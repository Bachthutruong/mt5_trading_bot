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

    def notify_daily_summary(
        self, daily_profit: float, wins: int, losses: int, report_date: str
    ):
        """Gửi báo cáo tổng kết cuối ngày."""
        total_trades = wins + losses
        win_rate = (wins / total_trades * 100) if total_trades > 0 else 0
        result_emoji = "🏆" if daily_profit >= 0 else "📉"

        time_str = datetime.now().strftime("%H:%M:%S")
        console = f"""
╔══════════════════════════════════════════════╗
║  📅 BÁO CÁO NGÀY {report_date}  [{time_str}]
╠══════════════════════════════════════════════╣
║  {result_emoji} P&L hôm nay:  ${daily_profit:+.2f}
║  ✅ Thắng: {wins}   ❌ Thua: {losses}   📊 Tổng: {total_trades}
║  🎯 Win Rate: {win_rate:.1f}%
╚══════════════════════════════════════════════╝"""
        print(console)
        self.logger.info(
            f"DAILY SUMMARY | {report_date} | P&L: ${daily_profit:+.2f} | "
            f"W/L: {wins}/{losses} | WinRate: {win_rate:.1f}%"
        )

        if self._ready:
            self._send(
                f"📅 <b>BÁO CÁO NGÀY {report_date}</b>\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"{result_emoji} <b>P&L:</b>      <code>${daily_profit:+.2f}</code>\n"
                f"✅ <b>Thắng:</b>    <code>{wins}</code>\n"
                f"❌ <b>Thua:</b>     <code>{losses}</code>\n"
                f"📊 <b>Tổng lệnh:</b><code>{total_trades}</code>\n"
                f"🎯 <b>Win Rate:</b> <code>{win_rate:.1f}%</code>"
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
