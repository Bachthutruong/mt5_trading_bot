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
    "account_id": "3b295189-5da5-4e99-888a-ea9627f8fae4",
}

# ─── DANH SÁCH TÀI KHOẢN (Multi-Account Support) ─────────────────────────────
# Dashboard có thể chọn tài khoản để theo dõi và giao dịch
ACCOUNTS_CONFIG = [
    {
        "id": "3b295189-5da5-4e99-888a-ea9627f8fae4",   # MetaAPI account ID (DEFAULT)
        "name": "Account 413514019",
        "mt5_login": 413514019,
        "default": True,
    },
    {
        "id": "9840f5b4-0ecb-458a-8514-a748fbad8ac8",   # MetaAPI account ID (cũ)
        "name": "Exness Trial 463028636",
        "mt5_login": 463028636,
        "default": False,
    },
]

import os

# Thông tin MT5 gốc (tham khảo)
MT5_CONFIG = {
    "login": 463028636,
    "password": "Vuduybach2909@",
    "server": "Exness-MT5Trial17",
}

# ─── CẤU HÌNH SYMBOL GIAO DỊCH ───────────────────────────────────────────────
SYMBOL      = os.getenv("BOT_SYMBOL", "XAUUSD")  # Đọc từ ENV: mặc định XAUUSD. Truyền `BOT_SYMBOL=USDJPY` để chạy USD/JPY.
TIMEFRAME   = "M5"        # Khung phân tích entry: M5
TIMEFRAME_HTF = "H1"      # Higher Time Frame (xu hướng dài hạn)

if SYMBOL == "USDJPY":
    # USD/JPY: BUY = USD mạnh / JPY yếu, SELL = USD yếu / JPY mạnh
    _k_bull = [
        # Fed hawkish / USD strong
        "rate hike", "hawkish fed", "fed tightening", "higher for longer", "fed hawkish",
        "rate hike expectations", "monetary tightening", "usd strength", "dollar rally",
        "strong dollar", "dollar surge", "dollar bullish", "dxy rise", "usd surge",
        # US economic strength
        "nfp beat", "jobs strong", "payroll beat", "us gdp beat", "retail sales beat",
        "ism strong", "pmi expansion", "us economic growth", "us economy strong",
        "unemployment low", "consumer confidence rise", "us inflation rise",
        # BoJ dovish / JPY weak
        "boj dovish", "boj hold", "ycc maintained", "boj easy", "japan deflation",
        "japan weak economy", "boj unchanged", "yen weakness", "yen falls",
        "weak yen policy", "yen depreciation", "japan trade deficit",
        "boj keeps rates", "boj yield curve control",
        # Risk-on (USD/JPY goes up in risk-on)
        "risk-on", "risk appetite", "equity rally", "stock market rally",
        "risk assets", "soft landing", "economic optimism",
    ]
    _k_bear = [
        # Fed dovish / USD weak
        "rate cut", "dovish fed", "fed pivot", "fed pause", "quantitative easing",
        "fed rate cut", "monetary easing", "dollar falls", "weak dollar", "usd decline",
        "dollar selloff", "dollar bearish", "dxy drop", "dollar weakness",
        # US economic weakness
        "us recession", "us slowdown", "gdp miss", "jobs weak", "payroll miss",
        "retail sales miss", "us inflation fall", "unemployment rise", "us default risk",
        # BoJ hawkish / JPY strong (yen strengthens = USD/JPY falls)
        "boj hike", "boj rate hike", "boj hawkish", "ycc removal", "japan rate rise",
        "boj tightening", "boj intervention", "yen surge", "yen rally",
        "yen strengthens", "japan rate hike", "boj pivot", "japan yields rise",
        "yen safe haven", "yen intervention", "japan cpi rise",
        # Risk-off (yen safe haven = USD/JPY falls)
        "risk-off", "safe haven", "flight to safety", "geopolitical", "war", "crisis",
        "recession fears", "bank failure", "financial turmoil", "market selloff",
        "equity selloff", "vix spike",
    ]
    _av_ticker = ""   # Topics-only search (FOREX:USDJPY không hợp lệ trong AV free tier)
    _av_kw = ["USDJPY", "USD", "JPY", "yen", "dollar-yen"]
    _maux_symbol = "USDJPY"
    _maux_kw = ["USDJPY", "JPY", "yen"]
    FINNHUB_CAT = "forex"

