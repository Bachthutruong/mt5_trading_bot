from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
import os
import json
import pandas as pd
from datetime import datetime
import mt5_api as mt5
from config import SYMBOL, METAAPI_CONFIG, ACCOUNTS_CONFIG
import uvicorn
import threading
from typing import List, Optional

app = FastAPI(title="MT5 Bot Dashboard API")

# Enable CORS for Vercel
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Multi-Account State ───────────────────────────────────────────────────────
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_ACTIVE_ACCOUNT_FILE = os.path.join(_BASE_DIR, "data", "active_account.json")

def _load_active_account_id() -> str:
    try:
        if os.path.exists(_ACTIVE_ACCOUNT_FILE):
            with open(_ACTIVE_ACCOUNT_FILE) as f:
                saved = json.load(f).get("account_id", "")
                if saved and any(a["id"] == saved for a in ACCOUNTS_CONFIG):
                    return saved
    except Exception:
        pass
    # Use default account from config
    for acc in ACCOUNTS_CONFIG:
        if acc.get("default"):
            return acc["id"]
    return ACCOUNTS_CONFIG[0]["id"] if ACCOUNTS_CONFIG else METAAPI_CONFIG["account_id"]

def _save_active_account_id(account_id: str):
    os.makedirs(os.path.join(_BASE_DIR, "data"), exist_ok=True)
    with open(_ACTIVE_ACCOUNT_FILE, "w") as f:
        json.dump({"account_id": account_id}, f)

active_account_id = _load_active_account_id()

# Trạng thái kết nối
connection_status = {"status": "connecting", "message": "Đang khởi tạo kết nối MT5..."}

def background_init():
    global connection_status
    try:
        acc_id = active_account_id
        acc_info = next((a for a in ACCOUNTS_CONFIG if a["id"] == acc_id), {})
        acc_name = acc_info.get("name", acc_id[:8])
        print(f"🚀 [Background] Khởi tạo kết nối MT5 → {acc_name}...")
        success = mt5.initialize(token=METAAPI_CONFIG["token"], account_id=acc_id)
        if success:
            connection_status = {"status": "ok", "message": f"✅ Đã kết nối: {acc_name}"}
            print(f"✅ Kết nối MT5 thành công: {acc_name}")
        else:
            connection_status = {"status": "error", "message": f"❌ Kết nối thất bại: {acc_name}"}
            print(f"❌ Kết nối MT5 thất bại: {acc_name}")
    except Exception as e:
        connection_status = {"status": "error", "message": f"❌ Lỗi: {str(e)}"}
        print(f"❌ Lỗi khởi tạo: {e}")

@app.on_event("startup")
def startup_event():
    # Chạy khởi tạo trong thread riêng để không chặn Web Server
    threading.Thread(target=background_init, daemon=True).start()

@app.get("/api/health")
def health():
    return {
        "status": connection_status["status"],
        "message": connection_status["message"],
        "active_account_id": active_account_id,
        "timestamp": datetime.now().isoformat()
    }

# ─── Account Management Endpoints ─────────────────────────────────────────────
@app.get("/api/accounts")
def get_accounts():
    """Danh sách các tài khoản có thể kết nối."""
    return [
        {
            "id": a["id"],
            "name": a["name"],
            "mt5_login": a["mt5_login"],
            "active": a["id"] == active_account_id
        }
        for a in ACCOUNTS_CONFIG
    ]

@app.post("/api/switch-account")
def switch_account(account_id: str):
    """Chuyển sang tài khoản khác và kết nối lại."""
    global active_account_id, connection_status
    if not any(a["id"] == account_id for a in ACCOUNTS_CONFIG):
        raise HTTPException(status_code=400, detail=f"Unknown account_id: {account_id}")
    active_account_id = account_id
    _save_active_account_id(account_id)
    connection_status = {"status": "connecting", "message": "Đang kết nối lại..."}
    threading.Thread(target=background_init, daemon=True).start()
    acc_info = next((a for a in ACCOUNTS_CONFIG if a["id"] == account_id), {})
    return {"status": "ok", "active_account_id": account_id, "name": acc_info.get("name", "")}

@app.get("/api/account")
def get_account():
    acc = mt5.account_info()
    if not acc:
        raise HTTPException(status_code=500, detail="Could not fetch account info")

    return {
        "login": acc.login,
        "server": acc.server,
        "balance": acc.balance,
        "equity": acc.equity,
        "margin": acc.margin,
        "margin_free": acc.margin_free,
        "leverage": acc.leverage,
        "currency": getattr(acc, "currency", "USD")
    }

