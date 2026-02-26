#!/bin/bash
# ╔══════════════════════════════════════════════════════════════╗
# ║   DEPLOY: Push code lên VPS và chạy bot                    ║
# ║   Chạy từ Mac: bash deploy.sh                              ║
# ╚══════════════════════════════════════════════════════════════╝
#
# Cách dùng:
#   LẦN ĐẦU (cài đặt + deploy):  bash deploy.sh --setup
#   CẬP NHẬT code:                bash deploy.sh
#   CHỈ restart:                  bash deploy.sh --restart

set -e

# ─── CẤU HÌNH VPS ─────────────────────────────────────────────────────────────
VPS_HOST="72.62.76.54"
VPS_USER="root"
VPS_DIR="/opt/mt5bot"
SSH_CMD="ssh ${VPS_USER}@${VPS_HOST}"
SCP_CMD="scp"

# ─── DANH SÁCH FILE CẦN DEPLOY ────────────────────────────────────────────────
BOT_FILES=(
    "main.py"
    "config.py"
    "news_analyzer.py"
    "technical_analyzer.py"
    "risk_manager.py"
    "trade_executor.py"
    "trade_monitor.py"
    "notifier.py"
    "logger.py"
    "requirements.txt"
)

echo "╔══════════════════════════════════════════════════════╗"
echo "║  🚀 DEPLOY MT5 Bot → VPS ($VPS_HOST)               ║"
echo "╚══════════════════════════════════════════════════════╝"
echo ""

# ─── PARSE ARGUMENTS ──────────────────────────────────────────────────────────
DO_SETUP=false
RESTART_ONLY=false

for arg in "$@"; do
    case $arg in
        --setup)  DO_SETUP=true ;;
        --restart) RESTART_ONLY=true ;;
    esac
done

# ─── CHỈ RESTART ──────────────────────────────────────────────────────────────
if [ "$RESTART_ONLY" = true ]; then
    echo "🔄 Restart bot trên VPS..."
    $SSH_CMD "systemctl restart mt5bot && systemctl status mt5bot --no-pager"
    echo "✅ Done!"
    exit 0
fi

# ─── LẦN ĐẦU: CÀI ĐẶT MÔI TRƯỜNG ───────────────────────────────────────────
if [ "$DO_SETUP" = true ]; then
    echo "⚙️  [SETUP] Cài đặt môi trường VPS (mất 10-20 phút)..."
    echo ""

    # Upload setup script
    echo "📤 Upload setup_vps.sh..."
    $SCP_CMD setup_vps.sh ${VPS_USER}@${VPS_HOST}:/tmp/setup_vps.sh

    # Chạy setup trên VPS
    echo "🔧 Chạy cài đặt trên VPS..."
    $SSH_CMD "chmod +x /tmp/setup_vps.sh && bash /tmp/setup_vps.sh"

    echo ""
    echo "✅ Setup hoàn tất!"
    echo ""
fi

# ─── DEPLOY CODE ──────────────────────────────────────────────────────────────
echo "📤 Upload code lên VPS..."

# Tạo thư mục trên VPS
$SSH_CMD "mkdir -p ${VPS_DIR}/logs"

# Upload từng file
for f in "${BOT_FILES[@]}"; do
    if [ -f "$f" ]; then
        echo "   📄 $f"
        $SCP_CMD "$f" "${VPS_USER}@${VPS_HOST}:${VPS_DIR}/$f"
    else
        echo "   ⚠️  Không tìm thấy: $f"
    fi
done

echo ""
echo "✅ Upload xong!"

# ─── RESTART BOT ──────────────────────────────────────────────────────────────
echo ""
echo "🔄 Restart bot service..."
$SSH_CMD "systemctl restart mt5bot 2>/dev/null || echo 'Service chưa chạy, starting...'; systemctl start mt5bot 2>/dev/null || true"

# Chờ 3 giây rồi kiểm tra
sleep 3
echo ""
echo "📊 Trạng thái bot:"
$SSH_CMD "systemctl status mt5bot --no-pager -l 2>/dev/null || echo 'Kiểm tra: journalctl -u mt5bot -f'"

echo ""
echo "╔══════════════════════════════════════════════════════╗"
echo "║  ✅ DEPLOY HOÀN TẤT!                                ║"
echo "╠══════════════════════════════════════════════════════╣"
echo "║  Quản lý từ xa (SSH):                               ║"
echo "║    ssh ${VPS_USER}@${VPS_HOST}                      ║"
echo "║                                                      ║"
echo "║  Xem log realtime:                                   ║"
echo "║    ssh ${VPS_USER}@${VPS_HOST} journalctl -u mt5bot -f"
echo "║                                                      ║"
echo "║  Lệnh hữu ích:                                      ║"
echo "║    bash deploy.sh            # Cập nhật code         ║"
echo "║    bash deploy.sh --restart  # Restart bot           ║"
echo "║    bash deploy.sh --setup    # Cài lại môi trường    ║"
echo "╚══════════════════════════════════════════════════════╝"
