# 🤖 MT5 Trading Bot v2.0 — XAUUSD Professional System

> Bot giao dịch tự động chuyên nghiệp cho MetaTrader 5  
> **3 nguồn tin tức** + **5 chỉ báo kỹ thuật** + **Trailing Stop** + **Close Alert**

---

## 📁 Cấu trúc

```
Bot_MT5_Trading/
├── main.py                 # 🎯 Entry point — khởi động bot
├── config.py               # ⚙️  Cấu hình (MT5, API keys, Telegram, Risk)
├── news_analyzer.py        # 📰 Phân tích tin tức đa nguồn (3 API)
├── technical_analyzer.py   # 📊 5 chỉ báo + HTF + Pattern (Score 0-100)
├── risk_manager.py         # 💰 Tính lot size + lọc phiên + spread check
├── trade_executor.py       # ⚡ Gửi lệnh MT5 (auto filling + retry)
├── trade_monitor.py        # 👁️  Theo dõi close + Trailing Stop (thread)
├── notifier.py             # 🔔 Console + Telegram (vào/đóng/daily)
├── logger.py               # 📝 Rotating file logger
├── requirements.txt        # 📦 Thư viện Python
└── logs/                   # 📂 File log
```

---

## ⚡ Khởi chạy nhanh

```bash
# 1. Cài thư viện (trên Windows VPS)
pip install -r requirements.txt

# 2. Mở config.py → điền:
#    MT5_CONFIG:   login, password, server
#    Finnhub key:  finnhub_api_key (miễn phí: finnhub.io/register)
#    Telegram:     bot_token + chat_id

# 3. Mở MT5 terminal → bật Allow Automated Trading

# 4. Chạy
python main.py
```

---

## 🔄 Luồng hoạt động

```
┌─────────────────────────────────────────────────────────────┐
│  [30s/lần]  VÒNG LẶP PHÂN TÍCH                              │
│                                                             │
│  1. 📰 Tin tức (Finnhub + AlphaVantage + MarketAux)         │
│     → Weighted composite score (-1.0 → +1.0)               │
│     → Event blackout (ForexFactory lịch kinh tế)            │
│                                                             │
│  2. 📊 Kỹ thuật (RSI + MACD + EMA + BB + Stoch)            │
│     → Score 0-100 | HTF(H4) confirm | Candlestick pattern  │
│     → Support & Resistance động từ Swing High/Low          │
│                                                             │
│  3. 🔍 Đồng thuận: Tin = Tech + Score ≥ 60 + Conf ≥ 3/5   │
│                                                             │
│  4. ✅ Check: Phiên London/NY | Spread | Lệnh mở < 2       │
│                                                             │
│  5. 💰 Lot size (2% vốn) | SL/TP theo ATR + S&R            │
│                                                             │
│  6. 🚨 THÔNG BÁO → Console + Telegram                      │
│                                                             │
│  7. ⚡ Gửi lệnh MT5 (auto filling + retry requote)          │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│  [5s/lần]  TRADE MONITOR (Background Thread)                │
│                                                             │
│  • Phát hiện lệnh đóng → Telegram P&L (win/loss)           │
│  • Trailing Stop: tự dịch SL khi lãi ≥ 1×RR               │
│  • Daily limit: dừng khi thua 6% hoặc lãi 5%/ngày          │
│  • Báo cáo tổng kết cuối ngày (Win Rate, P&L tổng)         │
└─────────────────────────────────────────────────────────────┘
```

---

## 📊 5 Chỉ báo Kỹ thuật

| Chỉ báo                   | Điểm max | BUY                           | SELL                                 |
| ------------------------- | -------- | ----------------------------- | ------------------------------------ |
| **RSI(14)**               | 15       | RSI ≤ 30 (quá bán)            | RSI ≥ 70 (quá mua)                   |
| **MACD(12,26,9)**         | 20       | Crossover lên                 | Crossover xuống                      |
| **EMA(21/50/200)**        | 20       | Giá > 21 > 50 > 200           | Giá < 21 < 50 < 200                  |
| **Bollinger Bands(20,2)** | 15       | %B ≤ 0.05 (dưới lower)        | %B ≥ 0.95 (trên upper)               |
| **Stochastic(14,3)**      | 15       | K < 20 + cross up             | K > 80 + cross down                  |
| **HTF (H4)**              | 10       | EMA align bullish             | EMA align bearish                    |
| **Candle Pattern**        | 5        | Engulfing/Hammer/Morning Star | Engulfing/Shooting Star/Evening Star |
| **Tổng**                  | **100**  | ≥ 60 để vào BUY               | ≥ 60 để vào SELL                     |

---

## 📰 3 Nguồn Tin tức

| Nguồn             | Trọng số | Tính chất                       | Đăng ký                                                                                    |
| ----------------- | -------- | ------------------------------- | ------------------------------------------------------------------------------------------ |
| **Finnhub**       | 35%      | Keyword matching (tự phân tích) | [finnhub.io](https://finnhub.io/register) (miễn phí, 60 calls/phút)                        |
| **Alpha Vantage** | 40%      | NLP sentiment score sẵn         | [alphavantage.co](https://www.alphavantage.co/support/#api-key) (miễn phí, 500 calls/ngày) |
| **MarketAux**     | 25%      | Entity sentiment (GOLD, USD)    | [marketaux.com](https://www.marketaux.com) (miễn phí, 100 calls/ngày)                      |

---

## 🔔 Telegram Notifications

Bot gửi Telegram cho **MỌI sự kiện**:

| Sự kiện           | Emoji | Nội dung                                       |
| ----------------- | ----- | ---------------------------------------------- |
| **Vào lệnh**      | 🟢/🔴 | Symbol, hướng, giá, SL, TP, Lot, Source Scores |
| **Lệnh khớp**     | ✅    | Ticket #, giá thực, lot                        |
| **Đóng lệnh**     | 💚/💔 | Win/Loss, P&L, lý do đóng, daily stats         |
| **Trailing Stop** | ✨    | SL mới, giá hiện tại                           |
| **Daily Summary** | 📅    | Tổng P&L, Win Rate, W/L count                  |
| **Lỗi**           | 🚨    | Mô tả lỗi                                      |

---

## ⚠️ Về mục tiêu lợi nhuận

> **Giao dịch tài chính có rủi ro cao. Không có hệ thống nào đảm bảo lợi nhuận.**
>
> Bot được thiết kế để TỐI ƯU tỷ lệ thắng bằng cách:
>
> - Chỉ vào lệnh khi CÓ SỰ ĐỒNG THUẬN (tin tức + kỹ thuật)
> - Trailing Stop bảo vệ lợi nhuận
> - Daily loss limit bảo vệ vốn (dừng khi thua 6%)
> - R:R Ratio mặc định 1:2+ (mỗi lệnh thắng gấp đôi lệnh thua)
>
> **Khuyến nghị**: Test trên tài khoản DEMO ít nhất 2-4 tuần.

---

## 🖥️ Yêu cầu hệ thống

- **Windows VPS** (MT5 chỉ chạy trên Windows)
- **Python 3.9+**
- **MT5 terminal** đang chạy & đã đăng nhập
- **Internet ổn định** cho API calls
