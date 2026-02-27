"""
╔══════════════════════════════════════════════════════════════╗
║        MT5 TRADING BOT v2.0 - CONFIGURATION FILE            ║
║        Quant Developer: Professional Trading System          ║
╚══════════════════════════════════════════════════════════════╝
"""

# ─── CẤU HÌNH METAAPI (Cloud API — giải pháp chính) ───────────────────────────
# MetaAPI: https://app.metaapi.cloud/billing → nạp tiền để kích hoạt
METAAPI_CONFIG = {
    "token": "eyJhbGciOiJSUzUxMiIsInR5cCI6IkpXVCJ9.eyJfaWQiOiI5ZjM5ZWZlZDNiNTBlYzFjMGNkOWM5OWQ0NWYyZTVhOCIsImFjY2Vzc1J1bGVzIjpbeyJpZCI6InRyYWRpbmctYWNjb3VudC1tYW5hZ2VtZW50LWFwaSIsIm1ldGhvZHMiOlsidHJhZGluZy1hY2NvdW50LW1hbmFnZW1lbnQtYXBpOnJlc3Q6cHVibGljOio6KiJdLCJyb2xlcyI6WyJyZWFkZXIiLCJ3cml0ZXIiXSwicmVzb3VyY2VzIjpbIio6JFVTRVJfSUQkOioiXX0seyJpZCI6Im1ldGFhcGktcmVzdC1hcGkiLCJtZXRob2RzIjpbIm1ldGFhcGktYXBpOnJlc3Q6cHVibGljOio6KiJdLCJyb2xlcyI6WyJyZWFkZXIiLCJ3cml0ZXIiXSwicmVzb3VyY2VzIjpbIio6JFVTRVJfSUQkOioiXX0seyJpZCI6Im1ldGFhcGktcnBjLWFwaSIsIm1ldGhvZHMiOlsibWV0YWFwaS1hcGk6d3M6cHVibGljOio6KiJdLCJyb2xlcyI6WyJyZWFkZXIiLCJ3cml0ZXIiXSwicmVzb3VyY2VzIjpbIio6JFVTRVJfSUQkOioiXX0seyJpZCI6Im1ldGFhcGktcmVhbC10aW1lLXN0cmVhbWluZy1hcGkiLCJtZXRob2RzIjpbIm1ldGFhcGktYXBpOndzOnB1YmxpYzoqOioiXSwicm9sZXMiOlsicmVhZGVyIiwid3JpdGVyIl0sInJlc291cmNlcyI6WyIqOiRVU0VSX0lEJDoqIl19LHsiaWQiOiJtZXRhc3RhdHMtYXBpIiwibWV0aG9kcyI6WyJtZXRhc3RhdHMtYXBpOnJlc3Q6cHVibGljOio6KiJdLCJyb2xlcyI6WyJyZWFkZXIiLCJ3cml0ZXIiXSwicmVzb3VyY2VzIjpbIio6JFVTRVJfSUQkOioiXX0seyJpZCI6InJpc2stbWFuYWdlbWVudC1hcGkiLCJtZXRob2RzIjpbInJpc2stbWFuYWdlbWVudC1hcGk6cmVzdDpwdWJsaWM6KjoqIl0sInJvbGVzIjpbInJlYWRlciIsIndyaXRlciJdLCJyZXNvdXJjZXMiOlsiKjokVVNFUl9JRCQ6KiJdfSx7ImlkIjoiY29weWZhY3RvcnktYXBpIiwibWV0aG9kcyI6WyJjb3B5ZmFjdG9yeS1hcGk6cmVzdDpwdWJsaWM6KjoqIl0sInJvbGVzIjpbInJlYWRlciIsIndyaXRlciJdLCJyZXNvdXJjZXMiOlsiKjokVVNFUl9JRCQ6KiJdfSx7ImlkIjoibXQtbWFuYWdlci1hcGkiLCJtZXRob2RzIjpbIm10LW1hbmFnZXItYXBpOnJlc3Q6ZGVhbGluZzoqOioiLCJtdC1tYW5hZ2VyLWFwaTpyZXN0OnB1YmxpYzoqOioiXSwicm9sZXMiOlsicmVhZGVyIiwid3JpdGVyIl0sInJlc291cmNlcyI6WyIqOiRVU0VSX0lEJDoqIl19LHsiaWQiOiJiaWxsaW5nLWFwaSIsIm1ldGhvZHMiOlsiYmlsbGluZy1hcGk6cmVzdDpwdWJsaWM6KjoqIl0sInJvbGVzIjpbInJlYWRlciJdLCJyZXNvdXJjZXMiOlsiKjokVVNFUl9JRCQ6KiJdfV0sImlnbm9yZVJhdGVMaW1pdHMiOmZhbHNlLCJ0b2tlbklkIjoiMjAyMTAyMTMiLCJpbXBlcnNvbmF0ZWQiOmZhbHNlLCJyZWFsVXNlcklkIjoiOWYzOWVmZWQzYjUwZWMxYzBjZDljOTlkNDVmMmU1YTgiLCJpYXQiOjE3NzIxNTk5ODZ9.SAg4gURptkZC3sRwBqU59JpTmwfLLpZqUJa9L4B0eYzpyVCBJFOAN3nSmUufbVJjs2Hd7iwxBr0ZpMhWo_RTBG-FHvrlckv1hUSmtB0dO5w5i0fS0mG3NbKYWlayR4FDSrg8apCQjUVky1IBrfAdSIwzABe9DIEpnDkBuMR9Y6IHzcyFCd6vpJfcqKCIvD8hOHuowxdcoU4dBZl24W9kkDlBXtbOTzniQoCIGvgyG8a3Wrs0FHPpyOIzEMGHXUyr1_NO9STfBLK4bq1dYPWhYffQdhTaNoYjVkKYttgd3X9ePLr9el2a7YTjh3QF4E1lPArXApPdeuXJo0hiKQN12yGVMlVb7-3clJq_dQ_i4g6doB4186cBil6bJIMw1x-KaOxkdbLQyc-gg_1NE1raE96kapixGRCEo4RcWbawske3DdR4CNQniwiDseEoqg5_eL5M4Zm0CV-lXhwlJPuKOfbG3uI1deU5CBQYS5HW3H3S-sbnqZlnHAf4DKk5R_wt7IVuwB4HHXV5lsxqWU6mU4N0IAyG6tC_v1f2XvCrTFcPRT4X2AngNESSWG_kgiStiQzvBxWl9aVClstAgxPNzt6doffYPCnxy9moznBG7pbYBdwVvs4dYRjzHvVHPoEHatKxeV_8dTWcWGUZCJAHyYxpJPiMNeagdtMr1WB04MY",
    "account_id": "9840f5b4-0ecb-458a-8514-a748fbad8ac8",
}

