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

import mt5_api as mt5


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
        self._limit_notified      = False  # Chặn spam Telegram khi đã gửi daily limit alert
        self._limit_acknowledged  = False  # User cho phép tiếp tục sau daily limit

        # v5.22: Callback khi SL hit — để TradingBot reset cooldown từ thời điểm CLOSE
        # Root cause: cooldown tính từ OPEN → có thể vào lệnh chỉ 7 min sau SL close
        # Loss #1584398816: mở 17:28, SL close 17:55, next trade 18:02 (34min từ OPEN > 25min)
        self.on_sl_close_callback = None

        # ── v5.20: Load today's stats từ file nếu bot restart giữa ngày ──────
        # Root cause: restart lúc 05:44 UTC → USDJPY stats reset về 0 → trade 04:47 không được count
        self._load_daily_stats_if_exists()

        # Trailing stop config
        self.trailing_enabled = RISK_CONFIG.get("trailing_stop_enabled", True)
        self.trailing_rr      = RISK_CONFIG.get("trailing_activate_rr", 1.0)
        self.trailing_step    = RISK_CONFIG.get("trailing_step_atr", 0.5)

        # Polling interval (giây)
        self.poll_interval = 5  # Kiểm tra mỗi 5 giây

        # API error tracking (giảm log spam khi API lỗi liên tục)
        self._positions_get_fail_count = 0

        self.logger.info("TradeMonitor khởi tạo.")

    # ─── KHỞI ĐỘNG / DỪNG ────────────────────────────────────────────────────

    def start(self):
        """Khởi chạy monitor trong thread riêng."""
        self._recover_orphan_positions()
        self._running = True
        self._thread  = threading.Thread(target=self._monitor_loop, daemon=True, name="TradeMonitor")
        self._thread.start()
        self.logger.info("TradeMonitor đã khởi động (background thread).")

    def _recover_orphan_positions(self):
        """
        v5.28: Khi bot khởi động lại, query các lệnh đang mở chưa được đăng ký.
        Tránh mất track orphan positions khi restart giữa chừng.
        """
        try:
            positions = mt5.positions_get(symbol=SYMBOL)
            if not positions:
                return
            for pos in positions:
                if pos.magic != self.MAGIC_NUMBER:
                    continue
                if pos.ticket in self._open_positions:
                    continue
                action = "BUY" if pos.type == 0 else "SELL"
                # Dùng atr=0 vì không có ATR lúc recover (trailing stop sẽ không hoạt động)
                self._open_positions[pos.ticket] = {
                    "action":     action,
                    "open_price": pos.open_price,
                    "sl":         pos.sl,
                    "tp":         pos.tp,
                    "lots":       pos.volume,
                    "atr":        0.0,
                    "open_time":  datetime.now(timezone.utc),
                    "last_profit": pos.profit,
                    "trailing_activated": False,
                }
                self.logger.info(
                    f"TradeMonitor: Recovered orphan #{pos.ticket} "
                    f"({action} {SYMBOL} @ {pos.open_price} | P&L={pos.profit:.2f})"
                )
        except Exception as e:
            self.logger.warning(f"TradeMonitor: _recover_orphan_positions lỗi: {e}")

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
        # Lấy tất cả lệnh đang mở thuộc bot này (theo magic number)
        current_positions = mt5.positions_get(symbol=SYMBOL)
        active_tickets = set()

        # None = lỗi API (504 timeout, network drop, v.v.)
        # KHÔNG được phát hiện "đóng lệnh" khi API lỗi — tránh ghost notification
        api_ok = current_positions is not None

        if current_positions:
            if self._positions_get_fail_count > 0:
                self.logger.info(f"TradeMonitor: positions_get() phục hồi sau {self._positions_get_fail_count} lần lỗi")
            self._positions_get_fail_count = 0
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
        # Fix ghost trade: chỉ xử lý khi API trả về hợp lệ (không phải None)
        # Root cause: positions_get() trả None (HTTP 504) → active_tickets rỗng
        # → bot tưởng tất cả lệnh đã đóng → gửi thông báo ghost với close_price=0.00
        if not api_ok:
            self._positions_get_fail_count += 1
            # Log: lần đầu + mỗi 60 giây (mỗi 12 lần poll × 5s) — tránh spam log
            if self._positions_get_fail_count == 1 or self._positions_get_fail_count % 12 == 0:
                self.logger.warning(
                    f"TradeMonitor: positions_get() lỗi (lần {self._positions_get_fail_count}) "
                    f"— bỏ qua phát hiện đóng lệnh, giữ {len(self._open_positions)} vị thế"
                )
            return

        closed_tickets = set(self._open_positions.keys()) - active_tickets
        for ticket in closed_tickets:
            self._handle_closed_trade(ticket)

    def _handle_closed_trade(self, ticket: int):
        """Xử lý khi phát hiện lệnh đã đóng — lấy lịch sử và gửi thông báo."""
        trade_info = self._open_positions.pop(ticket, {})
        last_known_profit = trade_info.get("last_profit", None)  # P&L từ lần poll cuối

        # Lấy deal history để biết P&L thực tế
        # MetaAPI xử lý deal bất đồng bộ — có thể chưa có ngay khi position biến mất
        # → Retry 3 lần với 3s delay mỗi lần
        from datetime import timedelta
        open_time = trade_info.get("open_time", datetime.now(timezone.utc) - timedelta(days=1))
        # Trừ 5 phút để tránh lệch đồng hồ
        time_from_ts = max(0.0, open_time.timestamp() - 300)

        profit = None
        close_price = 0.0
        close_reason = "Unknown"

        for attempt in range(3):
            if attempt > 0:
                time.sleep(3)  # Chờ MetaAPI xử lý deal

            deals = mt5.history_deals_get(
                time_from_ts,
                datetime.now(timezone.utc).timestamp() + 60
            )

            if deals:
                for deal in deals:
                    if deal.order == ticket or deal.position_id == ticket:
                        if deal.entry == mt5.DEAL_ENTRY_OUT:
                            profit      = deal.profit
                            close_price = deal.price
                            if deal.reason == mt5.DEAL_REASON_SL:
                                close_reason = "Stop Loss"
                            elif deal.reason == mt5.DEAL_REASON_TP:
                                close_reason = "Take Profit"
                            elif deal.reason == mt5.DEAL_REASON_CLIENT:
                                close_reason = "Đóng thủ công"
                            else:
                                close_reason = f"Code {deal.reason}"
                            break

            if profit is not None:
                break  # Tìm được deal, thoát retry loop

        # Fallback: dùng last_profit nếu deal không tìm được sau 3 lần thử
        if profit is None:
            profit = last_known_profit if last_known_profit is not None else 0.0
            self.logger.warning(
                f"TradeMonitor: Không tìm được deal đóng #{ticket} sau 3 lần thử "
                f"— dùng last_profit={profit:.2f} làm fallback (SL/TP từ vị thế đăng ký)"
            )
            # Đoán lý do từ SL/TP nếu chưa biết
            if close_reason == "Unknown" and profit != 0.0:
                if profit < 0:
                    close_reason = "Stop Loss (fallback)"
                else:
                    close_reason = "Take Profit (fallback)"

        # Cập nhật daily stats — phân biệt rõ WIN/LOSS/BREAKEVEN
        self._daily_profit += profit
        if profit > 0:
            self._daily_wins += 1
            result_emoji = "✅ WIN"
        elif profit < 0:
            self._daily_losses += 1
            result_emoji = "❌ LOSS"
        else:
            # profit == 0: hòa (đóng đúng giá vào) hoặc deal không tìm được
            # KHÔNG nhầm thành WIN khi thực ra là deal chưa tìm được
            if close_reason.startswith("Stop Loss"):
                self._daily_losses += 1
                result_emoji = "❌ LOSS (SL)"
            elif close_reason.startswith("Take Profit"):
                self._daily_wins += 1
                result_emoji = "✅ WIN (TP)"
            else:
                # Thực sự hòa hoặc chưa xác định — không count W/L
                result_emoji = "⚖️ BREAKEVEN"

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

        # v5.20: Lưu stats ngay sau mỗi lệnh đóng (không chờ đến midnight)
        # Root cause: bot restart giữa ngày → stats reset → trades trước restart mất
        today = datetime.now(timezone.utc).date()
        self._save_daily_stats(today)

        # v5.22: Callback khi SL hit — reset cooldown từ thời điểm CLOSE, không phải OPEN
        if close_reason.startswith("Stop Loss") and self.on_sl_close_callback:
            try:
                self.on_sl_close_callback()
            except Exception:
                pass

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
        if not self.trailing_enabled:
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

    def acknowledge_limit(self):
        """User xác nhận tiếp tục trade sau daily limit — bypass limit check."""
        self._limit_acknowledged = True
        self._limit_notified     = True  # Không gửi lại thông báo
        self.logger.info("Daily limit acknowledged by user — tiếp tục trading")

    def _check_daily_limits(self) -> bool:
        """
        Kiểm tra Daily Loss Limit và Daily Profit Target.
        Nếu vượt ngưỡng → trả về True để báo cho main loop dừng giao dịch.
        User có thể acknowledge → bypass limit check.
        """
        # User đã xác nhận tiếp tục → bypass limit
        if self._limit_acknowledged:
            return False

        account = mt5.account_info()
        if account is None:
            return False

        balance = account.balance
        if balance == 0:
            return False

        daily_pnl_pct = (self._daily_profit / balance) * 100
        loss_limit    = RISK_CONFIG.get("daily_loss_limit_pct", 6.0)
        profit_target = RISK_CONFIG.get("daily_profit_target_pct", 5.0)

        if daily_pnl_pct <= -loss_limit:
            if not self._limit_notified:
                # Gửi interactive message thay vì dừng cứng — user chọn tiếp tục/dừng
                self.notifier.notify_daily_limit_interactive(daily_pnl_pct, loss_limit, self._daily_profit)
                self._limit_notified = True
            return True

        if daily_pnl_pct >= profit_target:
            if not self._limit_notified:
                msg = (
                    f"🎯 DAILY PROFIT TARGET đạt! P&L hôm nay: +{daily_pnl_pct:.2f}% "
                    f"(mục tiêu: +{profit_target}%). Bot tạm dừng để bảo toàn lợi nhuận."
                )
                self.logger.info(msg)
                self.notifier.notify_error(msg)
                self._limit_notified = True
            return True

        return False

    def _check_daily_reset(self):
        """Reset daily stats mỗi ngày mới (UTC 00:00)."""
        today = datetime.now(timezone.utc).date()
        if self._daily_reset_date != today:
            if self._daily_reset_date is not None:
                # Lưu stats rồi gửi báo cáo tổng hợp (chỉ 1 bot gửi nhờ atomic flag)
                self._save_daily_stats(self._daily_reset_date)
                self._maybe_send_combined_report(self._daily_reset_date)
            self._daily_profit       = 0.0
            self._daily_wins         = 0
            self._daily_losses       = 0
            self._limit_notified     = False   # Reset flag để ngày mới gửi thông báo được
            self._limit_acknowledged = False   # Reset acknowledgement mỗi ngày mới
            self._daily_reset_date = today
            self.logger.info(f"Daily stats đã reset cho ngày {today}.")

    def _load_daily_stats_if_exists(self):
        """Load daily stats từ file nếu bot restart giữa ngày (v5.20)."""
        import json, os
        today = datetime.now(timezone.utc).date()
        data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
        stats_file = os.path.join(data_dir, f"daily_{SYMBOL}_{today}.json")
        if os.path.exists(stats_file):
            try:
                with open(stats_file, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                self._daily_profit = float(saved.get("profit", 0.0))
                self._daily_wins   = int(saved.get("wins", 0))
                self._daily_losses = int(saved.get("losses", 0))
                self._daily_reset_date = today  # Ngăn _check_daily_reset reset lại
                self.logger.info(
                    f"TradeMonitor: Restored daily stats từ file "
                    f"P&L=${self._daily_profit:.2f} W{self._daily_wins}/L{self._daily_losses}"
                )
            except Exception as e:
                self.logger.warning(f"TradeMonitor: Không load được daily stats: {e}")

    def _save_daily_stats(self, report_date):
        """Lưu daily stats của symbol hiện tại vào file JSON chia sẻ."""
        import json, os
        data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
        os.makedirs(data_dir, exist_ok=True)
        stats_file = os.path.join(data_dir, f"daily_{SYMBOL}_{report_date}.json")
        stats = {
            "symbol":  SYMBOL,
            "date":    str(report_date),
            "profit":  self._daily_profit,
            "wins":    self._daily_wins,
            "losses":  self._daily_losses,
        }
        try:
            with open(stats_file, "w", encoding="utf-8") as f:
                json.dump(stats, f)
            self.logger.info(
                f"Đã lưu daily stats {SYMBOL} {report_date}: "
                f"P&L=${self._daily_profit:.2f} W{self._daily_wins}/L{self._daily_losses}"
            )
        except Exception as e:
            self.logger.warning(f"_save_daily_stats lỗi: {e}")

    def _maybe_send_combined_report(self, report_date):
        """
        Gửi 1 báo cáo tổng hợp tất cả symbols.
        Dùng atomic flag (os.O_EXCL) để đảm bảo chỉ 1 process gửi.
        """
        import json, os, glob
        data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
        sent_flag = os.path.join(data_dir, f"daily_sent_{report_date}.flag")

        # Atomic: chỉ process đầu tiên tạo được flag mới gửi
        try:
            fd = os.open(sent_flag, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
        except FileExistsError:
            return  # Bot khác đã gửi rồi
        except Exception as e:
            self.logger.warning(f"_maybe_send_combined_report flag error: {e}")
            return

        # v5.19: Đợi 20s để các bot khác có thời gian lưu stats trước khi đọc
        # Root cause race condition: XAUUSD bot tạo flag trước, đọc ngay → USDJPY chưa kịp save
        # → "USDJPY: Không có dữ liệu" dù đã trade
        import time
        time.sleep(20)

        # Đọc stats của tất cả symbols (có file là có data)
        all_stats = {}
        for sym in ["XAUUSD", "USDJPY", "BTCUSD"]:
            sym_file = os.path.join(data_dir, f"daily_{sym}_{report_date}.json")
            if os.path.exists(sym_file):
                try:
                    with open(sym_file, "r", encoding="utf-8") as f:
                        all_stats[sym] = json.load(f)
                except Exception:
                    all_stats[sym] = None
            else:
                all_stats[sym] = None

        # Dọn flag files cũ hơn 7 ngày
        try:
            for old in glob.glob(os.path.join(data_dir, "daily_sent_*.flag")):
                fn = os.path.basename(old)  # daily_sent_2026-03-01.flag
                d_str = fn.replace("daily_sent_", "").replace(".flag", "")
                from datetime import date as _date
                d = _date.fromisoformat(d_str)
                if (report_date - d).days > 7:
                    os.remove(old)
        except Exception:
            pass

        self.notifier.notify_combined_daily_summary(all_stats, str(report_date))

    # ─── THUỘC TÍNH ──────────────────────────────────────────────────────────

    @property
    def daily_profit(self) -> float:
        return self._daily_profit

    @property
    def is_daily_limit_hit(self) -> bool:
        return self._check_daily_limits()
