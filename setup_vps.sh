#!/bin/bash
# ╔══════════════════════════════════════════════════════════════╗
# ║   SETUP VPS: Cài đặt môi trường cho MT5 Trading Bot        ║
# ║   Chạy trên VPS (Ubuntu x86_64)                            ║
# ╚══════════════════════════════════════════════════════════════╝
#
# Script này được tự động chạy bởi deploy.sh
# KHÔNG CHẠY THỦ CÔNG trên Mac — chỉ chạy trên VPS

set -e

echo "╔══════════════════════════════════════════════════════╗"
echo "║  MT5 Trading Bot — Cài đặt VPS                     ║"
echo "╚══════════════════════════════════════════════════════╝"

# ─── 1. CẬP NHẬT HỆ THỐNG ────────────────────────────────────────────────────
echo ""
echo "📦 [1/7] Cập nhật hệ thống..."
apt-get update -y
apt-get upgrade -y
apt-get install -y wget curl gnupg2 software-properties-common \
    xvfb cabextract unzip p7zip-full screen htop

# ─── 2. CÀI WINE ─────────────────────────────────────────────────────────────
echo ""
echo "🍷 [2/7] Cài đặt Wine..."

# Kiểm tra nếu Wine đã cài
if command -v wine &>/dev/null; then
    echo "   Wine đã có: $(wine --version)"
else
    dpkg --add-architecture i386
    mkdir -pm755 /etc/apt/keyrings 2>/dev/null || true
    wget -q -O /etc/apt/keyrings/winehq-archive.key https://dl.winehq.org/wine-builds/winehq.key

    # Detect Ubuntu version
    UBUNTU_CODENAME=$(lsb_release -cs 2>/dev/null || echo "jammy")
    echo "   Ubuntu codename: $UBUNTU_CODENAME"

    # Thử tải sources cho đúng version, fallback về jammy
    wget -q -NP /etc/apt/sources.list.d/ \
        "https://dl.winehq.org/wine-builds/ubuntu/dists/${UBUNTU_CODENAME}/winehq-${UBUNTU_CODENAME}.sources" 2>/dev/null \
    || wget -q -NP /etc/apt/sources.list.d/ \
        "https://dl.winehq.org/wine-builds/ubuntu/dists/jammy/winehq-jammy.sources"

    apt-get update
    apt-get install -y --install-recommends winehq-stable || \
    apt-get install -y wine wine32 wine64
    echo "   ✅ Wine cài xong: $(wine --version)"
fi

# ─── 3. KHỞI TẠO WINE PREFIX ─────────────────────────────────────────────────
echo ""
echo "🔧 [3/7] Khởi tạo Wine prefix..."

export DISPLAY=:99
export WINEDEBUG=-all
export WINEPREFIX=/root/.wine

# Khởi động virtual display
Xvfb :99 -screen 0 1024x768x16 &
XVFB_PID=$!
sleep 2

if [ ! -d "$WINEPREFIX/drive_c" ]; then
    echo "   Tạo Wine prefix mới (win64)..."
    WINEARCH=win64 wineboot --init
    wineserver --wait
    echo "   ✅ Wine prefix OK"
else
    echo "   Wine prefix đã tồn tại"
fi

# ─── 4. CÀI PYTHON CHO WINDOWS (qua Wine) ────────────────────────────────────
echo ""
echo "🐍 [4/7] Cài Python 3.11 Windows (qua Wine)..."

PYTHON_CHECK=$(wine C:\\Python311\\python.exe --version 2>/dev/null || echo "NOT_FOUND")
if [[ "$PYTHON_CHECK" == *"3.11"* ]]; then
    echo "   Python đã có: $PYTHON_CHECK"
else
    echo "   Đang tải Python 3.11..."
    wget -q -O /tmp/python-installer.exe \
        "https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe"

    echo "   Đang cài đặt Python (có thể mất 1-2 phút)..."
    wine /tmp/python-installer.exe /quiet /passive \
        InstallAllUsers=1 PrependPath=1 \
        Include_pip=1 Include_test=0 \
        TargetDir=C:\\Python311

    wineserver --wait
    rm -f /tmp/python-installer.exe

    # Xác nhận
    wine C:\\Python311\\python.exe --version
    echo "   ✅ Python cài xong"
fi

# Tạo alias tiện ích
cat > /usr/local/bin/winpy << 'ENDSCRIPT'
#!/bin/bash
export DISPLAY=:99
export WINEDEBUG=-all
export WINEPREFIX=/root/.wine
wine C:\\Python311\\python.exe "$@"
ENDSCRIPT
chmod +x /usr/local/bin/winpy