import os

# Thông tin MT5 gốc (tham khảo)
MT5_CONFIG = {
    "login": 463028636,
    "password": "Vuduybach2909@",
    "server": "Exness-MT5Trial17",
}

# ─── CẤU HÌNH SYMBOL GIAO DỊCH ───────────────────────────────────────────────
SYMBOL      = os.getenv("BOT_SYMBOL", "XAUUSD")  # Đọc từ ENV, mặc định XAUUSD. Truyền `BOT_SYMBOL=BTCUSD` để chạy BTC.
TIMEFRAME   = "M1"        # Khung phân tích entry: M1, M5, M15, M30, H1, H4
TIMEFRAME_HTF = "H1"      # Higher Time Frame (xu hướng dài hạn) — xác nhận thêm (H1 là hợp lý cho M1)

if SYMBOL == "BTCUSD":
    _k_bull = [
        # Core bullish
        "bitcoin", "crypto breakout", "etf approval", "halving", "bull run", "adoption", "crypto rally",
        "institutional buying", "btc surge", "bitcoin jumps", "crypto boom", "etf inflows", "microstrategy",
        "institutional adoption", "btc breakout", "all-time high", "whale buying", "supply crunch",
        "short squeeze", "lightning network",
        # ETF & institutional
        "bitcoin spot etf", "blackrock bitcoin", "bitcoin reserve", "grayscale", "bitcoin treasury",
        "corporate buying", "btc dominance", "institutional allocation",
        # Adoption & tech
        "el salvador", "crypto adoption", "layer2", "defi growth", "tokenization", "web3 funding",
        "blockchain upgrade", "lightning payment", "bitcoin network",
        # Market structure
        "higher high", "breakout", "golden cross", "accumulation", "demand zone",
        "exchange inflow", "long squeeze", "funding rate positive", "open interest rise",
    ]
    _k_bear = [
        # Core bearish
        "crypto ban", "hack", "sec regulation", "selloff", "bitcoin drop", "bear market", "crackdown",
        "btc falls", "crypto crash", "bitcoin plunge", "exchange outflow", "regulatory pressure",
        "fud", "liquidation", "death cross", "overbought",
        # Exchange & regulatory
        "binance fine", "regulatory enforcement", "sec action", "crypto tax", "crypto winter",
        "defi exploit", "bridge hack", "exchange collapse", "ftx collapse",
        # Market weakness
        "miner capitulation", "hash rate decline", "net outflow", "bitcoin sell-off",
        "lower low", "breakdown", "distribution zone", "funding rate negative",
        "long liquidation", "whale selling", "flash crash", "panic selling",
    ]
    _av_ticker = "CRYPTO:BTC"
    _av_kw = ["BTC", "BITCOIN", "BTCUSD"]
    _maux_symbol = "BTCUSD,BITCOIN"
    _maux_kw = ["BTC", "BITCOIN", "BTCUSD"]
    FINNHUB_CAT = "crypto"
