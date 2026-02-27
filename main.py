"""
╔══════════════════════════════════════════════════════════════╗
║        MT5 TRADING BOT v2.0 - Main Controller               ║
║                                                              ║
║  Quant Developer Professional Trading System                ║
║  Symbol: XAUUSD | Đa nguồn tin | 5 chỉ báo | Trailing Stop ║
╚══════════════════════════════════════════════════════════════╝

LUỒNG HOẠT ĐỘNG v2.0:
  1. Kết nối MetaAPI Cloud (không cần MT5 terminal)
  2. Khởi chạy TradeMonitor (background thread → theo dõi close + trailing)
  3. Vòng lặp phân tích:
     a. Kiểm tra Daily Limit (đạt target hoặc quá loss → dừng)
     b. Phân tích TIN TỨC đa nguồn (Finnhub + AlphaVantage + MarketAux)
     c. Kiểm tra Event Blackout (lịch kinh tế ForexFactory)
     d. Phân tích KỸ THUẬT 5 chỉ báo + HTF + Pattern (Score 0-100)
     e. Kiểm tra ĐỒNG THUẬN (news + tech cùng hướng, score ≥ 60/100)
     f. Kiểm tra PHIÊN giao dịch (London/NY) + spread + lệnh mở
     g. Tính LOT SIZE (rủi ro 2% vốn)
     h. THÔNG BÁO qua Console + Telegram
     i. THỰC THI lệnh → đăng ký TradeMonitor
  4. TradeMonitor theo dõi liên tục:
     - Phát hiện lệnh đóng → gửi Telegram P&L
     - Trailing Stop tự động
     - Báo cáo cuối ngày
"""

import time
import signal
from datetime import datetime, timezone
from typing import Optional

from config import SYMBOL, TIMEFRAME, TIMEFRAME_HTF, SIGNAL_CONFIG, RISK_CONFIG
from logger import setup_logger
from news_analyzer import NewsAnalyzer
from technical_analyzer import TechnicalAnalyzer
from risk_manager import RiskManager
from trade_executor import TradeExecutor
from notifier import Notifier
from trade_monitor import TradeMonitor


