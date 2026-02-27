"""
╔══════════════════════════════════════════════════════════════╗
║        MT5 TRADING BOT v2.0 - CONFIGURATION FILE            ║
║        Quant Developer: Professional Trading System          ║
╚══════════════════════════════════════════════════════════════╝
"""

# ─── CẤU HÌNH METAAPI (Cloud API — giải pháp chính) ───────────────────────────
# MetaAPI: https://app.metaapi.cloud/billing → nạp tiền để kích hoạt
METAAPI_CONFIG = {
    "token": "eyJhbGciOiJSUzUxMiIsInR5cCI6IkpXVCJ9.eyJfaWQiOiI5ZjM5ZWZlZDNiNTBlYzFjMGNkOWM5OWQ0NWYyZTVhOCIsImFjY2Vzc1J1bGVzIjpbeyJpZCI6InRyYWRpbmctYWNjb3VudC1tYW5hZ2VtZW50LWFwaSIsIm1ldGhvZHMiOlsidHJhZGluZy1hY2NvdW50LW1hbmFnZW1lbnQtYXBpOnJlc3Q6cHVibGljOio6KiJdLCJyb2xlcyI6WyJyZWFkZXIiLCJ3cml0ZXIiXSwicmVzb3VyY2VzIjpbIio6JFVTRVJfSUQkOioiXX0seyJpZCI6Im1ldGFhcGktcmVzdC1hcGkiLCJtZXRob2RzIjpbIm1ldGFhcGktYXBpOnJlc3Q6cHVibGljOio6KiJdLCJyb2xlcyI6WyJyZWFkZXIiLCJ3cml0ZXIiXSwicmVzb3VyY2VzIjpbIio6JFVTRVJfSUQkOioiXX0seyJpZCI6Im1ldGFhcGktcnBjLWFwaSIsIm1ldGhvZHMiOlsibWV0YWFwaS1hcGk6d3M6cHVibGljOio6KiJdLCJyb2xlcyI6WyJyZWFkZXIiLCJ3cml0ZXIiXSwicmVzb3VyY2VzIjpbIio6JFVTRVJfSUQkOioiXX0seyJpZCI6Im1ldGFhcGktcmVhbC10aW1lLXN0cmVhbWluZy1hcGkiLCJtZXRob2RzIjpbIm1ldGFhcGktYXBpOndzOnB1YmxpYzoqOioiXSwicm9sZXMiOlsicmVhZGVyIiwid3JpdGVyIl0sInJlc291cmNlcyI6WyIqOiRVU0VSX0lEJDoqIl19LHsiaWQiOiJtZXRhc3RhdHMtYXBpIiwibWV0aG9kcyI6WyJtZXRhc3RhdHMtYXBpOnJlc3Q6cHVibGljOio6KiJdLCJyb2xlcyI6WyJyZWFkZXIiLCJ3cml0ZXIiXSwicmVzb3VyY2VzIjpbIio6JFVTRVJfSUQkOioiXX0seyJpZCI6InJpc2stbWFuYWdlbWVudC1hcGkiLCJtZXRob2RzIjpbInJpc2stbWFuYWdlbWVudC1hcGk6cmVzdDpwdWJsaWM6KjoqIl0sInJvbGVzIjpbInJlYWRlciIsIndyaXRlciJdLCJyZXNvdXJjZXMiOlsiKjokVVNFUl9JRCQ6KiJdfSx7ImlkIjoiY29weWZhY3RvcnktYXBpIiwibWV0aG9kcyI6WyJjb3B5ZmFjdG9yeS1hcGk6cmVzdDpwdWJsaWM6KjoqIl0sInJvbGVzIjpbInJlYWRlciIsIndyaXRlciJdLCJyZXNvdXJjZXMiOlsiKjokVVNFUl9JRCQ6KiJdfSx7ImlkIjoibXQtbWFuYWdlci1hcGkiLCJtZXRob2RzIjpbIm10LW1hbmFnZXItYXBpOnJlc3Q6ZGVhbGluZzoqOioiLCJtdC1tYW5hZ2VyLWFwaTpyZXN0OnB1YmxpYzoqOioiXSwicm9sZXMiOlsicmVhZGVyIiwid3JpdGVyIl0sInJlc291cmNlcyI6WyIqOiRVU0VSX0lEJDoqIl19LHsiaWQiOiJiaWxsaW5nLWFwaSIsIm1ldGhvZHMiOlsiYmlsbGluZy1hcGk6cmVzdDpwdWJsaWM6KjoqIl0sInJvbGVzIjpbInJlYWRlciJdLCJyZXNvdXJjZXMiOlsiKjokVVNFUl9JRCQ6KiJdfV0sImlnbm9yZVJhdGVMaW1pdHMiOmZhbHNlLCJ0b2tlbklkIjoiMjAyMTAyMTMiLCJpbXBlcnNvbmF0ZWQiOmZhbHNlLCJyZWFsVXNlcklkIjoiOWYzOWVmZWQzYjUwZWMxYzBjZDljOTlkNDVmMmU1YTgiLCJpYXQiOjE3NzIxMTUzMTh9.k2JYJAM_vv_HtOOjuZrK58OAj01kz5ZzhoH975epCLwNvVG77606qo-AzhdronjyM2NqKjAA2FJjBHb71FOHabccQVa9d_MYrp6srNElW59rvwf55ysiGsTsSyoLsgIHgQEE0x6amdhDTS-ayLJg4bK19K3idpIip9Tk1NPykybEU07S0VPR9gf7Mrk5lwDHU0ntEvx9LqajIE6KfXpJZIVwozV-g9dTXAurJl4l_fLRNmcxzHlWJ-rxN0I-jGOZcfglOcBWbQDKjGJYYrx20fY2BFH-twKWh4NrmyAAxiyuEN2KZRa75K0oSgWymU7ipOteWd7GaEXnVBK_CvrgYCnX5rCcaOlZclr1RgixrZ2bnkNP2LGs6rtZetaPfhqd6FqtRypLkaBh_eN_Ts7NIWJ60TLxrSo4-uFugyeIyL4GWwPQU96B2v7XQQ8GAYyDgHrvw3ONhAUqXVOauPCnP8maHb90mvDDqXxPTan-t8Cc0A6SE-jBCAbH42n072zf5hVsIMXReeGnxEc_mhB1VSsL59wackl_jmvszMmIUXE1h8HMm2jk1Ismb90JxGlsP01vQpypQrkNboF-swBlvAS3B73KXFVuhKLlWERWO41PgXBui-2Qa9gDLzuKBRHGM59mNAkT8-JzME8pQn-jRzIlXh9A1AZfAC4NUXcdFTA",
    "account_id": "938e9986-8110-4b67-a45c-6ba62299a121",
}

