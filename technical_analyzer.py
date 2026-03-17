"""
╔══════════════════════════════════════════════════════════════╗
║    MODULE: TECHNICAL ANALYZER v3.0 - Phân tích kỹ thuật     ║
╚══════════════════════════════════════════════════════════════╝

Chỉ báo sử dụng (9 chỉ báo — hệ thống điểm 0-100):
  1. RSI(14)             — Overbought/Oversold + Divergence
  2. MACD(12,26,9)       — Momentum + Crossover
  3. EMA(21/50/200)      — Xu hướng 3 tầng
  4. Bollinger Bands(20) — Squeeze + Breakout + %B
  5. Stochastic(14,3)    — Momentum confirmation
  6. ADX(14)             — Sức mạnh xu hướng (Average Directional Index)
  7. Williams %R(14)     — Momentum oscillator bổ sung
  8. Volume Analysis     — Xác nhận bằng khối lượng tick

Phân tích cấu trúc thị trường:
  - Higher Time Frame (HTF) confirmation: H1 cùng hướng
  - Support & Resistance động từ swing high/low
  - Market Structure: HH/HL (uptrend) hay LH/LL (downtrend)
  - Fibonacci Retracement (0.382, 0.5, 0.618)
  - BB Squeeze detection (báo hiệu breakout sắp đến)
  - RSI Divergence (phân kỳ tăng/giảm)

Mẫu nến (12 mẫu):
  - Bullish/Bearish Engulfing
  - Hammer / Shooting Star (Pin Bar)
  - Doji
  - Morning Star / Evening Star
  - Three White Soldiers / Three Black Crows  [MỚI]
  - Bullish/Bearish Harami                    [MỚI]
  - Tweezer Bottom / Tweezer Top              [MỚI]
  - Dark Cloud Cover / Piercing Pattern       [MỚI]

Hệ thống điểm v3.0:
  RSI(12) + MACD(15) + EMA(15) + BB(10) + Stoch(10) +
  ADX(10) + WillR(8) + MS(5) + Divergence(5) +
  HTF(10) + Pattern(12) + Volume(5) → tối đa 117 → giới hạn 100
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from typing import Optional, List, Tuple
from logger import setup_logger
from config import SYMBOL, TIMEFRAME, TIMEFRAME_HTF, INDICATOR_CONFIG, RISK_CONFIG, SIGNAL_CONFIG, RANGE_CONFIG

import mt5_api as mt5


@dataclass
class TechnicalSignal:
    """Kết quả phân tích kỹ thuật toàn diện v3.0."""
    direction: str              # "BUY", "SELL", "NEUTRAL"
    confirmations: int          # Số chỉ báo đồng thuận (0-9)
    conflict_count: int         # Số chỉ báo NGƯỢC chiều (0-9) — càng cao = trade càng rủi ro
    total_score: int            # Điểm tổng hợp (0-100)

    # ── Tín hiệu từng chỉ báo ─────────────────────────────────────────────────
    rsi_signal: str
    macd_signal: str
    ema_signal: str
    bb_signal: str
    stoch_signal: str
    adx_signal: str             # [MỚI] ADX
    willr_signal: str           # [MỚI] Williams %R
    htf_signal: str             # Higher Time Frame
    pattern_signal: str
    market_structure: str       # [MỚI] HH/HL hay LH/LL
    divergence_type: str        # [MỚI] "BUY"=bullish div, "SELL"=bearish div, "NEUTRAL"
    volume_signal: str          # [MỚI] "HIGH", "NORMAL", "LOW"

    # ── Giá trị cụ thể ────────────────────────────────────────────────────────
    rsi_value: float
    macd_histogram: float
    ema_fast: float
    ema_slow: float
    bb_upper: float
    bb_lower: float
    bb_pct_b: float             # %B: vị trí giá trong dải BB (0-1)
    bb_squeeze: bool            # [MỚI] True nếu bands đang squeeze
    stoch_k: float
    stoch_d: float
    adx_value: float            # [MỚI] ADX
    plus_di: float              # [MỚI] +DI
    minus_di: float             # [MỚI] -DI
    willr_value: float          # [MỚI] Williams %R
    volume_ratio: float         # [MỚI] Tỷ lệ volume/average
    atr_value: float
    current_price: float

    # ── SL/TP đề xuất ─────────────────────────────────────────────────────────
    sl_price: float
    tp_price: float

    # ── Support & Resistance ───────────────────────────────────────────────────
    nearest_support: float
    nearest_resistance: float

    # ── Fibonacci Levels ───────────────────────────────────────────────────────
    fib_382: float              # [MỚI] Fibonacci 38.2%
    fib_500: float              # [MỚI] Fibonacci 50%
    fib_618: float              # [MỚI] Fibonacci 61.8%

    # ── Candlestick pattern ────────────────────────────────────────────────────
    pattern_name: str

    # ── Tóm tắt ───────────────────────────────────────────────────────────────
    summary: str
    score_breakdown: str        # [MỚI] Chi tiết điểm từng chỉ báo


@dataclass
class RangeAnalysis:
    """Kết quả phân tích thị trường sideway (range trading)."""
    is_ranging: bool            # True nếu đang sideway (ADX < threshold)
    adx_value: float            # ADX hiện tại
    support: float              # Mức hỗ trợ (swing low gần nhất)
    resistance: float           # Mức kháng cự (swing high gần nhất)
    range_width: float          # Chiều rộng range (resistance - support)
    range_width_atr: float      # Range width tính theo ATR
    near_support: bool          # Giá đang gần support (25% dưới range)
    near_resistance: bool       # Giá đang gần resistance (25% trên range)
    breakout_risk: bool         # True nếu phát hiện dấu hiệu breakout
    breakout_reason: str        # Lý do breakout (vol spike / ADX rising)
    current_price: float        # Giá hiện tại
    atr_value: float            # ATR hiện tại
    tp_buy: float               # TP cho lệnh BUY (45% range từ support)
    tp_sell: float              # TP cho lệnh SELL (45% range từ resistance)
    sl_buy: float               # SL cho lệnh BUY (0.8×ATR dưới support)
    sl_sell: float              # SL cho lệnh SELL (0.8×ATR trên resistance)
    closes_above_r: int = 0    # Số nến đóng trên resistance trong 5 nến gần nhất
    closes_below_s: int = 0    # Số nến đóng dưới support trong 5 nến gần nhất
    vol_ratio: float = 1.0     # Volume ratio hiện tại
    plus_di: float = 0.0       # +DI hiện tại
    minus_di: float = 0.0      # -DI hiện tại
    touch_count_r: int = 0     # Số swing highs trong cluster resistance (S/R strength)
    touch_count_s: int = 0     # Số swing lows trong cluster support
    adx_delta: float = 0.0     # ADX[now] - ADX[5 candles ago] (trend tăng tốc hay giảm)


class TechnicalAnalyzer:
    """
    Phân tích kỹ thuật đa chỉ báo + đa khung thời gian v3.0.
    9 chỉ báo + Market Structure + Divergence + Volume + Fibonacci.
    """

    TF_MAP = {
        "M1": 1, "M5": 5, "M15": 15, "M30": 30,
        "H1": 60, "H4": 240, "D1": 1440, "W1": 10080, "MN1": 43200,
    }

    def __init__(self):
        self.logger = setup_logger("TechnicalAnalyzer")
        self.symbol = SYMBOL

        # ── Đọc config chỉ báo ────────────────────────────────────────────────
        cfg = INDICATOR_CONFIG

        # Chỉ báo cũ
        self.rsi_period   = cfg["rsi_period"]
        self.rsi_ob       = cfg["rsi_overbought"]
        self.rsi_os       = cfg["rsi_oversold"]
        self.macd_fast    = cfg["macd_fast"]
        self.macd_slow    = cfg["macd_slow"]
        self.macd_sig     = cfg["macd_signal"]
        self.ema_fast_p   = cfg["ema_fast"]
        self.ema_slow_p   = cfg["ema_slow"]
        self.ema_trend_p  = cfg["ema_trend"]
        self.bb_period    = cfg["bb_period"]
        self.bb_std       = cfg["bb_std"]
        self.stoch_k_p    = cfg["stoch_k"]
        self.stoch_d_p    = cfg["stoch_d"]
        self.stoch_obuy   = cfg["stoch_overbought"]
        self.stoch_osell  = cfg["stoch_oversold"]
        self.atr_period   = cfg["atr_period"]
        self.sr_lookback  = cfg["sr_lookback"]
        self.sr_strength  = cfg["sr_strength"]
        self.candle_count = cfg["candle_count"]
        self.candle_htf   = cfg["candle_count_htf"]

        # Chỉ báo mới
        self.adx_period   = cfg.get("adx_period", 14)
        self.adx_strong   = cfg.get("adx_strong_trend", 25)
        self.adx_very_str = cfg.get("adx_very_strong", 35)
        self.willr_period = cfg.get("willr_period", 14)
        self.willr_ob     = cfg.get("willr_overbought", -20)
        self.willr_os     = cfg.get("willr_oversold", -80)
        self.vol_ma_p     = cfg.get("volume_ma_period", 20)
        self.ms_lookback  = cfg.get("market_structure_lookback", 50)
        self.ms_swing     = cfg.get("market_structure_swing", 3)
        self.div_lookback = cfg.get("divergence_lookback", 20)

        # Rủi ro
        self.atr_sl_mult  = RISK_CONFIG["atr_sl_multiplier"]
        self.atr_tp_mult  = RISK_CONFIG["atr_tp_multiplier"]

        # HTF
        self.require_htf  = SIGNAL_CONFIG.get("require_htf_confirmation", True)

        self.logger.info(
            f"TechnicalAnalyzer v3.0 | {SYMBOL} | Entry: {TIMEFRAME} | HTF: {TIMEFRAME_HTF} | "
            f"Chỉ báo: RSI+MACD+EMA+BB+Stoch+ADX+WillR+Volume+MarketStructure"
        )

    # ─── PHƯƠNG THỨC CHÍNH ────────────────────────────────────────────────────

    def analyze(self) -> Optional[TechnicalSignal]:
        """Phân tích kỹ thuật đầy đủ — trả về TechnicalSignal v3.0."""

        # Lấy dữ liệu nến khung entry
        df = self._get_candles(TIMEFRAME, self.candle_count)
        if df is None or len(df) < max(self.ema_trend_p, self.macd_slow) + 50:
            self.logger.error("Không đủ dữ liệu nến cho khung Entry.")
            return None

        # Lấy dữ liệu nến HTF
        df_htf = self._get_candles(TIMEFRAME_HTF, self.candle_htf)

        # Tính toán tất cả chỉ báo
        df = self._calc_all(df)
        last = df.iloc[-1]
        prev = df.iloc[-2]
        current_price = float(last["close"])

        # ── Phân tích từng chỉ báo ───────────────────────────────────────────
        rsi_sig    = self._analyze_rsi(float(last["rsi"]), float(prev["rsi"]))
        macd_sig   = self._analyze_macd(float(last["macd_hist"]), float(prev["macd_hist"]),
                                        float(last["macd_line"]), float(last["signal_line"]))
        ema_sig    = self._analyze_ema(current_price, float(last["ema_fast"]),
                                       float(last["ema_slow"]), float(last["ema_trend"]))
        bb_sig     = self._analyze_bb(current_price, float(last["bb_upper"]),
                                      float(last["bb_lower"]), float(last["bb_mid"]),
                                      float(last["bb_pct_b"]))
        stoch_sig  = self._analyze_stoch(float(last["stoch_k"]), float(last["stoch_d"]),
                                         float(prev["stoch_k"]))

        # ADX
        adx_val     = float(last.get("adx", 0))
        plus_di_val = float(last.get("plus_di", 0))
        minus_di_val= float(last.get("minus_di", 0))
        adx_sig     = self._analyze_adx(adx_val, plus_di_val, minus_di_val)

        # Williams %R
        willr_val  = float(last.get("willr", -50))
        willr_sig  = self._analyze_willr(willr_val)

        # Volume
        vol_ratio  = float(last.get("vol_ratio", 1.0))
        vol_sig    = self._analyze_volume(vol_ratio)

        # Higher Time Frame signal
        htf_sig = "NEUTRAL"
        if df_htf is not None and len(df_htf) > self.ema_trend_p + 10:
            df_htf = self._calc_all(df_htf)
            lh = df_htf.iloc[-1]
            htf_sig = self._analyze_ema(float(lh["close"]), float(lh["ema_fast"]),
                                         float(lh["ema_slow"]), float(lh["ema_trend"]))

        # Candlestick pattern (v3.0 — 12 mẫu)
        pattern_name, pattern_sig = self._detect_patterns(df)

        # Market Structure
        ms_sig = self._analyze_market_structure(df)

        # RSI Divergence
        div_sig = self._detect_rsi_divergence(df)

        # BB Squeeze
        bb_squeeze = self._detect_bb_squeeze(df)

        # Fibonacci levels
        fib_382, fib_500, fib_618 = self._calc_fibonacci(df)

        # ── Tính điểm tổng hợp ──────────────────────────────────────────────
        # Phát hiện MACD crossover để phân biệt tín hiệu mạnh (crossover=15pts) vs yếu (10pts)
        prev_macd = float(prev["macd_hist"])
        curr_macd = float(last["macd_hist"])
        macd_crossover = (prev_macd <= 0 < curr_macd) or (prev_macd >= 0 > curr_macd)

        buy_score, sell_score, breakdown = self._calculate_score(
            rsi_sig, macd_sig, ema_sig, bb_sig, stoch_sig,
            adx_sig, willr_sig, ms_sig, div_sig, vol_sig,
            htf_sig, pattern_sig, pattern_name,
            float(last["rsi"]), float(last["macd_hist"]),
            float(last["bb_pct_b"]), float(last["stoch_k"]),
            willr_val, adx_val, macd_crossover
        )

        # ── Over-extension detection: giá quá xa EMA200 → giảm điểm ─────────
        # BTC thường duy trì 3-8% trên EMA200 trong uptrend — chỉ phạt khi thực sự extreme
        ema200_val = float(last.get("ema_trend", 0))
        if ema200_val > 0:
            ext_pct = abs(current_price - ema200_val) / ema200_val * 100
            above   = current_price > ema200_val
            if ext_pct >= 8.0:
                penalty = 10
            elif ext_pct >= 5.0:
                penalty = 5
            else:
                penalty = 0
            if penalty:
                if above:
                    buy_score  = max(0, buy_score  - penalty)
                    breakdown["OvExt"] = f"BUY-{penalty}({ext_pct:.1f}%↑EMA200)"
                else:
                    sell_score = max(0, sell_score - penalty)
                    breakdown["OvExt"] = f"SELL-{penalty}({ext_pct:.1f}%↓EMA200)"
            else:
                breakdown["OvExt"] = f"OK({ext_pct:.1f}%)"

        # ── ADX Trend Context Override v3.8 ──────────────────────────────────
        # Khi ADX mạnh, oscillators ở extreme KHÔNG phải reversal mà là TREND MOMENTUM.
        # RSI=16 trong SELL downtrend = giá rơi mạnh = SELL momentum, KHÔNG phải BUY reversal.
        # QUAN TRỌNG: Ngưỡng ADX khác nhau cho BUY và SELL:
        #   SELL: ADX>28 OK — oversold trong downtrend là momentum continuation (nguy hiểm thấp)
        #   BUY:  ADX>35 bắt buộc — overbought trong uptrend ADX=28-35 là REVERSAL WARNING
        #         Root cause: ADX=30 BUY + Stoch=74(SELL) bị flip thành BUY momentum (+6pt) →
        #         buy_score inflate từ ~37→47 → pass threshold=45 → SL -$10.02
        #         Fix v3.8: hạ ngưỡng BUY từ >28 → >35 (riêng biệt với SELL giữ >28)
        if adx_val > 28 and adx_sig == "SELL":
            # SELL: ADX>28 — oversold oscillators = SELL trend momentum (giá rơi mạnh là bình thường)
            rsi_now   = float(last["rsi"])
            stoch_now = float(last["stoch_k"])
            pct_b_now = float(last["bb_pct_b"])
            flip_log  = []
            if rsi_sig == "BUY":
                pts = 12 if rsi_now <= self.rsi_os else 7
                buy_score  = max(0, buy_score  - pts)
                sell_score = min(100, sell_score + pts)
                flip_log.append(f"RSI↓{pts}")
            if willr_sig == "BUY":
                buy_score  = max(0, buy_score  - 8)
                sell_score = min(100, sell_score + 8)
                flip_log.append("WillR↓8")
            if bb_sig == "BUY":
                pts = 10 if pct_b_now <= 0.05 else 8 if pct_b_now <= 0.10 else 6
                buy_score  = max(0, buy_score  - pts)
                sell_score = min(100, sell_score + pts)
                flip_log.append(f"BB↓{pts}")
            if stoch_sig == "BUY":
                pts = 10 if stoch_now <= self.stoch_osell else 6
                buy_score  = max(0, buy_score  - pts)
                sell_score = min(100, sell_score + pts)
                flip_log.append(f"Stoch↓{pts}")
            if flip_log:
                breakdown["TrendCtx"] = f"SELL(ADX{adx_val:.0f}:{','.join(flip_log)})"
        elif adx_val > 45 and adx_sig == "BUY":
            # BUY: ADX>45 bắt buộc — chỉ flip khi trend CỰC mạnh (nâng 40→45 v5.16)
            # ADX 28-45 BUY + Stoch/RSI overbought = REVERSAL WARNING
            # Root cause: ADX=37.6 BUY, Stoch=89.3+WillR=-2.1 flip thành BUY momentum → SL -$12.81
            rsi_now   = float(last["rsi"])
            stoch_now = float(last["stoch_k"])
            pct_b_now = float(last["bb_pct_b"])
            flip_log  = []
            if rsi_sig == "SELL":
                pts = 12 if rsi_now >= self.rsi_ob else 7
                sell_score = max(0, sell_score - pts)
                buy_score  = min(100, buy_score  + pts)
                flip_log.append(f"RSI↑{pts}")
            if willr_sig == "SELL":
                sell_score = max(0, sell_score - 8)
                buy_score  = min(100, buy_score  + 8)
                flip_log.append("WillR↑8")
            if bb_sig == "SELL":
                pts = 10 if pct_b_now >= 0.95 else 8 if pct_b_now >= 0.90 else 6
                sell_score = max(0, sell_score - pts)
                buy_score  = min(100, buy_score  + pts)
                flip_log.append(f"BB↑{pts}")
            if stoch_sig == "SELL":
                pts = 10 if stoch_now >= self.stoch_obuy else 6
                sell_score = max(0, sell_score - pts)
                buy_score  = min(100, buy_score  + pts)
                flip_log.append(f"Stoch↑{pts}")
            if flip_log:
                breakdown["TrendCtx"] = f"BUY(ADX{adx_val:.0f}:{','.join(flip_log)})"

        # ── Xác định hướng sơ bộ ────────────────────────────────────────────
        # Dùng min_direction_score (thấp hơn) để xác định hướng BUY/SELL.
        # min_total_score (trade threshold) vẫn được kiểm tra sau ở _consensus().
        # Tách biệt 2 threshold tránh tình trạng direction=NEUTRAL → confirmations=0
        # dù các chỉ báo rõ ràng đang chỉ một hướng (ví dụ score=40 trên M5).
        min_dir_score = SIGNAL_CONFIG.get("min_direction_score", 35)
        direction = "NEUTRAL"
        total_score = 0

        if buy_score >= min_dir_score and buy_score > sell_score:
            direction = "BUY"
            total_score = buy_score
        elif sell_score >= min_dir_score and sell_score > buy_score:
            direction = "SELL"
            total_score = sell_score
        else:
            total_score = max(buy_score, sell_score)

        # ── HTF: Counter-trend hoặc hard-block ───────────────────────────────
        if direction != "NEUTRAL" and SIGNAL_CONFIG.get("require_htf_confirmation", True):
            if htf_sig != "NEUTRAL" and htf_sig != direction:
                allow_ct  = SIGNAL_CONFIG.get("allow_counter_trend", True)
                ct_min    = SIGNAL_CONFIG.get("counter_trend_min_score", 65)
                ct_rsi    = SIGNAL_CONFIG.get("counter_trend_rsi_extreme", 65)
                ct_stoch  = SIGNAL_CONFIG.get("counter_trend_stoch_extreme", 72)

                rsi_val   = float(last["rsi"])
                stoch_val = float(last["stoch_k"])

                # Kiểm tra RSI/Stoch cực đoan (overbought/oversold ngược HTF)
                rsi_extreme   = (direction == "SELL" and rsi_val >= ct_rsi) or \
                                (direction == "BUY"  and rsi_val <= (100 - ct_rsi))
                stoch_extreme = (direction == "SELL" and stoch_val >= ct_stoch) or \
                                (direction == "BUY"  and stoch_val <= (100 - ct_stoch))

                # Exception: ADX>45 strong M5 trend — bypass HTF block
                # M5 breakdown/breakout với ADX=45+ là cực kỳ mạnh, có thể vượt qua H1 bias
                # Root cause v1: XAUUSD ADX=48.9 -DI:38>>+DI:9.3 bị block vì H1=BUY
                # Root cause v2: ADX=30 BUY + HTF=SELL → bypass (>30 quá thấp) → SL -$10.02
                # Root cause v3: ADX=37.6 BUY + HTF=SELL → bypass (>35 quá thấp) → SL -$12.81
                # Fix v3.9: nâng ngưỡng >35 → >40 — ADX 35-40 chưa đủ mạnh để override H1
                # Fix v5.16: nâng ngưỡng >40 → >45 — USDJPY ADX=41.5+HTF=BUY bypass → SELL SL -$4.10
                strong_m5_trend = adx_val > 45 and adx_sig == direction

                if strong_m5_trend:
                    self.logger.info(
                        f"HTF-ADXOverride: {direction} theo ADX={adx_val:.0f}>45 "
                        f"— bypass HTF={htf_sig} (very strong M5 trend)"
                    )
                elif allow_ct and total_score >= ct_min and (rsi_extreme or stoch_extreme):
                    # Cho phép counter-trend nhưng phạt theo config (mặc định -5)
                    ct_penalty = SIGNAL_CONFIG.get("counter_trend_penalty", 5)
                    total_score = max(0, total_score - ct_penalty)
                    self.logger.info(
                        f"HTF-CounterTrend: {direction} ngược HTF={htf_sig} "
                        f"— score={total_score} RSI={rsi_val:.1f} Stoch={stoch_val:.1f}"
                    )
                else:
                    self.logger.info(
                        f"HTF-Block: {direction} bị chặn bởi HTF={TIMEFRAME_HTF}({htf_sig}) "
                        f"— score={total_score} rsi_ext={rsi_extreme} stoch_ext={stoch_extreme}"
                    )
                    direction = "NEUTRAL"

        # ── Đếm confirmations VÀ conflicts (9 chỉ báo + Pattern) ────────────
        # Fix v3.5: Thêm pattern_sig vào conflict count
        # Pattern đại diện cho hành động giá gần nhất → phải được tính là tín hiệu xung đột
        all_sigs = [rsi_sig, macd_sig, ema_sig, bb_sig, stoch_sig,
                    adx_sig, willr_sig, ms_sig, div_sig, pattern_sig]
        if direction != "NEUTRAL":
            confirmations  = all_sigs.count(direction)
            opposite       = "SELL" if direction == "BUY" else "BUY"
            conflict_count = all_sigs.count(opposite)

            # ── Smart conflict: Oscillator extreme tự nhiên trong xu hướng ──
            # Trong downtrend mạnh (SELL), RSI/Stoch/WillR cực kỳ oversold
            # là BÌNH THƯỜNG — không phải tín hiệu phản kháng thực sự.
            # Trong uptrend mạnh (BUY), RSI/Stoch/WillR cực kỳ overbought
            # là rủi ro thực sự — GIỮ làm conflict.
            if direction == "SELL" and conflict_count > 0:
                rsi_raw   = float(last["rsi"])
                stoch_raw = float(last["stoch_k"])
                wr_raw    = float(last["willr"])
                natural_oversold = sum([
                    rsi_raw   <= self.rsi_os   and rsi_sig   == "BUY",
                    stoch_raw <= self.stoch_osell and stoch_sig == "BUY",
                    wr_raw    <= self.willr_os  and willr_sig  == "BUY",
                ])
                conflict_count = max(0, conflict_count - natural_oversold)

            # ── Trend context confirmations v3.8 ─────────────────────────────
            # Trong ADX mạnh, oscillators ở extreme = trend confirmations (không phải reversal)
            # SELL: ADX>28 — oversold oscillators trong downtrend là momentum, giảm conflicts
            # BUY:  ADX>35 — overbought oscillators trong uptrend chỉ valid khi trend RẤT mạnh
            #       Fix v3.8: ADX=30 BUY + Stoch=74(SELL) từng được xóa khỏi conflicts → SAI
            if adx_val > 28 and adx_sig in ("BUY", "SELL") and direction == adx_sig:
                rsi_raw2   = float(last["rsi"])
                stoch_raw2 = float(last["stoch_k"])
                pct_b_raw2 = float(last["bb_pct_b"])
                if direction == "SELL":
                    # SELL: Keep at ADX>28 — oversold trong downtrend là trend continuation
                    trend_conf = sum([
                        rsi_sig   == "BUY" and rsi_raw2   <= self.rsi_os,
                        willr_sig == "BUY",
                        stoch_sig == "BUY" and stoch_raw2 <= self.stoch_osell,
                        bb_sig    == "BUY" and pct_b_raw2 <= 0.2,
                    ])
                else:  # BUY
                    # BUY: Only at ADX>45 — overbought trong uptrend chỉ là momentum khi ADX CỰC mạnh
                    # Root cause v5.10: ADX=37.6 BUY, Stoch=89.3+WillR=-2.1 → trend_conf xóa conflict → SL -$12.81
                    # Fix v5.16: nâng 40→45 cho nhất quán với HTF-ADXOverride
                    if adx_val > 45:
                        trend_conf = sum([
                            rsi_sig   == "SELL" and rsi_raw2   >= self.rsi_ob,
                            willr_sig == "SELL",
                            stoch_sig == "SELL" and stoch_raw2 >= self.stoch_obuy,
                            bb_sig    == "SELL" and pct_b_raw2 >= 0.8,
                        ])
                    else:
                        trend_conf = 0  # ADX 28-45 BUY: không giảm conflicts cho overbought
                confirmations  = min(9, confirmations + trend_conf)
                conflict_count = max(0, conflict_count - trend_conf)
        else:
            confirmations  = 0
            conflict_count = 0

        # ATR, SL, TP
        atr = float(last["atr"])
        sl_price, tp_price = self._sl_tp(current_price, direction, atr, df)

        # Support & Resistance
        support, resistance = self._calc_sr(df)

        # Score breakdown string
        score_str = " | ".join(f"{k}:{v}" for k, v in breakdown.items())

        # Summary
        summary = self._build_summary(
            rsi_sig, macd_sig, ema_sig, bb_sig, stoch_sig,
            adx_sig, willr_sig, ms_sig, div_sig, vol_sig,
            htf_sig, pattern_name, last, breakdown, bb_squeeze
        )

        result = TechnicalSignal(
            direction=direction,
            confirmations=confirmations,
            conflict_count=conflict_count,
            total_score=total_score,
            # Signals
            rsi_signal=rsi_sig, macd_signal=macd_sig, ema_signal=ema_sig,
            bb_signal=bb_sig, stoch_signal=stoch_sig,
            adx_signal=adx_sig, willr_signal=willr_sig,
            htf_signal=htf_sig, pattern_signal=pattern_sig,
            market_structure=ms_sig, divergence_type=div_sig,
            volume_signal=vol_sig,
            # Values
            rsi_value=round(float(last["rsi"]), 2),
            macd_histogram=round(float(last["macd_hist"]), 5),
            ema_fast=round(float(last["ema_fast"]), 2),
            ema_slow=round(float(last["ema_slow"]), 2),
            bb_upper=round(float(last["bb_upper"]), 2),
            bb_lower=round(float(last["bb_lower"]), 2),
            bb_pct_b=round(float(last["bb_pct_b"]), 3),
            bb_squeeze=bb_squeeze,
            stoch_k=round(float(last["stoch_k"]), 2),
            stoch_d=round(float(last["stoch_d"]), 2),
            adx_value=round(adx_val, 2),
            plus_di=round(plus_di_val, 2),
            minus_di=round(minus_di_val, 2),
            willr_value=round(willr_val, 2),
            volume_ratio=round(vol_ratio, 2),
            atr_value=round(atr, 2),
            current_price=round(current_price, 2),
            sl_price=round(sl_price, 2),
            tp_price=round(tp_price, 2),
            nearest_support=round(support, 2),
            nearest_resistance=round(resistance, 2),
            fib_382=round(fib_382, 2),
            fib_500=round(fib_500, 2),
            fib_618=round(fib_618, 2),
            pattern_name=pattern_name,
            summary=summary,
            score_breakdown=score_str,
        )

        self.logger.info(
            f"Kỹ thuật: {direction} | Score: {total_score}/100 | Conf: {confirmations}/9 | "
            f"RSI={result.rsi_value} | ADX={adx_val:.1f}(+DI:{plus_di_val:.1f}/-DI:{minus_di_val:.1f}) | "
            f"WillR={willr_val:.1f} | Vol={vol_ratio:.2f}x | "
            f"HTF={htf_sig} | MS={ms_sig} | Div={div_sig} | Pattern={pattern_name}"
        )
        if bb_squeeze:
            self.logger.info("   ⚡ BB SQUEEZE phát hiện — Breakout sắp xảy ra!")
        return result

    # ─── LẤY DỮ LIỆU NẾN ────────────────────────────────────────────────────

    def _get_candles(self, tf_str: str, count: int) -> Optional[pd.DataFrame]:
        tf_int = self.TF_MAP.get(tf_str.upper())
        if tf_int is None:
            return None

        mt5_tf_map = {
            1: mt5.TIMEFRAME_M1, 5: mt5.TIMEFRAME_M5, 15: mt5.TIMEFRAME_M15,
            30: mt5.TIMEFRAME_M30, 60: mt5.TIMEFRAME_H1, 240: mt5.TIMEFRAME_H4,
            1440: mt5.TIMEFRAME_D1, 10080: mt5.TIMEFRAME_W1, 43200: mt5.TIMEFRAME_MN1,
        }
        mt5_tf = mt5_tf_map.get(tf_int, mt5.TIMEFRAME_H1)

        rates = mt5.copy_rates_from_pos(self.symbol, mt5_tf, 0, count)
        if rates is None or len(rates) == 0:
            self.logger.error(f"Không lấy được dữ liệu nến {tf_str}: {mt5.last_error()}")
            return None

        df = pd.DataFrame(rates)
        df["time"] = pd.to_datetime(df["time"], unit="s")
        df.set_index("time", inplace=True)
        return df

    # ─── TÍNH TOÁN CHỈ BÁO ───────────────────────────────────────────────────

    def _calc_all(self, df: pd.DataFrame) -> pd.DataFrame:
        """Tính tất cả chỉ báo (9 chỉ báo) vào DataFrame."""
        c = df["close"]
        h = df["high"]
        l = df["low"]

        # RSI
        df["rsi"] = self._rsi(c, self.rsi_period)

        # MACD
        ema_f = c.ewm(span=self.macd_fast, adjust=False).mean()
        ema_s = c.ewm(span=self.macd_slow, adjust=False).mean()
        df["macd_line"]   = ema_f - ema_s
        df["signal_line"] = df["macd_line"].ewm(span=self.macd_sig, adjust=False).mean()
        df["macd_hist"]   = df["macd_line"] - df["signal_line"]

        # EMA
        df["ema_fast"]  = c.ewm(span=self.ema_fast_p,  adjust=False).mean()
        df["ema_slow"]  = c.ewm(span=self.ema_slow_p,  adjust=False).mean()
        df["ema_trend"] = c.ewm(span=self.ema_trend_p, adjust=False).mean()

        # Bollinger Bands
        bb_mid         = c.rolling(self.bb_period).mean()
        bb_std         = c.rolling(self.bb_period).std()
        df["bb_mid"]   = bb_mid
        df["bb_upper"] = bb_mid + self.bb_std * bb_std
        df["bb_lower"] = bb_mid - self.bb_std * bb_std
        band_width     = df["bb_upper"] - df["bb_lower"]
        df["bb_pct_b"] = (c - df["bb_lower"]) / band_width.replace(0, np.nan)
        df["bb_width"] = band_width / bb_mid.replace(0, np.nan)

        # Stochastic (Full)
        low_n  = l.rolling(self.stoch_k_p).min()
        high_n = h.rolling(self.stoch_k_p).max()
        raw_k  = 100 * (c - low_n) / (high_n - low_n).replace(0, np.nan)
        df["stoch_k"] = raw_k.rolling(self.stoch_d_p).mean()
        df["stoch_d"] = df["stoch_k"].rolling(self.stoch_d_p).mean()

        # ATR
        df["atr"] = self._atr(h, l, c, self.atr_period)

        # ADX (mới)
        df["adx"], df["plus_di"], df["minus_di"] = self._adx(h, l, c, self.adx_period)

        # Williams %R (mới)
        df["willr"] = self._williams_r(h, l, c, self.willr_period)

        # Volume ratio (mới) — dùng tick_volume nếu có
        if "tick_volume" in df.columns:
            vol = df["tick_volume"].astype(float)
        elif "volume" in df.columns:
            vol = df["volume"].astype(float)
        else:
            vol = pd.Series(np.ones(len(df)), index=df.index)

        vol_ma = vol.rolling(self.vol_ma_p).mean().replace(0, np.nan)
        df["vol_ratio"] = vol / vol_ma

        return df

    # ─── CHỈ BÁO TĨNH (STATIC METHODS) ──────────────────────────────────────

    @staticmethod
    def _rsi(close: pd.Series, period: int) -> pd.Series:
        delta = close.diff()
        gain  = delta.clip(lower=0)
        loss  = -delta.clip(upper=0)
        ag    = gain.ewm(alpha=1/period, min_periods=period, adjust=False).mean()
        al    = loss.ewm(alpha=1/period, min_periods=period, adjust=False).mean()
        rs    = ag / al.replace(0, np.finfo(float).eps)
        return 100 - 100 / (1 + rs)

    @staticmethod
    def _atr(h, l, c, period):
        prev_c = c.shift(1)
        tr = pd.concat([h - l, (h - prev_c).abs(), (l - prev_c).abs()], axis=1).max(axis=1)
        return tr.ewm(alpha=1/period, min_periods=period, adjust=False).mean()

    @staticmethod
    def _adx(h: pd.Series, l: pd.Series, c: pd.Series, period: int):
        """
        Tính ADX, +DI, -DI bằng phương pháp Wilder Smoothing.
        ADX > 25: xu hướng mạnh | ADX < 20: thị trường đi ngang
        +DI > -DI: xu hướng tăng | -DI > +DI: xu hướng giảm
        """
        prev_c = c.shift(1)
        tr = pd.concat([h - l, (h - prev_c).abs(), (l - prev_c).abs()], axis=1).max(axis=1)

        up   = h.diff()
        down = -l.diff()
        plus_dm  = pd.Series(np.where((up > down) & (up > 0),   up,   0.0), index=h.index)
        minus_dm = pd.Series(np.where((down > up) & (down > 0), down, 0.0), index=h.index)

        alpha = 1.0 / period
        atr_s     = tr.ewm(alpha=alpha, min_periods=period, adjust=False).mean()
        plus_di_s = 100 * plus_dm.ewm(alpha=alpha, min_periods=period, adjust=False).mean() \
                    / atr_s.replace(0, np.nan)
        minus_di_s= 100 * minus_dm.ewm(alpha=alpha, min_periods=period, adjust=False).mean() \
                    / atr_s.replace(0, np.nan)

        di_sum  = (plus_di_s + minus_di_s).replace(0, np.nan)
        dx      = 100 * (plus_di_s - minus_di_s).abs() / di_sum
        adx     = dx.ewm(alpha=alpha, min_periods=period, adjust=False).mean()

        return adx, plus_di_s, minus_di_s

    @staticmethod
    def _williams_r(h: pd.Series, l: pd.Series, c: pd.Series, period: int) -> pd.Series:
        """
        Williams %R: từ -100 đến 0.
        < -80: oversold (BUY signal) | > -20: overbought (SELL signal)
        """
        high_n   = h.rolling(period).max()
        low_n    = l.rolling(period).min()
        range_hl = (high_n - low_n).replace(0, np.nan)
        return -100 * (high_n - c) / range_hl

    # ─── PHÂN TÍCH TỪNG CHỈ BÁO ─────────────────────────────────────────────

    def _analyze_rsi(self, rsi: float, prev_rsi: float = 50.0) -> str:
        """
        RSI với momentum direction tại vùng biên 30-40 / 60-70.
        v3.2: Bắt đảo chiều sớm khi RSI 60-70 rơi nhanh (>= 5pts/nến).
          RSI 31 đang TĂNG → BUY (hồi phục từ oversold)
          RSI 31 đang GIẢM → SELL (rơi sâu hơn)
          RSI 65 rơi mạnh từ 70 → SELL (đảo chiều sớm)
        """
        if np.isnan(rsi):           return "NEUTRAL"
        if rsi <= self.rsi_os:      return "BUY"    # <=30 oversold
        if rsi >= self.rsi_ob:      return "SELL"   # >=70 overbought
        if 40 <= rsi <= 60:         return "NEUTRAL" # midrange
        if rsi > 60:
            # Vùng 60-70: bullish momentum
            # Nhưng nếu RSI đang rơi mạnh (≥5 pts) → đảo chiều sớm
            if not np.isnan(prev_rsi) and (prev_rsi - rsi) >= 5:
                return "SELL"   # Rơi nhanh từ overbought zone → sắp đảo chiều
            return "BUY"    # Bullish momentum bình thường
        # Vùng 30–40: dùng momentum để quyết định
        if not np.isnan(prev_rsi) and rsi > prev_rsi:
            return "BUY"    # RSI đang tăng, hồi phục từ oversold → BUY
        return "SELL"       # RSI đang giảm, tiếp tục bearish → SELL

    def _analyze_macd(self, hist: float, prev_hist: float,
                      macd_line: float, signal: float) -> str:
        """MACD: ưu tiên crossover, hướng histogram và vị trí so với 0."""
        if prev_hist <= 0 < hist:   return "BUY"
        if prev_hist >= 0 > hist:   return "SELL"
        if hist > 0 and macd_line > signal:  return "BUY"
        if hist < 0 and macd_line < signal:  return "SELL"
        if hist > 0 and macd_line > 0:       return "BUY"
        if hist < 0 and macd_line < 0:       return "SELL"
        return "NEUTRAL"

    def _analyze_ema(self, price: float, ef: float, es: float, et: float) -> str:
        """EMA alignment: perfect stacking hoặc giá nằm trên/dưới các EMA."""
        if price > ef > es > et:        return "BUY"
        if price < ef < es < et:        return "SELL"
        if price > ef and ef > es:      return "BUY"
        if price < ef and ef < es:      return "SELL"
        if price > es and ef > et:      return "BUY"
        if price < es and ef < et:      return "SELL"
        return "NEUTRAL"

    def _analyze_bb(self, price: float, upper: float, lower: float,
                    mid: float, pct_b: float) -> str:
        """
        Bollinger Bands: %B xác định vị trí giá trong dải.
        Fix v3.4: Vùng trung tính rộng 0.15-0.85 — tránh xung đột với tín hiệu trend.
        Trong uptrend, giá thường ở pct_b=0.50-0.80 → NEUTRAL (không phải SELL).
        Chỉ signal khi giá thực sự cực đoan (gần/ngoài band).
        """
        if np.isnan(pct_b):  return "NEUTRAL"
        if pct_b <= 0.05:    return "BUY"    # Dưới lower band — oversold cực độ
        elif pct_b >= 0.95:  return "SELL"   # Trên upper band — overbought cực độ
        elif pct_b <= 0.15:  return "BUY"    # Rất gần lower band — oversold mạnh
        elif pct_b >= 0.85:  return "SELL"   # Rất gần upper band — overbought mạnh
        return "NEUTRAL"                      # Vùng giữa (0.15-0.85): trung tính

    def _analyze_stoch(self, k: float, d: float, prev_k: float) -> str:
        """
        Stochastic: extreme zones + crossover + momentum.
        Fix v3.1: đối xứng hoàn toàn — K > D → BUY, K < D → SELL.
        """
        if np.isnan(k) or np.isnan(d):  return "NEUTRAL"
        # Extreme zones (ưu tiên cao nhất)
        if k < self.stoch_osell:        return "BUY"   # < 20 quá bán
        if k > self.stoch_obuy:         return "SELL"  # > 80 quá mua
        # Crossover tín hiệu mạnh
        if prev_k <= d and k > d:       return "BUY"
        if prev_k >= d and k < d:       return "SELL"
        # Momentum: K so với D (ĐỐI XỨNG — fix asymmetry cũ)
        if k > d:                       return "BUY"
        if k < d:                       return "SELL"
        return "NEUTRAL"

    def _analyze_adx(self, adx: float, plus_di: float, minus_di: float) -> str:
        """
        ADX: xác nhận sức mạnh xu hướng và hướng.
        - ADX >= 25: xu hướng đủ mạnh để theo
        - +DI > -DI: xu hướng tăng | -DI > +DI: xu hướng giảm
        """
        if np.isnan(adx) or np.isnan(plus_di) or np.isnan(minus_di):
            return "NEUTRAL"
        if adx >= self.adx_strong:
            return "BUY" if plus_di > minus_di else "SELL"
        # Dù ADX yếu, nếu DI chênh lệch lớn vẫn cho signal nhẹ
        di_diff = abs(plus_di - minus_di)
        if adx >= 20 and di_diff >= 10:
            return "BUY" if plus_di > minus_di else "SELL"
        return "NEUTRAL"

    def _analyze_willr(self, wr: float) -> str:
        """
        Williams %R: -100 đến 0.
        <= -80: oversold → BUY | >= -20: overbought → SELL
        Fix v3.5: Vùng -80 đến -20 = NEUTRAL. WillR ở giữa không đủ extreme
        để xác định hướng — chỉ tín hiệu khi thực sự oversold/overbought.
        """
        if np.isnan(wr):                return "NEUTRAL"
        if wr <= self.willr_os:         return "BUY"    # <= -80 (extreme oversold)
        elif wr >= self.willr_ob:       return "SELL"   # >= -20 (extreme overbought)
        return "NEUTRAL"                                 # -80 đến -20: không đủ extreme

    def _analyze_volume(self, vol_ratio: float) -> str:
        """Volume: phân loại khối lượng so với trung bình."""
        if np.isnan(vol_ratio) or vol_ratio <= 0:
            return "NORMAL"
        if vol_ratio >= 1.5:    return "HIGH"
        elif vol_ratio >= 0.8:  return "NORMAL"
        else:                   return "LOW"

    # ─── MARKET STRUCTURE ────────────────────────────────────────────────────

    def _analyze_market_structure(self, df: pd.DataFrame) -> str:
        """
        Phân tích cấu trúc thị trường:
        - HH + HL = BUY (xu hướng tăng)
        - LH + LL = SELL (xu hướng giảm)
        """
        lookback = min(self.ms_lookback, len(df) - self.ms_swing * 2 - 5)
        if lookback < 15:
            return "NEUTRAL"

        recent = df.iloc[-lookback:]
        n = self.ms_swing
        swing_highs = []
        swing_lows  = []

        for i in range(n, len(recent) - n):
            h_val = float(recent.iloc[i]["high"])
            l_val = float(recent.iloc[i]["low"])
            if all(h_val >= float(recent.iloc[i+j]["high"]) for j in range(-n, n+1) if j != 0):
                swing_highs.append(h_val)
            if all(l_val <= float(recent.iloc[i+j]["low"])  for j in range(-n, n+1) if j != 0):
                swing_lows.append(l_val)

        if len(swing_highs) >= 2 and len(swing_lows) >= 2:
            hh = swing_highs[-1] > swing_highs[-2]
            hl = swing_lows[-1]  > swing_lows[-2]
            lh = swing_highs[-1] < swing_highs[-2]
            ll = swing_lows[-1]  < swing_lows[-2]

            if hh and hl:   return "BUY"    # Higher High + Higher Low
            if lh and ll:   return "SELL"   # Lower High + Lower Low
            if hh and ll:   return "NEUTRAL"  # Mixed — thị trường đang xác nhận
            if lh and hl:   return "NEUTRAL"
        return "NEUTRAL"

    # ─── RSI DIVERGENCE ──────────────────────────────────────────────────────

    def _detect_rsi_divergence(self, df: pd.DataFrame) -> str:
        """
        Phát hiện phân kỳ RSI:
        - Bullish Divergence: giá tạo LL mới nhưng RSI tạo HL → BUY
        - Bearish Divergence: giá tạo HH mới nhưng RSI tạo LH → SELL
        """
        lookback = min(self.div_lookback, len(df))
        recent = df.iloc[-lookback:].dropna(subset=["rsi"])
        if len(recent) < 10:
            return "NEUTRAL"

        closes   = recent["close"].values
        rsi_vals = recent["rsi"].values

        # Chia đôi để so sánh
        mid = len(recent) // 2
        if mid < 3:
            return "NEUTRAL"

        price_first_min = closes[:mid].min()
        price_last_min  = closes[mid:].min()
        rsi_first_min   = rsi_vals[:mid].min()
        rsi_last_min    = rsi_vals[mid:].min()

        price_first_max = closes[:mid].max()
        price_last_max  = closes[mid:].max()
        rsi_first_max   = rsi_vals[:mid].max()
        rsi_last_max    = rsi_vals[mid:].max()

        # Bullish divergence (điều kiện chặt chẽ)
        if (price_last_min < price_first_min * 0.999 and
                rsi_last_min > rsi_first_min + 2 and
                rsi_last_min < 45):
            return "BUY"

        # Bearish divergence
        if (price_last_max > price_first_max * 1.001 and
                rsi_last_max < rsi_first_max - 2 and
                rsi_last_max > 55):
            return "SELL"

        return "NEUTRAL"

    # ─── BB SQUEEZE DETECTION ────────────────────────────────────────────────

    def _detect_bb_squeeze(self, df: pd.DataFrame) -> bool:
        """
        BB Squeeze: khi dải Bollinger thu hẹp đến < 50% mức trung bình 20 kỳ.
        Báo hiệu breakout sắp xảy ra — cần chú ý hướng đột phá.
        """
        bw = df["bb_width"].dropna()
        if len(bw) < 20:
            return False
        current_bw = float(bw.iloc[-1])
        avg_bw     = float(bw.rolling(20).mean().iloc[-1])
        if np.isnan(current_bw) or np.isnan(avg_bw) or avg_bw == 0:
            return False
        return current_bw < avg_bw * 0.5

    # ─── FIBONACCI RETRACEMENT ────────────────────────────────────────────────

    def _calc_fibonacci(self, df: pd.DataFrame) -> Tuple[float, float, float]:
        """
        Tính mức Fibonacci từ swing high/low gần nhất (100 nến).
        Trả về (fib_38.2%, fib_50%, fib_61.8%)
        """
        lookback = min(100, len(df))
        recent = df.iloc[-lookback:]
        swing_high = float(recent["high"].max())
        swing_low  = float(recent["low"].min())
        diff = swing_high - swing_low
        if diff == 0:
            p = float(df.iloc[-1]["close"])
            return p, p, p
        fib_382 = swing_high - 0.382 * diff
        fib_500 = swing_high - 0.500 * diff
        fib_618 = swing_high - 0.618 * diff
        return fib_382, fib_500, fib_618

    # ─── CANDLESTICK PATTERN DETECTION v3.0 (12 mẫu) ─────────────────────────

    def _detect_patterns(self, df: pd.DataFrame) -> Tuple[str, str]:
        """
        Phát hiện 12 mẫu nến hành động giá:
        Mạnh (12đ): Bullish/Bearish Engulfing, Morning/Evening Star,
                    Three White Soldiers, Three Black Crows
        Trung (8đ): Hammer, Shooting Star, Bullish/Bearish Harami,
                    Dark Cloud Cover, Piercing Pattern
        Yếu (4đ):  Doji, Tweezer Bottom/Top
        """
        if len(df) < 4:
            return "None", "NEUTRAL"

        c1 = df.iloc[-1]
        c2 = df.iloc[-2]
        c3 = df.iloc[-3]
        c4 = df.iloc[-4]

        o1, h1, l1, cl1 = float(c1["open"]), float(c1["high"]), float(c1["low"]), float(c1["close"])
        o2, h2, l2, cl2 = float(c2["open"]), float(c2["high"]), float(c2["low"]), float(c2["close"])
        o3, h3, l3, cl3 = float(c3["open"]), float(c3["high"]), float(c3["low"]), float(c3["close"])
        o4, h4, l4, cl4 = float(c4["open"]), float(c4["high"]), float(c4["low"]), float(c4["close"])

        body1 = abs(cl1 - o1)
        body2 = abs(cl2 - o2)
        body3 = abs(cl3 - o3)
        range1 = h1 - l1
        range2 = h2 - l2
        upper_wick1 = h1 - max(o1, cl1)
        lower_wick1 = min(o1, cl1) - l1

        atr = float(df.iloc[-1].get("atr", range1)) if "atr" in df.columns else range1

        # ─── STRONG PATTERNS (12 pts) ─────────────────────────────────────────

        # Three White Soldiers (3 nến xanh tăng dần)
        if (cl4 < o4 and                     # Nến 4: xu hướng giảm trước
                cl3 > o3 and cl2 > o2 and cl1 > o1 and   # 3 nến đều xanh
                cl1 > cl2 > cl3 and                        # Mỗi nến đóng cao hơn
                o1 > o2 > o3 and                           # Mỗi nến mở cao hơn
                body1 > atr * 0.3 and body2 > atr * 0.3 and body3 > atr * 0.3):  # Cả 3 thân đủ lớn
            return "Three White Soldiers", "BUY"

        # Three Black Crows (3 nến đỏ giảm dần)
        if (cl4 > o4 and                     # Nến 4: xu hướng tăng trước
                cl3 < o3 and cl2 < o2 and cl1 < o1 and   # 3 nến đều đỏ
                cl1 < cl2 < cl3 and                        # Mỗi nến đóng thấp hơn
                o1 < o2 < o3 and                           # Mỗi nến mở thấp hơn
                body1 > atr * 0.3 and body2 > atr * 0.3 and body3 > atr * 0.3):  # Cả 3 thân đủ lớn
            return "Three Black Crows", "SELL"

        # Bullish Engulfing
        if (cl2 < o2 and cl1 > o1 and
                o1 <= cl2 and cl1 >= o2):
            return "Bullish Engulfing", "BUY"

        # Bearish Engulfing
        if (cl2 > o2 and cl1 < o1 and
                o1 >= cl2 and cl1 <= o2):
            return "Bearish Engulfing", "SELL"

        # Morning Star (3 nến, đảo chiều tăng)
        if (cl3 < o3 and
                abs(cl2 - o2) < (h2 - l2) * 0.3 and
                cl1 > o1 and
                cl1 > (o3 + cl3) / 2):
            return "Morning Star", "BUY"

        # Evening Star (3 nến, đảo chiều giảm)
        if (cl3 > o3 and
                abs(cl2 - o2) < (h2 - l2) * 0.3 and
                cl1 < o1 and
                cl1 < (o3 + cl3) / 2):
            return "Evening Star", "SELL"

        # ─── MEDIUM PATTERNS (8 pts) ──────────────────────────────────────────

        # Hammer (Bullish Pin Bar)
        if (range1 > 0 and
                lower_wick1 >= 2 * body1 and
                upper_wick1 <= 0.3 * range1 and
                cl2 < o2):
            return "Hammer (Bullish Pin Bar)", "BUY"

        # Shooting Star (Bearish Pin Bar)
        if (range1 > 0 and
                upper_wick1 >= 2 * body1 and
                lower_wick1 <= 0.3 * range1 and
                cl2 > o2):
            return "Shooting Star (Bearish Pin Bar)", "SELL"

        # Bullish Harami (nến nhỏ xanh trong thân nến đỏ lớn)
        if (cl2 < o2 and body2 > atr * 0.5 and
                cl1 > o1 and
                o1 >= min(o2, cl2) and cl1 <= max(o2, cl2)):
            return "Bullish Harami", "BUY"

        # Bearish Harami (nến nhỏ đỏ trong thân nến xanh lớn)
        if (cl2 > o2 and body2 > atr * 0.5 and
                cl1 < o1 and
                o1 <= max(o2, cl2) and cl1 >= min(o2, cl2)):
            return "Bearish Harami", "SELL"

        # Dark Cloud Cover (đảo chiều giảm sau nến tăng mạnh)
        if (cl2 > o2 and body2 > atr * 0.4 and
                o1 > cl2 and
                cl1 < (o2 + cl2) / 2 and cl1 < o1):
            return "Dark Cloud Cover", "SELL"

        # Piercing Pattern (đảo chiều tăng sau nến giảm mạnh)
        if (cl2 < o2 and body2 > atr * 0.4 and
                o1 < cl2 and
                cl1 > (o2 + cl2) / 2 and cl1 > o1):
            return "Piercing Pattern", "BUY"

        # ─── WEAK PATTERNS (4 pts) ────────────────────────────────────────────

        # Tweezer Bottom (hai đáy tương đương → đảo chiều tăng)
        if (abs(l1 - l2) < atr * 0.1 and cl2 < o2 and cl1 > o1):
            return "Tweezer Bottom", "BUY"

        # Tweezer Top (hai đỉnh tương đương → đảo chiều giảm)
        if (abs(h1 - h2) < atr * 0.1 and cl2 > o2 and cl1 < o1):
            return "Tweezer Top", "SELL"

        # Doji — thân nến rất nhỏ = do dự, không có hướng rõ ràng
        # Fix: trả về NEUTRAL thay vì đoán hướng từ nến trước (không đáng tin cậy)
        if range1 > 0 and body1 <= 0.1 * range1:
            return "Doji", "NEUTRAL"

        return "None", "NEUTRAL"

    # ─── HỆ THỐNG TÍNH ĐIỂM v3.0 (0-100) ────────────────────────────────────

    def _calculate_score(self, rsi_sig, macd_sig, ema_sig, bb_sig, stoch_sig,
                         adx_sig, willr_sig, ms_sig, div_sig, vol_sig,
                         htf_sig, pattern_sig, pattern_name,
                         rsi_val, macd_hist, pct_b, stoch_k, willr_val, adx_val,
                         macd_crossover: bool = False):
        """
        Tính điểm BUY và SELL độc lập (0-100) v3.0.

        Thang điểm:
        RSI          : 12 điểm
        MACD         : 15 điểm
        EMA          : 15 điểm
        BB           : 10 điểm
        Stochastic   : 10 điểm
        ADX          : 10 điểm  [MỚI]
        Williams %R  : 8 điểm   [MỚI]
        Market Struct: 5 điểm   [MỚI]
        RSI Divergence: 5 điểm  [MỚI]
        HTF          : 10 điểm
        Pattern      : 12 điểm  (tăng từ 10)
        Volume       : 5 điểm   [MỚI - confirms leading direction]
                     ─────────────
        Tổng tối đa  : 117 → giới hạn về 100
        """
        buy_pts  = 0
        sell_pts = 0
        breakdown = {}

        # RSI (12 pts max)
        if rsi_sig == "BUY":
            pts = 12 if rsi_val <= self.rsi_os else 7
            buy_pts += pts; breakdown["RSI"] = f"BUY+{pts}"
        elif rsi_sig == "SELL":
            pts = 12 if rsi_val >= self.rsi_ob else 7
            sell_pts += pts; breakdown["RSI"] = f"SELL+{pts}"
        else:
            breakdown["RSI"] = "N"

        # MACD (15 pts max)
        # Crossover (đường cắt zero-line) = tín hiệu mạnh nhất → 15 pts
        # Momentum tiếp diễn (histogram cùng chiều, không cắt) → 10 pts
        if macd_sig == "BUY":
            pts = 15 if macd_crossover else 10
            tag = f"cross,h={macd_hist:+.4f}" if macd_crossover else f"h={macd_hist:+.4f}"
            buy_pts += pts; breakdown["MACD"] = f"BUY+{pts}({tag})"
        elif macd_sig == "SELL":
            pts = 15 if macd_crossover else 10
            tag = f"cross,h={macd_hist:+.4f}" if macd_crossover else f"h={macd_hist:+.4f}"
            sell_pts += pts; breakdown["MACD"] = f"SELL+{pts}({tag})"
        else:
            breakdown["MACD"] = f"N(h={macd_hist:+.4f})"

        # EMA (15 pts max)
        if ema_sig == "BUY":
            buy_pts += 15; breakdown["EMA"] = "BUY+15"
        elif ema_sig == "SELL":
            sell_pts += 15; breakdown["EMA"] = "SELL+15"
        else:
            breakdown["EMA"] = "N"

        # BB (10 pts max) — gradient theo khoảng cách tới band
        if bb_sig == "BUY":
            if pct_b <= 0.05:   pts = 10   # Dưới lower band — cực kỳ oversold
            elif pct_b <= 0.10: pts = 8    # Chạm lower band — oversold mạnh
            else:               pts = 6    # Gần lower band — nhẹ
            buy_pts += pts; breakdown["BB"] = f"BUY+{pts}(%B:{pct_b:.2f})"
        elif bb_sig == "SELL":
            if pct_b >= 0.95:   pts = 10   # Trên upper band — cực kỳ overbought
            elif pct_b >= 0.90: pts = 8    # Chạm upper band — overbought mạnh
            else:               pts = 6    # Gần upper band — nhẹ
            sell_pts += pts; breakdown["BB"] = f"SELL+{pts}(%B:{pct_b:.2f})"
        else:
            breakdown["BB"] = f"N(%B:{pct_b:.2f})"

        # Stochastic (10 pts max)
        if stoch_sig == "BUY":
            pts = 10 if stoch_k <= self.stoch_osell else 6
            buy_pts += pts; breakdown["Stoch"] = f"BUY+{pts}"
        elif stoch_sig == "SELL":
            pts = 10 if stoch_k >= self.stoch_obuy else 6
            sell_pts += pts; breakdown["Stoch"] = f"SELL+{pts}"
        else:
            breakdown["Stoch"] = "N"

        # ADX (10 pts max) [MỚI]
        if adx_sig == "BUY":
            pts = 10 if adx_val >= self.adx_very_str else 6
            buy_pts += pts; breakdown["ADX"] = f"BUY+{pts}(ADX:{adx_val:.0f})"
        elif adx_sig == "SELL":
            pts = 10 if adx_val >= self.adx_very_str else 6
            sell_pts += pts; breakdown["ADX"] = f"SELL+{pts}(ADX:{adx_val:.0f})"
        else:
            breakdown["ADX"] = f"N(ADX:{adx_val:.0f})"

        # Williams %R (8 pts max) [MỚI]
        # Fix v3.5: _analyze_willr() chỉ trả về BUY khi <=−80, SELL khi >=−20
        # → Luôn là extreme signal = 8 pts (dead branch 2pts đã xóa)
        if willr_sig == "BUY":
            buy_pts += 8; breakdown["WillR"] = "BUY+8"
        elif willr_sig == "SELL":
            sell_pts += 8; breakdown["WillR"] = "SELL+8"
        else:
            breakdown["WillR"] = "N"

        # Market Structure (5 pts max) [MỚI]
        if ms_sig == "BUY":
            buy_pts += 5; breakdown["MS"] = "BUY+5"
        elif ms_sig == "SELL":
            sell_pts += 5; breakdown["MS"] = "SELL+5"
        else:
            breakdown["MS"] = "N"

        # RSI Divergence (5 pts max) [MỚI]
        if div_sig == "BUY":
            buy_pts += 5; breakdown["Div"] = "BUY+5"
        elif div_sig == "SELL":
            sell_pts += 5; breakdown["Div"] = "SELL+5"
        else:
            breakdown["Div"] = "N"

        # HTF (10 pts max)
        # Fix v3.4: HTF NEUTRAL = không chặn = cộng nhẹ +3 cho hướng đang dẫn
        # Thay vì 0 pts (old) — tránh thiếu hụt 10 pts khi H1 đang sideways nhưng không oppose
        if htf_sig == "BUY":
            buy_pts += 10; breakdown["HTF"] = "BUY+10"
        elif htf_sig == "SELL":
            sell_pts += 10; breakdown["HTF"] = "SELL+10"
        else:
            # HTF trung tính: không chặn → thưởng nhẹ cho hướng đang dẫn
            if buy_pts > sell_pts:
                buy_pts += 3; breakdown["HTF"] = "N→BUY+3"
            elif sell_pts > buy_pts:
                sell_pts += 3; breakdown["HTF"] = "N→SELL+3"
            else:
                breakdown["HTF"] = "N"

        # Candlestick Pattern (12 pts max) — v3.0 thêm mẫu mạnh hơn
        strong_patterns = [
            "Bullish Engulfing", "Bearish Engulfing",
            "Morning Star", "Evening Star",
            "Three White Soldiers", "Three Black Crows",
        ]
        medium_patterns = [
            "Hammer (Bullish Pin Bar)", "Shooting Star (Bearish Pin Bar)",
            "Bullish Harami", "Bearish Harami",
            "Dark Cloud Cover", "Piercing Pattern",
        ]
        # Weak: Doji, Tweezer Bottom, Tweezer Top → 4 pts

        pattern_pts = 0
        if pattern_sig == "BUY":
            if pattern_name in strong_patterns:   pattern_pts = 12
            elif pattern_name in medium_patterns: pattern_pts = 8
            else:                                 pattern_pts = 4
            buy_pts += pattern_pts
            breakdown["Pat"] = f"BUY+{pattern_pts}({pattern_name[:10]})"
        elif pattern_sig == "SELL":
            if pattern_name in strong_patterns:   pattern_pts = 12
            elif pattern_name in medium_patterns: pattern_pts = 8
            else:                                 pattern_pts = 4
            sell_pts += pattern_pts
            breakdown["Pat"] = f"SELL+{pattern_pts}({pattern_name[:10]})"
        else:
            breakdown["Pat"] = "N"

        # Volume (5 pts max — confirms leading direction) [MỚI]
        if vol_sig == "HIGH":
            if buy_pts > sell_pts:
                buy_pts += 5;  breakdown["Vol"] = "HIGH→BUY+5"
            elif sell_pts > buy_pts:
                sell_pts += 5; breakdown["Vol"] = "HIGH→SELL+5"
            else:
                breakdown["Vol"] = "HIGH"
        elif vol_sig == "LOW":
            # Khối lượng thấp → giảm tin cậy nhẹ (fix v3.4: -3→-2 tránh cliff effect)
            # Cliff effect cũ: score=36 → -3 = 33 → dưới min_dir=35 → NEUTRAL dù 6 indicator khớp
            buy_pts  = max(0, buy_pts  - 2)
            sell_pts = max(0, sell_pts - 2)
            breakdown["Vol"] = "LOW-2"
        else:
            breakdown["Vol"] = "NORM"

        buy_pts  = min(100, buy_pts)
        sell_pts = min(100, sell_pts)

        return buy_pts, sell_pts, breakdown

    # ─── SUPPORT & RESISTANCE ─────────────────────────────────────────────────

    def _calc_sr(self, df: pd.DataFrame):
        """Tính Support và Resistance gần nhất từ swing high/low."""
        price = float(df.iloc[-1]["close"])
        n = self.sr_strength
        highs = []
        lows  = []

        for i in range(n, len(df) - n):
            h = float(df.iloc[i]["high"])
            l = float(df.iloc[i]["low"])
            if all(h >= float(df.iloc[i+j]["high"]) for j in range(-n, n+1) if j != 0):
                highs.append(h)
            if all(l <= float(df.iloc[i+j]["low"])  for j in range(-n, n+1) if j != 0):
                lows.append(l)

        supports    = [lv for lv in lows  if lv < price]
        resistances = [hv for hv in highs if hv > price]

        nearest_support    = max(supports)    if supports    else price * 0.99
        nearest_resistance = min(resistances) if resistances else price * 1.01

        return nearest_support, nearest_resistance

    # ─── SL/TP THÔNG MINH ─────────────────────────────────────────────────────

    def _sl_tp(self, price: float, direction: str, atr: float, df: pd.DataFrame):
        """
        SL/TP dựa trên ATR, điều chỉnh theo Support/Resistance gần nhất.
        Cap SL tối đa 2.5×ATR để tránh R:R quá xấu khi S/R quá xa.
        """
        support, resistance = self._calc_sr(df)
        sl_dist  = atr * self.atr_sl_mult   # Base: 1.5 × ATR
        tp_dist  = atr * self.atr_tp_mult   # Base: 1.5 × ATR → R:R = 1.0 (TP gần hơn, hit rate cao)
        max_sl   = atr * 2.5                # Giới hạn: không vượt quá 2.5 × ATR

        if direction == "BUY":
            sl = price - sl_dist
            # Đẩy SL xuống dưới support nếu support cao hơn SL hiện tại
            if sl > support:
                sl = min(sl, support - 0.2 * atr)
            # Giới hạn SL không xa quá 2.5 × ATR (tránh R:R xấu)
            sl = max(sl, price - max_sl)

            tp = price + tp_dist
            if tp > resistance:
                adjusted_tp = resistance - 0.1 * atr
                if (adjusted_tp - price) >= max(atr, (price - sl) * 0.8):
                    tp = adjusted_tp

        elif direction == "SELL":
            sl = price + sl_dist
            # Đẩy SL lên trên resistance nếu resistance thấp hơn SL hiện tại
            if sl < resistance:
                sl = max(sl, resistance + 0.2 * atr)
            # Giới hạn SL không xa quá 2.5 × ATR
            sl = min(sl, price + max_sl)

            tp = price - tp_dist
            if tp < support:
                adjusted_tp = support + 0.1 * atr
                if (price - adjusted_tp) >= max(atr, (sl - price) * 0.8):
                    tp = adjusted_tp
        else:
            sl = price - sl_dist
            tp = price + tp_dist

        return sl, tp

    # ─── TÓM TẮT ─────────────────────────────────────────────────────────────

    def _build_summary(self, rsi_sig, macd_sig, ema_sig, bb_sig, stoch_sig,
                       adx_sig, willr_sig, ms_sig, div_sig, vol_sig,
                       htf_sig, pattern, last, breakdown, bb_squeeze) -> str:
        parts = []
        if rsi_sig != "NEUTRAL":
            parts.append(f"RSI={float(last['rsi']):.1f}({rsi_sig})")
        if macd_sig != "NEUTRAL":
            parts.append(f"MACD({macd_sig})")
        if ema_sig != "NEUTRAL":
            parts.append(f"EMA({ema_sig})")
        if bb_sig != "NEUTRAL":
            parts.append(f"BB%b={float(last['bb_pct_b']):.2f}({bb_sig})")
        if stoch_sig != "NEUTRAL":
            parts.append(f"Stoch={float(last['stoch_k']):.1f}({stoch_sig})")
        if adx_sig != "NEUTRAL":
            parts.append(f"ADX={float(last.get('adx', 0)):.1f}({adx_sig})")
        if willr_sig != "NEUTRAL":
            parts.append(f"WillR={float(last.get('willr', -50)):.1f}({willr_sig})")
        if ms_sig != "NEUTRAL":
            parts.append(f"MS({ms_sig})")
        if div_sig != "NEUTRAL":
            parts.append(f"Div({div_sig})")
        if htf_sig != "NEUTRAL":
            parts.append(f"HTF-{TIMEFRAME_HTF}({htf_sig})")
        if vol_sig == "HIGH":
            parts.append("Vol=HIGH")
        if pattern != "None":
            parts.append(f"Pat={pattern}")
        if bb_squeeze:
            parts.append("BB-SQUEEZE!")

        return " | ".join(parts) if parts else "Không có tín hiệu rõ ràng"

    # ─── RANGE TRADING ANALYSIS ───────────────────────────────────────────────

    @staticmethod
    def _cluster_swing_levels(levels: list, tol_abs: float, prefer: str = "high"):
        """
        Group swing levels within tol_abs (absolute price) tolerance.
        prefer='high' → chọn cluster có average cao nhất (resistance).
        prefer='low'  → chọn cluster có average thấp nhất (support).
        Ưu tiên cluster >= 2 touches (S/R được test nhiều lần = mạnh hơn).
        Trả về (level: float, touch_count: int).
        v5.27: Thay thế max/min đơn giản bằng density-based level selection.
        """
        if not levels:
            return None, 0
        clusters: list = []
        for lvl in sorted(levels):
            placed = False
            for cluster in clusters:
                if abs(lvl - cluster[0]) <= tol_abs:
                    cluster.append(lvl)
                    placed = True
                    break
            if not placed:
                clusters.append([lvl])

        # Ưu tiên cluster có >= 2 touches (level được test nhiều lần = hỗ trợ/kháng cự mạnh)
        strong = [c for c in clusters if len(c) >= 2]
        pool = strong if strong else clusters

        if prefer == "high":
            best = max(pool, key=lambda c: sum(c) / len(c))
        else:
            best = min(pool, key=lambda c: sum(c) / len(c))

        return float(sum(best) / len(best)), len(best)

    def analyze_sideways_range(self) -> Optional[RangeAnalysis]:
        """
        Phân tích thị trường sideway để tìm cơ hội range trading.
        Trả về RangeAnalysis nếu ADX < threshold, None nếu không đủ dữ liệu.
        """
        cfg = RANGE_CONFIG
        if not cfg.get("enabled", True):
            return None

        lookback = cfg.get("lookback_candles", 50)
        # Lấy thêm 20 nến để tính ATR/ADX chính xác
        df = self._get_candles(TIMEFRAME, lookback + 20)
        if df is None or len(df) < lookback:
            self.logger.warning("analyze_sideways_range: Không đủ dữ liệu nến")
            return None

        df = self._calc_all(df)
        last = df.iloc[-1]

        adx_val = float(last.get("adx", 0))
        atr_val = float(last.get("atr", 0))
        current_price = float(last["close"])

        if atr_val <= 0:
            return None

        # ── Phát hiện swing high / swing low từ lookback_candles nến ─────────
        recent = df.iloc[-(lookback):]
        highs = recent["high"].values
        lows = recent["low"].values

        # Swing high: nến có high cao nhất trong cửa sổ 5 nến mỗi bên
        swing_highs = []
        swing_lows = []
        window = 5
        for i in range(window, len(highs) - window):
            if highs[i] == max(highs[i - window: i + window + 1]):
                swing_highs.append(highs[i])
            if lows[i] == min(lows[i - window: i + window + 1]):
                swing_lows.append(lows[i])

        # Yêu cầu tối thiểu min_swing_touches điểm để xác nhận range hợp lệ
        min_touches = cfg.get("min_swing_touches", 2)
        if len(swing_highs) < min_touches or len(swing_lows) < min_touches:
            self.logger.info(
                f"   [Range] Không đủ swing points (H:{len(swing_highs)}/L:{len(swing_lows)} < {min_touches}) — bỏ qua range"
            )
            return None

        # Lấy S/R — v5.27: Density clustering thay vì max/min đơn giản
        # Tìm cluster swing level được test nhiều lần nhất (S/R mạnh hơn khi nhiều touches)
        # Root cause v5.19: max/min lấy extreme point 1 lần touch → kém chính xác
        # Cluster tolerance = 0.4×ATR (gộp swings gần nhau, đủ cho cả XAUUSD/USDJPY)
        cluster_tol = atr_val * 0.4
        resistance, touch_r = self._cluster_swing_levels(swing_highs, cluster_tol, prefer="high")
        support,    touch_s = self._cluster_swing_levels(swing_lows,  cluster_tol, prefer="low")
        if resistance is None or support is None:
            return None

        if resistance <= support:
            return None

        range_width = resistance - support
        range_width_atr = range_width / atr_val

        # ── Kiểm tra range có hợp lệ không (không quá hẹp, không quá rộng) ──
        min_w = cfg.get("min_width_atr", 1.5)
        max_w = cfg.get("max_width_atr", 8.0)
        if range_width_atr < min_w or range_width_atr > max_w:
            self.logger.info(
                f"   [Range] Width={range_width_atr:.2f}×ATR ngoài [{min_w},{max_w}] "
                f"(S={support:.5f} R={resistance:.5f} ATR={atr_val:.5f}) — bỏ qua"
            )
            return None

        # ── Xác định giá đang ở đâu trong range ─────────────────────────────
        proximity_pct = cfg.get("proximity_pct", 0.25)
        proximity_abs = range_width * proximity_pct

        # v5.19: Thêm upper/lower bound — price phải AT hoặc BELOW resistance (không SELL khi đã trên R)
        # Root cause: entry 159.302 > resistance 159.288 → SELL vào breakout → SL -$1.76 (0 phút!)
        price_near_support    = (support <= current_price <= support + proximity_abs)
        price_near_resistance = (resistance - proximity_abs <= current_price <= resistance)

        # ── Kiểm tra recent breakout: nếu close gần đây đã vượt S/R → breakout ──
        # Phát hiện sớm: 2+ nến đóng trên resistance → không còn ranging tại mức này
        recent5_closes = recent["close"].values[-5:]
        closes_above_r = sum(1 for c in recent5_closes if c > resistance)
        closes_below_s = sum(1 for c in recent5_closes if c < support)

        # ── Oscillator confirmation (không BUY khi đang overbought ở support) ─
        rsi_val = float(last.get("rsi", 50))
        stoch_k = float(last.get("stoch_k", 50))

        stoch_buy_max  = cfg.get("stoch_buy_max", 50)
        stoch_sell_min = cfg.get("stoch_sell_min", 50)
        rsi_buy_max    = cfg.get("rsi_buy_max", 55)
        rsi_sell_min   = cfg.get("rsi_sell_min", 45)

        osc_confirms_buy  = (stoch_k <= stoch_buy_max)  and (rsi_val <= rsi_buy_max)
        osc_confirms_sell = (stoch_k >= stoch_sell_min) and (rsi_val >= rsi_sell_min)

        # ── DI direction check — không SELL khi +DI >> -DI (bullish momentum) ─
        # Root cause: +DI=28.8 >> -DI=16.2 khi entry SELL → giá breakout → SL hit
        plus_di  = float(last.get("plus_di",  0))
        minus_di = float(last.get("minus_di", 0))
        di_threshold = 1.1  # +DI > 1.1×(-DI) = bullish momentum, không SELL (tightened from 1.3 — v5.20)
        di_ok_for_sell = not (plus_di > minus_di * di_threshold)
        di_ok_for_buy  = not (minus_di > plus_di * di_threshold)

        # ── Candle direction confirmation (1 trong 2 nến cuối phải confirm) ──
        # Không SELL tại resistance nếu nến đang bullish (giá đang tăng)
        if len(df) >= 2:
            prev_row = df.iloc[-2]
            last_candle_bearish = float(last["close"]) < float(last["open"])
            prev_candle_bearish = float(prev_row["close"]) < float(prev_row["open"])
            last_candle_bullish = float(last["close"]) > float(last["open"])
            prev_candle_bullish = float(prev_row["close"]) > float(prev_row["open"])
            candle_confirms_sell = last_candle_bearish or prev_candle_bearish
            candle_confirms_buy  = last_candle_bullish or prev_candle_bullish
        else:
            candle_confirms_sell = True
            candle_confirms_buy  = True

        near_support    = price_near_support    and osc_confirms_buy  and di_ok_for_buy  and candle_confirms_buy
        near_resistance = price_near_resistance and osc_confirms_sell and di_ok_for_sell and candle_confirms_sell

        # ── H1 trend filter — không SELL range khi H1 bullish, không BUY range khi H1 bearish ──
        # Root cause v5.20: USDJPY H1=BUY uptrend liên tục → 3 range SELL losses liên tiếp
        # Mỗi "resistance" chỉ là đỉnh tạm thời trong uptrend — giá tiếp tục tăng cao hơn
        htf_ema_fast = htf_ema_slow = 0.0
        try:
            htf_df = self._get_candles(TIMEFRAME_HTF, 40)
            if htf_df is not None and len(htf_df) >= 30:
                htf_df = self._calc_all(htf_df)
                htf_last = htf_df.iloc[-1]
                htf_ema_fast = float(htf_last.get("ema_fast", 0) or 0)
                htf_ema_slow = float(htf_last.get("ema_slow", 0) or 0)
        except Exception:
            pass
        if htf_ema_fast > 0 and htf_ema_slow > 0:
            if near_resistance and htf_ema_fast > htf_ema_slow:
                near_resistance = False
                self.logger.info(
                    f"   [Range] SELL chặn: H1 EMA bullish "
                    f"(ema_fast={htf_ema_fast:.5f} > ema_slow={htf_ema_slow:.5f})"
                )
            if near_support and htf_ema_fast < htf_ema_slow:
                near_support = False
                self.logger.info(
                    f"   [Range] BUY chặn: H1 EMA bearish "
                    f"(ema_fast={htf_ema_fast:.5f} < ema_slow={htf_ema_slow:.5f})"
                )

        if price_near_support and not osc_confirms_buy:
            self.logger.info(
                f"   [Range] Gần support nhưng osc overbought "
                f"(Stoch={stoch_k:.1f}>{stoch_buy_max} or RSI={rsi_val:.1f}>{rsi_buy_max}) → BUY chặn"
            )
        if price_near_resistance and not osc_confirms_sell:
            self.logger.info(
                f"   [Range] Gần resistance nhưng osc oversold "
                f"(Stoch={stoch_k:.1f}<{stoch_sell_min} or RSI={rsi_val:.1f}<{rsi_sell_min}) → SELL chặn"
            )
        if price_near_support and osc_confirms_buy and not di_ok_for_buy:
            self.logger.info(
                f"   [Range] Gần support nhưng -DI momentum bearish "
                f"(-DI={minus_di:.1f} > +DI={plus_di:.1f}×{di_threshold}) → BUY chặn"
            )
        if price_near_resistance and osc_confirms_sell and not di_ok_for_sell:
            self.logger.info(
                f"   [Range] Gần resistance nhưng +DI momentum bullish "
                f"(+DI={plus_di:.1f} > -DI={minus_di:.1f}×{di_threshold}) → SELL chặn"
            )
        if price_near_resistance and osc_confirms_sell and di_ok_for_sell and not candle_confirms_sell:
            self.logger.info(
                f"   [Range] Gần resistance nhưng 2 nến cuối đều bullish → SELL chặn"
            )
        if price_near_support and osc_confirms_buy and di_ok_for_buy and not candle_confirms_buy:
            self.logger.info(
                f"   [Range] Gần support nhưng 2 nến cuối đều bearish → BUY chặn"
            )

        # ── Phát hiện breakout risk ─────────────────────────────────────────
        breakout_risk = False
        breakout_reason = ""

        # 1) Volume spike: vol_ratio ≥ breakout_vol_mult × 1
        vol_ratio = float(last.get("vol_ratio", 1.0))
        vol_mult = cfg.get("breakout_vol_mult", 1.8)
        if vol_ratio >= vol_mult:
            breakout_risk = True
            breakout_reason = f"Vol spike {vol_ratio:.2f}×avg"

        # 2) ADX rising rapidly (>= 5 pts trong 5 nến)
        if len(df) >= 6:
            adx_5ago = float(df.iloc[-6].get("adx", adx_val))
            adx_rise = adx_val - adx_5ago
            adx_rising_thresh = cfg.get("breakout_adx_rising", 5.0)
            if adx_rise >= adx_rising_thresh:
                breakout_risk = True
                breakout_reason = (breakout_reason + f" | " if breakout_reason else "") + \
                                  f"ADX tăng +{adx_rise:.1f} pts/5 nến"

        # 3) Giá đã thoát khỏi range (current price)
        if current_price > resistance or current_price < support:
            # v5.19: Hạ từ resistance+0.3×ATR → resistance. Giá TRÊN resistance = breakout
            # Root cause: entry 159.302 > resistance 159.288 (0.014 trên) → không bị detect
            # vì threshold 159.288+0.3×0.066=159.308, còn 159.302 < 159.308 → pass wrongly
            breakout_risk = True
            breakout_reason = (breakout_reason + " | " if breakout_reason else "") + "Giá thoát range"

        # 4) Recent closes vượt resistance/support (early breakout detection)
        # v5.19: Nếu 2+ nến đóng cửa TRÊN resistance → không còn ranging tại mức này
        if closes_above_r >= 2:
            breakout_risk = True
            breakout_reason = (breakout_reason + " | " if breakout_reason else "") + \
                              f"{closes_above_r}/5 nến đóng trên R"
        if closes_below_s >= 2:
            breakout_risk = True
            breakout_reason = (breakout_reason + " | " if breakout_reason else "") + \
                              f"{closes_below_s}/5 nến đóng dưới S"

        # ── ADX delta: trend tăng tốc hay giảm tốc? ─────────────────────────
        # Dùng cho breakout detection: ADX rising = breakout có momentum
        adx_delta = 0.0
        if len(df) >= 6:
            adx_delta = adx_val - float(df.iloc[-6].get("adx", adx_val))

        # ── Tính TP / SL ──────────────────────────────────────────────────────
        tp_pct = cfg.get("tp_pct", 0.45)
        sl_atr_mult = cfg.get("sl_atr_mult", 0.8)

        tp_buy = support + range_width * tp_pct          # BUY TP = support + 45% range
        sl_buy = support - atr_val * sl_atr_mult          # BUY SL = support - 0.8×ATR
        tp_sell = resistance - range_width * tp_pct       # SELL TP = resistance - 45% range
        sl_sell = resistance + atr_val * sl_atr_mult      # SELL SL = resistance + 0.8×ATR

        is_ranging = adx_val < cfg.get("adx_threshold", 20)

        self.logger.info(
            f"RangeAnalysis: ADX={adx_val:.1f}({'ranging' if is_ranging else 'trending'}) Δ{adx_delta:+.1f} "
            f"+DI={plus_di:.1f}/-DI={minus_di:.1f} "
            f"S={support:.5f}({touch_s}T) R={resistance:.5f}({touch_r}T) W={range_width_atr:.1f}×ATR "
            f"RSI={rsi_val:.1f} Stoch={stoch_k:.1f} "
            f"Near={'S✓' if near_support else 'S✗' if price_near_support else 'R✓' if near_resistance else 'R✗' if price_near_resistance else 'mid'} "
            f"Breakout={'YES:'+breakout_reason if breakout_risk else 'NO'}"
        )

        return RangeAnalysis(
            is_ranging=is_ranging,
            adx_value=adx_val,
            support=support,
            resistance=resistance,
            range_width=range_width,
            range_width_atr=range_width_atr,
            near_support=near_support,
            near_resistance=near_resistance,
            breakout_risk=breakout_risk,
            breakout_reason=breakout_reason,
            current_price=current_price,
            atr_value=atr_val,
            tp_buy=tp_buy,
            tp_sell=tp_sell,
            sl_buy=sl_buy,
            sl_sell=sl_sell,
            closes_above_r=closes_above_r,
            closes_below_s=closes_below_s,
            vol_ratio=vol_ratio,
            plus_di=plus_di,
            minus_di=minus_di,
            touch_count_r=touch_r,
            touch_count_s=touch_s,
            adx_delta=adx_delta,
        )