elif SYMBOL == "BTCUSD":
    # Bitcoin / USD — biến động cao, 24/7, nhạy cảm với tin tức crypto
    _k_bull = [
        # Institutional & ETF
        "bitcoin ETF", "spot ETF approved", "ETF inflows", "institutional buying",
        "MicroStrategy", "blackrock bitcoin", "fidelity bitcoin", "bitcoin reserve",
        "strategic bitcoin reserve", "government bitcoin", "nation state buying",
        "bitcoin adoption", "corporate treasury",
        # Halving & supply
        "bitcoin halving", "halving event", "supply shock", "miner revenue",
        "BTC scarcity", "bitcoin supply", "block reward", "post halving",
        "miner accumulation", "satoshi", "bitcoin supply squeeze",
        # Market structure bullish
        "bitcoin all-time high", "BTC breakout", "crypto bull market",
        "bitcoin accumulation", "whale buying", "on-chain accumulation",
        "bitcoin dominance", "crypto rally", "BTC surge", "bitcoin pump",
        "long squeeze", "short squeeze bitcoin", "bitcoin rally",
        # Macro bullish
        "rate cut", "fed pivot", "dollar weakness", "inflation hedge",
        "store of value", "digital gold", "debasement hedge", "risk-on",
        "liquidity injection", "quantitative easing",
        # Positive regulation
        "bitcoin legalization", "crypto regulation clarity", "pro-crypto",
        "coinbase approval", "bitcoin legal tender", "crypto framework positive",
        "stablecoin regulation positive", "crypto bill signed",
        # Network growth
        "lightning network", "bitcoin layer2", "crypto adoption",
        "bitcoin payment", "blockchain adoption", "DeFi growth",
    ]
    _k_bear = [
        # Regulation & bans
        "bitcoin ban", "SEC lawsuit crypto", "crypto crackdown",
        "china bitcoin ban", "government seizure", "harsh crypto regulation",
        "bitcoin illegal", "crypto tax crackdown", "CBDC replace crypto",
        # Hack & fraud
        "exchange hack", "crypto hack", "exchange insolvency", "crypto fraud",
        "mt gox selling", "gox bitcoin dump", "Ponzi scheme crypto",
        "tether depeg", "stablecoin collapse", "rug pull",
        # Market weakness
        "bitcoin crash", "crypto winter", "BTC sell-off",
        "miner capitulation", "ETF outflows", "institutional selling",
        "bitcoin bearish", "crypto bear market", "leverage flush",
        "liquidation cascade", "long liquidation", "bitcoin dump",
        "de-risking crypto", "profit taking bitcoin",
        # Macro bearish
        "risk-off", "recession", "rate hike", "dollar strength",
        "equity selloff", "margin calls", "tightening liquidity",
        # Competition/tech risk
        "bitcoin fork", "51% attack", "network vulnerability",
        "quantum computing bitcoin", "bitcoin obsolete",
    ]
    _av_ticker = ""  # Topics-only (crypto tickers không hợp lệ trong AV free tier)
    _av_kw = ["BITCOIN", "BTC", "BTCUSD", "cryptocurrency", "crypto"]
    _maux_symbol = "BTC"
    _maux_kw = ["BTC", "BITCOIN", "BTCUSD", "cryptocurrency"]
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
        "treasury yields rise", "yields rise", "treasury yield rise", "bond yields rise",
        # Gold weakness
        "gold falls", "gold selloff", "profit taking", "gold bearish", "ETF outflows",
        "overvalued", "gold resistance", "bearish crossover", "gold correction",
        "gold supply increase", "gold mining output", "gold contango",
        # Jobs/economy
        "NFP beat", "jobs strong", "payroll beat", "unemployment low",
        "retail sales beat", "ism strong", "pmi expansion",
    ]
    _av_ticker = ""   # Topics-only search (FOREX:XAUUSD không hợp lệ trong AV free tier)
    _av_kw = ["XAU", "GOLD", "XAUUSD"]
    _maux_symbol = "XAUUSD,GOLD"
    _maux_kw = ["XAU", "GOLD", "XAUUSD"]
    FINNHUB_CAT = "forex"

