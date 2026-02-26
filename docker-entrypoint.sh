#!/bin/bash
# ╔══════════════════════════════════════════════════════════════╗
# ║      DOCKER ENTRYPOINT: Khởi động MT5 Terminal + Bot        ║
# ╚══════════════════════════════════════════════════════════════╝

set -e

echo "╔══════════════════════════════════════════════════════╗"
echo "║  MT5 Trading Bot - Docker Container Starting...     ║"
echo "╚══════════════════════════════════════════════════════╝"

# ─── 1. Dọn dẹp lock files cũ (fix lỗi restart) ──────────────────────────────
rm -f /tmp/.X99-lock /tmp/.X11-unix/X99 2>/dev/null || true

# ─── 2. Khởi động Virtual Display (Xvfb) ──────────────────────────────────────
echo "📺 Khởi động virtual display (Xvfb)..."
Xvfb :99 -screen 0 1024x768x16 &
XVFB_PID=$!
sleep 2

export DISPLAY=:99

# ─── 3. Kiểm tra Wine hoạt động không ─────────────────────────────────────────
echo "🔍 Kiểm tra Wine..."
if wine --version 2>/dev/null; then
    echo "   ✅ Wine OK"
else
    echo "   ⚠️  Wine không chạy được!"
    echo "   Kiểm tra: Docker Desktop → Settings → General"
    echo "   ✅ Bật 'Use Rosetta for x86_64/amd64 emulation'"
    echo "   Sau đó: docker compose down && docker compose build && docker compose up -d"
    exit 1
fi

# ─── 4. Khởi tạo Wine prefix nếu chưa có ─────────────────────────────────────
if [ ! -d "$WINEPREFIX/drive_c" ]; then
    echo "🔧 Khởi tạo Wine prefix lần đầu..."
    WINEARCH=win32 wineboot --init 2>/dev/null || true
    sleep 5
    wineserver --wait 2>/dev/null || true
fi

# ─── 5. Tìm và khởi động MT5 Terminal ─────────────────────────────────────────
echo "📈 Tìm MT5 Terminal..."

MT5_EXE=""
# Tìm trong Wine prefix
MT5_EXE=$(find "$WINEPREFIX" -name "terminal64.exe" -type f 2>/dev/null | head -1)
if [ -z "$MT5_EXE" ]; then
    MT5_EXE=$(find "$WINEPREFIX" -name "terminal.exe" -type f 2>/dev/null | head -1)
fi

if [ -z "$MT5_EXE" ]; then
    echo "⚠️  Không tìm thấy MT5 Terminal!"
    echo "   Đang thử cài đặt MT5..."
    
    # Thử tải và cài MT5
    if [ -f /tmp/mt5setup.exe ]; then
        wine /tmp/mt5setup.exe /auto 2>/dev/null || true
        sleep 20
        wineserver --wait 2>/dev/null || true
        MT5_EXE=$(find "$WINEPREFIX" -name "terminal64.exe" -o -name "terminal.exe" -type f 2>/dev/null | head -1)
    fi
    
    if [ -z "$MT5_EXE" ]; then
        echo "   ❌ Vẫn không tìm thấy MT5."
        echo "   Bot sẽ chạy nhưng không kết nối được MT5."
    fi
fi

if [ -n "$MT5_EXE" ]; then
    echo "   ✅ Tìm thấy: $MT5_EXE"
    echo "📈 Khởi động MT5 Terminal..."
    wine "$MT5_EXE" /portable &
    MT5_PID=$!
    echo "   ⏳ Chờ MT5 khởi động (30 giây)..."
    sleep 30
    
    if kill -0 $MT5_PID 2>/dev/null; then
        echo "   ✅ MT5 Terminal đang chạy (PID: $MT5_PID)"
    else
        echo "   ⚠️  MT5 có thể chưa sẵn sàng. Bot sẽ retry kết nối."
    fi
fi

echo ""
echo "╔══════════════════════════════════════════════════════╗"
echo "║  🤖 Khởi chạy Trading Bot...                        ║"
echo "╚══════════════════════════════════════════════════════╝"
echo ""

# ─── 6. Chạy Bot ──────────────────────────────────────────────────────────────
exec "$@"