else:
    # Mặc định XAUUSD
    _k_bull = [
        # Monetary policy dovish
        "rate cut", "dovish", "fed pause", "quantitative easing", "QE", "low rates",
        "negative real yields", "real yield decline", "break-even inflation", "fed pivot",
        "interest rate cut", "monetary easing", "liquidity injection", "fed dovish",
        # Inflation
        "inflation", "CPI rise", "inflation surge", "stagflation", "hyperinflation",
        "core inflation up", "pce higher", "inflation expectations", "inflation fears",
        # Safe haven demand
        "safe haven", "gold rally", "refuge", "flight to safety", "war", "conflict",
        "geopolitical", "crisis", "recession", "bank failure", "debt ceiling",
        "default risk", "safe-haven appeal", "record high", "gold futures rise",
        "nuclear threat", "energy crisis", "political uncertainty", "election risk",
        "banking crisis", "credit risk", "systemic risk", "financial turmoil",
        # Gold demand
        "gold demand", "central bank buying", "gold reserves", "ETF inflows",
        "central bank gold purchase", "gold etf inflow", "debasement", "currency devaluation",
        "gold standard", "emerging market buying", "china gold reserve", "india gold demand",
        "comex gold", "gold lease rate", "gold backwardation",
        # Dollar weakness
        "weak dollar", "dollar falls", "DXY drop", "dollar weakness", "dollar selloff",
        "usd decline", "dollar bearish", "dollar index falls",
        # Market structure
        "bullish momentum", "breakout", "higher high", "golden cross", "support holds",
        "supply shortage", "safe-haven flows", "risk-off", "equity selloff",
    ]
    _k_bear = [
        # Monetary policy hawkish
        "rate hike", "hawkish", "fed tightening", "quantitative tightening", "QT",
        "interest rate rise", "higher for longer", "fed hawkish", "rate hike expectations",
        "monetary tightening", "tightening cycle", "real yield rise",
        # Deflation/disinflation
        "CPI drop", "deflation", "disinflation", "inflation eases", "pce lower",
        "disinflation confirmed", "inflation cooling", "price pressures ease",
        # Risk-on environment
        "risk-on", "risk appetite", "stock rally", "equities surge", "bond yields climb",
        "equity bullish", "risk assets rally", "soft landing", "economic resilience",
        "gdp beat", "economic growth",
        # Dollar strength
        "strong dollar", "dollar rally", "USD strength", "DXY rise", "dollar bullish",
        "dollar index rise", "usd surge", "dollar buying",
        # Bond yields
        "bond yield rise", "treasury yield surge", "10-year yield up", "yield curve",
        "real rates positive", "yield spike",
        # Gold weakness
        "gold falls", "gold selloff", "profit taking", "gold bearish", "ETF outflows",
        "overvalued", "gold resistance", "bearish crossover", "gold correction",
        "gold supply increase", "gold mining output", "gold contango",
        # Jobs/economy
        "NFP beat", "jobs strong", "payroll beat", "unemployment low",
        "retail sales beat", "ism strong", "pmi expansion",
    ]
    _av_ticker = "FOREX:XAUUSD"
    _av_kw = ["XAU", "GOLD", "XAUUSD"]
    _maux_symbol = "XAUUSD,GOLD"
    _maux_kw = ["XAU", "GOLD", "XAUUSD"]
    FINNHUB_CAT = "forex"

