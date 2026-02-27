#!/bin/bash
# ╔══════════════════════════════════════════════════════════════╗
# ║   START BOT: Khởi động MT5 Terminal + Bot (headless)        ║
# ║   MT5 chạy ngầm — bạn không cần mở gì cả                  ║
# ╚══════════════════════════════════════════════════════════════╝

export WINEDEBUG=-all
export WINEPREFIX=/root/.wine
export DISPLAY=:99
export PYTHONIOENCODING=utf-8

LOG_PREFIX="$(date '+%Y-%m-%d %H:%M:%S')"

# ─── 1. KHỞI ĐỘNG XVFB (MÀN HÌNH ẢO) ────────────────────────────────────────
# Kill Xvfb cũ nếu có
pkill -f "Xvfb :99" 2>/dev/null || true
sleep 1

Xvfb :99 -screen 0 1024x768x16 -ac +extension GLX +render -noreset &
XVFB_PID=$!
sleep 2
echo "$LOG_PREFIX | Display: $DISPLAY | WINEPREFIX: $WINEPREFIX"

# ─── 2. KILL MT5 CŨ NẾU CÒN CHẠY ────────────────────────────────────────────
wineserver -k 2>/dev/null || true
sleep 2

# ─── 3. KHỞI ĐỘNG MT5 TERMINAL VỚI THÔNG TIN ĐĂNG NHẬP ──────────────────────
MT5_EXE="$WINEPREFIX/drive_c/Program Files/MetaTrader 5/terminal64.exe"

if [ -f "$MT5_EXE" ]; then
    echo "$LOG_PREFIX | Khởi động MT5 Terminal..."
    
    # Khởi động MT5 với đăng nhập tự động
    # /login:... /password:... /server:... để MT5 tự đăng nhập
    wine "$MT5_EXE" \
        /login:463028636 \
        /password:Vuduybach2909@ \
        /server:Exness-MT5Trial17 \
        &
    
    MT5_PID=$!
    echo "$LOG_PREFIX | MT5 PID: $MT5_PID"
    
    # Chờ MT5 khởi động + đăng nhập broker (cần 30-60 giây)
    echo "$LOG_PREFIX | Chờ MT5 khởi động + đăng nhập (60 giây)..."
    sleep 60
    
    # Kiểm tra MT5 còn chạy không
    if kill -0 $MT5_PID 2>/dev/null; then
        echo "$LOG_PREFIX | ✅ MT5 Terminal đang chạy (PID: $MT5_PID)"
    else
        echo "$LOG_PREFIX | ⚠️ MT5 Terminal có thể đã crash, thử tiếp..."
    fi
else
    echo "$LOG_PREFIX | ❌ Không tìm thấy MT5: $MT5_EXE"
    echo "$LOG_PREFIX | Chạy: bash deploy.sh --setup"
    exit 1
fi

# ─── 4. CHẠY PYTHON BOT (QUA WINE PYTHON) ────────────────────────────────────
WINPY="$WINEPREFIX/drive_c/Python39/python.exe"

if [ ! -f "$WINPY" ]; then
    echo "$LOG_PREFIX | ❌ Wine Python không tìm thấy: $WINPY"
    exit 1
fi

echo "$LOG_PREFIX | Khởi động Python bot..."
cd /opt/mt5bot

# Chạy bot — exec để main process là Python (systemd theo dõi được)
exec wine "$WINPY" main.py