@app.get("/api/positions")
def get_positions(symbol: Optional[str] = None):
    # If symbol is provided, filter; otherwise get all positions
    positions = mt5.positions_get(symbol=symbol) if symbol else mt5.positions_get()
    if not positions:
        return []

    return [
        {
            "ticket": p.ticket,
            "symbol": p.symbol,
            "type": "BUY" if p.type == 0 else "SELL",
            "volume": p.volume,
            "price_open": p.price_open,
            "price_current": p.price_current,
            "sl": p.sl,
            "tp": p.tp,
            "profit": p.profit,
            "comment": p.comment
        } for p in positions
    ]

@app.get("/api/history")
def get_history(days: int = 7, symbol: Optional[str] = None):
    from datetime import timedelta
    time_to = datetime.now()
    time_from = time_to - timedelta(days=days)

    deals = mt5.history_deals_get(time_from.timestamp(), time_to.timestamp())
    if not deals:
        return []

    # Filter for closing deals associated with the bot
    history = []
    for d in deals:
        if d.entry == 1: # DEAL_ENTRY_OUT
            if symbol and d.symbol != symbol:
                continue
            history.append({
                "ticket": d.ticket,
                "position_id": d.position_id,
                "symbol": d.symbol,
                "type": "BUY" if d.type == 1 else "SELL", # Opposite of entry type for close
                "price": d.price,
                "volume": d.volume,
                "profit": d.profit,
                "comment": d.comment,
                "reason": d.reason,
                "time": datetime.fromtimestamp(d.time).strftime('%Y-%m-%d %H:%M:%S')
            })
    return history

@app.get("/api/symbols")
def get_active_symbols():
    """Lấy danh sách các mã đang có log hoặc đang có lệnh mở."""
    symbols = set()

    # 1. Check logs directory
    logs_dir = os.path.join(_BASE_DIR, "logs")
    if os.path.exists(logs_dir):
        for f in os.listdir(logs_dir):
            if f.startswith("trading_bot_") and f.endswith(".log"):
                s = f.replace("trading_bot_", "").replace(".log", "").split(".")[0]
                if s:
                    symbols.add(s)

    # 2. Check open positions
    pos = mt5.positions_get()
    if pos:
        for p in pos:
            symbols.add(p.symbol)

    # Always include the default symbol
    symbols.add(SYMBOL)

    return sorted(list(symbols))

@app.get("/api/logs")
def get_logs(symbol: str = Query(None), lines: int = 100):
    if not symbol:
        symbol = SYMBOL

    # Try per-symbol log first (v5.22 format)
    log_file = os.path.join(_BASE_DIR, "logs", f"trading_bot_{symbol}.log")
    if not os.path.exists(log_file):
        log_file = os.path.join(_BASE_DIR, "logs", f"bot_{symbol}_stderr.log")
    if not os.path.exists(log_file):
        log_file = os.path.join(_BASE_DIR, "logs", "trading_bot.log")

    if not os.path.exists(log_file):
        return [f"Log for {symbol} not found."]

    try:
        with open(log_file, "r") as f:
            content = f.readlines()
            return content[-lines:]
    except Exception as e:
        return [f"Error reading log: {str(e)}"]

@app.get("/api/news")
def get_news(symbol: str = Query(None)):
    """Trả về kết quả phân tích tin tức mới nhất cho mỗi symbol."""
    symbols = [symbol] if symbol else ["XAUUSD", "USDJPY", "BTCUSD"]
    result = {}
    for sym in symbols:
        state_file = os.path.join(_BASE_DIR, "data", f"news_{sym}.json")
        if os.path.exists(state_file):
            try:
                with open(state_file, "r", encoding="utf-8") as f:
                    result[sym] = json.load(f)
            except Exception:
                result[sym] = None
        else:
            result[sym] = None
    if symbol:
        return result.get(symbol) or {}
    return result

@app.post("/api/symbols/add")
def add_symbol(symbol: str):
    """Ghi nhận yêu cầu thêm mã. Ở bản hiện tại, nó chỉ trả về confirm."""
    # Trong tương lai có thể viết vào config hoặc start process mới
    return {"status": "success", "message": f"Yêu cầu thêm mã {symbol} đã được ghi nhận. Hãy khởi động bot cho mã này qua start_bot.sh với env BOT_SYMBOL={symbol}"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