# ─── QUẢN LÝ VỐN & RỦI RO ───────────────────────────────────────────────────
RISK_CONFIG = {
    "risk_per_trade_pct": 1.0,       # % rủi ro mỗi lệnh — giảm 1.5→1.0 để hạn chế drawdown
    "max_open_trades": 1,            # Tối đa 1 lệnh mở tại một thời điểm (chất lượng > số lượng)
    "atr_sl_multiplier": 1.5,        # SL = ATR × 1.5 (tighter → ít risk hơn, lot size lớn hơn với $50)
    "atr_tp_multiplier": 1.5,        # TP = ATR × 1.5 → R:R = 1:1.0 (TP gần hơn → hit rate cao, lãi ~$15/ATR$10)
    "max_slippage_points": 30,       # Slippage tối đa (points)
    "atr_period": 14,
    "min_lot": 0.01,
    "max_lot": 5.0,
    # Trailing Stop: bảo vệ lợi nhuận khi giá đi đúng hướng
    "trailing_stop_enabled": True,
    "trailing_activate_rr": 1.0,     # Kích hoạt trailing khi lãi = 1×RR
    "trailing_step_atr": 0.5,        # Dịch SL mỗi bước = 0.5×ATR
    # Daily Loss Limit: dừng bot sớm hơn để bảo vệ tài khoản
    "daily_loss_limit_pct": 4.0,     # Dừng khi thua 4% vốn/ngày (giảm từ 6%)
    "daily_profit_target_pct": 1000.0,  # Dừng khi đạt 4% lãi/ngày
    # Tài khoản nhỏ — cho phép min_lot 0.01 XAUUSD dù SL lớn hơn balance (broker stop-out bảo vệ)
    "max_single_trade_risk_pct": 1000.0,  # 1000% = luôn dùng min_lot, không từ chối vì account nhỏ
    # pip_value_per_lot: ghi đè tick_value từ MetaAPI để tính risk chính xác
    # XAUUSD: 100 oz/lot × $1/point = $100/lot/point (MetaAPI trả tick_value=$10 cho 0.10 COMEX, sai 10x)
    "pip_value_per_lot": 100.0,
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
    "min_sentiment_score": 0.20,
    "min_technical_confirmations": 4,   # Tối thiểu 4/9 chỉ báo phải đồng thuận
    "min_total_score": 55,              # Ngưỡng điểm mặc định — override theo symbol bên dưới
    "scan_interval_seconds": 30,        # Quét mỗi 30s
    "trade_cooldown_minutes": 25,       # Cooldown 25 phút — tăng 15→25 để block re-entry ngay sau SL hit (root cause Trade 2 SL -$2.43)

    # max_conflict_signals: Số chỉ báo NGƯỢC chiều tối đa
    # Giảm 3→2: ADX=30 + MACD(SELL)+Stoch(SELL) = 2 conflicts là quá nhiều mâu thuẫn cho moderate trend
    # ADX>35: +2 bonus trong consensus → max=4 cho strong trends (vẫn OK)
    "max_conflict_signals": 2,

    # ADX tối thiểu — thị trường phải có xu hướng rõ ràng
    "min_adx_to_trade": 22,            # Tăng 20→22: tránh ranging market
    "adx_weak_score_penalty": 5,       # ADX 22-25 → tăng ngưỡng thêm 5 điểm

    # Không có tin tức → kỹ thuật phải thật mạnh
    "no_news_score_bonus": 7,

    # Tin tức NGƯỢC chiều kỹ thuật → tăng ngưỡng đáng kể
    "news_headwind_penalty": 10,       # Re-enable: +10 điểm khi news ngược tech direction

    # min_direction_score: để tech_analyzer xác định BUY/SELL (thấp hơn trade threshold)
    "min_direction_score": 35,

    # Lọc theo phiên giao dịch (giờ UTC)
    # USDJPY: Tokyo(0-9) + London(7-16) + NY(12-21)
    # XAUUSD: Asia(0-8) + London(7-16) + NY(12-21)
    "session_filter_enabled": True,
    "trading_sessions": (
        [
            {"name": "Tokyo",    "start_utc": 0,  "end_utc": 9},   # Tokyo active hours
            {"name": "London",   "start_utc": 7,  "end_utc": 16},
            {"name": "New York", "start_utc": 12, "end_utc": 21},
        ] if SYMBOL == "USDJPY" else [
            {"name": "Asia",     "start_utc": 0,  "end_utc": 8},   # 07:00-15:00 VN (vàng Asia)
            {"name": "London",   "start_utc": 7,  "end_utc": 16},  # 14:00-23:00 VN
            {"name": "New York", "start_utc": 12, "end_utc": 21},  # 19:00-04:00 VN
        ]
    ),

    # Blackout trước/sau tin tức lớn (phút)
    "news_blackout_before_min": 30,
    "news_blackout_after_min": 20,     # Tăng 15→20 phút sau tin tức

    # HTF Confirmation & Counter-Trend
    "require_htf_confirmation": True,
    "allow_counter_trend": True,
    "counter_trend_min_score": 65,     # Tăng 60→65: CT cần điểm cao hơn
    "counter_trend_rsi_extreme": 68,   # RSI ≤ 32 hoặc ≥ 68 (mở rộng zone extreme)
    "counter_trend_stoch_extreme": 75, # Stoch ≤ 25 hoặc ≥ 75
    "counter_trend_penalty": 8,        # Phạt -8 điểm khi CT (tăng từ -5)
}