cat > /usr/local/bin/winpip << 'ENDSCRIPT'
#!/bin/bash
export DISPLAY=:99
export WINEDEBUG=-all
export WINEPREFIX=/root/.wine
wine C:\\Python311\\Scripts\\pip.exe "$@"
ENDSCRIPT
chmod +x /usr/local/bin/winpip

# ─── 5. CÀI THƯ VIỆN PYTHON ──────────────────────────────────────────────────
echo ""
echo "📚 [5/7] Cài thư viện Python..."
winpip install --no-cache-dir MetaTrader5 pandas numpy requests python-dateutil pytz
wineserver --wait
echo "   ✅ Thư viện Python OK"

# ─── 6. CÀI MT5 TERMINAL ──────────────────────────────────────────────────────
echo ""
echo "📈 [6/7] Cài MetaTrader 5 Terminal..."

MT5_EXE=$(find "$WINEPREFIX" -name "terminal64.exe" -type f 2>/dev/null | head -1)
if [ -n "$MT5_EXE" ]; then
    echo "   MT5 đã có: $MT5_EXE"
else
    echo "   Đang tải MT5 installer..."
    wget -q -O /tmp/mt5setup.exe \
        "https://download.mql5.com/cdn/web/metaquotes.software.corp/mt5/mt5setup.exe"

    echo "   Đang cài MT5 (khoảng 30-60 giây)..."
    wine /tmp/mt5setup.exe /auto
    sleep 30
    wineserver --wait
    rm -f /tmp/mt5setup.exe

    MT5_EXE=$(find "$WINEPREFIX" -name "terminal64.exe" -type f 2>/dev/null | head -1)
    if [ -n "$MT5_EXE" ]; then
        echo "   ✅ MT5 đã cài: $MT5_EXE"
    else
        echo "   ⚠️  MT5 có thể chưa cài xong. Thử chạy lại script."
    fi
fi

# Dừng Xvfb tạm thời
kill $XVFB_PID 2>/dev/null || true

# ─── 7. TẠO SYSTEMD SERVICE (tự khởi động + auto-restart) ─────────────────────
echo ""
echo "⚙️  [7/7] Tạo systemd service..."

cat > /etc/systemd/system/mt5bot.service << 'EOF'
[Unit]
Description=MT5 Trading Bot v2.0
After=network.target
Wants=network-online.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/mt5bot
Environment=DISPLAY=:99
Environment=WINEDEBUG=-all
Environment=WINEPREFIX=/root/.wine

# Khởi động Xvfb trước, rồi MT5, rồi bot
ExecStartPre=/bin/bash -c 'rm -f /tmp/.X99-lock /tmp/.X11-unix/X99 2>/dev/null; Xvfb :99 -screen 0 1024x768x16 & sleep 2'
ExecStart=/usr/local/bin/winpy /opt/mt5bot/main.py

# Auto-restart nếu crash (chờ 30 giây)
Restart=on-failure
RestartSec=30

# Log
StandardOutput=append:/opt/mt5bot/logs/bot_stdout.log
StandardError=append:/opt/mt5bot/logs/bot_stderr.log

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable mt5bot.service

# ─── TẠO THƯ MỤC BOT ─────────────────────────────────────────────────────────
mkdir -p /opt/mt5bot/logs

echo ""
echo "╔══════════════════════════════════════════════════════╗"
echo "║  ✅ CÀI ĐẶT HOÀN TẤT!                              ║"
echo "╠══════════════════════════════════════════════════════╣"
echo "║  Wine:    $(wine --version 2>/dev/null || echo 'checking...')"
echo "║  Python:  $(winpy --version 2>/dev/null || echo 'checking...')"
echo "║  MT5:     ${MT5_EXE:-'Chưa tìm thấy'}"
echo "║  Bot dir: /opt/mt5bot/"
echo "║  Service: mt5bot.service"
echo "╠══════════════════════════════════════════════════════╣"
echo "║  Lệnh quản lý:"
echo "║    systemctl start mt5bot    # Chạy bot"
echo "║    systemctl stop mt5bot     # Dừng bot"
echo "║    systemctl status mt5bot   # Xem trạng thái"
echo "║    journalctl -u mt5bot -f   # Xem log realtime"
echo "╚══════════════════════════════════════════════════════╝"