# ─── QUẢN LÝ VỐN & RỦI RO ───────────────────────────────────────────────────
RISK_CONFIG = {
    "risk_per_trade_pct": 2.0,      # % rủi ro mỗi lệnh (nâng lên 2% để tăng profit)
    "max_open_trades": 3,            # Tăng lên tối đa 3 lệnh cùng lúc
    "atr_sl_multiplier": 1.2,        # SL = ATR × 1.2 (chặt hơn → tỷ lệ thắng cao hơn)
    "atr_tp_multiplier": 2.5,        # TP = ATR × 2.5 → R:R = 1:2.08
    "max_slippage_points": 30,       # Slippage tối đa (points)
    "atr_period": 14,
    "min_lot": 0.01,
    "max_lot": 5.0,
    # Trailing Stop: dịch chuyển SL khi lãi đạt ngưỡng
    "trailing_stop_enabled": True,
    "trailing_activate_rr": 1.0,     # Kích hoạt trailing khi lãi = 1×RR
    "trailing_step_atr": 0.5,        # Dịch SL mỗi bước = 0.5×ATR
    # Daily Loss Limit: dừng bot nếu thua quá nhiều trong ngày
    "daily_loss_limit_pct": 6.0,     # Dừng khi thua 6% vốn/ngày
    "daily_profit_target_pct": 5.0,  # Dừng khi đạt 5% lãi/ngày (bảo toàn lợi nhuận)
}

