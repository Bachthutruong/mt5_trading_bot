"""
╔══════════════════════════════════════════════════════════════╗
║    MODULE: TECHNICAL ANALYZER v2.0 - Phân tích kỹ thuật     ║
╚══════════════════════════════════════════════════════════════╝

Chỉ báo sử dụng (5 chỉ báo — cần ≥ 3 đồng thuận):
  1. RSI(14)          — Overbought/Oversold
  2. MACD(12,26,9)    — Momentum + Crossover
  3. EMA(21/50/200)   — Xu hướng 3 tầng
  4. Bollinger Bands  — Squeeze + Breakout
  5. Stochastic(14,3) — Momentum confirmation

Bổ sung nâng cao:
  - Higher Time Frame (HTF) confirmation: H4 cùng hướng với H1
  - Support & Resistance động từ swing high/low
  - Candlestick pattern detection: Engulfing, Pin Bar, Doji
  - Market Structure: Higher High/Lower Low
  - Score tổng hợp (0-100) thay vì chỉ đếm số xác nhận
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from typing import Optional, List
from logger import setup_logger
from config import SYMBOL, TIMEFRAME, TIMEFRAME_HTF, INDICATOR_CONFIG, RISK_CONFIG, SIGNAL_CONFIG

try:
    import MetaTrader5 as mt5
except ImportError:
    mt5 = None


@dataclass
class TechnicalSignal:
    """Kết quả phân tích kỹ thuật toàn diện."""
    direction: str              # "BUY", "SELL", "NEUTRAL"
    confirmations: int          # Số chỉ báo đồng thuận (0-5)
    total_score: int            # Điểm tổng hợp (0-100)

    # Tín hiệu từng chỉ báo
    rsi_signal: str
    macd_signal: str
    ema_signal: str
    bb_signal: str
    stoch_signal: str
    htf_signal: str             # Higher Time Frame (H4)
    pattern_signal: str         # Candlestick pattern

    # Giá trị cụ thể
    rsi_value: float
    macd_histogram: float
    ema_fast: float
    ema_slow: float
    bb_upper: float
    bb_lower: float
    bb_pct_b: float             # %B: vị trí giá trong dải BB (0-1)
    stoch_k: float
    stoch_d: float
    atr_value: float
    current_price: float

    # SL/TP đề xuất
    sl_price: float
    tp_price: float

    # Support & Resistance
    nearest_support: float
    nearest_resistance: float

    # Candlestick pattern
    pattern_name: str           # Tên mẫu nến phát hiện được

    # Tóm tắt
    summary: str


class TechnicalAnalyzer:
    """
    Phân tích kỹ thuật đa chỉ báo + đa khung thời gian.
    Tính điểm tổng hợp 0-100 để quyết định vào lệnh.
    """

    TF_MAP = {
        "M1": 1, "M5": 5, "M15": 15, "M30": 30,
        "H1": 60, "H4": 240, "D1": 1440, "W1": 10080, "MN1": 43200,
    }

    def __init__(self):
        self.logger = setup_logger("TechnicalAnalyzer")
        self.symbol = SYMBOL

        # Chỉ báo
        cfg = INDICATOR_CONFIG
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

        # Rủi ro
        self.atr_sl_mult  = RISK_CONFIG["atr_sl_multiplier"]
        self.atr_tp_mult  = RISK_CONFIG["atr_tp_multiplier"]

        # HTF
        self.require_htf  = SIGNAL_CONFIG.get("require_htf_confirmation", True)

        self.logger.info(f"TechnicalAnalyzer v2.0 | {SYMBOL} | Entry: {TIMEFRAME} | HTF: {TIMEFRAME_HTF}")

    # ─── PHƯƠNG THỨC CHÍNH ────────────────────────────────────────────────────

    def analyze(self) -> Optional[TechnicalSignal]:
        """Phân tích kỹ thuật đầy đủ — trả về TechnicalSignal."""
        # Lấy dữ liệu nến khung entry
        df = self._get_candles(TIMEFRAME, self.candle_count)
        if df is None or len(df) < max(self.ema_trend_p, self.macd_slow) + 50:
            self.logger.error("Không đủ dữ liệu nến cho khung Entry.")
            return None

        # Lấy dữ liệu nến HTF (Higher Time Frame)
        df_htf = self._get_candles(TIMEFRAME_HTF, self.candle_htf)

        # Tính toán tất cả chỉ báo
        df = self._calc_all(df)
        last = df.iloc[-1]
        prev = df.iloc[-2]
        current_price = float(last["close"])

        # ── Phân tích từng chỉ báo ───────────────────────────────────────────
        rsi_sig    = self._analyze_rsi(float(last["rsi"]))
        macd_sig   = self._analyze_macd(float(last["macd_hist"]), float(prev["macd_hist"]),
                                        float(last["macd_line"]), float(last["signal_line"]))
        ema_sig    = self._analyze_ema(current_price, float(last["ema_fast"]),
                                       float(last["ema_slow"]), float(last["ema_trend"]))
        bb_sig     = self._analyze_bb(current_price, float(last["bb_upper"]),
                                      float(last["bb_lower"]), float(last["bb_mid"]),
                                      float(last["bb_pct_b"]))
        stoch_sig  = self._analyze_stoch(float(last["stoch_k"]), float(last["stoch_d"]),
                                         float(prev["stoch_k"]))

        # Higher Time Frame signal
        htf_sig = "NEUTRAL"
        if df_htf is not None and len(df_htf) > self.ema_trend_p + 10:
            df_htf = self._calc_all(df_htf)
            lh = df_htf.iloc[-1]
            htf_sig = self._analyze_ema(float(lh["close"]), float(lh["ema_fast"]),
                                         float(lh["ema_slow"]), float(lh["ema_trend"]))

        # Candlestick pattern
        pattern_name, pattern_sig = self._detect_patterns(df)

        # ── Tính điểm tổng hợp ──────────────────────────────────────────────
        buy_score, sell_score, breakdown = self._calculate_score(
            rsi_sig, macd_sig, ema_sig, bb_sig, stoch_sig, htf_sig, pattern_sig,
            float(last["rsi"]), float(last["macd_hist"]), float(last["bb_pct_b"])
        )

        # Xác định hướng
        min_score = SIGNAL_CONFIG.get("min_total_score", 60)
        if buy_score >= min_score and buy_score > sell_score:
            direction = "BUY"
            total_score = buy_score
        elif sell_score >= min_score and sell_score > buy_score:
            direction = "SELL"
            total_score = sell_score
        else:
            direction = "NEUTRAL"
            total_score = max(buy_score, sell_score)

        # Đếm confirmations
        sigs = [rsi_sig, macd_sig, ema_sig, bb_sig, stoch_sig]
        confirmations = sigs.count(direction) if direction != "NEUTRAL" else 0

        # ATR, SL, TP
        atr = float(last["atr"])
        sl_price, tp_price = self._sl_tp(current_price, direction, atr, df)

        # Support & Resistance
        support, resistance = self._calc_sr(df)

        # Summary
        summary = self._build_summary(rsi_sig, macd_sig, ema_sig, bb_sig, stoch_sig,
                                      htf_sig, pattern_name, last, breakdown)

        result = TechnicalSignal(
            direction=direction,
            confirmations=confirmations,
            total_score=total_score,
            rsi_signal=rsi_sig, macd_signal=macd_sig, ema_signal=ema_sig,
            bb_signal=bb_sig, stoch_signal=stoch_sig,
            htf_signal=htf_sig, pattern_signal=pattern_sig,
            rsi_value=round(float(last["rsi"]), 2),
            macd_histogram=round(float(last["macd_hist"]), 5),
            ema_fast=round(float(last["ema_fast"]), 2),
            ema_slow=round(float(last["ema_slow"]), 2),
            bb_upper=round(float(last["bb_upper"]), 2),
            bb_lower=round(float(last["bb_lower"]), 2),
            bb_pct_b=round(float(last["bb_pct_b"]), 3),
            stoch_k=round(float(last["stoch_k"]), 2),
            stoch_d=round(float(last["stoch_d"]), 2),
            atr_value=round(atr, 2),
            current_price=round(current_price, 2),
            sl_price=round(sl_price, 2),
            tp_price=round(tp_price, 2),
            nearest_support=round(support, 2),
            nearest_resistance=round(resistance, 2),
            pattern_name=pattern_name,
            summary=summary
        )

        self.logger.info(
            f"Kỹ thuật: {direction} | Score: {total_score}/100 | Conf: {confirmations}/5 | "
            f"RSI={result.rsi_value} | MACD={result.macd_histogram:+.5f} | "
            f"%B={result.bb_pct_b:.2f} | Stoch={result.stoch_k:.1f} | "
            f"HTF={htf_sig} | Pattern={pattern_name}"
        )
        return result

    # ─── LẤY DỮ LIỆU NẾN ────────────────────────────────────────────────────

    def _get_candles(self, tf_str: str, count: int) -> Optional[pd.DataFrame]:
        if mt5 is None:
            self.logger.error("MetaTrader5 chưa được cài đặt (chạy trên Windows).")
            return None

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
        """Tính tất cả chỉ báo vào DataFrame."""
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
        # %B: (price - lower) / (upper - lower)  → 0 = lower, 1 = upper
        band_width     = df["bb_upper"] - df["bb_lower"]
        df["bb_pct_b"] = (c - df["bb_lower"]) / band_width.replace(0, np.nan)
        df["bb_width"] = band_width / bb_mid   # Bandwidth (đo squeez)

        # Stochastic (Full)
        low_n  = l.rolling(self.stoch_k_p).min()
        high_n = h.rolling(self.stoch_k_p).max()
        raw_k  = 100 * (c - low_n) / (high_n - low_n).replace(0, np.nan)
        df["stoch_k"] = raw_k.rolling(self.stoch_d_p).mean()  # Smooth K
        df["stoch_d"] = df["stoch_k"].rolling(self.stoch_d_p).mean()  # Signal D

        # ATR
        df["atr"] = self._atr(h, l, c, self.atr_period)

        return df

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

    # ─── PHÂN TÍCH TỪNG CHỈ BÁO ─────────────────────────────────────────────

    def _analyze_rsi(self, rsi: float) -> str:
        """RSI: quá bán → BUY, quá mua → SELL, momentum theo 50."""
        if rsi <= self.rsi_os:       return "BUY"
        elif rsi >= self.rsi_ob:     return "SELL"
        elif 45 <= rsi <= 65:        return "NEUTRAL"
        elif rsi > 50:               return "BUY"
        else:                        return "SELL"

    def _analyze_macd(self, hist: float, prev_hist: float,
                      macd_line: float, signal: float) -> str:
        """MACD: ưu tiên crossover, sau đó theo histogram."""
        # Crossover (mạnh nhất)
        if prev_hist <= 0 < hist:   return "BUY"
        if prev_hist >= 0 > hist:   return "SELL"
        # Hướng histogram
        if hist > 0 and macd_line > signal:  return "BUY"
        if hist < 0 and macd_line < signal:  return "SELL"
        return "NEUTRAL"

    def _analyze_ema(self, price: float, ef: float, es: float, et: float) -> str:
        """EMA alignment: perfect stacking = mạnh nhất."""
        if price > ef > es > et:        return "BUY"   # Perfect bullish
        if price < ef < es < et:        return "SELL"  # Perfect bearish
        if price > ef and ef > es:      return "BUY"   # Bullish partial
        if price < ef and ef < es:      return "SELL"  # Bearish partial
        return "NEUTRAL"

    def _analyze_bb(self, price: float, upper: float, lower: float,
                    mid: float, pct_b: float) -> str:
        """
        Bollinger Bands:
        - Giá chạm/vượt Upper Band: quá mua → SELL
        - Giá chạm/vượt Lower Band: quá bán → BUY
        - Giá ở giữa: theo hướng so với Mid (BB[20])
        """
        if pct_b <= 0.05:                return "BUY"   # Dưới lower band
        elif pct_b >= 0.95:              return "SELL"  # Trên upper band
        elif pct_b < 0.35 and price > mid:  return "BUY"
        elif pct_b > 0.65 and price < mid:  return "SELL"
        elif price < mid:                return "SELL"
        elif price > mid:                return "BUY"
        return "NEUTRAL"

    def _analyze_stoch(self, k: float, d: float, prev_k: float) -> str:
        """Stochastic: quá bán → BUY, quá mua → SELL, + crossover."""
        # Crossover trong vùng extreme
        if prev_k <= self.stoch_osell and k > d:    return "BUY"
        if prev_k >= self.stoch_obuy  and k < d:    return "SELL"
        if k < self.stoch_osell:                    return "BUY"
        if k > self.stoch_obuy:                     return "SELL"
        if k > d and k < 50:                        return "BUY"
        if k < d and k > 50:                        return "SELL"
        return "NEUTRAL"

    # ─── CANDLESTICK PATTERN DETECTION ─────────────────────────────────────

    def _detect_patterns(self, df: pd.DataFrame):
        """
        Phát hiện mẫu nến hành động giá (Price Action) phổ biến:
        - Bullish/Bearish Engulfing
        - Hammer / Shooting Star (Pin Bar)
        - Doji (do dự / đảo chiều)
        - Morning Star / Evening Star
        """
        if len(df) < 3:
            return "None", "NEUTRAL"

        c1 = df.iloc[-1]   # Nến hiện tại
        c2 = df.iloc[-2]   # Nến trước
        c3 = df.iloc[-3]   # Nến 2 trước

        o1, h1, l1, cl1 = float(c1["open"]), float(c1["high"]), float(c1["low"]), float(c1["close"])
        o2, h2, l2, cl2 = float(c2["open"]), float(c2["high"]), float(c2["low"]), float(c2["close"])
        o3, h3, l3, cl3 = float(c3["open"]), float(c3["high"]), float(c3["low"]), float(c3["close"])

        body1 = abs(cl1 - o1)
        body2 = abs(cl2 - o2)
        range1 = h1 - l1
        upper_wick1 = h1 - max(o1, cl1)
        lower_wick1 = min(o1, cl1) - l1

        # ── Bullish Engulfing ─────────────────────────────────────────────
        if (cl2 < o2 and                 # Nến trước giảm (đỏ)
                cl1 > o1 and             # Nến hiện tại tăng (xanh)
                o1 < cl2 and            # Mở thấp hơn đáy nến trước
                cl1 > o2):              # Đóng cao hơn đỉnh nến trước
            return "Bullish Engulfing", "BUY"

        # ── Bearish Engulfing ─────────────────────────────────────────────
        if (cl2 > o2 and                 # Nến trước tăng (xanh)
                cl1 < o1 and             # Nến hiện tại giảm (đỏ)
                o1 > cl2 and            # Mở cao hơn đỉnh nến trước
                cl1 < o2):              # Đóng thấp hơn đáy nến trước
            return "Bearish Engulfing", "SELL"

        # ── Hammer (Bullish Pin Bar) ───────────────────────────────────────
        if (range1 > 0 and
                lower_wick1 >= 2 * body1 and   # Đuôi dưới dài >= 2× thân
                upper_wick1 <= 0.3 * range1 and  # Đuôi trên ngắn
                cl2 < o2):                      # Xu hướng trước là giảm
            return "Hammer (Bullish Pin Bar)", "BUY"

        # ── Shooting Star (Bearish Pin Bar) ────────────────────────────────
        if (range1 > 0 and
                upper_wick1 >= 2 * body1 and   # Đuôi trên dài >= 2× thân
                lower_wick1 <= 0.3 * range1 and  # Đuôi dưới ngắn
                cl2 > o2):                      # Xu hướng trước là tăng
            return "Shooting Star (Bearish Pin Bar)", "SELL"

        # ── Doji (Đảo chiều tiềm năng) ────────────────────────────────────
        if range1 > 0 and body1 <= 0.1 * range1:
            direction = "BUY" if cl2 < o2 else "SELL"  # Theo hướng đảo chiều
            return "Doji", direction

        # ── Morning Star (3 nến, đảo chiều tăng) ─────────────────────────
        if (cl3 < o3 and                 # Nến 1: đỏ dài
                abs(cl2 - o2) < (h2 - l2) * 0.3 and  # Nến 2: thân nhỏ (doji-like)
                cl1 > o1 and             # Nến 3: xanh
                cl1 > (o3 + cl3) / 2):  # Đóng trên giữa nến 1
            return "Morning Star", "BUY"

        # ── Evening Star (3 nến, đảo chiều giảm) ─────────────────────────
        if (cl3 > o3 and                 # Nến 1: xanh dài
                abs(cl2 - o2) < (h2 - l2) * 0.3 and  # Nến 2: thân nhỏ
                cl1 < o1 and             # Nến 3: đỏ
                cl1 < (o3 + cl3) / 2):  # Đóng dưới giữa nến 1
            return "Evening Star", "SELL"

        return "None", "NEUTRAL"

    # ─── HỆ THỐNG TÍNH ĐIỂM TỔNG HỢP (0-100) ────────────────────────────────

    def _calculate_score(self, rsi_sig, macd_sig, ema_sig, bb_sig, stoch_sig,
                         htf_sig, pattern_sig, rsi_val, macd_hist, pct_b):
        """
        Tính điểm BUY và SELL độc lập (0-100).
        
        Thang điểm:
        RSI          : 15 điểm (RSI extreme = 15, RSI directional = 8)
        MACD         : 20 điểm (crossover = 20, trend = 12)
        EMA          : 20 điểm (perfect align = 20, partial = 12)
        BB           : 15 điểm (extreme = 15, directional = 8)
        Stochastic   : 15 điểm (extreme + crossover = 15, directional = 8)
        HTF (H4)     : 10 điểm (xác nhận xu hướng dài hạn)
        Pattern      : 5  điểm (candlestick confirmation)
                     ──────────
        Tổng tối đa  : 100 điểm
        """
        buy_pts = 0
        sell_pts = 0
        breakdown = {}

        # RSI (15 pts max)
        if rsi_sig == "BUY":
            pts = 15 if rsi_val <= self.rsi_os else 8
            buy_pts += pts; breakdown["RSI"] = f"BUY +{pts}"
        elif rsi_sig == "SELL":
            pts = 15 if rsi_val >= self.rsi_ob else 8
            sell_pts += pts; breakdown["RSI"] = f"SELL +{pts}"
        else:
            breakdown["RSI"] = "NEUTRAL 0"

        # MACD (20 pts max)
        if macd_sig == "BUY":
            pts = 20 if abs(macd_hist) > 0 else 12
            buy_pts += pts; breakdown["MACD"] = f"BUY +{pts}"
        elif macd_sig == "SELL":
            pts = 20 if abs(macd_hist) > 0 else 12
            sell_pts += pts; breakdown["MACD"] = f"SELL +{pts}"
        else:
            breakdown["MACD"] = "NEUTRAL 0"

        # EMA (20 pts max)
        if ema_sig == "BUY":
            buy_pts += 20; breakdown["EMA"] = "BUY +20"
        elif ema_sig == "SELL":
            sell_pts += 20; breakdown["EMA"] = "SELL +20"
        else:
            breakdown["EMA"] = "NEUTRAL 0"

        # BB (15 pts max)
        if bb_sig == "BUY":
            pts = 15 if pct_b <= 0.05 else 8
            buy_pts += pts; breakdown["BB"] = f"BUY +{pts}"
        elif bb_sig == "SELL":
            pts = 15 if pct_b >= 0.95 else 8
            sell_pts += pts; breakdown["BB"] = f"SELL +{pts}"
        else:
            breakdown["BB"] = "NEUTRAL 0"

        # Stochastic (15 pts max)
        if stoch_sig == "BUY":
            pts = 15 if self.stoch_k <= self.stoch_osell else 8   # type: ignore
            buy_pts += pts; breakdown["Stoch"] = f"BUY +{pts}"
        elif stoch_sig == "SELL":
            pts = 15 if self.stoch_k >= self.stoch_obuy else 8    # type: ignore
            sell_pts += pts; breakdown["Stoch"] = f"SELL +{pts}"
        else:
            breakdown["Stoch"] = "NEUTRAL 0"

        # HTF H4 (10 pts max)
        if htf_sig == "BUY":
            buy_pts += 10; breakdown["HTF"] = "BUY +10"
        elif htf_sig == "SELL":
            sell_pts += 10; breakdown["HTF"] = "SELL +10"
        else:
            breakdown["HTF"] = "NEUTRAL 0"

        # Candlestick Pattern (5 pts max)
        if pattern_sig == "BUY":
            buy_pts += 5; breakdown["Pattern"] = "BUY +5"
        elif pattern_sig == "SELL":
            sell_pts += 5; breakdown["Pattern"] = "SELL +5"
        else:
            breakdown["Pattern"] = "NEUTRAL 0"

        # Giới hạn tối đa 100
        buy_pts  = min(100, buy_pts)
        sell_pts = min(100, sell_pts)

        return buy_pts, sell_pts, breakdown

    # ─── SUPPORT & RESISTANCE ─────────────────────────────────────────────────

    def _calc_sr(self, df: pd.DataFrame):
        """
        Tính Support và Resistance gần nhất từ swing high/low.
        Swing high: đỉnh cục bộ (nến giữa cao hơn n nến xung quanh)
        Swing low:  đáy cục bộ
        """
        price = float(df.iloc[-1]["close"])
        n = self.sr_strength
        highs = []
        lows  = []

        for i in range(n, len(df) - n):
            h = float(df.iloc[i]["high"])
            l = float(df.iloc[i]["low"])

            is_swing_high = all(h >= float(df.iloc[i+j]["high"]) for j in range(-n, n+1) if j != 0)
            is_swing_low  = all(l <= float(df.iloc[i+j]["low"])  for j in range(-n, n+1) if j != 0)

            if is_swing_high:
                highs.append(h)
            if is_swing_low:
                lows.append(l)

        # Support: swing low cao nhất nhưng vẫn < price
        supports    = [l for l in lows  if l < price]
        resistances = [h for h in highs if h > price]

        nearest_support    = max(supports)    if supports    else price * 0.99
        nearest_resistance = min(resistances) if resistances else price * 1.01

        return nearest_support, nearest_resistance

    # ─── SL/TP THÔNG MINH ─────────────────────────────────────────────────────

    def _sl_tp(self, price: float, direction: str, atr: float, df: pd.DataFrame):
        """
        SL/TP dựa trên ATR, nhưng điều chỉnh theo Support/Resistance gần nhất.
        - SL không đặt "trong" vùng S/R (đặt bên ngoài một chút)
        - TP hướng về vùng S/R tiếp theo
        """
        support, resistance = self._calc_sr(df)
        sl_dist = atr * self.atr_sl_mult
        tp_dist = atr * self.atr_tp_mult

        if direction == "BUY":
            sl = price - sl_dist
            # Nếu SL nằm trên support, dịch xuống dưới support thêm 0.2×ATR
            if sl > support:
                sl = support - 0.2 * atr
            tp = price + tp_dist
            # Nếu TP vượt qua resistance, đặt TP tại resistance - 0.1×ATR
            if tp > resistance:
                tp = resistance - 0.1 * atr

        elif direction == "SELL":
            sl = price + sl_dist
            if sl < resistance:
                sl = resistance + 0.2 * atr
            tp = price - tp_dist
            if tp < support:
                tp = support + 0.1 * atr
        else:
            sl = price - sl_dist
            tp = price + tp_dist

        return sl, tp

    # ─── TÓM TẮT ─────────────────────────────────────────────────────────────

    def _build_summary(self, rsi_sig, macd_sig, ema_sig, bb_sig, stoch_sig,
                       htf_sig, pattern, last, breakdown) -> str:
        parts = []
        if rsi_sig != "NEUTRAL":
            parts.append(f"RSI={float(last['rsi']):.1f}({rsi_sig})")
        if macd_sig != "NEUTRAL":
            parts.append(f"MACD({macd_sig}, hist={float(last['macd_hist']):+.4f})")
        if ema_sig != "NEUTRAL":
            parts.append(f"EMA({ema_sig})")
        if bb_sig != "NEUTRAL":
            parts.append(f"BB%b={float(last['bb_pct_b']):.2f}({bb_sig})")
        if stoch_sig != "NEUTRAL":
            parts.append(f"Stoch={float(last['stoch_k']):.1f}({stoch_sig})")
        if htf_sig != "NEUTRAL":
            parts.append(f"HTF-{TIMEFRAME_HTF}({htf_sig})")
        if pattern != "None":
            parts.append(f"Pattern={pattern}")

        score_str = " | ".join(f"{k}:{v}" for k, v in breakdown.items())
        return " | ".join(parts) if parts else "Không có tín hiệu rõ ràng"
