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

import mt5_api as mt5
from config import SYMBOL, TIMEFRAME, TIMEFRAME_HTF, SIGNAL_CONFIG, RISK_CONFIG, RANGE_CONFIG
from logger import setup_logger
from news_analyzer import NewsAnalyzer
from technical_analyzer import TechnicalAnalyzer, RangeAnalysis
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
        # v5.22: Reset cooldown từ thời điểm SL close, không phải open
        self.monitor.on_sl_close_callback = self._handle_sl_close

        # Config
        self.scan_interval     = SIGNAL_CONFIG["scan_interval_seconds"]
        self.min_sentiment     = SIGNAL_CONFIG["min_sentiment_score"]
        self.min_confirmations = SIGNAL_CONFIG["min_technical_confirmations"]
        self.min_total_score   = SIGNAL_CONFIG["min_total_score"]
        import os as _os; _sym = _os.environ.get("BOT_SYMBOL", "?"); print(f"[STARTUP] BOT_SYMBOL={_sym} min_total_score={self.min_total_score} confirmations={SIGNAL_CONFIG[chr(109)+chr(105)+chr(110)+chr(95)+chr(116)+chr(101)+chr(99)+chr(104)+chr(110)+chr(105)+chr(99)+chr(97)+chr(108)+chr(95)+chr(99)+chr(111)+chr(110)+chr(102)+chr(105)+chr(114)+chr(109)+chr(97)+chr(116)+chr(105)+chr(111)+chr(110)+chr(115)]}", flush=True)
        self.cooldown_min      = SIGNAL_CONFIG["trade_cooldown_minutes"]

        # State
        self._running = False
        self._last_trade_time: Optional[datetime] = None
        self._trade_count = 0
        self._scan_count = 0
        self._daily_paused  = False  # True khi đạt daily limit
        self._analyze_only  = False  # True khi paused — chỉ phân tích không trade

        # Balance check state (cho BTCUSD min_balance_to_trade)
        self._balance_cached: float = 0.0
        self._balance_cache_ts: float = 0.0   # Unix timestamp lần check cuối
        self._low_balance_notified: bool = False  # Tránh spam Telegram

        # Range trading state
        self._last_range_trade_time: Optional[datetime] = None  # Cooldown range trades
        self._range_trade_count: dict = {}  # {level_key: count} tránh overtrade cùng level
        self._range_trade_reset_date: str = ""  # Ngày reset gần nhất (YYYY-MM-DD)

        # Breakout retest state (v5.27): chờ giá quay lại test broken level
        self._breakout_pending: dict = {}
        # {level_key: {"direction", "broken_level", "detected_at", "cycle_count", "atr"}}

        # v5.28: HTF signal từ scan gần nhất — dùng để lọc counter-trend breakout
        self._last_htf_signal: str = "NEUTRAL"

        # Market open/close tracking
        self._market_was_open: Optional[bool] = None  # None = chưa kiểm tra (lần đầu)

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
                        self.logger.info("📊 Daily limit đạt → tạm dừng giao dịch, tiếp tục phân tích...")
                else:
                    self._daily_paused = False

                # Khi paused: check xem user đã bấm nút Telegram chưa
                if self._daily_paused:
                    cb = self.notifier.get_pending_callback()
                    if cb == "daily_continue":
                        self.notifier.clear_pending_callback()
                        self.monitor.acknowledge_limit()
                        self._daily_paused  = False
                        self._analyze_only  = False
                        self.logger.info("✅ User cho phép tiếp tục trade sau daily limit")
                        self.notifier._send(f"✅ <b>Bot tiếp tục giao dịch {SYMBOL} theo yêu cầu của bạn.</b>")
                    elif cb == "daily_stop":
                        self.notifier.clear_pending_callback()
                        self.logger.info("🛑 User xác nhận dừng trade hôm nay")
                        self.notifier._send(f"🛑 <b>Bot sẽ dừng giao dịch {SYMBOL} đến ngày mai.</b>")

                # Luôn phân tích (dù paused), chỉ dừng thực thi lệnh khi analyze_only=True
                self._analyze_only = self._daily_paused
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

    # ─── THEO DÕI TRẠNG THÁI THỊ TRƯỜNG ─────────────────────────────────────

    def _check_and_notify_market_status(self) -> bool:
        """
        Kiểm tra thị trường mở/đóng và gửi Telegram khi trạng thái thay đổi.
        Trả về True nếu thị trường đang mở (trong phiên).
        """
        is_open = self.risk.is_market_open()

        if self._market_was_open is None:
            # Lần đầu khởi động: thông báo trạng thái ban đầu
            if is_open:
                self.notifier.notify_market_opened(SYMBOL)
            else:
                self.notifier.notify_market_closed(SYMBOL)
            self._market_was_open = is_open
        elif is_open != self._market_was_open:
            # Trạng thái thay đổi
            if is_open:
                self.notifier.notify_market_opened(SYMBOL)
            else:
                self.notifier.notify_market_closed(SYMBOL)
            self._market_was_open = is_open

        return is_open

    # ─── CHU KỲ PHÂN TÍCH ────────────────────────────────────────────────────

    # ─── RANGE TRADING ───────────────────────────────────────────────────────

    def _try_range_trade(self) -> bool:
        """
        Thử vào lệnh range trading khi thị trường sideway.
        Trả về True nếu đã vào lệnh (bỏ qua trend analysis), False nếu không.
        """
        cfg = RANGE_CONFIG
        if not cfg.get("enabled", True):
            return False

        # ── Reset daily counter ───────────────────────────────────────────────
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        if today != self._range_trade_reset_date:
            self._range_trade_count.clear()
            self._range_trade_reset_date = today
            self.logger.info(f"Range trade counter reset cho ngày {today}")

        # ── Cooldown range trade ─────────────────────────────────────────────
        cooldown_min = cfg.get("cooldown_minutes", 15)
        if self._last_range_trade_time is not None:
            elapsed = (datetime.now(timezone.utc) - self._last_range_trade_time).total_seconds() / 60
            if elapsed < cooldown_min:
                self.logger.debug(f"Range trade cooldown: {elapsed:.1f}/{cooldown_min} phút")
                return False

        # ── Phân tích range ──────────────────────────────────────────────────
        self.logger.info("📐 [Range] Phân tích thị trường sideway...")
        try:
            ra = self.tech.analyze_sideways_range()
        except Exception as e:
            self.logger.error(f"Lỗi analyze_sideways_range: {e}")
            return False

        if ra is None:
            # Lý do chi tiết đã được log trong analyze_sideways_range()
            return False

        # ── Breakout trading — ưu tiên trước mean-reversion ──────────────────
        # Khi phát hiện breakout (3+ nến đóng ngoài S/R), thử vào breakout trade
        # Áp dụng cả khi ADX > threshold (trending), vì breakout xảy ra trong cả 2 thị trường
        if cfg.get("breakout_enabled", True) and ra.breakout_risk:
            if self._try_breakout_trade(ra, cfg):
                return True
            # Breakout detected nhưng không đủ điều kiện → không mean-reversion vì đang breakout
            self.logger.info(f"   [Range] Breakout detected ({ra.breakout_reason}) nhưng không đủ điều kiện — bỏ qua mean-reversion")
            return False

        if not ra.is_ranging:
            self.logger.info(f"   [Range] ADX={ra.adx_value:.1f} ≥ {cfg['adx_threshold']} — trending, bỏ qua")
            return False

        # ── Xác định hướng ────────────────────────────────────────────────────
        if ra.near_support:
            direction = "BUY"
            sl_price = ra.sl_buy
            tp_price = ra.tp_buy
        elif ra.near_resistance:
            direction = "SELL"
            sl_price = ra.sl_sell
            tp_price = ra.tp_sell
        else:
            self.logger.info(
                f"   → Giá ({ra.current_price:.5f}) ở giữa range "
                f"[{ra.support:.5f}–{ra.resistance:.5f}] — Không vào lệnh"
            )
            return False

        # ── Kiểm tra max trades per level ────────────────────────────────────
        max_trades = cfg.get("max_trades_per_range", 2)
        # Round S/R để key nhất quán dù float precision thay đổi nhẹ
        key_s = round(ra.support, 2)
        key_r = round(ra.resistance, 2)
        level_key = f"{direction}_{key_s}_{key_r}"
        count_at_level = self._range_trade_count.get(level_key, 0)
        if count_at_level >= max_trades:
            self.logger.info(
                f"   → Đã vào {count_at_level}/{max_trades} lệnh tại level này — Bỏ qua"
            )
            return False

        # ── Kiểm tra R:R tối thiểu ───────────────────────────────────────────
        risk = abs(ra.current_price - sl_price)
        reward = abs(tp_price - ra.current_price)
        rr = reward / risk if risk > 0 else 0
        if rr < 0.8:
            self.logger.info(f"   → Range R:R={rr:.2f} < 0.8 — Bỏ qua")
            return False

        # ── Kiểm tra không có lệnh đang mở cùng chiều ───────────────────────
        check = self.risk.pre_trade_check(direction)
        if not check.passed:
            self.logger.info(f"   → Pre-trade check fail: {check.rejection_reason}")
            return False

        # ── Lot cố định theo symbol ───────────────────────────────────────────
        lot_key = f"lot_{SYMBOL.lower()}"
        lot_size = cfg.get(lot_key, cfg.get("lot_default", 0.02))

        # ── Thông báo và thực thi ─────────────────────────────────────────────
        self.logger.info(
            f"   ✅ RANGE TRADE: {direction} | S={ra.support:.5f} R={ra.resistance:.5f} "
            f"W={ra.range_width_atr:.1f}×ATR | SL={sl_price:.5f} TP={tp_price:.5f} "
            f"Lot={lot_size} R:R={rr:.2f}"
        )
        self.notifier._send(
            f"📐 <b>RANGE TRADE — {SYMBOL} {direction}</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"ADX={ra.adx_value:.1f} (sideway) | W={ra.range_width_atr:.1f}×ATR\n"
            f"Support: <b>{ra.support:.5f}</b>  Resistance: <b>{ra.resistance:.5f}</b>\n"
            f"Entry: {ra.current_price:.5f} | SL: {sl_price:.5f} | TP: {tp_price:.5f}\n"
            f"R:R={rr:.2f} | Lot={lot_size}\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━"
        )

        result = self.executor.place_order(
            action=direction,
            lot_size=lot_size,
            sl_price=sl_price,
            tp_price=tp_price,
            comment=f"Bot2|{SYMBOL}|RANGE|{direction}"
        )

        if result.success:
            self._last_range_trade_time = datetime.now(timezone.utc)
            self._range_trade_count[level_key] = count_at_level + 1
            self._trade_count += 1
            self.notifier.notify_trade_executed(
                action=direction,
                ticket=result.ticket,
                entry_price=result.actual_price,
                sl_price=result.sl_price,
                tp_price=result.tp_price,
                lot_size=result.lot_size,
            )
            self.monitor.register_trade(
                ticket=result.ticket,
                action=direction,
                open_price=result.actual_price,
                sl=result.sl_price,
                tp=result.tp_price,
                lots=result.lot_size,
                atr=ra.atr_value,
            )
            self.logger.info(f"✅ Range lệnh #{result.ticket} OK")
            return True
        else:
            self.logger.warning(f"Range trade thất bại: {result.error_description}")
            return False

    def _check_retest_entry(self, ra, cfg) -> bool:
        """
        v5.27: Kiểm tra xem có breakout pending đang chờ retest không.
        Khi price kéo về broken level (retest zone) → vào lệnh với SL chặt.
        False breakout (price xuyên ngược qua level) hoặc timeout → hủy pending.
        Trả về True nếu đã place order.
        """
        if not self._breakout_pending:
            return False

        price = ra.current_price
        atr   = ra.atr_value
        buf   = cfg.get("breakout_retest_buffer_atr", 0.3) * atr
        timeout = cfg.get("breakout_retest_timeout", 10)
        sl_atr  = cfg.get("breakout_retest_sl_atr", 0.5)
        tp_rr   = cfg.get("breakout_retest_tp_rr", 3.0)

        to_delete = []
        for key, pb in list(self._breakout_pending.items()):
            pb["cycle_count"] += 1
            direction    = pb["direction"]
            broken_level = pb["broken_level"]
            bk_atr       = pb.get("atr", atr)

            # ── Timeout ───────────────────────────────────────────────────────
            if pb["cycle_count"] >= timeout:
                self.logger.info(
                    f"   [Retest] Timeout {pb['cycle_count']} cycles — hủy {direction}@{broken_level:.5f}"
                )
                to_delete.append(key)
                continue

            # ── HTF flip: nếu HTF đổi chiều ngược sau khi queue → hủy pending ─
            # v5.28: HTF có thể chuyển từ BUY→SELL trong lúc chờ retest
            if cfg.get("breakout_require_htf_align", True):
                htf_now = self._last_htf_signal
                if htf_now not in ("NEUTRAL", direction):
                    self.logger.info(
                        f"   [Retest] HTF flip: {htf_now} ≠ {direction} — hủy pending {direction}@{broken_level:.5f}"
                    )
                    to_delete.append(key)
                    continue

            # ── False breakout: price xuyên ngược qua level ───────────────────
            if direction == "BUY" and price < broken_level - buf:
                self.logger.info(
                    f"   [Retest] FALSE breakout BUY: {price:.5f} < {broken_level:.5f}-buf — hủy"
                )
                to_delete.append(key)
                continue
            if direction == "SELL" and price > broken_level + buf:
                self.logger.info(
                    f"   [Retest] FALSE breakout SELL: {price:.5f} > {broken_level:.5f}+buf — hủy"
                )
                to_delete.append(key)
                continue

            # ── Kiểm tra retest zone ──────────────────────────────────────────
            if direction == "BUY":
                in_retest = broken_level <= price <= broken_level + buf
            else:
                in_retest = broken_level - buf <= price <= broken_level

            if not in_retest:
                self.logger.debug(
                    f"   [Retest] Chờ: {direction}@{broken_level:.5f} | price={price:.5f} "
                    f"(cycle {pb['cycle_count']}/{timeout})"
                )
                continue

            # ── Retest xác nhận! Tính SL/TP ─────────────────────────────────
            if direction == "BUY":
                sl_price = broken_level - bk_atr * sl_atr
                sl_dist  = abs(price - sl_price)
                tp_price = price + sl_dist * tp_rr
            else:
                sl_price = broken_level + bk_atr * sl_atr
                sl_dist  = abs(price - sl_price)
                tp_price = price - sl_dist * tp_rr

            rr = tp_rr  # R:R = tp_rr by construction

            # ── Pre-trade check ────────────────────────────────────────────────
            check = self.risk.pre_trade_check(direction)
            if not check.passed:
                self.logger.info(f"   [Retest] Pre-trade fail: {check.rejection_reason} — hủy")
                to_delete.append(key)
                continue

            lot_key  = f"lot_{SYMBOL.lower()}"
            lot_size = cfg.get(lot_key, cfg.get("lot_default", 0.02))

            self.logger.info(
                f"   ✅ RETEST ENTRY: {direction} @ {price:.5f} | level={broken_level:.5f} | "
                f"SL={sl_price:.5f} TP={tp_price:.5f} R:R={rr:.1f} Lot={lot_size}"
            )
            self.notifier._send(
                f"🎯 <b>BREAKOUT RETEST — {SYMBOL} {direction}</b>\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"Broken level: <b>{broken_level:.5f}</b> (retest xác nhận)\n"
                f"Entry: {price:.5f} | SL: {sl_price:.5f} | TP: {tp_price:.5f}\n"
                f"R:R={rr:.1f} | Lot={lot_size}\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━"
            )

            result = self.executor.place_order(
                action=direction,
                lot_size=lot_size,
                sl_price=sl_price,
                tp_price=tp_price,
                comment=f"Bot2|{SYMBOL}|BK_RETEST|{direction}"
            )

            if result.success:
                self._last_range_trade_time = datetime.now(timezone.utc)
                self._trade_count += 1
                key_s = round(ra.support, 2)
                key_r = round(ra.resistance, 2)
                bk_key = f"BK_{direction}_{key_s}_{key_r}"
                self._range_trade_count[bk_key] = self._range_trade_count.get(bk_key, 0) + 1
                to_delete.append(key)
                self.notifier.notify_trade_executed(
                    action=direction,
                    ticket=result.ticket,
                    entry_price=result.actual_price,
                    sl_price=result.sl_price,
                    tp_price=result.tp_price,
                    lot_size=result.lot_size,
                )
                self.monitor.register_trade(
                    ticket=result.ticket,
                    action=direction,
                    open_price=result.actual_price,
                    sl=result.sl_price,
                    tp=result.tp_price,
                    lots=result.lot_size,
                    atr=bk_atr,
                )
                for k in to_delete:
                    self._breakout_pending.pop(k, None)
                return True
            else:
                self.logger.warning(f"   [Retest] Place order thất bại: {result.error_description}")
                to_delete.append(key)

        for k in to_delete:
            self._breakout_pending.pop(k, None)
        return False

    def _try_breakout_trade(self, ra, cfg) -> bool:
        """
        Vào lệnh breakout khi giá đã xác nhận thoát khỏi range.
        v5.27: Retest mode — detect breakout và queue pending, sau đó enter khi price retest.
        Điều kiện detect: ≥3/5 nến đóng ngoài S/R, vol>=0.8×, dist<=1.0×ATR, DI xác nhận.
        """
        # ── Retest mode: check pending retest TRƯỚC khi detect breakout mới ────
        # v5.27: Nếu đang có pending breakout chờ retest → check price về level chưa
        if cfg.get("breakout_retest_enabled", True):
            if self._check_retest_entry(ra, cfg):
                return True

        closes_above_r = ra.closes_above_r
        closes_below_s = ra.closes_below_s
        min_closes = cfg.get("breakout_min_closes", 3)

        # ── Xác định hướng breakout ───────────────────────────────────────────
        if closes_below_s >= min_closes:
            direction = "SELL"
            broken_level = ra.support
        elif closes_above_r >= min_closes:
            direction = "BUY"
            broken_level = ra.resistance
        else:
            self.logger.info(
                f"   [Breakout] Chưa đủ nến xác nhận: trên_R={closes_above_r} dưới_S={closes_below_s} "
                f"(cần {min_closes}/5)"
            )
            return False

        price = ra.current_price
        atr   = ra.atr_value

        # ── HTF alignment check (v5.28) ─────────────────────────────────────
        # Breakout counter-trend với H1 = rủi ro cao (fake breakout / pullback trong downtrend)
        # Root cause: BUY breakout @ 03:38 với HTF=H1(SELL) suốt → SL hit, no notification
        htf = self._last_htf_signal
        if cfg.get("breakout_require_htf_align", True):
            if htf not in ("NEUTRAL", direction):
                self.logger.info(
                    f"   [Breakout] HTF={htf} ≠ {direction} — counter-trend breakout, bỏ qua"
                )
                return False

        # ── ADX minimum: breakout chỉ hợp lệ khi trend đủ mạnh ─────────────
        # ADX yếu (< 28) = sideway, breakout rất dễ thất bại (false breakout)
        # Root cause: USDJPY BUY ADX=23.2 → failed, -$4.78
        min_adx_bk = cfg.get("breakout_min_adx", 28)
        if ra.adx_value < min_adx_bk:
            self.logger.info(
                f"   [Breakout] ADX={ra.adx_value:.1f} < {min_adx_bk} — trend quá yếu cho breakout, bỏ qua"
            )
            return False

        # ── ADX delta: trend phải đang tăng tốc ────────────────────────────
        # ADX >= 28 nhưng đang giảm (peak qua rồi) → breakout momentum yếu
        adx_delta_min = cfg.get("breakout_adx_delta_min", 2.0)
        if ra.adx_delta < adx_delta_min:
            self.logger.info(
                f"   [Breakout] ADX_delta={ra.adx_delta:+.1f} < {adx_delta_min} — trend không tăng tốc, bỏ qua"
            )
            return False

        # ── Price phải ở đúng phía của breakout ────────────────────────────────
        # Nếu 3/5 closes dưới S nhưng giá đã hồi về TRÊN S → breakout thất bại
        # Nếu 3/5 closes trên R nhưng giá đã về dưới R → bull trap, không vào
        if direction == "SELL" and price > broken_level:
            self.logger.info(
                f"   [Breakout] SELL: giá ({price:.5f}) đã hồi về TRÊN S={broken_level:.5f} "
                f"— breakout failed/bull trap, bỏ qua"
            )
            return False
        if direction == "BUY" and price < broken_level:
            self.logger.info(
                f"   [Breakout] BUY: giá ({price:.5f}) đã về DƯỚI R={broken_level:.5f} "
                f"— breakout failed/bear trap, bỏ qua"
            )
            return False

        # ── Volume filter ─────────────────────────────────────────────────────
        vol_min = cfg.get("breakout_vol_min", 0.8)
        if ra.vol_ratio < vol_min:
            self.logger.info(f"   [Breakout] Vol={ra.vol_ratio:.2f}× < {vol_min}× — thị trường thin, bỏ qua")
            return False

        # ── Distance filter: không chase breakout khi giá đã xa S/R ────────
        max_dist_atr = cfg.get("breakout_max_dist_atr", 1.5)
        dist = abs(price - broken_level)
        if dist > max_dist_atr * atr:
            self.logger.info(
                f"   [Breakout] Giá cách S/R {dist:.5f} > {max_dist_atr}×ATR={max_dist_atr*atr:.5f} — chase risk, bỏ qua"
            )
            return False

        # ── DI direction confirmation ──────────────────────────────────────
        plus_di  = ra.plus_di
        minus_di = ra.minus_di
        if direction == "SELL" and plus_di > minus_di * 1.3:
            self.logger.info(
                f"   [Breakout] SELL nhưng +DI={plus_di:.1f} >> -DI={minus_di:.1f} (bullish momentum) — bỏ qua"
            )
            return False
        if direction == "BUY" and minus_di > plus_di * 1.3:
            self.logger.info(
                f"   [Breakout] BUY nhưng -DI={minus_di:.1f} >> +DI={plus_di:.1f} (bearish momentum) — bỏ qua"
            )
            return False

        # ── DI ratio dominance: direction DI phải thống trị ≥ 1.8× ─────────
        # Không chỉ block DI ngược, phải yêu cầu DI xuôi chiếm ưu thế rõ ràng
        # Root cause: USDJPY BUY +DI=27.2/-DI=16.3 (ratio=1.67×, chưa đủ mạnh)
        min_di_ratio = cfg.get("breakout_min_di_ratio", 1.8)
        if direction == "SELL":
            di_ratio_val = minus_di / max(plus_di, 0.1)
            if di_ratio_val < min_di_ratio:
                self.logger.info(
                    f"   [Breakout] SELL -DI/+DI={di_ratio_val:.1f}× < {min_di_ratio}× — bearish DI không đủ dominant, bỏ qua"
                )
                return False
        else:
            di_ratio_val = plus_di / max(minus_di, 0.1)
            if di_ratio_val < min_di_ratio:
                self.logger.info(
                    f"   [Breakout] BUY +DI/-DI={di_ratio_val:.1f}× < {min_di_ratio}× — bullish DI không đủ dominant, bỏ qua"
                )
                return False

        # ── Max breakout per level ────────────────────────────────────────
        max_bk   = cfg.get("max_breakout_per_range", 1)
        key_s    = round(ra.support, 2)
        key_r    = round(ra.resistance, 2)
        level_key = f"BK_{direction}_{key_s}_{key_r}"
        count_at_level = self._range_trade_count.get(level_key, 0)
        if count_at_level >= max_bk:
            self.logger.info(f"   [Breakout] Đã vào {count_at_level}/{max_bk} breakout tại level này — bỏ qua")
            return False

        # ── Tính SL / TP ──────────────────────────────────────────────────
        # v5.25b: SL rộng hơn (1.5×ATR thay vì 0.6×ATR) để chịu retest sau breakout
        # TP dùng R:R cố định (SL_dist × 2.5) thay vì range_width×% (tránh TP quá xa)
        # Root cause: range_width=54pts → SL=6.4pts / TP=43pts → R:R=6.74
        #   → SL quá hẹp bị hit bởi CPI spike ngay lập tức ($-14.33 trong 5 phút)
        sl_atr_mult = cfg.get("breakout_sl_atr", 1.5)
        tp_rr       = cfg.get("breakout_tp_rr", 2.5)

        if direction == "SELL":
            sl_price  = broken_level + atr * sl_atr_mult   # SL phía trên support (bên kia level)
            sl_dist   = abs(price - sl_price)
            tp_price  = price - sl_dist * tp_rr             # TP = entry - SL_dist × 2.5
        else:
            sl_price  = broken_level - atr * sl_atr_mult   # SL phía dưới resistance (bên kia level)
            sl_dist   = abs(price - sl_price)
            tp_price  = price + sl_dist * tp_rr             # TP = entry + SL_dist × 2.5

        # ── R:R check ─────────────────────────────────────────────────────
        risk   = abs(price - sl_price)
        reward = abs(tp_price - price)
        rr     = reward / risk if risk > 0 else 0
        min_rr = cfg.get("breakout_min_rr", 1.5)
        if rr < min_rr:
            self.logger.info(f"   [Breakout] R:R={rr:.2f} < {min_rr} — Bỏ qua")
            return False

        # ── Retest mode: queue pending thay vì entry ngay ─────────────────
        # v5.27: Chờ giá retest lại broken level → entry chính xác hơn
        # SL = 0.5×ATR (vs 1.5×ATR immediate), R:R = 3.0 (vs 2.5)
        if cfg.get("breakout_retest_enabled", True):
            level_key_p = f"PENDING_{direction}_{round(broken_level, 2)}"
            if level_key_p not in self._breakout_pending:
                self._breakout_pending[level_key_p] = {
                    "direction": direction,
                    "broken_level": broken_level,
                    "detected_at": datetime.now(timezone.utc),
                    "cycle_count": 0,
                    "atr": atr,
                }
                closes_info_q = (f"{closes_below_s}/5 nến dưới S" if direction == "SELL"
                                 else f"{closes_above_r}/5 nến trên R")
                self.logger.info(
                    f"   [Breakout] 🔔 Queue RETEST: {direction} @ {broken_level:.5f} | "
                    f"{closes_info_q} | ADX={ra.adx_value:.1f} Δ{ra.adx_delta:+.1f} "
                    f"| DI={di_ratio_val:.1f}× — chờ price retest"
                )
                # Hủy pending ngược chiều (trend đổi hướng)
                opp = "SELL" if direction == "BUY" else "BUY"
                for k in [k for k in list(self._breakout_pending) if k.startswith(f"PENDING_{opp}_")]:
                    del self._breakout_pending[k]
                    self.logger.info(f"   [Breakout] Hủy pending ngược chiều: {k}")
            else:
                self.logger.debug(f"   [Breakout] Pending {direction}@{broken_level:.5f} đã tồn tại, bỏ qua")
            return False  # Chờ retest — không entry ngay

        # ── Immediate entry (retest disabled) ─────────────────────────────
        # ── Pre-trade check ───────────────────────────────────────────────
        check = self.risk.pre_trade_check(direction)
        if not check.passed:
            self.logger.info(f"   [Breakout] Pre-trade check fail: {check.rejection_reason}")
            return False

        # ── Lot size theo symbol ──────────────────────────────────────────
        lot_key  = f"lot_{SYMBOL.lower()}"
        lot_size = cfg.get(lot_key, cfg.get("lot_default", 0.02))

        closes_info = (f"{closes_below_s}/5 nến dưới S" if direction == "SELL"
                       else f"{closes_above_r}/5 nến trên R")

        self.logger.info(
            f"   ✅ BREAKOUT TRADE: {direction} | {closes_info} "
            f"S={ra.support:.5f} R={ra.resistance:.5f} ADX={ra.adx_value:.1f} "
            f"SL={sl_price:.5f} TP={tp_price:.5f} R:R={rr:.2f} Lot={lot_size}"
        )
        self.notifier._send(
            f"⚡ <b>BREAKOUT TRADE — {SYMBOL} {direction}</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"ADX={ra.adx_value:.1f} | {closes_info}\n"
            f"Support: <b>{ra.support:.5f}</b>  Resistance: <b>{ra.resistance:.5f}</b>\n"
            f"Entry: {price:.5f} | SL: {sl_price:.5f} | TP: {tp_price:.5f}\n"
            f"R:R={rr:.2f} | Lot={lot_size} | Vol={ra.vol_ratio:.2f}×\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━"
        )

        result = self.executor.place_order(
            action=direction,
            lot_size=lot_size,
            sl_price=sl_price,
            tp_price=tp_price,
            comment=f"Bot2|{SYMBOL}|BREAKOUT|{direction}"
        )

        if result.success:
            self._last_range_trade_time = datetime.now(timezone.utc)
            self._range_trade_count[level_key] = count_at_level + 1
            self._trade_count += 1
            self.notifier.notify_trade_executed(
                action=direction,
                ticket=result.ticket,
                entry_price=result.actual_price,
                sl_price=result.sl_price,
                tp_price=result.tp_price,
                lot_size=result.lot_size,
            )
            self.monitor.register_trade(
                ticket=result.ticket,
                action=direction,
                open_price=result.actual_price,
                sl=result.sl_price,
                tp=result.tp_price,
                lots=result.lot_size,
                atr=ra.atr_value,
            )
            self.logger.info(f"✅ Breakout lệnh #{result.ticket} OK")
            return True
        else:
            self.logger.warning(f"Breakout trade thất bại: {result.error_description}")
            return False

    def _cycle(self):
        """Một chu kỳ: Tin tức → Kỹ thuật → Đồng thuận → Kiểm tra → Thực thi."""

        # ── BƯỚC 0a: Kiểm tra thị trường mở/đóng (thông báo Telegram khi đổi) ─
        if not self._check_and_notify_market_status():
            return  # Thị trường đóng — không phân tích, tiết kiệm API

        # ── BƯỚC 0b: Kiểm tra số dư tối thiểu (áp dụng cho BTCUSD) ────────────
        # BTCUSD chỉ trade khi balance >= $1000 (cấu hình min_balance_to_trade)
        min_balance_req = RISK_CONFIG.get("min_balance_to_trade", 0.0)
        if min_balance_req > 0:
            now_ts = time.time()
            # Cache balance 5 phút (tránh gọi MetaAPI API quá nhiều)
            if now_ts - self._balance_cache_ts > 300:
                acct = mt5.account_info()
                if acct:
                    self._balance_cached = acct.balance
                    self._balance_cache_ts = now_ts

            if self._balance_cached < min_balance_req:
                # Thông báo Telegram một lần duy nhất (không spam)
                if not self._low_balance_notified:
                    self._low_balance_notified = True
                    msg = (
                        f"💰 <b>Số dư {SYMBOL}: ${self._balance_cached:.2f}</b> chưa đủ "
                        f"<b>${min_balance_req:.0f}</b> để giao dịch.\n"
                        f"Bot sẽ tự động bắt đầu phân tích và trade khi số dư ≥ ${min_balance_req:.0f}.\n"
                        f"Hiện tại: Giám sát thị trường, chờ nạp tiền..."
                    )
                    self.notifier._send(msg)
                    self.logger.info(f"   💰 Số dư ${self._balance_cached:.2f} < ${min_balance_req:.0f} — Chưa đủ vốn {SYMBOL}")
                else:
                    self.logger.info(f"   💰 Số dư ${self._balance_cached:.2f} < ${min_balance_req:.0f} — Bỏ qua {SYMBOL} cycle")
                return  # Skip toàn bộ phân tích
            else:
                # Số dư đã đủ sau khi từng thiếu → thông báo bắt đầu trade
                if self._low_balance_notified:
                    self._low_balance_notified = False
                    msg = (
                        f"✅ <b>Số dư {SYMBOL}: ${self._balance_cached:.2f}</b> đã ≥ ${min_balance_req:.0f} "
                        f"— Bot bắt đầu giao dịch <b>{SYMBOL}</b>!"
                    )
                    self.notifier._send(msg)
                    self.logger.info(f"   ✅ Số dư ${self._balance_cached:.2f} đủ — Bắt đầu giao dịch {SYMBOL}")

        # ── BƯỚC 0c: Kiểm tra BLACKOUT tin tức trước khi range/breakout trade ─────
        # CRITICAL FIX: range/breakout trade phải check blackout TRƯỚC khi vào lệnh
        # Root cause: XAUUSD SELL breakout vào lúc 16:38 trong CPI blackout (CPI=16:33)
        #             → SL hit ngay trong 5 phút ($-14.33) vì CPI spike
        # Range/breakout nằm ở step 0c, news blackout check ở step 1 → bị bypass hoàn toàn
        try:
            _pre_news = self.news.analyze()
            if _pre_news.blackout_active:
                self.logger.info(f"   [Range/Breakout] BLACKOUT active: {_pre_news.blackout_reason} — bỏ qua")
                # Không return ngay — tiếp tục để step 1 log chính thức
            else:
                # ── BƯỚC 0d: Range trading (sideway market) ───────────────────
                # Chỉ thử range/breakout khi không có blackout
                if not self._analyze_only and self._try_range_trade():
                    return  # Đã vào range lệnh — bỏ qua trend analysis cycle này
        except Exception as e:
            self.logger.warning(f"   [Range] News pre-check lỗi: {e} — thử range trade")
            if not self._analyze_only and self._try_range_trade():
                return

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

        # v5.28: Cập nhật HTF signal để lọc counter-trend breakout ở scan tiếp theo
        self._last_htf_signal = getattr(tech, "htf_signal", "NEUTRAL")

        self.logger.info(
            f"   → Kỹ thuật: {tech.direction} | Score: {tech.total_score}/100 | "
            f"Conf: {tech.confirmations}/9 | HTF: {tech.htf_signal} | Pattern: {tech.pattern_name}"
        )

        # ── BƯỚC 3: Kiểm tra đồng thuận ──────────────────────────────────────
        self.logger.info("🔍 [3/8] Kiểm tra đồng thuận...")
        direction = self._consensus(news, tech)
        if direction is None:
            return

        self.logger.info(f"   ✅ Đồng thuận: {direction} | Tech Score: {tech.total_score}/100")

        # ── BƯỚC 4: Analyze-only check (khi daily limit paused) ─────────────
        if self._analyze_only:
            self.logger.info(
                f"📊 [ANALYZE-ONLY] Daily limit paused — Tín hiệu: {direction} | "
                f"Score: {tech.total_score}/100 | Không vào lệnh."
            )
            return

        # ── BƯỚC 4b: Cooldown ─────────────────────────────────────────────────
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

        # ── v5.22: HARD BLOCK — risk per trade không được vượt daily loss limit ──
        # Root cause: USDJPY min_lot=0.1 + balance=$121 → risk=$7.00 (5.76%) > daily_limit=4%
        # Loss #1596584849: score=59 bypass soft guard → SL -$5.02 → hit daily limit ngay lệnh đầu
        # Fix: bất kể score, không bao giờ rủi ro 1 lệnh > toàn bộ ngân sách ngày
        _daily_limit_pct = RISK_CONFIG.get("daily_loss_limit_pct", 4.0)
        if pos.risk_pct > _daily_limit_pct:
            self.notifier.notify_signal_skipped(
                f"Risk quá cao: {pos.risk_pct:.1f}% > daily limit {_daily_limit_pct:.0f}% — "
                f"min_lot={pos.lot_size:.2f} quá lớn so với balance ${pos.account_balance:.0f} "
                f"(1 SL = mất toàn bộ ngân sách ngày)"
            )
            return

        # ── v5.20: Min-lot risk guard (soft — có thể bypass qua score cao) ─────
        # Khi min_lot override → actual_risk có thể gấp nhiều lần target_risk
        # v5.21: Dùng max_single_trade_risk_pct thay vì 3× cứng
        max_risk_pct_guard = RISK_CONFIG.get("max_single_trade_risk_pct", 8.0) / 100.0
        max_allowed_risk_guard = pos.account_balance * max_risk_pct_guard
        if pos.risk_amount > max_allowed_risk_guard and tech.total_score < self.min_total_score + 5:
            self.notifier.notify_signal_skipped(
                f"Min-lot risk guard: risk thực ${pos.risk_amount:.2f} ({pos.risk_pct:.1f}%) "
                f"> max {max_risk_pct_guard*100:.0f}% = ${max_allowed_risk_guard:.2f} — "
                f"score={tech.total_score} cần ≥{self.min_total_score + 5} khi dùng min_lot"
            )
            return

        self.logger.info(f"   Lot: {pos.lot_size:.2f} | Rủi ro: ${pos.risk_amount:.2f} ({pos.risk_pct:.2f}%)")

        # ── BƯỚC 7: THÔNG BÁO (Console + Telegram) ───────────────────────────
        self.logger.info("🚨 [7/8] Gửi thông báo trước lệnh...")
        tp_to_use = getattr(self, "_effective_tp", tech.tp_price) or tech.tp_price
        self.notifier.notify_pre_trade(
            action=direction,
            news_summary=news.summary,
            tech_summary=tech.summary,
            entry_price=tech.current_price,
            sl_price=tech.sl_price,
            tp_price=tp_to_use,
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
            top_headlines=getattr(news, "top_headlines", []),
        )

        # ── BƯỚC 8: THỰC THI LỆNH ────────────────────────────────────────────
        self.logger.info("⚡ [8/8] Gửi lệnh MT5...")
        result = self.executor.place_order(
            action=direction,
            lot_size=pos.lot_size,
            sl_price=tech.sl_price,
            tp_price=tp_to_use,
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
        Đồng thuận v3.2 — KỸ THUẬT là PRIMARY, tin tức là MODIFIER:
        1. Hướng ưu tiên: tech > news (kỹ thuật real-time hơn)
        2. Tối thiểu min_confirmations/9 chỉ báo đồng thuận
        3. GATE: ADX >= min_adx — thị trường phải có xu hướng
        4. GATE: conflict_count <= max_conflict — không quá nhiều chỉ báo ngược
        5. News NGƯỢC tech: tăng ngưỡng +10 (headwind, không block cứng)
           News CÙNG chiều: giảm ngưỡng -5 (tailwind)
        6. Score kỹ thuật >= ngưỡng đã điều chỉnh (cap 85)

        Fix v3.2: Bỏ hard-block khi news≠tech. BTC news luôn bullish (ETF, halving...)
        nhưng price có thể đang downtrend → kỹ thuật là tín hiệu thực tế nhất.
        """
        # Reset effective_tp về mặc định (tech.tp_price), sẽ override nếu strong trend
        self._effective_tp = tech.tp_price

        # ── 1. Xác định hướng giao dịch (Tech là PRIMARY) ─────────────────────
        d = tech.direction if tech.direction != "NEUTRAL" else news.direction
        if d == "NEUTRAL":
            self.notifier.notify_signal_skipped("Không có tín hiệu rõ ràng (cả 2 NEUTRAL)")
            return None

        # Ghi log nếu news và tech xung đột (không block, chỉ log)
        news_opposes = (news.direction != "NEUTRAL" and news.direction != d)
        if news_opposes:
            self.logger.info(
                f"   ⚠️  News={news.direction} ngược Tech={d} → tăng ngưỡng score (headwind)"
            )

        # ── 2. Đủ xác nhận chỉ báo ────────────────────────────────────────────
        if tech.confirmations < self.min_confirmations:
            self.notifier.notify_signal_skipped(
                f"Chỉ {tech.confirmations}/{self.min_confirmations} chỉ báo xác nhận {d}"
            )
            return None

        # ── 3. GATE: ADX — thị trường phải có xu hướng ───────────────────────
        min_adx   = SIGNAL_CONFIG.get("min_adx_to_trade", 18)
        adx_val   = getattr(tech, "adx_value", 0.0)
        if adx_val < min_adx:
            self.notifier.notify_signal_skipped(
                f"ADX={adx_val:.1f} < {min_adx} — thị trường đi ngang, không vào lệnh"
            )
            return None

        # v5.23: DI ratio — phân biệt momentum SELL vs reversal bounce
        # Cần khởi tạo TRƯỚC conflict gate vì dùng trong cả conflict + 4c gates
        # v5.24: 2 điều kiện bổ sung để tránh entry tại bounce zone:
        #   1) BB%b filter: giá KHÔNG ở extreme lower/upper BB (BB%b>0.15 cho SELL)
        #      Root cause: USDJPY SELL BB%b=0.00-0.10 → bounce ngay → 3 SL losses
        #   2) Vol != LOW: thị trường mỏng → thin liquidity → bounce violent hơn
        #      Root cause: 2/3 USDJPY losses đều có Vol=LOW
        _plus_di  = getattr(tech, "plus_di",  1.0) or 1.0
        _minus_di = getattr(tech, "minus_di", 0.0)
        _di_ratio_sell = _minus_di / max(_plus_di, 0.1)
        _di_ratio_buy  = _plus_di  / max(_minus_di, 0.1)
        adx_val_pre    = getattr(tech, "adx_value", 0.0)
        _bb_pct_b_pre  = getattr(tech, "bb_pct_b",  0.5)
        _vol_sig_pre   = getattr(tech, "volume_signal", "NORMAL")
        _strong_sell_di = (d == "SELL" and _di_ratio_sell >= 2.0 and adx_val_pre >= 30
                           and tech.total_score >= self.min_total_score + 10
                           and _bb_pct_b_pre > 0.15        # NOT at extreme lower BB
                           and _vol_sig_pre != "LOW")       # NOT low volume (thin market)
        _strong_buy_di  = (d == "BUY"  and _di_ratio_buy  >= 2.0 and adx_val_pre >= 30
                           and tech.total_score >= self.min_total_score + 10
                           and _bb_pct_b_pre < 0.85        # NOT at extreme upper BB
                           and _vol_sig_pre != "LOW")       # NOT low volume (thin market)

        # ── 4. GATE: Conflict — quá nhiều chỉ báo ngược chiều ────────────────
        max_conflicts = SIGNAL_CONFIG.get("max_conflict_signals", 2)
        conflicts     = getattr(tech, "conflict_count", 0)
        # ADX > 40: xu hướng CỰC mạnh → BB/Stoch/WillR overbought/oversold là trend momentum → nới lỏng +2
        # Tăng từ 35→40: ADX=37.6 BUY + Stoch=89.3+WillR=-2.1 → +2 conflict slot → bypass extreme → SL -$12.81
        # Root cause: ADX=37.6 vừa đủ để trigger max_conflicts+2 → cho phép overbought extreme → SL hit
        if adx_val > 40:
            max_conflicts += 2
        # v5.23: DI ratio ≥ 2.5 + ADX≥30 → oscillators oversold/overbought là momentum, không phải conflict
        # XAUUSD crash: -DI=30/+DI=11=2.7x → Stoch+WillR+BB oversold counted as 3 conflicts → blocked
        elif (_strong_sell_di and _di_ratio_sell >= 2.5) or (_strong_buy_di and _di_ratio_buy >= 2.5):
            max_conflicts += 1  # Allow 1 extra conflict (3 total) for strong DI momentum
            self.logger.info(
                f"   Conflict gate DI bonus (v5.23): DI ratio={_di_ratio_sell if d=='SELL' else _di_ratio_buy:.1f}x≥2.5"
                f" → max_conflicts {max_conflicts-1}→{max_conflicts} (oscillators = momentum)"
            )
        if conflicts >= max_conflicts:  # Fix B: >= (was >) — 3 conflicts vs max=3 should BLOCK
            self.notifier.notify_signal_skipped(
                f"Conflict={conflicts}/{max_conflicts} chỉ báo ngược {d} (BB/Stoch/WillR...) — tín hiệu mâu thuẫn"
            )
            return None

        # ── 4b. GATE: Volume + ADX — tránh vào lệnh khi thị trường ngủ ───────
        # Nếu volume cực thấp (< 50% TB) VÀ xu hướng chưa mạnh (ADX < 25)
        # → tín hiệu dễ là fake breakout, bỏ qua
        # Fix v3.5: Exception khi score rất cao (≥60) VÀ HTF cùng chiều → vẫn cho phép
        # Root cause: XAUUSD SELL Score=58 + Vol=LOW + ADX=20.7 → ≥55 exception → vào lệnh → SL hit -$15.94
        # Fix: Raise threshold 55→60: Score=58 < 60 → bị chặn đúng
        vol_sig   = getattr(tech, "volume_signal", "NORMAL")
        vol_ratio = getattr(tech, "volume_ratio",  1.0)

        # HARD BLOCK: Volume cực kỳ thấp — thị trường chết, không có thanh khoản thực
        # Root cause v5.9: USDJPY SELL Vol=0.03x — gate 4b bypass vì ADX=31.3>25 → SL -$1.35
        # Root cause v5.10: XAUUSD SELL Vol=0.11x barely above 0.10 → passed → SL -$12.60
        # Fix v5.10: Vol < 0.15x = tín hiệu không đáng tin cậy dù ADX thế nào
        # Fix v5.14: BTCUSD dùng threshold riêng 0.03 (crypto tick vol, xem config.py)
        _vol_hard_threshold = SIGNAL_CONFIG.get("vol_ratio_hard_block", 0.15)
        if vol_ratio < _vol_hard_threshold:
            self.notifier.notify_signal_skipped(
                f"Volume cực thấp ({vol_ratio:.2f}x avg) — thị trường không có thanh khoản, "
                f"tín hiệu {d} không đáng tin cậy (Gate 4b extreme)"
            )
            return None

        if vol_sig == "LOW" and adx_val < 25:
            htf_for_gate = getattr(tech, "htf_signal", "NEUTRAL")
            score_high_htf = (tech.total_score >= 60 and htf_for_gate == d)
            if score_high_htf:
                self.logger.info(
                    f"   Volume LOW + ADX={adx_val:.1f}<25 nhưng Score={tech.total_score}≥60 "
                    f"+ HTF={htf_for_gate} aligned → cho phép (tín hiệu chất lượng cao)"
                )
            else:
                self.notifier.notify_signal_skipped(
                    f"Volume thấp ({vol_sig}) + ADX={adx_val:.1f} < 25 — "
                    f"thị trường yếu, rủi ro fake signal cao"
                )
                return None

        # ── 4c. GATE: Extreme reversal — không vào lệnh khi đang ở cực oversold/overbought ──
        # Khi RSI + Stoch + WillR cùng ở cực đối lập hướng lệnh → giá sắp đảo chiều
        # NGOẠI LỆ: ADX > 28 = trending market (ADX>28 đã là xu hướng rõ ràng) → oscillator extremes là TREND MOMENTUM
        # Trong ADX=28-35: Stoch=6 + WillR=-97 khi SELL trend = giá tiếp tục rơi, KHÔNG phải đáy reversal
        rsi_val       = getattr(tech, "rsi_value",   50.0)
        stoch_k       = getattr(tech, "stoch_k",     50.0)
        willr_val     = getattr(tech, "willr_value", -50.0)
        bb_pct_b_val  = getattr(tech, "bb_pct_b",    0.5)   # Fix A: define early — used in Gate 4c_ext
        adx_strong_trend = adx_val > 28  # Hạ từ 35→28: ADX=28+ đủ mạnh để oscillators là momentum

        if not adx_strong_trend:
            if d == "BUY":
                ob_cnt = (
                    (1 if rsi_val   > 65  else 0) +   # hạ từ 72: bắt approaching overbought
                    (1 if stoch_k   > 75  else 0) +   # hạ từ 78
                    (1 if willr_val > -25 else 0)      # mở rộng từ -20: vùng gần overbought
                )
                if ob_cnt >= 2:  # Hạ từ 3→2: 2/3 chỉ báo overbought là đủ để block BUY
                    self.notifier.notify_signal_skipped(
                        f"BUY bị chặn: quá mua — RSI={rsi_val:.0f}(>65), Stoch={stoch_k:.0f}(>75), "
                        f"WillR={willr_val:.0f}(>-25) — {ob_cnt}/3 overbought"
                    )
                    return None

            elif d == "SELL":
                os_cnt = (
                    (1 if rsi_val   < 35  else 0) +   # mở rộng từ 28: bắt approaching oversold
                    (1 if stoch_k   < 25  else 0) +   # mở rộng từ 22
                    (1 if willr_val < -75 else 0)      # mở rộng từ -80
                )
                if os_cnt >= 2:  # Hạ từ 3→2: 2/3 chỉ báo oversold là đủ để block SELL
                    self.notifier.notify_signal_skipped(
                        f"SELL bị chặn: quá bán — RSI={rsi_val:.0f}(<35), Stoch={stoch_k:.0f}(<25), "
                        f"WillR={willr_val:.0f}(<-75) — {os_cnt}/3 oversold"
                    )
                    return None
        else:
            # ADX>28 bypass — nhưng vẫn chặn CỰC ĐỘ WillR TRỪ KHI trend CỰC mạnh + score cao
            # Logic: ADX>42 + score >= min_total+20 = momentum xác nhận, WillR cực đoan là FUEL
            #        ADX 28-42 hoặc score thấp = trend chưa đủ mạnh → WillR cực đoan vẫn nguy hiểm
            # Root cause: ADX=37.6 BUY + WillR=-2.1 → skip_extreme_willr=True → vào lệnh extreme → SL -$12.81
            # Fix v5.10: ADX 35→42, score floor min_total→min_total+20 (e.g. 45+20=65 thay vì 45)
            # EXCEPTION đúng: XAUUSD SELL WillR=-98.6, ADX=45+, score=100 → downtrend cực mạnh → cho phép
            skip_extreme_willr = (adx_val > 42 and tech.total_score >= self.min_total_score + 20)
            if not skip_extreme_willr:
                if d == "BUY" and willr_val > -5:
                    self.notifier.notify_signal_skipped(
                        f"BUY bị chặn: CỰC KỲ overbought — WillR={willr_val:.1f}(>-5, gần 0) "
                        f"ADX={adx_val:.1f}<=42 hoặc Score={tech.total_score}<{self.min_total_score + 20} — không đủ xác nhận"
                    )
                    return None
                elif d == "SELL" and willr_val < -97:
                    self.notifier.notify_signal_skipped(
                        f"SELL bị chặn: CỰC KỲ oversold — WillR={willr_val:.1f}(<-97, gần -100) "
                        f"ADX={adx_val:.1f}<=42 hoặc Score={tech.total_score}<{self.min_total_score + 20} — không đủ xác nhận"
                    )
                    return None
                else:
                    self.logger.info(
                        f"   ADX={adx_val:.1f}>28 (trending market) → bỏ qua Gate 4c overbought/oversold"
                    )
            else:
                self.logger.info(
                    f"   ADX={adx_val:.1f}>42 + Score={tech.total_score}>={self.min_total_score + 20} "
                    f"→ trend CỰC mạnh, bỏ qua Gate 4c kể cả WillR cực đoan"
                )

        # ── 4c_abs. GATE: ABSOLUTE extreme oscillator combo — block bất kể ADX ────────
        # ADX=37.6 BUY: Stoch=89.3+WillR=-2.1 → bypassed all gates → SL -$12.81
        # ADX=40.3 BUY: Stoch=90.5+RSI=72.2+WillR=-18.4 → bypassed gates → SL -$3.43
        # Fix v5.10b: Expand WillR -10→-20, thêm RSI>70 condition (WillR=-18.4 không bị bắt bởi -10)
        # Fix v5.19: Thêm Stoch>78+BB%b>0.83 combo (dual overbought — cả oscillator lẫn price position)
        # Root cause: #1580846321 ADX=41 → max_conflicts 2→4 → Stoch=79+BB%b=0.87 slipped through → SL -$6.85
        # ADX=41 bypass Gate 4c_ext (28-37) nhưng Gate 4c_abs chỉ check Stoch>85 → Stoch=79 lọt qua
        if d == "BUY" and stoch_k > 78 and bb_pct_b_val > 0.83:
            self.notifier.notify_signal_skipped(
                f"BUY bị chặn (4c_abs dual): Stoch={stoch_k:.1f}>78 + BB%b={bb_pct_b_val:.2f}>0.83 "
                f"= overbought kép (oscillator + price position) — ADX={adx_val:.1f} Score={tech.total_score}"
            )
            return None
        if d == "SELL" and stoch_k < 22 and bb_pct_b_val < 0.17:
            # Symmetric: oversold kép (Stoch<22 + BB%b<0.17) — hard block
            # v5.23: Bypass khi -DI/+DI ≥ 2.0 + ADX≥30 + Score mạnh = momentum SELL, không phải bounce
            if _strong_sell_di:
                self.logger.info(
                    f"   Gate 4c_abs dual SELL BYPASS (v5.23): -DI={_minus_di:.1f}/+DI={_plus_di:.1f}"
                    f"={_di_ratio_sell:.1f}x + ADX={adx_val:.1f}≥30 + Score={tech.total_score}"
                    f" → strong downtrend momentum, Stoch={stoch_k:.1f}/BB%b={bb_pct_b_val:.2f} = acceleration"
                )
            elif not (adx_val >= 45 and tech.total_score >= self.min_total_score + 10):
                self.notifier.notify_signal_skipped(
                    f"SELL bị chặn (4c_abs dual): Stoch={stoch_k:.1f}<22 + BB%b={bb_pct_b_val:.2f}<0.17 "
                    f"= oversold kép — ADX={adx_val:.1f} -DI/+DI={_di_ratio_sell:.1f}x "
                    f"(bypass: ADX≥45 hoặc DI ratio≥2.0+ADX≥30+Score≥{self.min_total_score+10})"
                )
                return None
        if d == "BUY" and stoch_k > 85 and (willr_val > -20 or rsi_val > 70):
            self.notifier.notify_signal_skipped(
                f"BUY bị chặn TUYỆT ĐỐI: Stoch={stoch_k:.1f}>85 + "
                f"(WillR={willr_val:.1f}>-20={willr_val > -20} | RSI={rsi_val:.1f}>70={rsi_val > 70}) "
                f"= overbought cực đoan (Gate 4c_abs) — dù ADX={adx_val:.1f}"
            )
            return None
        if d == "SELL" and stoch_k < 20 and (willr_val < -80 or rsi_val < 30):
            # Fix v5.18: Nâng Stoch <15 → <20 — Stoch=16-19 + WillR=-88+RSI=27 slipped through → XAUUSD SELL SL -$9.97
            # EXCEPTION v5.11: ADX≥45 + signal mạnh → downtrend cực mạnh, oversold oscillators = momentum
            # v5.23: EXCEPTION thêm -DI/+DI≥2.0+ADX≥30 — XAUUSD crash: ADX=32/-DI=29/+DI=11, score=84, conf=8/9 bị chặn
            if adx_val >= 45 and tech.total_score >= self.min_total_score + 10:
                self.logger.info(
                    f"   Gate 4c_abs SELL BYPASS (v5.11): ADX={adx_val:.1f}≥45 + Score={tech.total_score}≥{self.min_total_score+10} "
                    f"→ downtrend cực mạnh, Stoch={stoch_k:.1f}/WillR={willr_val:.1f} = momentum continuation"
                )
            elif _strong_sell_di:
                self.logger.info(
                    f"   Gate 4c_abs SELL BYPASS (v5.23): -DI={_minus_di:.1f}/+DI={_plus_di:.1f}"
                    f"={_di_ratio_sell:.1f}x + ADX={adx_val:.1f}≥30 + Score={tech.total_score}"
                    f" → strong downtrend DI, Stoch={stoch_k:.1f}/WillR={willr_val:.1f} = momentum"
                )
            else:
                self.notifier.notify_signal_skipped(
                    f"SELL bị chặn TUYỆT ĐỐI: Stoch={stoch_k:.1f}<20 + "
                    f"(WillR={willr_val:.1f}<-80={willr_val < -80} | RSI={rsi_val:.1f}<30={rsi_val < 30}) "
                    f"= oversold cực đoan (Gate 4c_abs) — ADX={adx_val:.1f} -DI/+DI={_di_ratio_sell:.1f}x "
                    f"(bypass: ADX≥45 hoặc DI≥2.0+ADX≥30+Score≥{self.min_total_score+10})"
                )
                return None

        # ── 4c_ext. GATE: Combined Overbought/Oversold trong vùng ADX 28-35 ─────────
        # ADX>28 bypass Gate 4c chỉ check WillR cực đoan (>-5 hoặc <-97).
        # Nhưng Stoch+WillR cùng overbought/oversold dù không cực đoan vẫn là tín hiệu đảo chiều.
        # Root cause: USDJPY BUY Stoch=76.2(>73) + WillR=-16.8(>-20) + ADX=28.2(28-35) → SL hit -$0.68
        # Fix v5.6: Mở rộng điều kiện — ADX context override flip Stoch/RSI thành SELL confirmation
        #   khiến Conflicts=0 và Score=60 dù RSI=34.7, Stoch=18.3, BB%b=0.12 đều oversold (bounce zone).
        #   Root cause: ADX nhảy 27.6→29.8 → Gate 4c bypass + Override flip → Trade SELL tại đáy → SL hit -$1.74
        #   Fix: Thêm RSI+Stoch và BB%b+Stoch conditions — block khi price rõ ràng ở vùng đảo chiều
        # EXCEPTION: ADX>37 = trend mạnh → oscillators overbought là momentum, không phải reversal
        # Fix v5.18: Nâng ngưỡng exception từ >35 → >37 — USDJPY BUY ADX=35.3 bypass Gate 4c_ext → SL -$3.16
        # Root cause: ADX=35.3 > 35 → 4c_ext không áp dụng → Stoch=80+RSI=67 không bị chặn
        if adx_strong_trend and adx_val <= 37:
            # ADX 28-37: moderate trend — combined overbought/oversold vẫn nguy hiểm
            if d == "BUY":
                combined_ob = (
                    (stoch_k > 73 and willr_val > -20) or      # Original: Stoch+WillR overbought
                    (stoch_k > 72 and rsi_val > 62) or          # RSI+Stoch cùng overbought (was 75→72)
                    (stoch_k > 73 and bb_pct_b_val > 0.85)      # Tại đỉnh BB + Stoch overbought
                )
                if combined_ob:
                    self.notifier.notify_signal_skipped(
                        f"BUY bị chặn: Stoch={stoch_k:.1f} + WillR={willr_val:.1f} + RSI={rsi_val:.1f} + BB%b={bb_pct_b_val:.2f} "
                        f"= combined overbought trong ADX={adx_val:.1f}(28-37) — nguy cơ đảo chiều (Gate 4c_ext)"
                    )
                    return None
            elif d == "SELL":
                combined_os = (
                    (stoch_k < 27 and willr_val < -80) or       # Original: Stoch+WillR oversold
                    (stoch_k < 25 and rsi_val < 38) or           # NEW: RSI+Stoch cùng oversold (bounce zone)
                    (stoch_k < 25 and bb_pct_b_val < 0.15)       # NEW: Tại đáy BB + Stoch oversold
                )
                if combined_os:
                    # v5.23: Bypass khi -DI/+DI≥2.3 (DI divergence rất mạnh) — strong bearish momentum
                    if _strong_sell_di and _di_ratio_sell >= 2.3:
                        self.logger.info(
                            f"   Gate 4c_ext SELL BYPASS (v5.23): -DI={_minus_di:.1f}/+DI={_plus_di:.1f}"
                            f"={_di_ratio_sell:.1f}x≥2.3 + ADX={adx_val:.1f} → momentum SELL (không phải bounce)"
                        )
                    else:
                        self.notifier.notify_signal_skipped(
                            f"SELL bị chặn: Stoch={stoch_k:.1f} + WillR={willr_val:.1f} + RSI={rsi_val:.1f} + BB%b={bb_pct_b_val:.2f} "
                            f"= combined oversold trong ADX={adx_val:.1f}(28-37) -DI/+DI={_di_ratio_sell:.1f}x "
                            f"— nguy cơ đảo chiều (Gate 4c_ext)"
                        )
                        return None

        # ── 4g. GATE: ADX direction — không BUY khi trend đang SELL mạnh (và ngược lại) ──
        # Nếu ADX > 25 VÀ -DI >> +DI (tức là SELL trend mạnh) → không BUY trừ khi:
        #   1. RSI ≤ 37 (oversold sâu) VÀ
        #   2. Có bullish reversal pattern xác nhận (tránh "catching a falling knife")
        # Root cause v1: XAUUSD BUY khi ADX=36 direction=SELL, EMA=SELL → SL hit (-$24)
        # Root cause v2: XAUUSD BUY khi RSI=26.5, Pattern=None → SL hit (-$11.90 trong 10 phút)
        # Winning case:  XAUUSD BUY khi RSI=28, Pattern=Piercing → PASS ✓
        _bullish_reversal_pats = {
            "Bullish Engulfing", "Morning Star", "Hammer", "Hammer (Bullish Pin Bar)",
            "Piercing Pattern", "Three White Soldiers", "Dragonfly Doji"
        }
        _bearish_reversal_pats = {
            "Bearish Engulfing", "Evening Star", "Shooting Star", "Shooting Star (Bearish Pin Bar)",
            "Dark Cloud Cover", "Three Black Crows", "Gravestone Doji"
        }
        plus_di  = getattr(tech, "plus_di",  0.0)
        minus_di = getattr(tech, "minus_di", 0.0)
        if adx_val > 25 and plus_di > 0 and minus_di > 0:
            if d == "BUY" and minus_di > plus_di * 1.4:
                if rsi_val > 37:
                    self.notifier.notify_signal_skipped(
                        f"BUY bị chặn: ADX direction=SELL (-DI:{minus_di:.1f} > +DI:{plus_di:.1f}x1.4) "
                        f"và RSI={rsi_val:.1f}>37 (chưa oversold) — không mua trong downtrend mạnh"
                    )
                    return None
                else:
                    # RSI ≤ 37: oversold, nhưng cần pattern xác nhận reversal
                    tech_pattern = getattr(tech, "pattern_name", "") or getattr(tech, "pattern", "") or ""
                    if tech_pattern not in _bullish_reversal_pats:
                        self.notifier.notify_signal_skipped(
                            f"BUY bị chặn: ADX dir=SELL (-DI:{minus_di:.1f}>+DI:{plus_di:.1f}x1.4), "
                            f"RSI={rsi_val:.1f} oversold nhưng thiếu pattern xác nhận "
                            f"(hiện: '{tech_pattern or 'None'}') — tránh catching falling knife"
                        )
                        return None
            elif d == "SELL" and plus_di > minus_di * 1.4:
                if rsi_val < 63:
                    self.notifier.notify_signal_skipped(
                        f"SELL bị chặn: ADX direction=BUY (+DI:{plus_di:.1f} > -DI:{minus_di:.1f}x1.4) "
                        f"và RSI={rsi_val:.1f}<63 (chưa overbought) — không bán trong uptrend mạnh"
                    )
                    return None
                else:
                    # RSI ≥ 63: overbought, nhưng cần pattern xác nhận reversal
                    tech_pattern = getattr(tech, "pattern_name", "") or getattr(tech, "pattern", "") or ""
                    if tech_pattern not in _bearish_reversal_pats:
                        self.notifier.notify_signal_skipped(
                            f"SELL bị chặn: ADX dir=BUY (+DI:{plus_di:.1f}>-DI:{minus_di:.1f}x1.4), "
                            f"RSI={rsi_val:.1f} overbought nhưng thiếu pattern xác nhận "
                            f"(hiện: '{tech_pattern or 'None'}') — tránh catching rising knife"
                        )
                        return None

        # ── 4d. GATE: Strong opposite pattern — hành động giá ngược chiều mạnh ──
        # Pattern đại diện cho nến hiện tại/gần nhất — là tín hiệu hành động giá cụ thể nhất.
        # Nếu pattern MẠNH ngược chiều lệnh, đây là dấu hiệu đảo chiều → KHÔNG vào lệnh.
        # Fix v3.5: Tránh BUY khi nến cuối là Bearish Engulfing (và ngược lại).
        # v4.9: Mở rộng set — thêm Hammer/Pin Bar/Doji (đã gây lỗ vì không block SELL + Hammer)
        _strong_sell_pats = {
            "Bearish Engulfing", "Three Black Crows", "Evening Star", "Dark Cloud Cover",
            "Shooting Star", "Shooting Star (Bearish Pin Bar)", "Gravestone Doji"
        }
        _strong_buy_pats = {
            "Bullish Engulfing", "Three White Soldiers", "Morning Star", "Piercing Pattern",
            "Hammer", "Hammer (Bullish Pin Bar)", "Dragonfly Doji"
        }
        pattern_name_gate = getattr(tech, "pattern_name", "None")
        if d == "BUY" and pattern_name_gate in _strong_sell_pats:
            self.notifier.notify_signal_skipped(
                f"Pattern {pattern_name_gate} (SELL mạnh) ngược BUY — "
                f"hành động giá vừa xác nhận đảo chiều xuống"
            )
            return None
        if d == "SELL" and pattern_name_gate in _strong_buy_pats:
            # EXCEPTION v5.11: ADX≥45 → downtrend cực mạnh, bullish pattern chỉ là pullback/consolidation
            # Root cause block: USDJPY SELL Score=65-67/ADX=51.8 bị chặn vì Morning Star
            # Trong downtrend ADX≥45, Morning Star/Hammer thường chỉ là nến hồi ngắn, không phải reversal
            if adx_val >= 45:
                self.logger.info(
                    f"   Gate 4d SELL BYPASS (v5.11): ADX={adx_val:.1f}≥45 + Pattern={pattern_name_gate} "
                    f"→ downtrend cực mạnh, bullish pattern chỉ là pullback tạm thời trong sóng giảm"
                )
            else:
                self.notifier.notify_signal_skipped(
                    f"Pattern {pattern_name_gate} (BUY mạnh) ngược SELL — "
                    f"hành động giá vừa xác nhận đảo chiều lên (ADX={adx_val:.1f} < 45 để bypass)"
                )
                return None

        # ── 4d_ext. GATE: Pattern Context Validation — pattern phải xuất hiện đúng vị trí ──
        # Bearish reversal patterns (Evening Star, Engulfing...) PHẢI hình thành ở ĐỈNH (RSI cao, BB trên cao)
        # Nếu chúng xuất hiện khi RSI<40 hoặc BB%b<0.20 → giá đang ở ĐÁYBB → sẽ bounce, không tiếp tục xuống
        # Root cause: XAUUSD SELL với Evening Star khi RSI=35.9 + BB%b=0.03 → SL hit -$15.94
        # Tương tự, Bullish patterns phải ở ĐÁY (RSI<60, BB%b<0.80)
        bb_pct_b_val = getattr(tech, "bb_pct_b", 0.5)
        _bearish_top_pats_ctx = {
            "Evening Star", "Bearish Engulfing", "Shooting Star", "Shooting Star (Bearish Pin Bar)",
            "Dark Cloud Cover", "Three Black Crows", "Gravestone Doji", "Tweezer Top"
        }
        _bullish_bottom_pats_ctx = {
            "Morning Star", "Bullish Engulfing", "Hammer", "Hammer (Bullish Pin Bar)",
            "Dragonfly Doji", "Piercing Pattern", "Three White Soldiers", "Tweezer Bottom"
        }
        pattern_4d_ext = getattr(tech, "pattern_name", "") or ""
        if d == "SELL" and pattern_4d_ext in _bearish_top_pats_ctx:
            # Bearish reversal phải xuất hiện ở đỉnh: RSI>50 hoặc BB%b>0.30
            if rsi_val < 40 or bb_pct_b_val < 0.20:
                # EXCEPTION v5.11: ADX≥45 → trend quá mạnh, BB bands bị nén, oscillators ở đáy là bình thường
                # Root cause block: USDJPY SELL Score=65/ADX=52.5 bị chặn vì Tweezer Top tại RSI=36-37/BB%b=0.20
                if adx_val >= 45:
                    self.logger.info(
                        f"   Gate 4d_ext SELL BYPASS (v5.11): ADX={adx_val:.1f}≥45 + Pattern='{pattern_4d_ext}' "
                        f"→ RSI={rsi_val:.1f}/BB%b={bb_pct_b_val:.2f} thấp nhưng trend cực mạnh — pattern valid trong downtrend"
                    )
                else:
                    self.notifier.notify_signal_skipped(
                        f"SELL bị chặn: Pattern '{pattern_4d_ext}' không hợp lệ — "
                        f"RSI={rsi_val:.1f}(<40) / BB%b={bb_pct_b_val:.2f}(<0.20) = giá đang ở ĐÁY BB, "
                        f"pattern đảo chiều xuống phải hình thành ở ĐỈNH (Gate 4d_ext)"
                    )
                    return None
        if d == "BUY" and pattern_4d_ext in _bullish_bottom_pats_ctx:
            # Bullish reversal phải xuất hiện ở đáy: RSI>60 VÀ BB%b>0.80 — dùng AND thay OR
            # Fix v5.17: OR quá strict → RSI=70.6 + BB%b=0.77 block Morning Star trong uptrend ADX=42+News=BUY
            # Trong strong uptrend, RSI tự nhiên elevated (70+) nhưng BB%b < 0.80 = chưa phải đỉnh tuyệt đối
            # Cần CÙNG LÚC cả hai: RSI>60 (overbought) VÀ BB%b>0.80 (price ở upper 20% BB)
            # Root cause: XAUUSD BUY Morning Star bị chặn sai tại 03-10 02:52 (ADX=42/News=+0.208/Score=67)
            if rsi_val > 60 and bb_pct_b_val > 0.80:
                # EXCEPTION v5.17: ADX≥45 → uptrend cực mạnh, RSI+BB elevated là bình thường
                if adx_val >= 45:
                    self.logger.info(
                        f"   Gate 4d_ext BUY BYPASS (v5.17): ADX={adx_val:.1f}≥45 + Pattern='{pattern_4d_ext}' "
                        f"→ uptrend cực mạnh, bullish pattern valid dù RSI={rsi_val:.1f}/BB%b={bb_pct_b_val:.2f}"
                    )
                else:
                    self.notifier.notify_signal_skipped(
                        f"BUY bị chặn: Pattern '{pattern_4d_ext}' không hợp lệ — "
                        f"RSI={rsi_val:.1f}(>60) VÀ BB%b={bb_pct_b_val:.2f}(>0.80) = giá đang ở ĐỈNH BB, "
                        f"pattern đảo chiều lên phải hình thành ở ĐÁY (Gate 4d_ext)"
                    )
                    return None

        # ── 4e. GATE: S/R Proximity — không vào lệnh khi kháng cự/hỗ trợ quá gần ──
        # Nếu kháng cự (BUY) hoặc hỗ trợ (SELL) nằm trong 0.5×ATR từ giá vào
        # → thiếu không gian để giá chạy đến TP → R:R xấu, tỉ lệ thắng thấp
        # EXCEPTION: ADX>30 = trend rõ ràng → S/R thường bị break qua → skip Gate 4e
        entry_price   = tech.current_price
        atr_for_gate  = tech.atr_value
        if atr_for_gate > 0 and adx_val <= 30:
            if d == "BUY":
                room_to_resist = tech.nearest_resistance - entry_price
                if 0 < room_to_resist < atr_for_gate * 0.5:
                    self.notifier.notify_signal_skipped(
                        f"BUY bị chặn: Kháng cự quá gần "
                        f"({tech.nearest_resistance:.2f}, cách {room_to_resist:.2f} = "
                        f"{room_to_resist/atr_for_gate:.1f}×ATR) — không đủ room"
                    )
                    return None
            elif d == "SELL":
                room_to_support = entry_price - tech.nearest_support
                if 0 < room_to_support < atr_for_gate * 0.5:
                    self.notifier.notify_signal_skipped(
                        f"SELL bị chặn: Hỗ trợ quá gần "
                        f"({tech.nearest_support:.2f}, cách {room_to_support:.2f} = "
                        f"{room_to_support/atr_for_gate:.1f}×ATR) — không đủ room"
                    )
                    return None
        elif adx_val > 30:
            self.logger.info(
                f"   ADX={adx_val:.1f}>30 (trending) → bỏ qua Gate 4e S/R proximity"
            )

        # ── 4f. GATE: R:R Validation — tỉ lệ Risk:Reward tối thiểu ──────────────
        # Nếu TP bị điều chỉnh về gần vì kháng cự/hỗ trợ chặn, R:R có thể < 1.0
        # → không đáng trade (kỳ vọng lãi không bù được rủi ro)
        # EXCEPTION: Trend rất mạnh (ADX>35 + HTF + MS confirm) → support/resistance sẽ bị phá
        # → Override TP về đúng 1×SL distance (R:R=1.0), không để S/R cap TP
        htf_4f = getattr(tech, "htf_signal", "NEUTRAL")
        ms_4f  = getattr(tech, "ms_signal",  "NEUTRAL")
        strong_trend_4f = (adx_val > 35 and htf_4f == d and ms_4f == d)
        # v5.23: DI ratio ≥ 2.5 + ADX≥30 = strong momentum trend, S/R sẽ bị phá → cũng override TP
        if not strong_trend_4f and htf_4f == d and ms_4f == d and adx_val >= 30:
            if (_strong_sell_di and _di_ratio_sell >= 2.5) or (_strong_buy_di and _di_ratio_buy >= 2.5):
                strong_trend_4f = True
                self.logger.info(
                    f"   Gate 4f TP override (v5.23 DI): -DI/+DI ratio={_di_ratio_sell if d=='SELL' else _di_ratio_buy:.1f}x≥2.5"
                    f" + ADX={adx_val:.1f}≥30 + HTF={htf_4f}+MS={ms_4f} → S/R sẽ bị phá"
                )

        # Lưu effective_tp để dùng cho cả Gate 4f check lẫn lệnh thực tế
        effective_tp = tech.tp_price

        if strong_trend_4f and tech.sl_price and tech.tp_price and entry_price:
            sl_distance = abs(entry_price - tech.sl_price)
            current_tp_dist = abs(tech.tp_price - entry_price)
            if sl_distance > 0 and current_tp_dist < sl_distance * 0.9:
                # TP bị cap bởi S/R → override về 1.0×SL distance (R:R = 1.0)
                if d == "BUY":
                    effective_tp = entry_price + sl_distance
                else:
                    effective_tp = entry_price - sl_distance
                self._effective_tp = effective_tp  # Lưu để dùng trong trade execution
                self.logger.info(
                    f"   ADX={adx_val:.1f}>35 + HTF={htf_4f} + MS={ms_4f} (strong trend) → "
                    f"TP override: {tech.tp_price:.2f} → {effective_tp:.2f} (R:R=1.0, phá S/R)"
                )

        if tech.sl_price and effective_tp and entry_price:
            # v5.22: Account for spread — BUY enters at ASK, not BID
            # Root cause: BTCUSD spread ~$30 → apparent R:R=0.874 (BID) vs actual R:R=0.646 (ASK)
            # Loss #1594163271: R:R check used BID price → passed Gate 4f → SL hit -$2.32
            _spread_adj = 0.0
            try:
                _tick = mt5.symbol_info_tick(SYMBOL)
                if _tick and _tick.ask > _tick.bid:
                    _spread_adj = _tick.ask - _tick.bid
            except Exception:
                pass
            entry_for_rr = entry_price + _spread_adj if d == "BUY" else entry_price

            if d == "BUY" and entry_for_rr > tech.sl_price:
                rr = (effective_tp - entry_for_rr) / (entry_for_rr - tech.sl_price)
                if rr < 0.85:
                    self.notifier.notify_signal_skipped(
                        f"R:R={rr:.2f} quá thấp (cần ≥ 0.85) — TP={effective_tp:.2f} "
                        f"quá gần entry, kháng cự chặn"
                        + (f" (spread={_spread_adj:.2f} included)" if _spread_adj > 0 else "")
                    )
                    return None
            elif d == "SELL" and tech.sl_price > entry_price:
                rr = (entry_price - effective_tp) / (tech.sl_price - entry_price)
                if rr < 0.85:
                    self.notifier.notify_signal_skipped(
                        f"R:R={rr:.2f} quá thấp (cần ≥ 0.85) — TP={effective_tp:.2f} "
                        f"quá gần entry, hỗ trợ chặn"
                    )
                    return None

        # ── 4h. GATE: Strong News Opposition ─────────────────────────────────────
        # Root cause gốc: SELL XAUUSD với News STRONG_BULLISH +0.64 + Hammer → SL hit -$21.36
        # v5.3: Phân biệt 2 trường hợp:
        #   A) ADX<=35 hoặc có reversal pattern → HARD BLOCK (nguy hiểm cao)
        #   B) ADX>35 + không có reversal pattern → SOFT BLOCK (+8 headwind vào section 5)
        #      Lý do: ADX>35 = downtrend mạnh, technical có thể thắng fundamental
        #      Pattern ngược (Hammer khi SELL) là tín hiệu đảo chiều rõ ràng → vẫn hard block
        news_strength_pre = getattr(news, "news_strength", "NEUTRAL")
        news_score_pre    = getattr(news, "sentiment_score", 0.0)
        gate4h_extra_headwind = 0  # Sẽ áp dụng ở section 5 nếu soft block

        _bullish_pats_4h = {
            "Hammer", "Hammer (Bullish Pin Bar)", "Dragonfly Doji",
            "Bullish Engulfing", "Morning Star", "Piercing Pattern", "Three White Soldiers"
        }
        _bearish_pats_4h = {
            "Shooting Star", "Shooting Star (Bearish Pin Bar)", "Gravestone Doji",
            "Bearish Engulfing", "Evening Star", "Dark Cloud Cover", "Three Black Crows"
        }
        pattern_4h = getattr(tech, "pattern_name", "") or ""

        if news_strength_pre == "STRONG_BULLISH" and d == "SELL":
            if pattern_4h in _bullish_pats_4h:
                # Hard block: News BULLISH + Pattern xác nhận đảo chiều lên → 2 yếu tố chống SELL
                self.notifier.notify_signal_skipped(
                    f"SELL bị chặn: News STRONG_BULLISH ({news_score_pre:+.2f}) + "
                    f"Pattern '{pattern_4h}' (bullish) — 2 yếu tố xác nhận đảo chiều lên"
                )
                return None
            elif adx_val > 35:
                # Soft block: ADX>35 downtrend mạnh, không có bullish pattern → chỉ thêm headwind
                gate4h_extra_headwind = 8
                self.logger.info(
                    f"   Gate 4h soft: News STRONG_BULLISH vs SELL, ADX={adx_val:.1f}>35, "
                    f"không có bullish pattern → +8 headwind (cần score cao hơn)"
                )
            else:
                # Hard block: ADX<=35, trend chưa đủ mạnh để trade ngược news mạnh
                self.notifier.notify_signal_skipped(
                    f"SELL bị chặn: News STRONG_BULLISH ({news_score_pre:+.2f}), "
                    f"ADX={adx_val:.1f}<=35 — trend chưa đủ mạnh để trade ngược fundamental"
                )
                return None

        if news_strength_pre == "STRONG_BEARISH" and d == "BUY":
            if pattern_4h in _bearish_pats_4h:
                self.notifier.notify_signal_skipped(
                    f"BUY bị chặn: News STRONG_BEARISH ({news_score_pre:+.2f}) + "
                    f"Pattern '{pattern_4h}' (bearish) — 2 yếu tố xác nhận đảo chiều xuống"
                )
                return None
            elif adx_val > 35:
                gate4h_extra_headwind = 8
                self.logger.info(
                    f"   Gate 4h soft: News STRONG_BEARISH vs BUY, ADX={adx_val:.1f}>35, "
                    f"không có bearish pattern → +8 headwind (cần score cao hơn)"
                )
            else:
                self.notifier.notify_signal_skipped(
                    f"BUY bị chặn: News STRONG_BEARISH ({news_score_pre:+.2f}), "
                    f"ADX={adx_val:.1f}<=35 — trend chưa đủ mạnh để trade ngược fundamental"
                )
                return None

        # ── 4i. GATE: HTF + RSI Extreme Reversal Warning ─────────────────────
        # Root cause: USDJPY SELL 00:01 UTC — ADX=52.1 SELL context override đã flip
        # RSI=27.8(BUY)+Stoch=9(BUY)+WillR=-88(BUY)+BB(BUY)+HTF-H1=BUY thành SELL confirmations
        # → score=90/9/9 (FALSE confidence). Thực tế: price đang ở vùng oversold cực đại
        # của uptrend H1 → reversal zone cực kỳ nguy hiểm để SELL.
        # Fix: Nếu HTF ngược direction VÀ RSI cực đoan → HARD BLOCK (bất kể ADX override)
        # Fix v5.16: nâng RSI threshold 30→35/70→65: Gate blocked RSI=29.1 nhưng RSI=32.2 vào 30s sau
        #   Root: USDJPY SELL ADX=41.5+HTF=BUY+RSI=32.2+WillR=-82.3+Pattern=Bullish Harami → SL -$4.10
        htf_sig_4i = getattr(tech, "htf_signal", "NEUTRAL")
        rsi_4i     = getattr(tech, "rsi_value", 50.0)
        if d == "SELL" and htf_sig_4i == "BUY" and rsi_4i < 35:
            self.notifier.notify_signal_skipped(
                f"SELL bị chặn: HTF-H1=BUY + RSI={rsi_4i:.1f}<35 — "
                f"bán vào vùng oversold của uptrend H1, nguy cơ reversal cao (Gate 4i)"
            )
            return None
        if d == "BUY" and htf_sig_4i == "SELL" and rsi_4i > 65:
            self.notifier.notify_signal_skipped(
                f"BUY bị chặn: HTF-H1=SELL + RSI={rsi_4i:.1f}>65 — "
                f"mua vào vùng overbought của downtrend H1, nguy cơ reversal cao (Gate 4i)"
            )
            return None

        # ── 5. Điều chỉnh ngưỡng score ────────────────────────────────────────
        score_threshold = self.min_total_score
        news_strength   = getattr(news, "news_strength", "NEUTRAL")
        sentiment_trend = getattr(news, "sentiment_trend", "STABLE")
        contradiction   = getattr(news, "contradiction", False)
        vol_sig         = getattr(tech, "volume_signal", "NORMAL")

        # News NGƯỢC chiều tech (headwind): cần điểm cao hơn
        if news_opposes:
            headwind = SIGNAL_CONFIG.get("news_headwind_penalty", 10)
            news_score_abs = abs(getattr(news, "sentiment_score", 0.0))
            if adx_val > 45:
                # ADX>45: trend CỰC mạnh → halve headwind (raised 35→45 v5.20)
                # Root cause: XAUUSD SELL + News=BULLISH +0.27, ADX=37.7 → headwind halved 10→5 → threshold=55 → score=56 PASSES → SL -$13.99
                # ADX=37.7 không đủ mạnh để bỏ qua BULLISH news confirmed → phải giữ full headwind
                headwind = max(3, headwind // 2)
            elif adx_val > 28 and news_score_abs < 0.25:
                # ADX 28-35: chỉ halve khi news đối lập rất yếu (<0.25, was 0.4)
                # Fix C: 0.4→0.25 — news_score=0.30 (BULLISH) từng halved headwind → XAUUSD SELL -$11.82
                headwind = max(3, headwind // 2)
            score_threshold += headwind
            self.logger.info(f"   News headwind ({news.direction}≠{d}) → tăng ngưỡng +{headwind} = {score_threshold}")

        # Soft opposing news: news.direction=NEUTRAL nhưng score lệch ngược direction
        # Root cause v5.12: XAUUSD SELL Score=47, news_score=+0.159 → SL -$8.77
        # Root cause v5.15: XAUUSD SELL Score=62, news_score=+0.12 (war/geopolitical = gold UP)
        #   → soft_headwind flat +5 → threshold=55, score=62 > 55 → vào lệnh → SL hit
        # Fix v5.15: Tiered headwind theo mức độ news_score lệch khỏi NEUTRAL
        #   >0.05:  +5  (weakly opposing — cảnh báo nhẹ)
        #   >0.10: +15  (moderately opposing — cần score cao hơn đáng kể)
        #   >0.20: +20  (strongly opposing — ngưỡng cao, news gần BULLISH/BEARISH thực sự)
        if not news_opposes:
            news_score_soft = getattr(news, "sentiment_score", 0.0)
            soft_abs = abs(news_score_soft)
            soft_opposing = (
                (d == "SELL" and news_score_soft > 0.05) or
                (d == "BUY"  and news_score_soft < -0.05)
            )
            if soft_opposing:
                if soft_abs > 0.20:
                    soft_headwind = 20
                elif soft_abs > 0.10:
                    soft_headwind = 15
                else:
                    soft_headwind = 5
                score_threshold += soft_headwind
                self.logger.info(
                    f"   News softly opposes {d} (score={news_score_soft:+.3f}, dir=NEUTRAL) "
                    f"→ soft headwind +{soft_headwind} = {score_threshold}"
                )

        # Counter-HTF penalty: khi M5 direction ngược H1 và trend chưa đủ mạnh (ADX≤45)
        # Root cause v5.8: XAUUSD BUY với HTF=SELL ADX=30 → vào lệnh counter-trend → SL -$10.02
        # Root cause v5.10: ADX=37.6 BUY + HTF=SELL → ADX=37.6>35 bypass penalty → SL -$12.81
        # Fix v5.10: ADX 35→40 — ADX=37.6 giờ bị penalty +8 (counter-trend không đủ mạnh)
        # Fix v5.16: ADX 40→45 — nhất quán với HTF-ADXOverride nâng 40→45
        htf_for_penalty = getattr(tech, "htf_signal", "NEUTRAL")
        if htf_for_penalty != "NEUTRAL" and htf_for_penalty != d and adx_val <= 45:
            counter_htf_penalty = 8
            score_threshold += counter_htf_penalty
            self.logger.info(
                f"   HTF={htf_for_penalty}≠{d} + ADX={adx_val:.1f}≤45 → counter-trend penalty +{counter_htf_penalty} = {score_threshold}"
            )

        # Vol=LOW + ADX moderate (25-37): volume thấp trong trend chưa đủ mạnh = tín hiệu kém tin cậy
        # Root cause: USDJPY SELL Vol=0.03x + ADX=31.3 → Gate 4b bypass (ADX>25) → SL -$1.35
        # Fix v5.8: Vol=LOW + ADX 25-35 → +8 threshold (cần score cao hơn để bù đắp)
        # Fix v5.18: Mở rộng 35→37 — nhất quán với Gate 4c_ext boundary (ADX=35.3 thoát penalty)
        if vol_sig == "LOW" and 25 <= adx_val <= 37:
            vol_penalty = 8
            score_threshold += vol_penalty
            self.logger.info(
                f"   Vol=LOW + ADX={adx_val:.1f}(25-37) → volume thấp trong trend vừa → +{vol_penalty} = {score_threshold}"
            )

        # MACD ngược chiều + ADX≤37: MACD là chỉ báo momentum quan trọng nhất
        # Khi momentum (MACD) đang đi ngược hướng lệnh, cần xác nhận chắc chắn hơn
        # Root cause: USDJPY SELL + MACD=BUY + Vol=LOW + ADX=31.3 → score=47 pass → SL -$1.35
        # Fix v5.8: MACD conflict + moderate ADX → +5 threshold
        # Fix v5.18: Mở rộng ≤35 → ≤37 — nhất quán với vol_low và Gate 4c_ext boundary
        macd_sig_check = getattr(tech, "macd_signal", "NEUTRAL")
        opposite_dir   = "SELL" if d == "BUY" else "BUY"
        if macd_sig_check == opposite_dir and adx_val <= 37:
            macd_penalty = 5
            score_threshold += macd_penalty
            self.logger.info(
                f"   MACD={macd_sig_check}≠{d} + ADX={adx_val:.1f}≤35 → momentum ngược → +{macd_penalty} = {score_threshold}"
            )

        # Gate 4h soft block penalty (áp dụng khi news strong nhưng ADX>35 + không có pattern)
        if gate4h_extra_headwind > 0:
            score_threshold += gate4h_extra_headwind
            self.logger.info(f"   Gate 4h soft penalty → tăng ngưỡng +{gate4h_extra_headwind} = {score_threshold}")

        # ADX yếu (20-25): cần điểm cao hơn (ADX < 20 đã bị chặn ở gate trên)
        if adx_val < 25:
            adx_penalty = SIGNAL_CONFIG.get("adx_weak_score_penalty", 5)
            score_threshold += adx_penalty
            self.logger.info(f"   ADX yếu ({adx_val:.1f}) → tăng ngưỡng +{adx_penalty} = {score_threshold}")

        # Không có dữ liệu tin tức (tất cả 0.00): cần kỹ thuật mạnh hơn
        if abs(news.sentiment_score) < 0.02 and getattr(news, "active_sources", 0) == 0:
            no_news_bonus = SIGNAL_CONFIG.get("no_news_score_bonus", 8)
            score_threshold += no_news_bonus
            self.logger.info(f"   Không có tin tức → tăng ngưỡng +{no_news_bonus} = {score_threshold}")

        # News STRONG cùng chiều (tailwind): giảm ngưỡng (nhưng KHÔNG xuống dưới min_total_score)
        # Root cause: max(40,...) cho phép score=42 pass khi min_total_score=45 → XAUUSD BUY -$30.49
        if news_strength in ("STRONG_BULLISH", "STRONG_BEARISH"):
            news_dir = "BUY" if news_strength == "STRONG_BULLISH" else "SELL"
            if news_dir == d:
                score_threshold = max(self.min_total_score, score_threshold - 5)
                self.logger.info(f"   News {news_strength} cùng chiều → giảm ngưỡng = {score_threshold}")

        # Sentiment momentum cùng chiều: giảm nhẹ (floor = min_total_score)
        if (sentiment_trend == "IMPROVING" and d == "BUY") or \
           (sentiment_trend == "DETERIORATING" and d == "SELL"):
            score_threshold = max(self.min_total_score, score_threshold - 3)
            self.logger.info(f"   Trend {sentiment_trend} cùng chiều → giảm ngưỡng = {score_threshold}")

        # Contradiction tin tức: tăng ngưỡng (configurable per symbol)
        # v5.21: BTCUSD contradiction_penalty=0 — crypto news luôn mâu thuẫn (bears vs bulls)
        #   Root cause: BTC news 21 bài BULLISH +0.565 nhưng contradiction=True → +5 → score 56/60 blocked
        if contradiction:
            contradiction_penalty = SIGNAL_CONFIG.get("contradiction_penalty", 5)
            if contradiction_penalty > 0:
                score_threshold += contradiction_penalty
                self.logger.info(f"   Contradiction tin tức → tăng ngưỡng +{contradiction_penalty} = {score_threshold}")

        # Cap ngưỡng tối đa = 85 (không quá khắt khe)
        score_threshold = min(score_threshold, 85)

        # ── 6. Kiểm tra score cuối cùng ──────────────────────────────────────
        if tech.total_score < score_threshold:
            self.notifier.notify_signal_skipped(
                f"Score {tech.total_score}/{score_threshold} — chưa đủ "
                f"(ADX={adx_val:.1f}, Conflicts={conflicts}, Vol={vol_sig}, "
                f"NewsHeadwind={'YES' if news_opposes else 'NO'})"
            )
            return None

        self.logger.info(
            f"   ✅ Consensus: {d} | Score: {tech.total_score}/{score_threshold} | "
            f"ADX={adx_val:.1f} | Conflicts={conflicts} | "
            f"News={news_strength} {sentiment_trend} | Headwind={news_opposes} | Vol={vol_sig}"
        )
        return d

    # ─── COOLDOWN ─────────────────────────────────────────────────────────────

    def _handle_sl_close(self):
        """v5.22: Khi SL hit, reset cooldown từ thời điểm CLOSE (không phải OPEN).
        Root cause: cooldown 25 min tính từ OPEN → có thể vào lại chỉ 7 min sau SL close.
        Loss #1584398816: USDJPY SELL, mở 17:28, SL close 17:55, next trade 18:02 (34min > 25min từ OPEN)."""
        self._last_trade_time = datetime.now(timezone.utc)
        self.logger.info("Cooldown reset: SL hit → đếm lại 25 phút từ thời điểm đóng lệnh")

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