# ─── CHỈ BÁO KỸ THUẬT ────────────────────────────────────────────────────────
INDICATOR_CONFIG = {
    # RSI
    "rsi_period": 14,
    "rsi_overbought": 70,
    "rsi_oversold": 30,

    # MACD
    "macd_fast": 12,
    "macd_slow": 26,
    "macd_signal": 9,

    # EMA
    "ema_fast": 21,
    "ema_slow": 50,
    "ema_trend": 200,

    # Bollinger Bands
    "bb_period": 20,
    "bb_std": 2.0,

    # Stochastic
    "stoch_k": 14,
    "stoch_d": 3,
    "stoch_smooth": 3,
    "stoch_overbought": 80,
    "stoch_oversold": 20,

    # ATR
    "atr_period": 14,

    # ── MỚI: ADX (Average Directional Index) ──────────────────────────────────
    "adx_period": 14,
    "adx_strong_trend": 25,    # ADX > 25 = xu hướng mạnh
    "adx_very_strong": 35,     # ADX > 35 = xu hướng rất mạnh

    # ── MỚI: Williams %R ──────────────────────────────────────────────────────
    "willr_period": 14,
    "willr_overbought": -20,   # > -20 = quá mua
    "willr_oversold": -80,     # < -80 = quá bán

    # ── MỚI: Volume Analysis ──────────────────────────────────────────────────
    "volume_ma_period": 20,    # Kỳ trung bình volume để so sánh

    # ── MỚI: Market Structure ─────────────────────────────────────────────────
    "market_structure_lookback": 50,   # Số nến để phân tích cấu trúc thị trường
    "market_structure_swing": 3,       # Số nến hai bên để xác nhận swing

    # ── MỚI: Divergence Detection ─────────────────────────────────────────────
    "divergence_lookback": 20,         # Số nến để phát hiện phân kỳ RSI

    # Support & Resistance (số nến nhìn lại để tìm swing)
    "sr_lookback": 100,
    "sr_strength": 4,

    # Số nến lấy từ MT5
    "candle_count": 600,
    "candle_count_htf": 300,
}

# ─── CẤU HÌNH TÍN HIỆU VÀO LỆNH ─────────────────────────────────────────────
SIGNAL_CONFIG = {
    "min_sentiment_score": 0.20,        # Phục hồi 0.20 để tin Neutral không bị hiểu lầm thành BUY
    "min_technical_confirmations": 2,   # Tối thiểu 2/5 chỉ báo đồng thuận (RSI, MACD, EMA, BB, Stoch)
    "min_total_score": 50,              # Điểm tổng hợp tối thiểu (0-100) để vào lệnh
    "scan_interval_seconds": 10,        # Quét rất nhanh mỗi 10 giây (nhạy tín hiệu)
    "trade_cooldown_minutes": 5,        # Giảm thời gian chờ xuống 5 phút sau mỗi lệnh

    # Lọc theo phiên giao dịch (giờ UTC) — chỉ giao dịch khi thanh khoản cao
    "session_filter_enabled": False,    # Tắt để có thể đánh ở mọi phiên, bao gồm phiên Á hiện tại
    "trading_sessions": [
        {"name": "London",   "start_utc": 7,  "end_utc": 16},   # 07:00-16:00 UTC
        {"name": "New York", "start_utc": 12, "end_utc": 21},   # 12:00-21:00 UTC
        # London+NY overlap 12:00-16:00 UTC = thời điểm tốt nhất
    ],

    # Blackout trước/sau tin tức lớn (phút)
    "news_blackout_before_min": 30,     # Không vào lệnh 30 phút TRƯỚC events lớn
    "news_blackout_after_min": 15,      # Không vào lệnh 15 phút SAU events lớn

    # Yêu cầu HTF (H4) cùng hướng với entry signal
    "require_htf_confirmation": True,
}

