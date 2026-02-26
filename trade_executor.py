"""
╔══════════════════════════════════════════════════════════════╗
║      MODULE: TRADE EXECUTOR v2.0 - Thực thi lệnh MT5       ║
╚══════════════════════════════════════════════════════════════╝

Nâng cấp v2.0:
  - Tự động detect filling type theo broker
  - Retry logic nếu bị requote
  - Docker/Wine compatible: tự tìm MT5 terminal path
  - Wait & retry khi MT5 chưa sẵn sàng (Docker startup)
"""

import os
import glob
import time
from dataclasses import dataclass
from typing import Optional
from logger import setup_logger
from config import MT5_CONFIG, SYMBOL, RISK_CONFIG

try:
    import MetaTrader5 as mt5
except ImportError:
    mt5 = None


@dataclass
class TradeResult:
    """Kết quả gửi lệnh."""
    success: bool
    ticket: int
    actual_price: float
    sl_price: float
    tp_price: float
    lot_size: float
    error_code: int
    error_description: str


class TradeExecutor:
    """Thực thi lệnh BUY/SELL trên MetaTrader 5."""

    RETCODE_DESC = {
        10009: "Thành công",
        10010: "Đã chấp nhận (async)",
        10004: "Requote",
        10006: "Từ chối",
        10013: "Tham số không hợp lệ",
        10014: "Khối lượng sai",
        10015: "Giá sai",
        10016: "SL/TP sai",
        10018: "Thị trường đóng",
        10019: "Không đủ tiền",
        10020: "Giá thay đổi quá nhiều",
        10027: "Algo trading tắt (server)",
        10028: "Algo trading tắt (client)",
    }

    MAGIC_NUMBER = 20241226

    def __init__(self):
        self.logger = setup_logger("TradeExecutor")
        self.max_slippage = RISK_CONFIG["max_slippage_points"]
        self._connected = False

    # ─── KẾT NỐI MT5 ─────────────────────────────────────────────────────────

    def connect(self) -> bool:
        """
        Kết nối MetaTrader 5 terminal.
        Trên Docker/Wine: tự động tìm đường dẫn MT5 và chờ MT5 khởi động.
        """
        if mt5 is None:
            self.logger.critical("❌ MetaTrader5 chưa cài! Chạy: pip install MetaTrader5")
            return False

        # Tìm đường dẫn MT5 (cần thiết cho Docker/Wine)
        mt5_path = self._find_mt5_path()

        # Retry kết nối (Docker: MT5 có thể chưa sẵn sàng)
        max_retries = 5
        retry_delay = 10  # giây

        for attempt in range(1, max_retries + 1):
            self.logger.info(f"Kết nối MT5 (lần {attempt}/{max_retries})...")

            # Chuẩn bị tham số init
            init_kwargs = {
                "login":    MT5_CONFIG["login"],
                "password": MT5_CONFIG["password"],
                "server":   MT5_CONFIG["server"],
                "timeout":  MT5_CONFIG["timeout"],
            }
            # Nếu tìm thấy MT5 path (Docker/Wine) → truyền path
            if mt5_path:
                init_kwargs["path"] = mt5_path
                self.logger.info(f"   MT5 path: {mt5_path}")
            # Portable mode (nếu bật trong config)
            if MT5_CONFIG.get("portable", False):
                init_kwargs["portable"] = True

            ok = mt5.initialize(**init_kwargs)

            if ok:
                break  # Kết nối thành công

            err = mt5.last_error()
            self.logger.warning(f"   Lần {attempt} thất bại: {err}")

            if attempt < max_retries:
                self.logger.info(f"   Chờ {retry_delay}s trước khi thử lại...")
                time.sleep(retry_delay)
            else:
                self.logger.error(
                    f"Kết nối MT5 thất bại sau {max_retries} lần!\n"
                    "Kiểm tra:\n"
                    "  1) MT5 terminal đang chạy (Docker: kiểm tra container logs)\n"
                    "  2) Login/password/server trong config.py\n"
                    "  3) Tools → Options → Allow Automated Trading\n"
                    "  4) Docker: đợi thêm hoặc tăng sleep trong entrypoint.sh"
                )
                return False

        account = mt5.account_info()
        if account is None:
            self.logger.error("Không lấy được thông tin tài khoản!")
            mt5.shutdown()
            return False

        self._connected = True

        # Kích hoạt symbol
        if not mt5.symbol_select(SYMBOL, True):
            self.logger.warning(f"Không kích hoạt được {SYMBOL}")

        self.logger.info(
            f"✅ MT5 OK | #{account.login} | {account.server}\n"
            f"   Balance: ${account.balance:.2f} | Equity: ${account.equity:.2f} | "
            f"Leverage: 1:{account.leverage}"
        )
        return True

    def disconnect(self):
        """Ngắt kết nối MT5."""
        if mt5 is not None and self._connected:
            mt5.shutdown()
            self._connected = False
            self.logger.info("Đã ngắt MT5.")

    # ─── GỬI LỆNH ─────────────────────────────────────────────────────────────

    def place_order(
        self,
        action: str,
        lot_size: float,
        sl_price: float,
        tp_price: float,
        comment: str = "MT5Bot"
    ) -> TradeResult:
        """
        Gửi lệnh BUY/SELL.
        Retry 1 lần nếu bị Requote.
        """
        if not self._connected or mt5 is None:
            return self._fail("Chưa kết nối MT5")

        # Lấy giá hiện tại
        tick = mt5.symbol_info_tick(SYMBOL)
        if tick is None:
            return self._fail(f"Không lấy được giá {SYMBOL}")

        if action == "BUY":
            order_type = mt5.ORDER_TYPE_BUY
            price = tick.ask
        elif action == "SELL":
            order_type = mt5.ORDER_TYPE_SELL
            price = tick.bid
        else:
            return self._fail(f"Action không hợp lệ: {action}")

        # Filling type
        sym_info = mt5.symbol_info(SYMBOL)
        filling = self._filling_type(sym_info)

        request = {
            "action":       mt5.TRADE_ACTION_DEAL,
            "symbol":       SYMBOL,
            "volume":       lot_size,
            "type":         order_type,
            "price":        price,
            "sl":           sl_price,
            "tp":           tp_price,
            "deviation":    self.max_slippage,
            "magic":        self.MAGIC_NUMBER,
            "comment":      comment,
            "type_time":    mt5.ORDER_TIME_GTC,
            "type_filling": filling,
        }

        self.logger.info(
            f"Gửi lệnh: {action} {SYMBOL} | Price: {price:.2f} | "
            f"Lot: {lot_size:.2f} | SL: {sl_price:.2f} | TP: {tp_price:.2f}"
        )

        # Gửi lệnh (+ retry nếu requote)
        for attempt in range(1, 3):
            result = mt5.order_send(request)
            if result is None:
                return self._fail(f"order_send = None | {mt5.last_error()}")

            code = result.retcode
            desc = self.RETCODE_DESC.get(code, f"Code {code}")

            if code == mt5.TRADE_RETCODE_DONE:
                actual = result.price if result.price > 0 else price
                self._log_slippage(price, actual, sym_info)
                self.logger.info(f"✅ Khớp lệnh! Ticket #{result.order} @ {actual:.2f}")
                return TradeResult(True, result.order, actual, sl_price, tp_price, lot_size, code, desc)

            # Requote → retry
            if code == mt5.TRADE_RETCODE_REQUOTE and attempt < 2:
                self.logger.warning(f"Requote (lần {attempt}). Thử lại...")
                tick = mt5.symbol_info_tick(SYMBOL)
                if tick:
                    request["price"] = tick.ask if action == "BUY" else tick.bid
                continue

            self.logger.error(f"❌ Lệnh thất bại | Code: {code} | {desc}")
            return TradeResult(False, 0, price, sl_price, tp_price, lot_size, code, desc)

        return self._fail("Requote liên tục")

    # ─── TIỆN ÍCH ─────────────────────────────────────────────────────────────

    def _filling_type(self, sym_info) -> int:
        """Auto-detect filling type theo broker."""
        if mt5 is None or sym_info is None:
            return 1
        mode = sym_info.filling_mode
        if mode & mt5.SYMBOL_FILLING_FOK:
            return mt5.ORDER_FILLING_FOK
        elif mode & mt5.SYMBOL_FILLING_IOC:
            return mt5.ORDER_FILLING_IOC
        return mt5.ORDER_FILLING_RETURN

    def _log_slippage(self, expected: float, actual: float, sym_info):
        if sym_info and sym_info.point > 0:
            slip = abs(expected - actual) / sym_info.point
            if slip > 0:
                self.logger.info(f"Slippage: {slip:.1f} pts | Kỳ vọng: {expected:.2f} → Thực: {actual:.2f}")

    def _fail(self, reason: str) -> TradeResult:
        self.logger.error(f"Trade fail: {reason}")
        return TradeResult(False, 0, 0, 0, 0, 0, -1, reason)

    def _find_mt5_path(self) -> Optional[str]:
        """
        Tìm đường dẫn terminal64.exe cho MT5.
        Trên Docker/Wine: quét trong WINEPREFIX.
        Trên Windows gốc: trả về None (mt5.initialize tự tìm).
        """
        # Nếu user chỉ định path trong config → dùng luôn
        custom_path = MT5_CONFIG.get("path", "")
        if custom_path and os.path.exists(custom_path):
            return custom_path

        # Kiểm tra có đang chạy trong Wine/Docker không
        wine_prefix = os.environ.get("WINEPREFIX", "")
        if not wine_prefix:
            # Windows gốc hoặc macOS native → để mt5.initialize tự tìm
            return None

        self.logger.info(f"Docker/Wine detected. WINEPREFIX: {wine_prefix}")

        # Các vị trí phổ biến của MT5 trong Wine
        search_patterns = [
            os.path.join(wine_prefix, "drive_c", "Program Files", "MetaTrader 5", "terminal64.exe"),
            os.path.join(wine_prefix, "drive_c", "Program Files (x86)", "MetaTrader 5", "terminal64.exe"),
            os.path.join(wine_prefix, "drive_c", "Program Files", "MetaQuotes", "Terminal", "*", "terminal64.exe"),
        ]

        for pattern in search_patterns:
            matches = glob.glob(pattern)
            if matches:
                path = matches[0]
                self.logger.info(f"Tìm thấy MT5: {path}")
                # Chuyển đổi sang Windows path cho Wine
                # /root/.wine/drive_c/... → C:\...
                win_path = path.replace(wine_prefix + "/drive_c/", "C:\\\\")
                win_path = win_path.replace("/", "\\\\")
                return win_path

        # Tìm toàn bộ Wine prefix
        try:
            import subprocess
            result = subprocess.run(
                ["find", wine_prefix, "-name", "terminal64.exe", "-type", "f"],
                capture_output=True, text=True, timeout=10
            )
            if result.stdout.strip():
                path = result.stdout.strip().split("\n")[0]
                win_path = path.replace(wine_prefix + "/drive_c/", "C:\\\\")
                win_path = win_path.replace("/", "\\\\")
                self.logger.info(f"Tìm thấy MT5 (search): {win_path}")
                return win_path
        except Exception:
            pass

        self.logger.warning("Không tìm thấy MT5 terminal trong Wine prefix.")
        return None

    @property
    def is_connected(self) -> bool:
        return self._connected
