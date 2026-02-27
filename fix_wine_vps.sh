#!/bin/bash
# ╔══════════════════════════════════════════════════════════════╗
# ║  FIX WINE VPS — Apply config mới và test IPC               ║
# ║  Chạy TRỰC TIẾP trên VPS: bash /opt/mt5bot/fix_wine_vps.sh ║
# ╚══════════════════════════════════════════════════════════════╝

set -e
BOT_DIR="/opt/mt5bot"
WINEPREFIX=/root/.wine

echo "╔══════════════════════════════════════════════════════╗"
echo "║  Fix Wine IPC cho MT5 Bot                           ║"
echo "╚══════════════════════════════════════════════════════╝"

# ─── THÔNG TIN MÔI TRƯỜNG ─────────────────────────────────────────────────────
echo ""
echo "📋 Môi trường:"
echo "   Wine:   $(wine --version 2>/dev/null || echo 'không có')"
echo "   OS:     $(lsb_release -ds 2>/dev/null || cat /etc/os-release | grep PRETTY | cut -d'"' -f2)"
echo "   Kernel: $(uname -r)"

# ─── DỪNG BOT ─────────────────────────────────────────────────────────────────
echo ""
echo "⏹️  Dừng bot và dọn dẹp..."
systemctl stop mt5bot 2>/dev/null || true
pkill -f "terminal64.exe" 2>/dev/null || true
pkill -f "python.exe" 2>/dev/null || true
pkill -f "wineserver" 2>/dev/null || true
killall Xvfb 2>/dev/null || true
sleep 3
echo "   Done."

# ─── CẬP NHẬT SYSTEMD SERVICE (thêm WINEESYNC=1, bỏ xvfb-run) ───────────────
echo ""
echo "⚙️  Cập nhật systemd service..."
cat > /etc/systemd/system/mt5bot.service << 'EOF'
[Unit]
Description=MT5 Trading Bot v2.0
After=network.target
Wants=network-online.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/mt5bot
Environment=WINEESYNC=1
Environment=WINEDEBUG=-all
Environment=WINEPREFIX=/root/.wine
Environment=PYTHONIOENCODING=utf-8

ExecStart=/opt/mt5bot/start_bot.sh

Restart=always
RestartSec=30

StandardOutput=append:/opt/mt5bot/logs/bot_stdout.log
StandardError=append:/opt/mt5bot/logs/bot_stderr.log

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
echo "   Service updated."

# ─── KIỂM TRA KERNEL HỖ TRỢ ESYNC ───────────────────────────────────────────
echo ""
echo "🔍 Kiểm tra kernel esync support..."
KERNEL_VER=$(uname -r | cut -d. -f1)
if [ "${KERNEL_VER:-0}" -ge 4 ]; then
    echo "   ✅ Kernel $(uname -r) hỗ trợ eventfd (WINEESYNC)"
else
    echo "   ⚠️  Kernel quá cũ, WINEESYNC có thể không hoạt động"
fi

# ─── TEST MT5 IPC TRỰC TIẾP ──────────────────────────────────────────────────
echo ""
echo "🔍 Test MT5 IPC với WINEESYNC=1..."

# Setup display
Xvfb :88 -screen 0 1024x768x16 &
sleep 3
export DISPLAY=:88
export WINEPREFIX=/root/.wine
export WINEDEBUG=-all
export WINEESYNC=1

# Start wineserver persistent
wineserver -f &
sleep 3
echo "   Wineserver started. Test mt5.initialize() (timeout 60s)..."

cd "$BOT_DIR"
timeout 90 wine C:\\Python39\\python.exe -c "
import MetaTrader5 as mt5, sys
print('Python version:', sys.version[:30])
try:
    ver = mt5.__version__
    print('MT5 lib version:', ver)
except:
    print('MT5 lib version: unknown')

path = r'C:\Program Files\MetaTrader 5\terminal64.exe'
print('Calling mt5.initialize(path=..., timeout=60000)...')
ok = mt5.initialize(path=path, timeout=60000)
print('Result:', ok)
print('Error:', mt5.last_error())
if ok:
    print('SUCCESS! Terminal info:', mt5.terminal_info())
    mt5.shutdown()
" 2>&1 || echo "   ERROR: timeout hoặc crash"

# Cleanup
kill %% 2>/dev/null || true
killall Xvfb 2>/dev/null || true
pkill -f "wineserver" 2>/dev/null || true
pkill -f "terminal64.exe" 2>/dev/null || true
sleep 2

# ─── KHỞI ĐỘNG LẠI BOT ───────────────────────────────────────────────────────
echo ""
echo "▶️  Khởi động lại bot với config mới..."
> /opt/mt5bot/logs/bot_stdout.log
> /opt/mt5bot/logs/bot_stderr.log
systemctl start mt5bot
sleep 5
echo ""
echo "📊 Trạng thái:"
systemctl status mt5bot --no-pager -l | head -20
echo ""
echo "╔══════════════════════════════════════════════════════╗"
echo "║  Theo dõi log:                                      ║"
echo "║    tail -f /opt/mt5bot/logs/bot_stderr.log          ║"
echo "╚══════════════════════════════════════════════════════╝"