# ─── CẤU HÌNH NGUỒN TIN TỨC ──────────────────────────────────────────────────
# Sử dụng TỐI ĐA 3 nguồn để tăng độ chính xác của sentiment
NEWS_CONFIG = {
    # ── Nguồn 1: Finnhub (tin tức chung & forex) ──────────────────────────────
    "finnhub_api_key": "d6fujs1r01qqnmbq3a6gd6fujs1r01qqnmbq3a70",
    # Đăng ký miễn phí: https://finnhub.io/register (60 calls/phút)

    # ── Nguồn 2: Alpha Vantage (tin tức & sentiment có điểm sẵn) ─────────────
    "alphavantage_api_key": "Y2X8MRYGOCDVGIRP",
    # Đăng ký miễn phí: https://www.alphavantage.co/support/#api-key (500 calls/ngày)
    # AV trả về sentiment label: Bullish/Bearish/Neutral + relevance score

    # ── Nguồn 3: MarketAux (tin tức tài chính có NLP sẵn) ────────────────────
    "marketaux_api_key": "tVgpyisx8fkqPx1syCJ7eBggiYK546iSWgLJUJmU",
    # Đăng ký miễn phí: https://www.marketaux.com (100 calls/ngày)

    # ── Trọng số của từng nguồn ───────────────────────────────────────────────
    "source_weights": {
        "finnhub": 0.35,         # 35% trọng số
        "alphavantage": 0.40,    # 40% (có NLP score sẵn → tin cậy hơn)
        "marketaux": 0.25,       # 25%
    },

    # ── Từ khóa phân tích ──────────────────────────────────────────
    "keywords_bullish": _k_bull,
    "keywords_bearish": _k_bear,
    
    # ── Mappers cho API ──────────────────────────────────────────
    "av_ticker": _av_ticker,
    "av_kw": _av_kw,
    "maux_symbol": _maux_symbol,
    "maux_kw": _maux_kw,

    "news_max_age_hours": 4,     # Tin trong 4 giờ gần nhất
    "news_count": 30,             # Lấy tối đa 30 tin/nguồn
    "cache_minutes": 10,          # Cache 10 phút (tiết kiệm API calls)

    # ── MỚI: Time-Decay Weighting ─────────────────────────────────────────────
    # Tin gần đây được ưu tiên hơn → giảm nhiễu từ tin cũ
    "time_decay_1h": 1.5,   # Tin < 1 giờ: trọng số 1.5×
    "time_decay_2h": 1.2,   # Tin 1-2 giờ: trọng số 1.2×
    "time_decay_3h": 1.0,   # Tin 2-3 giờ: trọng số 1.0× (bình thường)
    "time_decay_4h": 0.7,   # Tin 3-4 giờ: trọng số 0.7× (giảm tầm quan trọng)

    # ── MỚI: Sentiment Momentum ───────────────────────────────────────────────
    "sentiment_history_size": 5,   # Lưu 5 kết quả gần nhất để tính momentum

    # ── MỚI: Contradiction Threshold ─────────────────────────────────────────
    # Nếu hai nguồn chênh nhau quá ngưỡng này → hạ confidence
    "contradiction_threshold": 0.5,
}

# ─── CẤU HÌNH LỊCH KINH TẾ (Economic Calendar) ───────────────────────────────
# Đọc từ ForexFactory RSS hoặc Finnhub để biết sự kiện lớn sắp diễn ra
CALENDAR_CONFIG = {
    "enabled": True,
    # Các sự kiện quan trọng cần blackout (regex patterns)
    "high_impact_events": [
        "Non-Farm Payroll", "NFP", "FOMC", "Fed Rate Decision",
        "CPI", "PPI", "GDP", "Unemployment Rate", "Retail Sales",
        "ISM", "PMI Flash", "Jackson Hole", "ECB Rate Decision",
        "Interest Rate Decision",
    ],
    # Nguồn lịch kinh tế (RSS miễn phí)
    "forexfactory_rss": "https://nfs.faireconomy.media/ff_calendar_thisweek.xml",
}

# ─── CẤU HÌNH TELEGRAM ───────────────────────────────────────────────────────
TELEGRAM_CONFIG = {
    "enabled": True,
    "bot_token": "8626236473:AAGCNeQVoxabQtGR63S16OvJwbCN5w1sHAc",
    "chat_id": "1897518395",
    "parse_mode": "HTML",
    # Thông báo đóng lệnh (lãi/lỗ)
    "notify_on_close": True,
    # Thông báo daily summary (tóm tắt cuối ngày)
    "daily_summary_hour_utc": 21,   # Gửi báo cáo lúc 21:00 UTC (hết phiên NY)
}

# ─── CẤU HÌNH LOGGING ────────────────────────────────────────────────────────
LOG_CONFIG = {
    "log_level": "INFO",
    "log_file": "logs/trading_bot.log",
    "max_log_size_mb": 20,
    "backup_count": 7,
    "console_output": True,
}