# Thông tin MT5 gốc (tham khảo)
MT5_CONFIG = {
    "login": 463028636,
    "password": "Vuduybach2909@",
    "server": "Exness-MT5Trial17",
}

# ─── CẤU HÌNH SYMBOL GIAO DỊCH ───────────────────────────────────────────────
SYMBOL      = "XAUUSD"    # Đổi thành EURUSD, BTCUSD, v.v. khi cần
TIMEFRAME   = "H1"        # Khung phân tích entry: M15, M30, H1, H4
TIMEFRAME_HTF = "H4"      # Higher Time Frame (xu hướng dài hạn) — xác nhận thêm

# ─── QUẢN LÝ VỐN & RỦI RO ───────────────────────────────────────────────────
RISK_CONFIG = {
    "risk_per_trade_pct": 2.0,      # % rủi ro mỗi lệnh (nâng lên 2% để tăng profit)
    "max_open_trades": 2,            # Tối đa 2 lệnh cùng lúc để kiểm soát rủi ro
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

    # Support & Resistance (số nến nhìn lại để tìm swing)
    "sr_lookback": 50,
    "sr_strength": 3,       # Số nến hai bên để xác nhận swing high/low

    # Số nến lấy từ MT5
    "candle_count": 600,
    "candle_count_htf": 300,  # Nến cho Higher Time Frame
}

# ─── CẤU HÌNH TÍN HIỆU VÀO LỆNH ─────────────────────────────────────────────
SIGNAL_CONFIG = {
    "min_sentiment_score": 0.20,        # Ngưỡng sentiment tối thiểu (cao hơn = thận trọng hơn)
    "min_technical_confirmations": 3,   # Tối thiểu 3/5 chỉ báo đồng thuận (RSI, MACD, EMA, BB, Stoch)
    "min_total_score": 60,              # Điểm tổng hợp tối thiểu (0-100) để vào lệnh
    "scan_interval_seconds": 30,        # Quét mỗi 30 giây trên khung H1
    "trade_cooldown_minutes": 20,       # Chờ 20 phút sau mỗi lệnh

    # Lọc theo phiên giao dịch (giờ UTC) — chỉ giao dịch khi thanh khoản cao
    "session_filter_enabled": True,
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

    # ── Từ khóa phân tích cho XAUUSD ──────────────────────────────────────────
    "keywords_bullish_gold": [
        # Macro / Fed
        "rate cut", "dovish", "fed pause", "quantitative easing", "QE",
        "low rates", "negative real yields",
        # Vĩ mô / Lạm phát
        "inflation", "CPI rise", "inflation surge", "stagflation", "hyperinflation",
        # Rủi ro / Safe haven
        "safe haven", "gold rally", "refuge", "flight to safety",
        "war", "conflict", "geopolitical", "crisis", "recession",
        "bank failure", "debt ceiling", "default risk",
        # Nhu cầu vàng
        "gold demand", "central bank buying", "gold reserves", "ETF inflows",
        "weak dollar", "dollar falls", "DXY drop",
    ],
    "keywords_bearish_gold": [
        # Macro / Fed
        "rate hike", "hawkish", "fed tightening", "quantitative tightening", "QT",
        "interest rate rise", "higher for longer",
        # Vĩ mô
        "CPI drop", "deflation", "disinflation", "inflation eases",
        # Rủi ro giảm
        "risk-on", "risk appetite", "stock rally", "equities surge",
        # USD mạnh
        "strong dollar", "dollar rally", "USD strength", "DXY rise",
        "bond yield rise", "treasury yield surge",
        # Vàng giảm
        "gold falls", "gold selloff", "profit taking", "gold bearish",
        "ETF outflows",
        # Kinh tế tốt
        "NFP beat", "jobs strong", "economic growth", "GDP beat",
    ],

    "news_max_age_hours": 4,     # Tin trong 4 giờ gần nhất
    "news_count": 30,             # Lấy tối đa 30 tin/nguồn
    "cache_minutes": 10,          # Cache 10 phút (tiết kiệm API calls)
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