# ── XAUUSD — Ngưỡng cân bằng giữa số lệnh và chất lượng ─────────────────────
# Root cause v5.10b: XAUUSD SELL 00:01 UTC, ADX=21.3, 3/9 conf → passed → SL -$9.93
# Root cause v5.12: XAUUSD SELL Score=47, news_score=+0.159 (weakly bullish), MS=NEUTRAL → SL -$8.77
#   Threshold=45, Score=47 barely passed → Fix: raise min_total_score 45→50
if SYMBOL == "XAUUSD":
    SIGNAL_CONFIG["min_technical_confirmations"] = 5   # XAUUSD: 4→5 (v5.26: đảm bảo đa số xác nhận)
    SIGNAL_CONFIG["min_total_score"] = 60              # XAUUSD: 50→60 (v5.26: chỉ vào khi signal mạnh)
    SIGNAL_CONFIG["min_direction_score"] = 30          # XAUUSD: 30
    SIGNAL_CONFIG["adx_weak_score_penalty"] = 5        # +5 khi ADX yếu (tăng 4→5)
    SIGNAL_CONFIG["min_adx_to_trade"] = 22             # XAUUSD: tăng 20→22 (ADX=21.3 → blocked)
    SIGNAL_CONFIG["news_headwind_penalty"] = 10        # Bật lại: +10 khi news ngược tech
    RISK_CONFIG["daily_loss_limit_pct"] = 10.0         # XAUUSD: 4→10% (v5.23: mỗi bot/mã giới hạn 10%)

