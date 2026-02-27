"""
╔══════════════════════════════════════════════════════════════╗
║      MODULE: TRADE EXECUTOR v3.0 - MetaAPI Cloud             ║
║      Kết nối qua REST API — chạy trên mọi OS                ║
╚══════════════════════════════════════════════════════════════╝
"""

import time
from dataclasses import dataclass
from typing import Optional
from logger import setup_logger
from config import METAAPI_CONFIG, SYMBOL, RISK_CONFIG

import mt5_api as mt5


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
    """Thực thi lệnh BUY/SELL qua MetaAPI Cloud."""

    MAGIC_NUMBER = 20241226

    def __init__(self):
        self.logger = setup_logger("TradeExecutor")
        self.max_slippage = RISK_CONFIG["max_slippage_points"]
        self._connected = False

    # ─── KẾT NỐI ──────────────────────────────────────────────────────────────

    def connect(self) -> bool:
        """Kết nối MetaAPI Cloud."""
        token = METAAPI_CONFIG.get("token", "")
        account_id = METAAPI_CONFIG.get("account_id", "")

        if not token or not account_id:
            self.logger.error(
                "❌ MetaAPI chưa cấu hình!\n"
                "   Điền token + account_id vào config.py\n"
                "   Đăng ký: https://app.metaapi.cloud"
            )
            return False

        self.logger.info("Kết nối MetaAPI Cloud...")
        ok = mt5.initialize(token=token, account_id=account_id)
        if ok:
            self._connected = True
            mt5.symbol_select(SYMBOL, True)
            return True

        self.logger.error(f"MetaAPI kết nối thất bại: {mt5.last_error()}")
        return False

    def disconnect(self):
        """Ngắt kết nối."""
        if self._connected:
            mt5.shutdown()
            self._connected = False
            self.logger.info("MetaAPI đã ngắt kết nối.")

    # ─── GỬI LỆNH ────────────────────────────────────────────────────────────

    def place_order(
        self,
        action: str,
        lot_size: float,
        sl_price: float,
        tp_price: float,
        comment: str = "MT5Bot"
    ) -> TradeResult:
        """Gửi lệnh BUY/SELL."""
        if not self._connected:
            return self._fail("Chưa kết nối MetaAPI")

        tick = mt5.symbol_info_tick(SYMBOL)
        if tick is None:
            return self._fail("Không lấy được giá")

        if action.upper() == "BUY":
            order_type = mt5.ORDER_TYPE_BUY
            price = tick.ask
        elif action.upper() == "SELL":
            order_type = mt5.ORDER_TYPE_SELL
            price = tick.bid
        else:
            return self._fail(f"Action không hợp lệ: {action}")

        sym_info = mt5.symbol_info(SYMBOL)
        digits = sym_info.digits if sym_info else 2

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": SYMBOL,
            "volume": lot_size,
            "type": order_type,
            "price": round(price, digits),
            "sl": round(sl_price, digits),
            "tp": round(tp_price, digits),
            "deviation": self.max_slippage,
            "magic": self.MAGIC_NUMBER,
            "comment": comment,
            "type_time": 0,  # GTC
            "type_filling": mt5.ORDER_FILLING_IOC,
        }

        self.logger.info(
            f"📤 {action} {SYMBOL} | Lot: {lot_size} | "
            f"Price: {price:.{digits}f} | SL: {sl_price:.{digits}f} | TP: {tp_price:.{digits}f}"
        )

        for attempt in range(2):
            result = mt5.order_send(request)
            if result is None:
                return self._fail("order_send trả về None")

            if result.retcode == mt5.TRADE_RETCODE_DONE:
                actual_price = result.price if result.price else price
                self.logger.info(
                    f"✅ LỆNH KHỚP | #{result.order} | {action} {SYMBOL} "
                    f"@ {actual_price:.{digits}f} | Lot: {lot_size}"
                )
                return TradeResult(
                    success=True, ticket=result.order,
                    actual_price=actual_price, sl_price=sl_price,
                    tp_price=tp_price, lot_size=lot_size,
                    error_code=result.retcode, error_description="OK",
                )

            self.logger.warning(f"Lần {attempt+1} thất bại: retcode={result.retcode}")
            if attempt == 0:
                time.sleep(2)

        return self._fail(f"Lệnh thất bại: {getattr(result, 'comment', 'unknown')}")

    def _fail(self, reason: str) -> TradeResult:
        self.logger.error(f"❌ {reason}")
        return TradeResult(False, 0, 0, 0, 0, 0, -1, reason)

    @property
    def is_connected(self) -> bool:
        return self._connected
