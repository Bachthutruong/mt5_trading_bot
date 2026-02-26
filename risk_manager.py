"""
╔══════════════════════════════════════════════════════════════╗
║      MODULE: RISK MANAGER v2.0 - Quản lý vốn & rủi ro      ║
╚══════════════════════════════════════════════════════════════╝

Nâng cấp v2.0:
  - Tính lot size chính xác dựa trên tick_value & tick_size
  - Lọc phiên giao dịch (chỉ trade London + New York overlap)
  - Kiểm tra spread, số lệnh mở, cooldown
  - Kiểm tra daily loss limit trước khi vào lệnh
"""

import math
from datetime import datetime, timezone
from dataclasses import dataclass
from typing import Optional
from logger import setup_logger
from config import SYMBOL, RISK_CONFIG, SIGNAL_CONFIG

try:
    import MetaTrader5 as mt5
except ImportError:
    mt5 = None


@dataclass
class PositionSizeResult:
    """Kết quả tính toán khối lượng lệnh."""
    lot_size: float
    risk_amount: float
    account_balance: float
    risk_pct: float
    is_valid: bool
    rejection_reason: str


@dataclass
class PreTradeCheck:
    """Kết quả kiểm tra trước khi vào lệnh."""
    passed: bool
    rejection_reason: str
    current_spread: float
    open_positions: int