# ── USDJPY — Ngưỡng cao hơn vì USD/JPY nhạy cảm với tin tức Mỹ/Nhật ─────────
if SYMBOL == "USDJPY":
    SIGNAL_CONFIG["min_technical_confirmations"] = 5   # USDJPY: 3→5 (v5.26: loại entry yếu score=50-65)
    SIGNAL_CONFIG["min_total_score"] = 60              # USDJPY: 50→60 (v5.26: 4 lỗ liên tiếp score margin mỏng)
    SIGNAL_CONFIG["min_direction_score"] = 30          # USDJPY: 30 (lowered)
    SIGNAL_CONFIG["adx_weak_score_penalty"] = 5        # +5 khi ADX yếu
    SIGNAL_CONFIG["min_adx_to_trade"] = 20             # USDJPY: 22→20 (v5.22: ADX thực tế 21.3-21.7, cần hạ để vào được)
    SIGNAL_CONFIG["news_headwind_penalty"] = 10        # USDJPY: 10 (lowered từ 12)
    RISK_CONFIG["min_lot"] = 0.10                      # USDJPY: 0.1 lot (tăng từ 0.05)
    RISK_CONFIG["pip_value_per_lot"] = None            # USDJPY: dùng MetaAPI tick_value (thay đổi theo tỷ giá)
    RISK_CONFIG["daily_loss_limit_pct"] = 10.0         # USDJPY: 4→10% (v5.23: mỗi bot/mã giới hạn 10%)

# ─── CẤU HÌNH RANGE TRADING (Sideways Market) ────────────────────────────────
# Khi ADX < 20 (thị trường sideway), bot sẽ BUY gần support và SELL gần resistance
# với lot nhỏ cố định và TP ngắn để tối ưu hóa trong giai đoạn ranging.
RANGE_CONFIG = {
    "enabled": True,                  # Bật/tắt range trading
    "adx_threshold": 20,              # ADX < 20 = sideways
    "lookback_candles": 50,           # Số nến để xác định swing high/low
    "min_swing_touches": 2,           # Tối thiểu 2 swing high + 2 swing low để xác nhận range
    "proximity_pct": 0.15,            # % range width để coi là "gần" S/R (0.15 = 15%, tăng chất lượng entry)
    "tp_pct": 0.45,                   # TP = 45% chiều rộng range
    "sl_atr_mult": 0.8,               # SL = 0.8 × ATR bên ngoài S/R
    # ── Lot size theo symbol (khác nhau vì pip value khác nhau) ──────────────
    "lot_xauusd": 0.02,               # XAUUSD: 0.02 lot (ăn ngắn, vàng biến động $0.01/pip)
    "lot_usdjpy": 0.10,               # USDJPY: 0.10 lot (chuẩn min lot USDJPY)
    "lot_default": 0.02,              # Fallback cho symbol khác
    # ─────────────────────────────────────────────────────────────────────────
    "min_width_atr": 1.5,             # Range tối thiểu 1.5 × ATR (loại range quá hẹp)
    "max_width_atr": 8.0,             # Range tối đa 8.0 × ATR (loại biến động lớn)
    "breakout_vol_mult": 1.8,         # Volume spike ≥ 1.8× avg = breakout signal
    "breakout_adx_rising": 5.0,       # ADX tăng ≥ 5 pts trong 5 nến = pre-breakout
    "cooldown_minutes": 8,            # 15→8 (v5.27): vào lệnh nhanh hơn trong sideway
    "max_trades_per_range": 3,        # 1→3 (v5.27): cho phép 3 lần entry cùng level mỗi ngày
    # ── Oscillator confirmation (đảm bảo không BUY khi overbought) ───────────
    # v5.18b: Tăng ngưỡng để lọc momentum mạnh (Stoch=76 rising → SELL wrongly triggered SL -$0.49)
    "stoch_buy_max": 30,              # BUY tại support: Stochastic phải ≤ 30 (thực sự oversold)
    "stoch_sell_min": 70,             # SELL tại resistance: Stochastic phải ≥ 70 (thực sự overbought)
    "rsi_buy_max": 40,                # BUY tại support: RSI phải ≤ 40
    "rsi_sell_min": 60,               # SELL tại resistance: RSI phải ≥ 60
    # ── Breakout trading (khi giá thoát khỏi range với momentum) ─────────────
    "breakout_enabled": True,         # Bật breakout trading (vào lệnh khi giá phá range)
    "breakout_min_closes": 3,         # ≥ 3/5 nến đóng ngoài S/R = breakout xác nhận
    "breakout_sl_atr": 1.5,           # SL = 1.5×ATR phía bên kia S/R (đủ chịu retest sau breakout)
    # v5.25b: Đổi sang R:R cố định thay vì range_width×% (tránh TP quá xa khi range rộng)
    # Root cause: range_width=54pts → TP=43pts, SL=6.4pts → R:R=6.74 (không thực tế, SL quá hẹp)
    "breakout_tp_rr": 2.5,            # TP = SL_dist × 2.5 (R:R cố định 2.5) — dùng khi retest disabled
    "breakout_tp_pct": 0.80,          # Giữ lại để không lỗi code (không dùng nữa)
    "breakout_min_rr": 1.5,           # R:R tối thiểu 1.5 cho breakout trade
    "breakout_vol_min": 0.8,          # Vol tối thiểu 0.8× avg (không vào khi volume quá thấp)
    "breakout_max_dist_atr": 1.0,     # 1.5→1.0 (v5.27): không chase breakout quá xa level
    "max_breakout_per_range": 1,      # Tối đa 1 breakout trade per S/R level
    "lot_btcusd": 0.05,               # BTCUSD: 0.05 lot (BTC biến động mạnh, lot nhỏ)
    # ── Quality filters (v5.26): ngăn false breakout khi trend yếu ──────────
    # Root cause: USDJPY BUY ADX=23.2 (no trend), +DI/−DI=1.67× (weak) → SL
    "breakout_min_adx": 28,           # ADX tối thiểu để breakout hợp lệ (trend phải có)
    "breakout_min_di_ratio": 1.8,     # DI direction phải dominant ≥ 1.8× DI ngược
    # ── Retest entry mode (v5.27): chờ giá retest lại broken level ──────────
    # Gold standard: entry tại broken level khi nó hold = SL nhỏ, R:R tốt hơn
    # Thay vì chase entry ngay khi breakout detect (xa level, SL rộng)
    "breakout_adx_delta_min": 2.0,    # ADX phải tăng ≥ 2pts/5 nến (trend đang tăng tốc)
    "breakout_retest_enabled": True,  # Chờ retest broken level thay vì entry ngay lập tức
    "breakout_retest_buffer_atr": 0.3, # Retest zone: level ± 0.3×ATR
    "breakout_retest_timeout": 10,    # Hủy pending nếu không có retest sau 10 cycles (~50 phút)
    "breakout_retest_sl_atr": 0.5,    # SL retest entry: 0.5×ATR (tight, entry chính xác)
    "breakout_retest_tp_rr": 1.5,     # 3.0→1.5 (v5.27b): target profit ~$10-15/lệnh, hit rate cao hơn
    # v5.28: HTF alignment — block counter-trend breakout (BUY khi HTF=SELL = high SL risk)
    # Root cause: XAUUSD BUY retest @ 5029.47 với HTF=H1(SELL) suốt → SL hit + no notification
    "breakout_require_htf_align": True,  # True: BUY cần HTF=BUY/NEUTRAL, SELL cần HTF=SELL/NEUTRAL
    # v5.27: tp_pct hạ để range TP hit rate cao hơn (~35% bounce vs 45% trước)
    "tp_pct": 0.35,                   # 0.45→0.35 (v5.27): TP thực tế hơn, hit rate ~70%
}

