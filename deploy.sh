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
    "mt5_api.py"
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
echo "║  🚀 DEPLOY MT5 Bot v3.0 → VPS ($VPS_HOST)          ║"
echo "║  Mode: MetaAPI Cloud (không cần Wine/MT5)           ║"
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
    echo "⚙️  [SETUP] Cài đặt môi trường VPS (mất 1-2 phút)..."
    echo ""

    # Upload setup script + requirements
    echo "📤 Upload setup files..."
    $SCP_CMD setup_vps.sh ${VPS_USER}@${VPS_HOST}:/tmp/setup_vps.sh
    $SSH_CMD "mkdir -p ${VPS_DIR}"
    $SCP_CMD requirements.txt ${VPS_USER}@${VPS_HOST}:${VPS_DIR}/requirements.txt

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

# ─── CÀI THƯ VIỆN NẾU CẦN ───────────────────────────────────────────────────
echo ""
echo "📚 Kiểm tra thư viện Python..."
$SSH_CMD "source ${VPS_DIR}/venv/bin/activate 2>/dev/null && pip install -r ${VPS_DIR}/requirements.txt -q 2>/dev/null || echo '⚠️ Chạy bash deploy.sh --setup trước'"

# ─── RESTART BOT ──────────────────────────────────────────────────────────────
echo ""
echo "🔄 Restart bot service..."
$SSH_CMD "systemctl restart mt5bot 2>/dev/null || systemctl start mt5bot 2>/dev/null || echo 'Chạy --setup trước'"

# Chờ rồi kiểm tra
sleep 5
echo ""
echo "📊 Trạng thái bot:"
$SSH_CMD "systemctl status mt5bot --no-pager -l 2>/dev/null || echo 'Service chưa sẵn sàng'"

echo ""
echo "╔══════════════════════════════════════════════════════╗"
echo "║  ✅ DEPLOY HOÀN TẤT!                                ║"
echo "╠══════════════════════════════════════════════════════╣"
echo "║  Quản lý từ xa (SSH):                               ║"
echo "║    ssh ${VPS_USER}@${VPS_HOST}                      ║"
echo "║                                                      ║"
echo "║  Xem log realtime:                                   ║"
echo "║    ssh ${VPS_USER}@${VPS_HOST} \"tail -f ${VPS_DIR}/logs/bot_stderr.log\""
echo "║                                                      ║"
echo "║  Lệnh hữu ích:                                      ║"
echo "║    bash deploy.sh            # Cập nhật code         ║"
echo "║    bash deploy.sh --restart  # Restart bot           ║"
echo "║    bash deploy.sh --setup    # Cài lại môi trường    ║"
echo "╚══════════════════════════════════════════════════════╝"