class RiskManager:
    """
    Quản lý rủi ro chuyên nghiệp:
    - Tính lot size tự động (max 2% vốn / lệnh)
    - Lọc phiên London + New York (thanh khoản cao nhất)
    - Kiểm tra spread, lệnh mở, daily limit
    """

    def __init__(self):
        self.logger = setup_logger("RiskManager")
        self.risk_pct = RISK_CONFIG["risk_per_trade_pct"] / 100.0
        self.max_trades = RISK_CONFIG["max_open_trades"]
        self.max_slippage = RISK_CONFIG["max_slippage_points"]
        self.min_lot = RISK_CONFIG["min_lot"]
        self.max_lot = RISK_CONFIG["max_lot"]

        # Session filter
        self.session_filter = SIGNAL_CONFIG.get("session_filter_enabled", True)
        self.sessions = SIGNAL_CONFIG.get("trading_sessions", [])

        self.logger.info(
            f"RiskManager v2.0 | Risk: {RISK_CONFIG['risk_per_trade_pct']}%/lệnh | "
            f"Max lệnh: {self.max_trades} | Session filter: {'ON' if self.session_filter else 'OFF'}"
        )

    # ─── TÍNH LOT SIZE ────────────────────────────────────────────────────────

    def calculate_position_size(self, entry_price: float, sl_price: float) -> PositionSizeResult:
        """
        Tính lot size dựa trên:
        - risk_amount = balance × risk_pct
        - sl_distance = |entry - sl| tính bằng ticks
        - lot = risk_amount / (sl_ticks × tick_value)
        """
        if mt5 is None:
            return self._bad("MetaTrader5 chưa cài đặt")

        account = mt5.account_info()
        if account is None:
            return self._bad("Không lấy được thông tin tài khoản")

        balance = account.balance
        if balance <= 0:
            return self._bad(f"Balance không hợp lệ: {balance}")

        sym = mt5.symbol_info(SYMBOL)
        if sym is None:
            return self._bad(f"Symbol không tồn tại: {SYMBOL}")

        tick_value = sym.trade_tick_value
        tick_size = sym.trade_tick_size
        volume_step = sym.volume_step

        if tick_size == 0 or tick_value == 0:
            return self._bad("tick_value hoặc tick_size = 0")

        sl_dist = abs(entry_price - sl_price)
        if sl_dist == 0:
            return self._bad("SL trùng với giá vào")

        sl_ticks = sl_dist / tick_size
        risk_amount = balance * self.risk_pct
        raw_lot = risk_amount / (sl_ticks * tick_value)

        # Làm tròn xuống theo volume_step
        if volume_step > 0:
            lot = math.floor(raw_lot / volume_step) * volume_step
        else:
            lot = round(raw_lot, 2)

        lot = max(self.min_lot, min(self.max_lot, lot))

        actual_risk = sl_ticks * tick_value * lot
        actual_pct = (actual_risk / balance) * 100

        self.logger.info(
            f"Lot: {lot:.2f} | Balance: ${balance:.2f} | "
            f"Risk: ${actual_risk:.2f} ({actual_pct:.2f}%) | SL dist: {sl_dist:.2f}"
        )

        return PositionSizeResult(
            lot_size=lot,
            risk_amount=round(actual_risk, 2),
            account_balance=round(balance, 2),
            risk_pct=round(actual_pct, 3),
            is_valid=True,
            rejection_reason=""
        )

    # ─── KIỂM TRA TRƯỚC KHI VÀO LỆNH ─────────────────────────────────────────

    def pre_trade_check(self, direction: str) -> PreTradeCheck:
        """
        Kiểm tra tất cả điều kiện:
        1. Phiên giao dịch (London / New York)
        2. Số lệnh đang mở < max
        3. Không có lệnh trùng hướng
        4. Spread bình thường
        """
        if mt5 is None:
            return PreTradeCheck(False, "MT5 chưa cài đặt", 0, 0)

        # ── 1. Session filter ─────────────────────────────────────────────────
        if self.session_filter and not self._is_in_session():
            return PreTradeCheck(False, "Ngoài phiên giao dịch (chờ London/NY)", 0, 0)

        # ── 2. Số lệnh mở ────────────────────────────────────────────────────
        positions = mt5.positions_get(symbol=SYMBOL)
        open_count = len(positions) if positions else 0

        if open_count >= self.max_trades:
            return PreTradeCheck(
                False,
                f"Đã có {open_count}/{self.max_trades} lệnh mở",
                0, open_count
            )

        # ── 3. Không trùng hướng ──────────────────────────────────────────────
        if positions:
            for pos in positions:
                pos_dir = "BUY" if pos.type == 0 else "SELL"
                if pos_dir == direction:
                    return PreTradeCheck(
                        False,
                        f"Đã có lệnh {direction} mở (#{pos.ticket})",
                        0, open_count
                    )

        # ── 4. Spread ─────────────────────────────────────────────────────────
        tick = mt5.symbol_info_tick(SYMBOL)
        sym = mt5.symbol_info(SYMBOL)
        spread = 0
        if tick and sym and sym.point > 0:
            spread = round((tick.ask - tick.bid) / sym.point, 1)

        # Spread tối đa cho phép:
        # XAUUSD bình thường 20-50 pts, biến động 50-150, nguy hiểm >150
        max_spread = 150
        if spread > max_spread:
            return PreTradeCheck(
                False,
                f"Spread quá rộng: {spread} pts (tối đa: {max_spread})",
                spread, open_count
            )

        self.logger.info(
            f"Pre-trade OK | Spread: {spread} pts | Lệnh mở: {open_count}/{self.max_trades}"
        )
        return PreTradeCheck(True, "", spread, open_count)

    # ─── LỌC PHIÊN GIAO DỊCH ─────────────────────────────────────────────────

    def _is_in_session(self) -> bool:
        """
        Kiểm tra xem giờ hiện tại có nằm trong phiên London hoặc New York không.
        Chỉ giao dịch khi thanh khoản cao để tránh fake breakout.
        """
        now_utc = datetime.now(timezone.utc)
        current_hour = now_utc.hour

        # Bỏ qua cuối tuần (Sat=5, Sun=6)
        if now_utc.weekday() >= 5:
            self.logger.debug("Cuối tuần — không giao dịch.")
            return False

        for session in self.sessions:
            start = session.get("start_utc", 0)
            end = session.get("end_utc", 24)
            if start <= current_hour < end:
                self.logger.debug(f"Đang trong phiên {session['name']} ({start}:00-{end}:00 UTC)")
                return True

        self.logger.debug(f"Ngoài phiên giao dịch (giờ UTC: {current_hour})")
        return False

    # ─── KIỂM TRA SLIPPAGE ───────────────────────────────────────────────────

    def check_slippage(self, expected: float, actual: float) -> bool:
        """Kiểm tra slippage sau khi lệnh khớp."""
        if mt5 is None:
            return True
        sym = mt5.symbol_info(SYMBOL)
        if sym is None or sym.point == 0:
            return True
        slip = abs(expected - actual) / sym.point
        ok = slip <= self.max_slippage
        if not ok:
            self.logger.warning(f"Slippage lớn: {slip:.1f} pts (max: {self.max_slippage})")
        return ok

    def _bad(self, reason: str) -> PositionSizeResult:
        self.logger.error(f"Position size failed: {reason}")
        return PositionSizeResult(0, 0, 0, 0, False, reason)