# ── BTCUSD — Bitcoin, volatile cao, chỉ trade khi balance >= $1000 ────────────
# BTC biến động 3-8% / ngày → cần SL rộng hơn (ATR×2), score cao hơn (50),
# và balance đủ lớn để tránh stop-out: min $1000.
#
# v5.14 fixes (2026-03-07):
#   - min_total_score 55→50: BTC M5 market hiện tại cho max score ~54, 55 quá strict
#   - min_adx_to_trade 22→18: BTC ADX thường 19-24 trong ranging phase, 22 block quá nhiều
#   - vol_ratio_hard_block 0.15→0.03: Crypto TICK volume nhảy 0.01x khi nến vừa mở (1 tick đầu)
#     Broker MT5 đo tick volume (số lần giá thay đổi), không phải USD volume
#     → threshold 0.15x không phù hợp cho crypto, chỉ block khi vol=0 thực sự
if SYMBOL == "BTCUSD":
    SIGNAL_CONFIG["min_technical_confirmations"] = 4   # BTC: 4/9 xác nhận tối thiểu
    SIGNAL_CONFIG["min_total_score"] = 50              # BTC: 55→50 (market max ~54, v5.14)
    SIGNAL_CONFIG["min_direction_score"] = 35          # BTC: direction threshold
    SIGNAL_CONFIG["adx_weak_score_penalty"] = 5        # +5 khi ADX yếu
    SIGNAL_CONFIG["min_adx_to_trade"] = 18             # BTC: 22→18 (ADX thực tế 19-23, v5.14)
    SIGNAL_CONFIG["news_headwind_penalty"] = 12        # BTC: tin tức ảnh hưởng mạnh hơn
    SIGNAL_CONFIG["session_filter_enabled"] = False    # BTC: 24/7, không lọc phiên
    SIGNAL_CONFIG["no_news_score_bonus"] = 10          # BTC: cần tech mạnh hơn nếu không có tin
    SIGNAL_CONFIG["vol_ratio_hard_block"] = 0.03       # BTC: 0.15→0.03 (tick vol crypto, v5.14)
    SIGNAL_CONFIG["contradiction_penalty"] = 0         # BTC: crypto news luôn mâu thuẫn → không phạt (v5.21)
    RISK_CONFIG["min_lot"] = 0.01                      # BTC: 0.05→0.01 (v5.28: micro lot để fit $10 cap)
    RISK_CONFIG["atr_sl_multiplier"] = 1.5             # BTC: 2.0→1.5 (v5.28: tighter SL = ít risk hơn)
    RISK_CONFIG["atr_tp_multiplier"] = 1.5             # BTC: 2.0→1.5 (v5.28: cân xứng với SL)
    RISK_CONFIG["min_balance_to_trade"] = 100.0        # BTC: 1000→100 (v5.21: trade khi balance ≥ $100)
    RISK_CONFIG["pip_value_per_lot"] = 1.0             # BTC: fix 100→1 (1lot=1BTC, $1move=$1P&L, không phải $100)
    RISK_CONFIG["daily_loss_limit_pct"] = 10.0         # BTC: 4→10% (v5.22: small account, SL ~$10 = 8-10% bình thường)
    RISK_CONFIG["max_sl_usd"] = 10.0                   # BTC: v5.28 — hard cap: SL risk tối đa $10/lệnh