class TradingBot:
    """
    Bot giao dịch tự động MT5 v2.0.
    
    Kiến trúc:
    ┌──────────────────────────────────────────────────────────────┐
    │                     TradingBot (Main)                        │
    ├────────────┬────────────┬────────────┬──────────┬───────────┤
    │   News     │ Technical  │   Risk     │ Trade    │ Notifier  │
    │  Analyzer  │ Analyzer   │  Manager   │ Executor │           │
    │ ▪ Finnhub  │ ▪ RSI      │ ▪ Lot size │ ▪ MT5    │ ▪ Console │
    │ ▪ AlphaV   │ ▪ MACD     │ ▪ Session  │ ▪ Order  │ ▪ Telegram│
    │ ▪ MktAux   │ ▪ EMA      │ ▪ Spread   │ ▪ Retry  │ ▪ Close  │
    │ ▪ Calendar │ ▪ BB       │ ▪ Daily    │          │ ▪ Daily   │
    │            │ ▪ Stoch    │   Limit    │          │   Summary │
    │            │ ▪ HTF(H4)  │            │          │           │
    │            │ ▪ Patterns │            │          │           │
    └────────────┴────────────┴────────────┴──────────┴───────────┘
                               │
                    ┌─────────────────────┐
                    │   TradeMonitor      │
                    │ ▪ Background Thread │
                    │ ▪ Close Detection   │
                    │ ▪ Trailing Stop     │
                    │ ▪ Daily P&L Tracker │
                    └─────────────────────┘
    """

    VERSION = "3.0.0"

    def __init__(self):
        self.logger = setup_logger("TradingBot")

        # Modules
        self.news       = NewsAnalyzer()
        self.tech       = TechnicalAnalyzer()
        self.risk       = RiskManager()
        self.executor   = TradeExecutor()
        self.notifier   = Notifier()
        self.monitor    = TradeMonitor(self.notifier)

        # Config
        self.scan_interval     = SIGNAL_CONFIG["scan_interval_seconds"]
        self.min_sentiment     = SIGNAL_CONFIG["min_sentiment_score"]
        self.min_confirmations = SIGNAL_CONFIG["min_technical_confirmations"]
        self.min_total_score   = SIGNAL_CONFIG["min_total_score"]
        self.cooldown_min      = SIGNAL_CONFIG["trade_cooldown_minutes"]

        # State
        self._running = False
        self._last_trade_time: Optional[datetime] = None
        self._trade_count = 0
        self._scan_count = 0
        self._daily_paused = False  # True khi đạt daily limit

        # Graceful shutdown
        signal.signal(signal.SIGINT, self._on_shutdown)
        signal.signal(signal.SIGTERM, self._on_shutdown)

        self.logger.info(f"TradingBot v{self.VERSION} | {SYMBOL} | Entry: {TIMEFRAME} | HTF: {TIMEFRAME_HTF}")

    # ─── KHỞI ĐỘNG ───────────────────────────────────────────────────────────

    def start(self):
        """Khởi động bot."""
        self._banner()

        # Kết nối MetaAPI Cloud
        if not self.executor.connect():
            self.notifier.notify_error("Không thể kết nối MetaAPI!")
            return

        # Khởi chạy Trade Monitor (background thread)
        self.monitor.start()

        # Thông báo
        self.notifier.notify_bot_started()
        self._running = True

        self.logger.info(f"Bot chạy | Quét: {self.scan_interval}s | Cooldown: {self.cooldown_min} phút")

        # ── Vòng lặp chính ────────────────────────────────────────────────────
        try:
            while self._running:
                t0 = time.time()
                self._scan_count += 1

                self.logger.info(
                    f"\n{'━'*55}\n"
                    f"🔄 Lần quét #{self._scan_count} | {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
                )

                # Kiểm tra daily limit
                if self.monitor.is_daily_limit_hit:
                    if not self._daily_paused:
                        self._daily_paused = True
                        self.logger.info("📊 Daily limit đạt → tạm dừng giao dịch hôm nay.")
                else:
                    self._daily_paused = False

                if not self._daily_paused:
                    self._cycle()

                elapsed = time.time() - t0
                sleep = max(0, self.scan_interval - elapsed)
                if sleep > 0:
                    time.sleep(sleep)

        except Exception as e:
            self.logger.critical(f"Lỗi nghiêm trọng: {e}", exc_info=True)
            self.notifier.notify_error(f"Lỗi nghiêm trọng: {e}")
        finally:
            self._cleanup()

    # ─── CHU KỲ PHÂN TÍCH ────────────────────────────────────────────────────

    def _cycle(self):
        """Một chu kỳ: Tin tức → Kỹ thuật → Đồng thuận → Kiểm tra → Thực thi."""

        # ── BƯỚC 1: Phân tích tin tức đa nguồn ───────────────────────────────
        self.logger.info("📰 [1/8] Phân tích tin tức đa nguồn...")
        try:
            news = self.news.analyze()
        except Exception as e:
            self.logger.error(f"Lỗi tin tức: {e}")
            self.notifier.notify_signal_skipped(f"Lỗi module tin tức: {e}")
            return

        self.logger.info(
            f"   → Tin tức: {news.direction} | Score: {news.sentiment_score:+.3f} | "
            f"Conf: {news.confidence} | Tin: {news.news_count}"
        )

        # Kiểm tra blackout (sự kiện kinh tế lớn)
        if news.blackout_active:
            self.notifier.notify_signal_skipped(news.blackout_reason)
            return

        # Không còn bỏ qua tin tức NEUTRAL nữa (chuyển sang ưu tiên kỹ thuật)
        if news.direction == "NEUTRAL":
            self.logger.info("   → Tin tức NEUTRAL: Cho phép vào lệnh theo PTCB (Kỹ thuật)")

        # ── BƯỚC 2: Phân tích kỹ thuật 5 chỉ báo + HTF ──────────────────────
        self.logger.info("📊 [2/8] Phân tích kỹ thuật (RSI/MACD/EMA/BB/Stoch + HTF + Pattern)...")
        try:
            tech = self.tech.analyze()
        except Exception as e:
            self.logger.error(f"Lỗi kỹ thuật: {e}")
            self.notifier.notify_signal_skipped(f"Lỗi module kỹ thuật: {e}")
            return

        if tech is None:
            self.notifier.notify_signal_skipped("Không lấy được dữ liệu kỹ thuật MT5")
            return

        self.logger.info(
            f"   → Kỹ thuật: {tech.direction} | Score: {tech.total_score}/100 | "
            f"Conf: {tech.confirmations}/5 | HTF: {tech.htf_signal} | Pattern: {tech.pattern_name}"
        )

        # ── BƯỚC 3: Kiểm tra đồng thuận ──────────────────────────────────────
        self.logger.info("🔍 [3/8] Kiểm tra đồng thuận...")
        direction = self._consensus(news, tech)
        if direction is None:
            return

        self.logger.info(f"   ✅ Đồng thuận: {direction} | Tech Score: {tech.total_score}/100")

        # ── BƯỚC 4: Cooldown ──────────────────────────────────────────────────
        if not self._cooldown_ok():
            return

        # ── BƯỚC 5: Pre-trade check (session, spread, lệnh mở) ──────────────
        self.logger.info("✅ [5/8] Kiểm tra phiên/spread/lệnh mở...")
        check = self.risk.pre_trade_check(direction)
        if not check.passed:
            self.notifier.notify_signal_skipped(check.rejection_reason)
            return

        # ── BƯỚC 6: Tính lot size ─────────────────────────────────────────────
        self.logger.info("💰 [6/8] Tính lot size (rủi ro 2% vốn)...")
        pos = self.risk.calculate_position_size(
            entry_price=tech.current_price,
            sl_price=tech.sl_price,
        )
        if not pos.is_valid:
            self.notifier.notify_signal_skipped(f"Lot size lỗi: {pos.rejection_reason}")
            return

        self.logger.info(f"   Lot: {pos.lot_size:.2f} | Rủi ro: ${pos.risk_amount:.2f} ({pos.risk_pct:.2f}%)")

        # ── BƯỚC 7: THÔNG BÁO (Console + Telegram) ───────────────────────────
        self.logger.info("🚨 [7/8] Gửi thông báo trước lệnh...")
        self.notifier.notify_pre_trade(
            action=direction,
            news_summary=news.summary,
            tech_summary=tech.summary,
            entry_price=tech.current_price,
            sl_price=tech.sl_price,
            tp_price=tech.tp_price,
            lot_size=pos.lot_size,
            risk_amount=pos.risk_amount,
            sentiment_score=news.sentiment_score,
            tech_confirmations=tech.confirmations,
            total_score=tech.total_score,
            source_scores=news.source_scores,
            # v3.0: thông tin bổ sung
            news_strength=getattr(news, "news_strength", "NEUTRAL"),
            sentiment_trend=getattr(news, "sentiment_trend", "STABLE"),
            contradiction=getattr(news, "contradiction", False),
            bb_squeeze=getattr(tech, "bb_squeeze", False),
            market_structure=getattr(tech, "market_structure", "NEUTRAL"),
            divergence_type=getattr(tech, "divergence_type", "NEUTRAL"),
            adx_value=getattr(tech, "adx_value", 0.0),
            willr_value=getattr(tech, "willr_value", -50.0),
            volume_signal=getattr(tech, "volume_signal", "NORMAL"),
        )

        # ── BƯỚC 8: THỰC THI LỆNH ────────────────────────────────────────────
        self.logger.info("⚡ [8/8] Gửi lệnh MT5...")
        result = self.executor.place_order(
            action=direction,
            lot_size=pos.lot_size,
            sl_price=tech.sl_price,
            tp_price=tech.tp_price,
            comment=f"Bot2|{SYMBOL}|{direction}|S{tech.total_score}"
        )

        if result.success:
            self._last_trade_time = datetime.now(timezone.utc)
            self._trade_count += 1

            # Thông báo lệnh khớp
            self.notifier.notify_trade_executed(
                action=direction,
                ticket=result.ticket,
                entry_price=result.actual_price,
                sl_price=result.sl_price,
                tp_price=result.tp_price,
                lot_size=result.lot_size,
            )

            # Đăng ký vào TradeMonitor để theo dõi close + trailing stop
            self.monitor.register_trade(
                ticket=result.ticket,
                action=direction,
                open_price=result.actual_price,
                sl=result.sl_price,
                tp=result.tp_price,
                lots=result.lot_size,
                atr=tech.atr_value,
            )

            self.logger.info(f"✅ Lệnh #{result.ticket} OK | Tổng lệnh phiên: {self._trade_count}")
        else:
            self.notifier.notify_trade_rejected(
                action=direction,
                reason=result.error_description,
                error_code=result.error_code,
            )

    # ─── ĐỒNG THUẬN ──────────────────────────────────────────────────────────

    def _consensus(self, news, tech) -> Optional[str]:
        """
        Đồng thuận v3.0 — 5 điều kiện:
        1. Tin tức và kỹ thuật KHÔNG xung đột
        2. Tối thiểu min_confirmations/9 chỉ báo xác nhận
        3. Score kỹ thuật ≥ min_total_score/100
        4. Nếu có mâu thuẫn nguồn tin → yêu cầu score cao hơn
        5. STRONG_BULLISH/BEARISH news → giảm ngưỡng kỹ thuật (bonus)
        """
        # ── 1. Kiểm tra xung đột hướng ────────────────────────────────────────
        if (news.direction != "NEUTRAL" and tech.direction != "NEUTRAL" and
                news.direction != tech.direction):
            self.notifier.notify_signal_skipped(
                f"Xung đột: Tin={news.direction} vs Tech={tech.direction}"
            )
            return None

        # Nếu Tin tức NEUTRAL → ưu tiên kỹ thuật
        d = tech.direction if tech.direction != "NEUTRAL" else news.direction

        if d == "NEUTRAL":
            self.notifier.notify_signal_skipped("Không có tín hiệu rõ ràng")
            return None

        # ── 2. Đủ xác nhận chỉ báo ────────────────────────────────────────────
        if tech.confirmations < self.min_confirmations:
            self.notifier.notify_signal_skipped(
                f"Chỉ {tech.confirmations}/{self.min_confirmations} chỉ báo xác nhận {d}"
            )
            return None

        # ── 3. Điều chỉnh ngưỡng score theo news strength ────────────────────
        score_threshold = self.min_total_score
        news_strength   = getattr(news, "news_strength", "NEUTRAL")
        sentiment_trend = getattr(news, "sentiment_trend", "STABLE")
        contradiction   = getattr(news, "contradiction", False)

        # Nếu tín hiệu tin tức rất mạnh và cùng hướng → giảm ngưỡng 5 điểm
        if news_strength in ("STRONG_BULLISH", "STRONG_BEARISH"):
            news_dir = "BUY" if news_strength == "STRONG_BULLISH" else "SELL"
            if news_dir == d:
                score_threshold = max(40, score_threshold - 5)
                self.logger.info(f"   ✨ News strength {news_strength} → giảm ngưỡng xuống {score_threshold}")

        # Nếu tín hiệu tin tức đang cải thiện/xấu đi theo đúng hướng
        if (sentiment_trend == "IMPROVING" and d == "BUY") or \
           (sentiment_trend == "DETERIORATING" and d == "SELL"):
            score_threshold = max(40, score_threshold - 3)
            self.logger.info(f"   📈 Sentiment trend {sentiment_trend} → giảm ngưỡng xuống {score_threshold}")

        # Nếu có mâu thuẫn nguồn tin → tăng ngưỡng 5 điểm (cần xác nhận mạnh hơn)
        if contradiction:
            score_threshold += 5
            self.logger.info(f"   ⚠️ Contradiction detected → tăng ngưỡng lên {score_threshold}")

        # ── 4. Kiểm tra score ────────────────────────────────────────────────
        if tech.total_score < score_threshold:
            self.notifier.notify_signal_skipped(
                f"Score {tech.total_score}/{score_threshold} — chưa đủ mạnh (ngưỡng điều chỉnh)"
            )
            return None

        self.logger.info(
            f"   ✅ Consensus: {d} | Score: {tech.total_score}/{score_threshold} | "
            f"News: {news_strength} {sentiment_trend} | Contradiction: {contradiction}"
        )
        return d

    # ─── COOLDOWN ─────────────────────────────────────────────────────────────

    def _cooldown_ok(self) -> bool:
        if self._last_trade_time is None:
            return True
        mins = (datetime.now(timezone.utc) - self._last_trade_time).total_seconds() / 60
        if mins < self.cooldown_min:
            self.notifier.notify_signal_skipped(
                f"Cooldown: còn {self.cooldown_min - mins:.1f} phút"
            )
            return False
        return True

    # ─── SHUTDOWN ─────────────────────────────────────────────────────────────

    def _on_shutdown(self, *_):
        print("\n\n⚠️  Đang dừng bot an toàn...")
        self._running = False

    def _cleanup(self):
        self.logger.info("Đang dọn dẹp...")
        self.monitor.stop()
        self.executor.disconnect()
        self.notifier.notify_bot_stopped(
            f"Tổng lệnh: {self._trade_count} | Tổng quét: {self._scan_count}"
        )
        self.logger.info(f"Bot dừng | Lệnh: {self._trade_count} | Quét: {self._scan_count}")

    # ─── BANNER ───────────────────────────────────────────────────────────────

    def _banner(self):
        print(f"""
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║          MT5 TRADING BOT  v{self.VERSION}                          ║
║          Professional Quant Trading System                    ║
║                                                              ║
╠══════════════════════════════════════════════════════════════╣
║  📌 Symbol       : {SYMBOL:<41}║
║  ⏱️  Entry TF     : {TIMEFRAME:<41}║
║  📈 HTF Confirm  : {TIMEFRAME_HTF:<41}║
║  ☁️  Connection   : MetaAPI Cloud (mọi OS)              ║
║  📰 News Sources : Finnhub + AlphaVantage + MarketAux        ║
║  📊 Indicators   : RSI+MACD+EMA+BB+Stoch (5 chỉ báo)       ║
║  🕯️ Patterns     : Engulfing, Pin Bar, Morning/Evening Star ║
║  💰 Risk/Trade   : {RISK_CONFIG['risk_per_trade_pct']}% vốn | Max {RISK_CONFIG['max_open_trades']} lệnh mở{'':<14}║
║  🛡️ Trailing SL  : {'ON' if RISK_CONFIG['trailing_stop_enabled'] else 'OFF':<41}║
║  🔔 Telegram     : Vào lệnh + Đóng lệnh + Daily summary    ║
║  📅 Event Guard  : ForexFactory calendar blackout            ║
║                                                              ║
║  ⚠️  Nhấn Ctrl+C để dừng bot an toàn                        ║
╚══════════════════════════════════════════════════════════════╝
""")


# ─── ENTRY POINT ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    """
    CÁCH CHẠY:
        python main.py

    YÊU CẦU:
        1. config.py đã điền: MetaAPI token + account_id
        2. config.py đã điền: Finnhub key, Telegram bot
        3. pip install -r requirements.txt
    """
    bot = TradingBot()
    bot.start()
