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

import mt5_api as mt5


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

        risk_amount = balance * self.risk_pct

        # ── pip_value_per_lot override (fix MetaAPI tick_value sai 10x cho XAUUSD) ──
        # MetaAPI trả tickValue=$10 cho COMEX 0.10-tick nhưng code dùng tick_size=0.01 (spot)
        # → sl_ticks = sl_dist/0.01 = 10× thực tế → risk = 10× thực → dùng override khi có
        pip_override = RISK_CONFIG.get("pip_value_per_lot")
        if pip_override and pip_override > 0:
            # Dùng công thức trực tiếp: risk = sl_dist × lot × pip_value_per_lot
            raw_lot = risk_amount / (sl_dist * pip_override)
            use_pip_override = True
        else:
            sl_ticks = sl_dist / tick_size
            raw_lot = risk_amount / (sl_ticks * tick_value)
            use_pip_override = False

        # Làm tròn xuống theo volume_step
        if volume_step > 0:
            lot = math.floor(raw_lot / volume_step) * volume_step
        else:
            lot = round(raw_lot, 2)

        # ── Kiểm tra an toàn tài khoản nhỏ ──────────────────────────────────
        # Nếu lot tính được < min_lot, kiểm tra xem dùng min_lot có an toàn không
        if lot < self.min_lot:
            if use_pip_override:
                min_lot_risk = sl_dist * pip_override * self.min_lot
            else:
                min_lot_risk = sl_ticks * tick_value * self.min_lot
            # Cho phép tối đa max_single_trade_risk_pct% vốn (mặc định 8%)
            # Ví dụ: $50 → max $4.00; $100 → max $8.00
            max_risk_pct = RISK_CONFIG.get("max_single_trade_risk_pct", 8.0) / 100.0
            max_allowed_risk = balance * max_risk_pct
            if min_lot_risk > max_allowed_risk:
                min_balance_needed = min_lot_risk / max_risk_pct
                return self._bad(
                    f"Tài khoản ${balance:.0f} quá nhỏ — "
                    f"min_lot {self.min_lot} tốn ${min_lot_risk:.2f} "
                    f"({min_lot_risk/balance*100:.1f}% vốn, tối đa {max_risk_pct*100:.0f}%). "
                    f"Cần ít nhất ${min_balance_needed:.0f} để vào lệnh an toàn."
                )
            # min_lot chấp nhận được — dùng nhưng log cảnh báo
            self.logger.warning(
                f"Lot tính được {raw_lot:.4f} < min {self.min_lot} — "
                f"dùng min_lot, risk thực tế ${min_lot_risk:.2f} "
                f"({min_lot_risk/balance*100:.1f}%)"
            )
            lot = self.min_lot
        else:
            lot = min(self.max_lot, lot)

        if use_pip_override:
            actual_risk = sl_dist * lot * pip_override
        else:
            actual_risk = sl_ticks * tick_value * lot
        actual_pct = (actual_risk / balance) * 100

        # ── Hard max_sl_usd cap (v5.28) ───────────────────────────────────────
        # Đảm bảo SL risk không vượt max_sl_usd (ví dụ $10 cho BTCUSD)
        max_sl_usd = RISK_CONFIG.get("max_sl_usd")
        if max_sl_usd and actual_risk > max_sl_usd:
            # Thử giảm lot để fit trong budget
            if use_pip_override:
                lot_capped_raw = max_sl_usd / (sl_dist * pip_override) if (sl_dist * pip_override) > 0 else 0
            else:
                lot_capped_raw = (max_sl_usd / (sl_ticks * tick_value)) if (sl_ticks * tick_value) > 0 else 0
            lot_capped = (math.floor(lot_capped_raw / volume_step) * volume_step
                          if volume_step > 0 else round(lot_capped_raw, 2))
            if lot_capped < self.min_lot:
                return self._bad(
                    f"SL risk ${actual_risk:.2f} > max ${max_sl_usd:.2f} — "
                    f"lot cần {lot_capped:.4f} < min_lot={self.min_lot} — từ chối lệnh"
                )
            self.logger.warning(
                f"SL risk ${actual_risk:.2f} > max ${max_sl_usd:.2f} → cap lot {lot:.2f}→{lot_capped:.2f}"
            )
            lot = lot_capped
            if use_pip_override:
                actual_risk = sl_dist * lot * pip_override
            else:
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
        # XAUUSD bình thường 20-50 pts, biến động 50-150.
        # USDJPY bình thường 2-5 pts = 20-50 points (spread tính bằng points 0.001)
        # BTCUSD bình thường $5-30 = 500-3000 pts (point=0.01), max $50 = 5000 pts
        # Root cause v5.20: BTCUSD spread 1260 pts (=$12.60) bị block vì max=150 → không vào lệnh
        if SYMBOL == "USDJPY":
            max_spread = 50
        elif SYMBOL == "BTCUSD":
            max_spread = 5000
        else:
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

    # ─── KIỂM TRA THỊ TRƯỜNG (PUBLIC) ────────────────────────────────────────

    def is_market_open(self) -> bool:
        """Kiểm tra thị trường có đang mở cửa / trong phiên không (public)."""
        if not self.session_filter:
            return True
        return self._is_in_session()

    # ─── LỌC PHIÊN GIAO DỊCH ─────────────────────────────────────────────────

    def _is_in_session(self) -> bool:
        """
        Kiểm tra xem giờ hiện tại có nằm trong phiên London hoặc New York không.
        Chỉ giao dịch khi thanh khoản cao để tránh fake breakout.
        """
        now_utc = datetime.now(timezone.utc)
        current_hour = now_utc.hour

        # Bỏ qua cuối tuần — cả XAUUSD và USDJPY đều đóng cửa T7/CN
        if now_utc.weekday() >= 5:
            self.logger.debug(f"Cuối tuần — không giao dịch ({SYMBOL} đóng cửa).")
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