# ─── CẤU HÌNH NGUỒN TIN TỨC ──────────────────────────────────────────────────
# Sử dụng TỐI ĐA 3 nguồn để tăng độ chính xác của sentiment
NEWS_CONFIG = {
    # ── Nguồn 1: Finnhub (tin tức chung & forex) ──────────────────────────────
    "finnhub_api_key": "d6fujs1r01qqnmbq3a6gd6fujs1r01qqnmbq3a70",
    # Đăng ký miễn phí: https://finnhub.io/register (60 calls/phút)

    # ── Nguồn 2: Alpha Vantage (tin tức & sentiment có điểm sẵn) ─────────────
    "alphavantage_api_key": "Y2X8MRYGOCDVGIRP",
    # Đăng ký miễn phí: https://www.alphavantage.co/support/#api-key (25 calls/ngày free tier)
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

    "news_max_age_hours": 24,    # Tin trong 24 giờ — Asian session 08:00 UTC chỉ có 3 bài trong 12h
    "news_count": 100,            # Finnhub general có 100 bài, lấy hết để đọc nhiều nhất có thể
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
    # v5.22: Per-symbol log — 3 bot không lẫn vào 1 file, dễ đọc và phân tích hơn
    # Trước: 3 bot viết chung trading_bot.log → 110K+ dòng lẫn lộn, rotate mất data cũ
    "log_file": f"logs/trading_bot_{SYMBOL}.log",
    "max_log_size_mb": 50,   # 20→50MB: giữ lịch sử lâu hơn, ít rotate hơn
    "backup_count": 10,      # 10 × 50MB = 500MB history per symbol
    "console_output": True,
}
