"""
╔══════════════════════════════════════════════════════════════╗
║    MODULE: TRADE MONITOR - Theo dõi & Thông báo đóng lệnh   ║
╚══════════════════════════════════════════════════════════════╝

Chức năng:
  - Chạy trong luồng riêng (Thread), theo dõi các lệnh đang mở
  - Phát hiện khi lệnh đóng (đạt TP / chạm SL / đóng thủ công)
  - Gửi thông báo Telegram ngay lập tức khi đóng lệnh (kèm P&L)
  - Thực hiện Trailing Stop nếu được bật
  - Báo cáo tổng kết cuối ngày
"""

import threading
import time
from datetime import datetime, timezone, date
from typing import Dict, Optional
from logger import setup_logger
from config import RISK_CONFIG, SYMBOL, TELEGRAM_CONFIG

try:
    import MetaTrader5 as mt5
except ImportError:
    mt5 = None


class TradeMonitor:
    """
    Theo dõi lệnh đang mở trong nền.
    Chạy song song với vòng lặp phân tích chính.
    """

    MAGIC_NUMBER = 20241226  # Phải khớp với TradeExecutor

    def __init__(self, notifier):
        self.logger   = setup_logger("TradeMonitor")
        self.notifier = notifier

        # Trạng thái
        self._running     = False
        self._thread: Optional[threading.Thread] = None

        # Lưu snapshot lệnh đang mở (ticket → thông tin)
        # Format: {ticket: {"open_price", "sl", "tp", "type", "lots", "open_time", "profit_at_last_check"}}
        self._open_positions: Dict[int, dict] = {}

        # Daily stats
        self._daily_profit    = 0.0
        self._daily_wins      = 0
        self._daily_losses    = 0
        self._daily_reset_date: Optional[date] = None

        # Trailing stop config
        self.trailing_enabled = RISK_CONFIG.get("trailing_stop_enabled", True)
        self.trailing_rr      = RISK_CONFIG.get("trailing_activate_rr", 1.0)
        self.trailing_step    = RISK_CONFIG.get("trailing_step_atr", 0.5)

        # Polling interval (giây)
        self.poll_interval = 5  # Kiểm tra mỗi 5 giây

        self.logger.info("TradeMonitor khởi tạo.")

    # ─── KHỞI ĐỘNG / DỪNG ────────────────────────────────────────────────────

    def start(self):
        """Khởi chạy monitor trong thread riêng."""
        self._running = True
        self._thread  = threading.Thread(target=self._monitor_loop, daemon=True, name="TradeMonitor")
        self._thread.start()
        self.logger.info("TradeMonitor đã khởi động (background thread).")

    def stop(self):
        """Dừng monitor."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=10)
        self.logger.info("TradeMonitor đã dừng.")

    def register_trade(self, ticket: int, action: str, open_price: float,
                       sl: float, tp: float, lots: float, atr: float):
        """
        Đăng ký lệnh mới để theo dõi.
        Gọi từ main.py sau khi lệnh được thực thi thành công.
        """
        self._open_positions[ticket] = {
            "action":     action,
            "open_price": open_price,
            "sl":         sl,
            "tp":         tp,
            "lots":       lots,
            "atr":        atr,
            "open_time":  datetime.now(timezone.utc),
            "last_profit": 0.0,
            "trailing_activated": False,
        }
        self.logger.info(f"TradeMonitor: Đang theo dõi ticket #{ticket} ({action} {SYMBOL} @ {open_price})")

    # ─── VÒNG LẶP CHÍNH ─────────────────────────────────────────────────────

    def _monitor_loop(self):
        """Vòng lặp theo dõi chạy trong background thread."""
        self.logger.debug("Monitor loop bắt đầu.")

        while self._running:
            try:
                self._check_daily_reset()
                self._check_positions()
                self._check_daily_limits()
            except Exception as e:
                self.logger.error(f"TradeMonitor lỗi: {e}", exc_info=True)

            time.sleep(self.poll_interval)

    def _check_positions(self):
        """
        So sánh danh sách lệnh đang mở với snapshot trước đó.
        Nếu một ticket biến mất → lệnh đã đóng → gửi thông báo.
        """
        if mt5 is None:
            return

        # Lấy tất cả lệnh đang mở thuộc bot này (theo magic number)
        current_positions = mt5.positions_get(symbol=SYMBOL)
        active_tickets = set()

        if current_positions:
            for pos in current_positions:
                if pos.magic == self.MAGIC_NUMBER:
                    active_tickets.add(pos.ticket)
                    # Cập nhật profit realtime (để trailing stop)
                    if pos.ticket in self._open_positions:
                        self._open_positions[pos.ticket]["last_profit"] = pos.profit
                        # Kiểm tra trailing stop
                        if self.trailing_enabled:
                            self._check_trailing_stop(pos)

        # Tìm các ticket đã đóng (có trong snapshot nhưng không còn mở)
        closed_tickets = set(self._open_positions.keys()) - active_tickets
        for ticket in closed_tickets:
            self._handle_closed_trade(ticket)

    def _handle_closed_trade(self, ticket: int):
        """Xử lý khi phát hiện lệnh đã đóng — lấy lịch sử và gửi thông báo."""
        if mt5 is None:
            return

        trade_info = self._open_positions.pop(ticket, {})

        # Lấy deal history để biết P&L thực tế
        # Sử dụng HistoryDeals với ticket
        from datetime import timedelta
        time_from = trade_info.get("open_time", datetime.now(timezone.utc) - timedelta(days=1))

        deals = mt5.history_deals_get(
            time_from.timestamp(),
            datetime.now(timezone.utc).timestamp() + 60
        )

        # Tìm deal đóng lệnh (entry_type = DEAL_ENTRY_OUT)
        profit = 0.0
        close_price = 0.0
        close_reason = "Unknown"

        if deals:
            for deal in deals:
                if deal.order == ticket or deal.position_id == ticket:
                    if deal.entry == mt5.DEAL_ENTRY_OUT:
                        profit      = deal.profit
                        close_price = deal.price
                        # Xác định lý do đóng
                        if deal.reason == mt5.DEAL_REASON_SL:
                            close_reason = "Stop Loss"
                        elif deal.reason == mt5.DEAL_REASON_TP:
                            close_reason = "Take Profit"
                        elif deal.reason == mt5.DEAL_REASON_CLIENT:
                            close_reason = "Đóng thủ công"
                        else:
                            close_reason = f"Code {deal.reason}"
                        break

        # Cập nhật daily stats
        self._daily_profit += profit
        if profit >= 0:
            self._daily_wins += 1
            result_emoji = "✅ WIN"
        else:
            self._daily_losses += 1
            result_emoji = "❌ LOSS"

        # Tính thời gian giữ lệnh
        open_time = trade_info.get("open_time", datetime.now(timezone.utc))
        duration = datetime.now(timezone.utc) - open_time
        duration_str = f"{int(duration.total_seconds()//60)} phút"

        action     = trade_info.get("action", "?")
        open_price = trade_info.get("open_price", 0.0)
        sl         = trade_info.get("sl", 0.0)
        tp         = trade_info.get("tp", 0.0)
        lots       = trade_info.get("lots", 0.0)

        self.logger.info(
            f"{'='*55}\n"
            f"LỆNH ĐÓNG #{ticket} | {SYMBOL} {action} | {result_emoji}\n"
            f"Lý do: {close_reason} | P&L: ${profit:+.2f} | Thời gian giữ: {duration_str}\n"
            f"Daily P&L: ${self._daily_profit:+.2f} | W/L: {self._daily_wins}/{self._daily_losses}"
        )

        # Gửi thông báo Telegram
        self.notifier.notify_trade_closed(
            ticket=ticket,
            action=action,
            open_price=open_price,
            close_price=close_price,
            sl=sl,
            tp=tp,
            lots=lots,
            profit=profit,
            close_reason=close_reason,
            duration_str=duration_str,
            daily_profit=self._daily_profit,
            daily_wins=self._daily_wins,
            daily_losses=self._daily_losses,
            result_emoji=result_emoji,
        )

    # ─── TRAILING STOP ────────────────────────────────────────────────────────

    def _check_trailing_stop(self, pos):
        """
        Trailing Stop: khi lãi đạt ngưỡng kích hoạt, dịch SL theo giá.
        Giúp bảo vệ lợi nhuận khi giá chạy đúng hướng.
        """
        if not self.trailing_enabled or mt5 is None:
            return

        ticket   = pos.ticket
        info     = self._open_positions.get(ticket, {})
        atr      = info.get("atr", 10.0)
        sl       = info.get("sl", pos.sl)
        action   = info.get("action", "")
        open_p   = info.get("open_price", pos.price_open)

        # Khoảng cách SL gốc
        sl_dist_orig = abs(open_p - sl)
        if sl_dist_orig == 0:
            return

        current_price = pos.price_current
        current_profit_dist = abs(current_price - open_p)

        # Kích hoạt trailing khi đã lãi >= trailing_rr × SL_distance
        activate_dist = sl_dist_orig * self.trailing_rr
        if current_profit_dist < activate_dist:
            return

        # Tính SL mới
        step = atr * self.trailing_step
        if action == "BUY":
            new_sl = current_price - sl_dist_orig
            new_sl = max(new_sl, sl + step)  # Chỉ dịch lên, không dịch xuống
            if new_sl <= pos.sl:
                return
        elif action == "SELL":
            new_sl = current_price + sl_dist_orig
            new_sl = min(new_sl, sl - step)  # Chỉ dịch xuống
            if new_sl >= pos.sl:
                return
        else:
            return

        # Gửi lệnh modify SL lên MT5
        symbol_info = mt5.symbol_info(SYMBOL)
        digits = symbol_info.digits if symbol_info else 2
        new_sl = round(new_sl, digits)

        request = {
            "action":   mt5.TRADE_ACTION_SLTP,
            "position": ticket,
            "sl":       new_sl,
            "tp":       pos.tp,
        }
        result = mt5.order_send(request)
        if result and result.retcode == mt5.TRADE_RETCODE_DONE:
            self._open_positions[ticket]["sl"] = new_sl
            if not info.get("trailing_activated"):
                self._open_positions[ticket]["trailing_activated"] = True
                self.logger.info(f"✨ Trailing Stop kích hoạt | Ticket #{ticket} | New SL: {new_sl:.2f}")
                # Thông báo Telegram
                self.notifier.notify_trailing_stop_activated(
                    ticket=ticket, action=action, new_sl=new_sl, current_price=current_price
                )
            else:
                self.logger.debug(f"Trailing Stop dịch chuyển | #{ticket} | SL mới: {new_sl:.2f}")
        else:
            err = result.retcode if result else "N/A"
            self.logger.warning(f"Trailing Stop modify thất bại | #{ticket} | RetCode: {err}")

    # ─── KIỂM TRA GIỚI HẠN RỦI RO THEO NGÀY ─────────────────────────────────

    def _check_daily_limits(self) -> bool:
        """
        Kiểm tra Daily Loss Limit và Daily Profit Target.
        Nếu vượt ngưỡng → trả về True để báo cho main loop dừng giao dịch.
        """
        if mt5 is None:
            return False

        account = mt5.account_info()
        if account is None:
            return False

        # Tính % P&L hôm nay so với balance đầu ngày
        # (Dùng equity hiện tại so với balance)
        balance = account.balance
        if balance == 0:
            return False

        daily_pnl_pct = (self._daily_profit / balance) * 100

        loss_limit   = RISK_CONFIG.get("daily_loss_limit_pct", 6.0)
        profit_target = RISK_CONFIG.get("daily_profit_target_pct", 5.0)

        if daily_pnl_pct <= -loss_limit:
            msg = (
                f"🛑 DAILY LOSS LIMIT đạt! P&L hôm nay: {daily_pnl_pct:.2f}% "
                f"(giới hạn: -{loss_limit}%). Bot đang tạm dừng giao dịch ngày hôm nay."
            )
            self.logger.warning(msg)
            self.notifier.notify_error(msg)
            return True

        if daily_pnl_pct >= profit_target:
            msg = (
                f"🎯 DAILY PROFIT TARGET đạt! P&L hôm nay: +{daily_pnl_pct:.2f}% "
                f"(mục tiêu: +{profit_target}%). Bot tạm dừng để bảo toàn lợi nhuận."
            )
            self.logger.info(msg)
            self.notifier.notify_error(msg)  # dùng notify_error để đảm bảo gửi Telegram
            return True

        return False

    def _check_daily_reset(self):
        """Reset daily stats mỗi ngày mới (UTC 00:00)."""
        today = datetime.now(timezone.utc).date()
        if self._daily_reset_date != today:
            if self._daily_reset_date is not None:
                # Gửi báo cáo ngày cũ trước khi reset
                self.notifier.notify_daily_summary(
                    daily_profit=self._daily_profit,
                    wins=self._daily_wins,
                    losses=self._daily_losses,
                    report_date=str(self._daily_reset_date)
                )
            self._daily_profit = 0.0
            self._daily_wins   = 0
            self._daily_losses = 0
            self._daily_reset_date = today
            self.logger.info(f"Daily stats đã reset cho ngày {today}.")

    # ─── THUỘC TÍNH ──────────────────────────────────────────────────────────

    @property
    def daily_profit(self) -> float:
        return self._daily_profit

    @property
    def is_daily_limit_hit(self) -> bool:
        return self._check_daily_limits()
