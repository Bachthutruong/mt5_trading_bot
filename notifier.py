"""
╔══════════════════════════════════════════════════════════════╗
║       MODULE: NOTIFIER v2.0 - Hệ thống thông báo           ║
╚══════════════════════════════════════════════════════════════╝

Thông báo đầy đủ:
  ① Trước khi vào lệnh (pre-trade alert)
  ② Sau khi lệnh khớp (trade confirmed)
  ③ Khi lệnh ĐÓNG (lãi/lỗ, lý do đóng)  ← MỚI
  ④ Trailing Stop kích hoạt               ← MỚI
  ⑤ Lỗi / Cảnh báo
  ⑥ Báo cáo tóm tắt cuối ngày            ← MỚI
"""

import requests
import threading
import time as _time
from datetime import datetime, timezone
from typing import Optional
from logger import setup_logger
from config import TELEGRAM_CONFIG, SYMBOL


class Notifier:
    """
    Quản lý tất cả thông báo: Console + Telegram.
    Mọi sự kiện quan trọng đều được ghi log và gửi Telegram.
    """

    TELEGRAM_API = "https://api.telegram.org/bot{token}/sendMessage"

    def __init__(self):
        self.logger   = setup_logger("Notifier")
        self.enabled  = TELEGRAM_CONFIG["enabled"]
        self.token    = TELEGRAM_CONFIG["bot_token"]
        self.chat_id  = TELEGRAM_CONFIG["chat_id"]
        self.parse_mode = TELEGRAM_CONFIG["parse_mode"]
        self._ready   = self._validate_config()
        # Telegram callback polling (cho interactive daily limit)
        self._pending_callback: Optional[str] = None  # "daily_continue" | "daily_stop" | None
        self._polling_active  = False
        self._update_offset   = 0

    # ─── ① THÔNG BÁO TRƯỚC KHI VÀO LỆNH ─────────────────────────────────────

    def notify_pre_trade(
        self,
        action: str, news_summary: str, tech_summary: str,
        entry_price: float, sl_price: float, tp_price: float,
        lot_size: float, risk_amount: float,
        sentiment_score: float, tech_confirmations: int,
        total_score: int = 0, source_scores: dict = None,
        # v3.0 mới
        news_strength: str = "NEUTRAL",
        sentiment_trend: str = "STABLE",
        contradiction: bool = False,
        bb_squeeze: bool = False,
        market_structure: str = "NEUTRAL",
        divergence_type: str = "NEUTRAL",
        adx_value: float = 0.0,
        willr_value: float = -50.0,
        volume_signal: str = "NORMAL",
        top_headlines: list = None,
    ):
        """Thông báo BẮT BUỘC trước khi đặt lệnh (v3.0 — đầy đủ thông tin)."""
        source_scores = source_scores or {}
        rr = abs(tp_price - entry_price) / abs(sl_price - entry_price) if sl_price != entry_price else 0
        time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        emoji_action = "🟢 BUY" if action == "BUY" else "🔴 SELL"

        trend_icons = {"IMPROVING": "↗", "STABLE": "→", "DETERIORATING": "↘"}
        trend_icon  = trend_icons.get(sentiment_trend, "→")
        warn_str    = " ⚠️ MÂU THUẪN" if contradiction else ""
        squeeze_str = " ⚡ BB-SQUEEZE" if bb_squeeze else ""

        # Console
        console = f"""
╔══════════════════════════════════════════════════════╗
║  🚨 THÔNG BÁO VÀO LỆNH  [{time_str}]
╠══════════════════════════════════════════════════════╣
║  Cặp:    {SYMBOL}  |  Hành động: {emoji_action}
║  Giá:    {entry_price:<10.2f}  SL: {sl_price:<10.2f}  TP: {tp_price:<10.2f}
║  Lot:    {lot_size:.2f}     |  Rủi ro: ${risk_amount:.2f}  |  R:R = 1:{rr:.2f}
╠══════════════════════════════════════════════════════╣
║  📊 KỸ THUẬT: {total_score}/100  ({tech_confirmations}/9 xác nhận)
║  ADX={adx_value:.1f} | WillR={willr_value:.1f} | Vol={volume_signal} | MS={market_structure}
║  Div={divergence_type}{squeeze_str}
║  {self._short(tech_summary, 52)}
╠══════════════════════════════════════════════════════╣
║  📰 TÂM LÝ: {news_strength} (Score:{sentiment_score:+.2f}) {trend_icon}{warn_str}
║  {self._short(news_summary, 52)}
╚══════════════════════════════════════════════════════╝"""
        print(console)
        self.logger.info(
            f"PRE-TRADE | {SYMBOL} {action} | Score: {total_score}/100 | "
            f"Senti: {sentiment_score:+.2f} ({news_strength}) | "
            f"ADX={adx_value:.1f} | WillR={willr_value:.1f} | "
            f"SL: {sl_price:.2f} | TP: {tp_price:.2f} | Lot: {lot_size}"
        )

        # Telegram
        if self._ready:
            src_str = " | ".join(f"{k.upper()[:2]}:{v:+.2f}" for k, v in source_scores.items()
                                 if k != "composite") if source_scores else "N/A"
            extras = []
            if bb_squeeze:     extras.append("⚡ BB Squeeze")
            if contradiction:  extras.append("⚠️ Mâu thuẫn nguồn tin")
            if divergence_type != "NEUTRAL": extras.append(f"📐 Phân kỳ RSI ({divergence_type})")
            extras_str = " | ".join(extras) if extras else "Không có cảnh báo"

            tg_msg = (
                f"{'🟢' if action == 'BUY' else '🔴'} <b>TÍN HIỆU {action} — {SYMBOL}</b>\n"
                f"⏰ <code>{time_str}</code>\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"💵 <b>Vào lệnh:</b>    <code>{entry_price:.2f}</code>\n"
                f"🛡️ <b>Stop Loss:</b>   <code>{sl_price:.2f}</code>\n"
                f"🎯 <b>Take Profit:</b> <code>{tp_price:.2f}</code>\n"
                f"📦 <b>Lot:</b>         <code>{lot_size:.2f}</code>\n"
                f"💰 <b>Rủi ro:</b>      <code>${risk_amount:.2f}</code>\n"
                f"⚖️ <b>R:R Ratio:</b>   <code>1:{rr:.2f}</code>\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"📊 <b>Điểm kỹ thuật: {total_score}/100</b> ({tech_confirmations}/9 xác nhận)\n"
                f"ADX: <code>{adx_value:.1f}</code> | "
                f"WillR: <code>{willr_value:.1f}</code> | "
                f"Vol: <code>{volume_signal}</code> | "
                f"MS: <code>{market_structure}</code>\n"
                f"<code>{self._short(tech_summary, 200)}</code>\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"📰 <b>Tâm lý: {news_strength} {trend_icon}</b> (Score: {sentiment_score:+.2f})\n"
                f"Nguồn: {src_str}\n"
                f"<code>{self._short(news_summary, 200)}</code>\n"
            )
            # Thêm headlines nếu có
            if top_headlines:
                hl_lines = "\n".join(f"  • {h}" for h in top_headlines[:3])
                tg_msg += f"📋 <b>Bài báo liên quan:</b>\n{hl_lines}\n"
            tg_msg += (
                f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"ℹ️ {extras_str}"
            )
            self._send(tg_msg)

    # ─── ② SAU KHI LỆNH KHỚP ─────────────────────────────────────────────────

    def notify_trade_executed(
        self, action: str, ticket: int,
        entry_price: float, sl_price: float, tp_price: float, lot_size: float
    ):
        msg = f"✅ LỆNH KHỚP #{ticket} | {SYMBOL} {action}\n📌 {lot_size:.2f} Lot @ {entry_price:.2f}\n🛡️ SL: {sl_price:.2f} | 🎯 TP: {tp_price:.2f}"
        print(f"\n✅ [KHỚP] #{ticket} {SYMBOL} {action} @ {entry_price:.2f}")
        self.logger.info(f"EXECUTED | #{ticket} {SYMBOL} {action} @ {entry_price:.2f}")
        if self._ready:
            self._send(f"<b>{msg}</b>")

    # ─── ③ KHI LỆNH ĐÓNG (LÃI / LỖ) ─────────────────────────────────────────

    def notify_trade_closed(
        self,
        ticket: int, action: str,
        open_price: float, close_price: float,
        sl: float, tp: float, lots: float,
        profit: float, close_reason: str,
        duration_str: str,
        daily_profit: float, daily_wins: int, daily_losses: int,
        result_emoji: str,
    ):
        """
        Thông báo khi lệnh đóng — bất kể lý do:
        TP, SL, hoặc đóng thủ công.
        """
        time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        is_win   = profit >= 0
        direction_emoji = "🟢" if action == "BUY" else "🔴"
        pnl_emoji = "💚" if is_win else "💔"
        pnl_str   = f"${profit:+.2f}" if profit != 0 else "$0.00"

        # Console
        console = f"""
{'='*54}
  {result_emoji}  LỆNH ĐÓNG #{ticket}  [{time_str}]
  {direction_emoji} {SYMBOL} {action} | {lots:.2f} Lot
  📥 Vào: {open_price:.2f}  →  📤 Ra: {close_price:.2f}
  Lý do đóng: {close_reason}  |  Thời gian: {duration_str}
  {pnl_emoji} P&L: {pnl_str}
  ─────────────────────────────────────────────
  📅 Hôm nay: ${daily_profit:+.2f} | W:{daily_wins} / L:{daily_losses}
{'='*54}"""
        print(console)
        self.logger.info(
            f"CLOSED #{ticket} {SYMBOL} {action} | {close_reason} | "
            f"P&L: {pnl_str} | Daily: ${daily_profit:+.2f}"
        )

        # Telegram
        if self._ready:
            win_loss = "WIN 🏆" if is_win else "LOSS 💸"
            tg_msg = (
                f"{pnl_emoji} <b>LỆNH ĐÓNG — {win_loss}</b>\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"🎫 <b>Ticket:</b>    <code>#{ticket}</code>\n"
                f"{direction_emoji} <b>Lệnh:</b>     <code>{SYMBOL} {action} — {lots:.2f} Lot</code>\n"
                f"📥 <b>Mở:</b>       <code>{open_price:.2f}</code>\n"
                f"📤 <b>Đóng:</b>     <code>{close_price:.2f}</code>\n"
                f"🔖 <b>Lý do:</b>    <code>{close_reason}</code>\n"
                f"⏱️ <b>Giữ:</b>      <code>{duration_str}</code>\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"{pnl_emoji} <b>Lãi/Lỗ:</b>   <code>{pnl_str}</code>\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"📅 <b>Hôm nay:</b>  <code>${daily_profit:+.2f} | ✅{daily_wins} ❌{daily_losses}</code>"
            )
            self._send(tg_msg)

    # ─── ④ TRAILING STOP KÍCH HOẠT ───────────────────────────────────────────

    def notify_trailing_stop_activated(
        self, ticket: int, action: str, new_sl: float, current_price: float
    ):
        """Thông báo khi Trailing Stop được kích hoạt."""
        msg_console = (
            f"\n✨ [TRAILING STOP] #{ticket} {SYMBOL} {action} | "
            f"Giá: {current_price:.2f} | SL mới: {new_sl:.2f} (Break-Even+ zone)"
        )
        print(msg_console)
        self.logger.info(f"TRAILING STOP | #{ticket} {action} | Price: {current_price:.2f} | New SL: {new_sl:.2f}")

        if self._ready:
            self._send(
                f"✨ <b>Trailing Stop kích hoạt</b>\n"
                f"🎫 Ticket <code>#{ticket}</code> | {SYMBOL} {action}\n"
                f"📌 Giá hiện tại: <code>{current_price:.2f}</code>\n"
                f"🛡️ SL dịch sang: <code>{new_sl:.2f}</code> (Break-Even+)"
            )

    # ─── ⑥ BÁO CÁO TỔNG KẾT NGÀY ────────────────────────────────────────────

    def notify_combined_daily_summary(self, all_stats: dict, report_date: str):
        """
        Gửi 1 báo cáo tổng hợp tất cả symbols.
        all_stats = {"XAUUSD": {...} | None, "USDJPY": {...} | None, "BTCUSD": {...} | None}
        """
        total_profit = sum((s["profit"] if s else 0.0) for s in all_stats.values())
        total_wins   = sum((s["wins"]   if s else 0)   for s in all_stats.values())
        total_losses = sum((s["losses"] if s else 0)   for s in all_stats.values())
        total_trades = total_wins + total_losses
        win_rate = (total_wins / total_trades * 100) if total_trades > 0 else 0
        result_emoji = "🏆" if total_profit >= 0 else "📉"

        time_str = datetime.now().strftime("%H:%M:%S")
        self.logger.info(
            f"COMBINED DAILY SUMMARY | {report_date} | "
            f"Total P&L: ${total_profit:+.2f} | W{total_wins}/L{total_losses} | WR: {win_rate:.1f}%"
        )

        if not self._ready:
            return

        sym_emojis = {"XAUUSD": "🥇", "USDJPY": "💴", "BTCUSD": "₿"}
        lines = [
            f"📅 <b>BÁO CÁO NGÀY {report_date}</b>",
            f"⏰ <code>{time_str} UTC</code>",
            f"━━━━━━━━━━━━━━━━━━━━━━━━",
            f"{result_emoji} <b>P&L tổng:</b>  <code>${total_profit:+.2f}</code>",
            f"📊 <b>Tổng lệnh:</b> <code>{total_trades}</code>"
            f"  |  🎯 <b>Win Rate:</b> <code>{win_rate:.1f}%</code>",
            f"✅ <b>Thắng:</b> <code>{total_wins}</code>"
            f"  |  ❌ <b>Thua:</b> <code>{total_losses}</code>",
            f"━━━━━━━━━━━━━━━━━━━━━━━━",
        ]

        for sym, s in all_stats.items():
            emoji = sym_emojis.get(sym, "📈")
            if s is None:
                lines.append(f"{emoji} <b>{sym}:</b>  <code>Không có dữ liệu</code>")
            else:
                sym_trades = s["wins"] + s["losses"]
                sym_wr = (s["wins"] / sym_trades * 100) if sym_trades > 0 else 0
                p_emoji = "🟢" if s["profit"] >= 0 else "🔴"
                lines.append(
                    f"{emoji} <b>{sym}:</b>  "
                    f"{p_emoji} <code>${s['profit']:+.2f}</code>  "
                    f"W<code>{s['wins']}</code>/L<code>{s['losses']}</code>"
                    f"  (<code>{sym_wr:.0f}%</code>)"
                )

        self._send("\n".join(lines))

    # ─── THỊ TRƯỜNG MỞ / ĐÓNG CỬA ───────────────────────────────────────────

    def notify_market_opened(self, symbol: str):
        """Thông báo thị trường / phiên giao dịch mở cửa."""
        time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"\n🟢 [{symbol}] THỊ TRƯỜNG MỞ CỬA | {time_str}")
        self.logger.info(f"MARKET OPENED | {symbol}")
        if self._ready:
            self._send(
                f"🟢 <b>THỊ TRƯỜNG MỞ CỬA — {symbol}</b>\n"
                f"⏰ <code>{time_str}</code>\n"
                f"✅ Bot bắt đầu quét tín hiệu"
            )

    def notify_market_closed(self, symbol: str):
        """Thông báo thị trường / phiên giao dịch đóng cửa."""
        time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"\n🔴 [{symbol}] THỊ TRƯỜNG ĐÓNG CỬA | {time_str}")
        self.logger.info(f"MARKET CLOSED | {symbol}")
        if self._ready:
            self._send(
                f"🔴 <b>THỊ TRƯỜNG ĐÓNG CỬA — {symbol}</b>\n"
                f"⏰ <code>{time_str}</code>\n"
                f"⏸️ Bot tạm dừng giao dịch, chờ phiên tiếp theo"
            )

    def notify_btc_paused(self, balance: float, min_balance: float):
        """BTCUSD tạm dừng vì số dư không đủ."""
        time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"\n⚠️  BTCUSD TẠM DỪNG | Số dư ${balance:,.2f} < ${min_balance:,.0f}")
        self.logger.warning(f"BTC PAUSED | Balance ${balance:.2f} < min ${min_balance:.0f}")
        if self._ready:
            self._send(
                f"⚠️ <b>BTCUSD TẠM DỪNG — SỐ DƯ KHÔNG ĐỦ</b>\n"
                f"⏰ <code>{time_str}</code>\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"💰 Số dư hiện tại:  <code>${balance:,.2f}</code>\n"
                f"📊 Yêu cầu tối thiểu: <code>${min_balance:,.0f}</code>\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"💡 Nạp thêm tiền để kích hoạt lại BTCUSD\n"
                f"✅ Bot XAUUSD vẫn hoạt động bình thường"
            )

    # ─── CÁC THÔNG BÁO PHỤ ───────────────────────────────────────────────────

    def notify_trade_rejected(self, action: str, reason: str, error_code: Optional[int] = None):
        err = f" (Err:{error_code})" if error_code else ""
        print(f"\n⚠️  [TỪ CHỐI] {SYMBOL} {action} | {reason}{err}")
        self.logger.warning(f"REJECTED | {SYMBOL} {action} | {reason}{err}")
        if self._ready:
            self._send(f"⚠️ <b>LỆNH BỊ TỪ CHỐI{err}</b>\n{SYMBOL} {action}\nLý do: {reason}")

    def notify_signal_skipped(self, reason: str):
        print(f"  ℹ️  Bỏ qua: {reason}")
        self.logger.info(f"SKIPPED | {reason}")

    def notify_bot_started(self):
        msg = (
            f"🤖 <b>MT5 BOT v3.0 ĐÃ KHỞI ĐỘNG</b>\n"
            f"📌 Symbol: <code>{SYMBOL}</code>\n"
            f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"✅ 3-nguồn tin | 9 chỉ báo (RSI+MACD+EMA+BB+Stoch+ADX+WillR+Vol+MS)\n"
            f"✅ Time-decay news | Sentiment momentum | Divergence detection\n"
            f"✅ 12 mẫu nến | Fibonacci | BB Squeeze | Trailing Stop"
        )
        print(f"\n🤖 BOT MT5 v3.0 ĐÃ KHỞI ĐỘNG | {SYMBOL}")
        self.logger.info("BOT STARTED v3.0")
        if self._ready:
            self._send(msg)

    def notify_bot_stopped(self, reason: str = "Người dùng dừng"):
        print(f"\n🛑 BOT DỪNG | {reason}")
        self.logger.info(f"BOT STOPPED | {reason}")
        if self._ready:
            self._send(f"🛑 <b>BOT ĐÃ DỪNG</b>\nLý do: {reason}")

    def notify_error(self, msg: str):
        print(f"\n🚨 [LỖI] {msg}")
        self.logger.error(f"ERROR | {msg}")
        if self._ready:
            self._send(f"🚨 <b>LỖI BOT</b>\n{msg}")

    # ─── DAILY LIMIT INTERACTIVE ─────────────────────────────────────────────

    def notify_daily_limit_interactive(self, daily_pnl_pct: float, limit_pct: float, daily_profit: float):
        """Gửi thông báo interactive khi đạt daily limit — user chọn tiếp tục hay dừng."""
        time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        msg_text = (
            f"🛑 <b>DAILY LOSS LIMIT — {SYMBOL}</b>\n"
            f"⏰ <code>{time_str}</code>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📉 P&L hôm nay: <code>{daily_pnl_pct:+.2f}%</code>\n"
            f"⚠️ Giới hạn: <code>-{limit_pct:.1f}%</code>\n"
            f"💰 Lỗ: <code>${daily_profit:+.2f}</code>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"⏸️ Bot tạm dừng giao dịch. Vẫn tiếp tục phân tích tín hiệu.\n\n"
            f"<b>Bạn muốn làm gì?</b>"
        )
        keyboard = {"inline_keyboard": [[
            {"text": "✅ Tiếp tục trade hôm nay", "callback_data": "daily_continue"},
            {"text": "🛑 Dừng đến ngày mai",      "callback_data": "daily_stop"},
        ]]}
        print(f"\n🛑 DAILY LIMIT | {SYMBOL} | P&L: {daily_pnl_pct:.2f}%")
        self.logger.warning(f"DAILY LIMIT HIT | {SYMBOL} | {daily_pnl_pct:.2f}% | ${daily_profit:.2f}")

        if not self._ready:
            return
        url = self.TELEGRAM_API.format(token=self.token)
        payload = {
            "chat_id": self.chat_id, "text": msg_text,
            "parse_mode": self.parse_mode, "reply_markup": keyboard,
            "disable_web_page_preview": True,
        }
        for attempt in range(1, 4):
            try:
                r = requests.post(url, json=payload, timeout=10)
                if r.status_code == 200:
                    self._pending_callback = None
                    self._start_callback_polling()
                    return
                self.logger.warning(f"Telegram daily limit (lần {attempt}): HTTP {r.status_code}")
            except Exception as e:
                self.logger.warning(f"Telegram daily limit (lần {attempt}): {e}")

    def _start_callback_polling(self):
        """Bắt đầu background thread polling Telegram getUpdates."""
        if self._polling_active:
            return
        self._polling_active = True
        t = threading.Thread(target=self._poll_updates, daemon=True, name="TelegramPoller")
        t.start()
        self.logger.info("TelegramPoller: Bắt đầu nhận callback từ user...")

    def _poll_updates(self):
        """Background thread: poll Telegram getUpdates để nhận inline keyboard callbacks."""
        url = f"https://api.telegram.org/bot{self.token}/getUpdates"
        while self._polling_active:
            try:
                params = {
                    "timeout": 5, "offset": self._update_offset,
                    "allowed_updates": ["callback_query"],
                }
                r = requests.get(url, params=params, timeout=10)
                if r.status_code == 200:
                    for update in r.json().get("result", []):
                        self._update_offset = update["update_id"] + 1
                        cb = update.get("callback_query", {})
                        cb_data = cb.get("data", "")
                        if cb_data in ("daily_continue", "daily_stop"):
                            self._pending_callback = cb_data
                            self._answer_callback(
                                cb.get("id", ""),
                                "✅ Bot tiếp tục giao dịch!" if cb_data == "daily_continue"
                                else "🛑 Bot dừng đến ngày mai.",
                            )
                            self._polling_active = False
                            self.logger.info(f"TelegramPoller: Nhận '{cb_data}' từ user")
                            return
            except Exception as e:
                self.logger.debug(f"TelegramPoller: {e}")
            _time.sleep(2)

    def _answer_callback(self, callback_id: str, text: str):
        """Dismiss loading indicator trên Telegram inline keyboard."""
        try:
            requests.post(
                f"https://api.telegram.org/bot{self.token}/answerCallbackQuery",
                json={"callback_query_id": callback_id, "text": text},
                timeout=5,
            )
        except Exception:
            pass

    def get_pending_callback(self) -> Optional[str]:
        """Trả về callback từ user ('daily_continue', 'daily_stop', hoặc None)."""
        return self._pending_callback

    def clear_pending_callback(self):
        """Xóa callback sau khi đã xử lý."""
        self._pending_callback = None
        self._polling_active   = False

    # ─── GỬI TELEGRAM ────────────────────────────────────────────────────────

    def _send(self, message: str) -> bool:
        url = self.TELEGRAM_API.format(token=self.token)
        payload = {
            "chat_id":    self.chat_id,
            "text":       message,
            "parse_mode": self.parse_mode,
            "disable_web_page_preview": True,
        }
        for attempt in range(1, 4):
            try:
                r = requests.post(url, json=payload, timeout=10)
                if r.status_code == 200:
                    return True
                self.logger.warning(f"Telegram (lần {attempt}): HTTP {r.status_code}")
            except Exception as e:
                self.logger.warning(f"Telegram (lần {attempt}): {e}")
        return False

    def _validate_config(self) -> bool:
        if not self.enabled:
            return False
        if "YOUR" in self.token or "YOUR" in str(self.chat_id):
            self.logger.warning("Telegram CHƯA CẤU HÌNH (config.py → TELEGRAM_CONFIG).")
            return False
        return True

    @staticmethod
    def _short(text: str, max_len: int) -> str:
        return text[:max_len] + "..." if len(text) > max_len else text
