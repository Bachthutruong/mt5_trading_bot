#!/bin/bash
# ╔══════════════════════════════════════════════════════════════╗
# ║   SETUP VPS: MetaAPI Cloud (không cần Wine/MT5 Terminal)    ║
# ║   Chỉ cần Python + pip + systemd                           ║
# ╚══════════════════════════════════════════════════════════════╝

set -e

echo "╔══════════════════════════════════════════════════════╗"
echo "║  MT5 Trading Bot — Setup VPS (MetaAPI Cloud)        ║"
echo "╚══════════════════════════════════════════════════════╝"

# ─── 1. CẬP NHẬT HỆ THỐNG ────────────────────────────────────────────────────
echo ""
echo "📦 [1/3] Cập nhật hệ thống..."
apt-get update -y -qq
apt-get install -y -qq python3 python3-pip python3-venv curl

# ─── 2. PYTHON VIRTUAL ENVIRONMENT ───────────────────────────────────────────
echo ""
echo "🐍 [2/3] Tạo Python venv + cài thư viện..."
mkdir -p /opt/mt5bot/logs

if [ ! -d "/opt/mt5bot/venv" ]; then
    python3 -m venv /opt/mt5bot/venv
fi

source /opt/mt5bot/venv/bin/activate
pip install --upgrade pip -q
pip install -r /opt/mt5bot/requirements.txt -q
echo "   Python: $(python3 --version)"

# ─── 3. SYSTEMD SERVICE ──────────────────────────────────────────────────────
echo ""
echo "⚙️  [3/3] Tạo systemd service..."

systemctl stop mt5bot 2>/dev/null || true

cat > /etc/systemd/system/mt5bot.service << 'EOF'
[Unit]
Description=MT5 Trading Bot (MetaAPI Cloud)
After=network.target
Wants=network-online.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/mt5bot
Environment=PYTHONIOENCODING=utf-8
Environment=PYTHONUNBUFFERED=1
ExecStart=/opt/mt5bot/venv/bin/python /opt/mt5bot/main.py
Restart=always
RestartSec=30
StandardOutput=append:/opt/mt5bot/logs/bot_stdout.log
StandardError=append:/opt/mt5bot/logs/bot_stderr.log

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable mt5bot.service

> /opt/mt5bot/logs/bot_stdout.log
> /opt/mt5bot/logs/bot_stderr.log

echo ""
echo "╔══════════════════════════════════════════════════════╗"
echo "║  ✅ HOÀN TẤT! Bot sẽ chạy qua MetaAPI Cloud        ║"
echo "║  Không cần Wine, MT5 Terminal hay Xvfb               ║"
echo "╠══════════════════════════════════════════════════════╣"
echo "║  systemctl start mt5bot   # Chạy"
echo "║  systemctl stop mt5bot    # Dừng"
echo "║  tail -f /opt/mt5bot/logs/bot_stderr.log  # Xem log"
echo "╚══════════════════════════════════════════════════════╝"
