"""
╔══════════════════════════════════════════════════════════════╗
║   MetaAPI Wrapper — Kết nối MetaTrader 5                     ║
║   Ưu tiên: MetaTrader5 library (Wine) → MetaAPI (fallback)  ║
╚══════════════════════════════════════════════════════════════╝

Trên VPS Linux: chạy qua Wine Python → dùng MetaTrader5 library gốc
Fallback: nếu có MetaAPI token → dùng REST API (Cloud)
"""

import os
import sys

# ─── Thử import MetaTrader5 gốc (Windows / Wine) ─────────────────────────────
try:
    import MetaTrader5 as _mt5
    _HAS_MT5 = True
except ImportError:
    _mt5 = None
    _HAS_MT5 = False

# ─── Re-export tất cả constants từ MetaTrader5 ───────────────────────────────
if _HAS_MT5:
    # Constants
    TIMEFRAME_M1  = _mt5.TIMEFRAME_M1
    TIMEFRAME_M5  = _mt5.TIMEFRAME_M5
    TIMEFRAME_M15 = _mt5.TIMEFRAME_M15
    TIMEFRAME_M30 = _mt5.TIMEFRAME_M30
    TIMEFRAME_H1  = _mt5.TIMEFRAME_H1
    TIMEFRAME_H4  = _mt5.TIMEFRAME_H4
    TIMEFRAME_D1  = _mt5.TIMEFRAME_D1
    TIMEFRAME_W1  = _mt5.TIMEFRAME_W1
    TIMEFRAME_MN1 = _mt5.TIMEFRAME_MN1

    TRADE_ACTION_DEAL = _mt5.TRADE_ACTION_DEAL
    TRADE_ACTION_SLTP = _mt5.TRADE_ACTION_SLTP

    ORDER_TYPE_BUY  = _mt5.ORDER_TYPE_BUY
    ORDER_TYPE_SELL = _mt5.ORDER_TYPE_SELL

    ORDER_FILLING_FOK = _mt5.ORDER_FILLING_FOK
    ORDER_FILLING_IOC = _mt5.ORDER_FILLING_IOC
    ORDER_FILLING_BOC = getattr(_mt5, 'ORDER_FILLING_BOC', 2)

    TRADE_RETCODE_DONE = _mt5.TRADE_RETCODE_DONE

    DEAL_ENTRY_IN  = _mt5.DEAL_ENTRY_IN
    DEAL_ENTRY_OUT = _mt5.DEAL_ENTRY_OUT

    DEAL_REASON_SL     = _mt5.DEAL_REASON_SL
    DEAL_REASON_TP     = _mt5.DEAL_REASON_TP
    DEAL_REASON_CLIENT = _mt5.DEAL_REASON_CLIENT

    # ─── Functions — proxy trực tiếp đến MetaTrader5 ─────────────────────

    def initialize(**kwargs):
        """Kết nối MT5 terminal."""
        path = kwargs.get("path")
        login = kwargs.get("login")
        password = kwargs.get("password")
        server = kwargs.get("server")
        timeout = kwargs.get("timeout", 60000)
        portable = kwargs.get("portable", False)

        init_kwargs = {"timeout": timeout, "portable": portable}
        if path:
            init_kwargs["path"] = path
        if login:
            init_kwargs["login"] = login
        if password:
            init_kwargs["password"] = password
        if server:
            init_kwargs["server"] = server

        return _mt5.initialize(**init_kwargs)

    def shutdown():
        return _mt5.shutdown()

    def last_error():
        return _mt5.last_error()

    def account_info():
        return _mt5.account_info()

    def symbol_info(symbol):
        return _mt5.symbol_info(symbol)

    def symbol_info_tick(symbol):
        return _mt5.symbol_info_tick(symbol)

    def symbol_select(symbol, enable=True):
        return _mt5.symbol_select(symbol, enable)

    def copy_rates_from_pos(symbol, timeframe, start, count):
        return _mt5.copy_rates_from_pos(symbol, timeframe, start, count)

    def positions_get(**kwargs):
        return _mt5.positions_get(**kwargs)

    def history_deals_get(from_ts, to_ts):
        return _mt5.history_deals_get(from_ts, to_ts)

    def order_send(request):
        return _mt5.order_send(request)

else:
    # ─── Fallback: MetaAPI REST API (nếu MetaTrader5 không có) ────────────
    import time
    import requests
    import numpy as np
    from datetime import datetime, timezone, timedelta
    from dataclasses import dataclass
    from typing import Optional, List, Dict, Any
    from logger import setup_logger

    try:
        import urllib3
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    except:
        pass

    logger = setup_logger("MetaAPI")

    # Constants
    TIMEFRAME_M1  = 1
    TIMEFRAME_M5  = 5
    TIMEFRAME_M15 = 15
    TIMEFRAME_M30 = 30
    TIMEFRAME_H1  = 16385
    TIMEFRAME_H4  = 16388
    TIMEFRAME_D1  = 16408
    TIMEFRAME_W1  = 32769
    TIMEFRAME_MN1 = 49153

    TRADE_ACTION_DEAL = 1
    TRADE_ACTION_SLTP = 6

    ORDER_TYPE_BUY  = 0
    ORDER_TYPE_SELL = 1

    ORDER_FILLING_FOK = 0
    ORDER_FILLING_IOC = 1
    ORDER_FILLING_BOC = 2

    TRADE_RETCODE_DONE = 10009

    DEAL_ENTRY_IN  = 0
    DEAL_ENTRY_OUT = 1

    DEAL_REASON_SL     = 3
    DEAL_REASON_TP     = 4
    DEAL_REASON_CLIENT = 0

    _TF_TO_METAAPI = {
        TIMEFRAME_M1: "1m", TIMEFRAME_M5: "5m", TIMEFRAME_M15: "15m",
        TIMEFRAME_M30: "30m", TIMEFRAME_H1: "1h", TIMEFRAME_H4: "4h",
        TIMEFRAME_D1: "1d", TIMEFRAME_W1: "1w", TIMEFRAME_MN1: "1mn",
        1: "1m", 5: "5m", 15: "15m", 30: "30m", 60: "1h", 240: "4h", 1440: "1d", 10080: "1w", 43200: "1mn",
    }

    # ── Data Classes ──────────────────────────────────────────────────────
    @dataclass
    class _AccountInfo:
        login: int = 0; server: str = ""; balance: float = 0.0
        equity: float = 0.0; margin: float = 0.0; margin_free: float = 0.0
        leverage: int = 0; currency: str = "USD"; name: str = ""

    @dataclass
    class _SymbolInfo:
        name: str = ""; point: float = 0.0; digits: int = 0
        trade_tick_value: float = 0.0; trade_tick_size: float = 0.0
        volume_step: float = 0.01; volume_min: float = 0.01; volume_max: float = 100.0
        filling_mode: int = 0; bid: float = 0.0; ask: float = 0.0

    @dataclass
    class _SymbolTick:
        bid: float = 0.0; ask: float = 0.0; last: float = 0.0; time: int = 0

    @dataclass
    class _Position:
        ticket: int = 0; type: int = 0; symbol: str = ""; volume: float = 0.0
        price_open: float = 0.0; price_current: float = 0.0
        sl: float = 0.0; tp: float = 0.0; profit: float = 0.0
        magic: int = 0; comment: str = ""

    @dataclass
    class _Deal:
        ticket: int = 0; order: int = 0; position_id: int = 0; entry: int = 0
        type: int = 0; price: float = 0.0; volume: float = 0.0; profit: float = 0.0
        reason: int = 0; symbol: str = ""; comment: str = ""; time: int = 0

    @dataclass
    class _OrderResult:
        retcode: int = 0; deal: int = 0; order: int = 0
        volume: float = 0.0; price: float = 0.0; comment: str = ""

    # ── MetaAPI Client ────────────────────────────────────────────────────
    class _Client:
        # URL của REST API Client thay đổi tùy vào region của server MT5
        # Ví dụ: v1.london.agiliumtrade.ai, hoặc v1.new-york.agiliumtrade.ai
        BASE_TMPL = "https://mt-client-api-v1.{region}.agiliumtrade.ai"
        PROV = "https://mt-provisioning-api-v1.agiliumtrade.agiliumtrade.ai"

        def __init__(self):
            self._token = ""; self._aid = ""; self._ok = False
            self._s = requests.Session(); self._err = (0, "")
            self._acct = None; self._sym_cache = {}
            self.BASE = ""

        def _h(self):
            return {"auth-token": self._token, "Content-Type": "application/json"}

        def _api(self, m, url, data=None, t=30):
            try:
                r = self._s.request(m, url, headers=self._h(), json=data, timeout=t, verify=False)
                if r.status_code in (200, 201):
                    return r.json() if r.text else {}
                self._err = (r.status_code, r.text[:200])
                logger.warning(f"API {m} {url.split('/')[-1]} → {r.status_code}")
                return None
            except Exception as e:
                self._err = (-1, str(e)); logger.error(f"API: {e}"); return None

        def init(self, token, aid):
            self._token = token; self._aid = aid
            logger.info(f"Kết nối MetaAPI: {aid[:8]}...")
            
            # 1. Lấy thông tin tài khoản (để lấy region)
            acc = self._api("GET", f"{self.PROV}/users/current/accounts/{aid}")
            if not acc:
                return False
                
            region = acc.get("region", "agiliumtrade")
            self.BASE = self.BASE_TMPL.format(region=region)
            logger.info(f"Region: {region} | Client API: {self.BASE}")

            # 2. Triển khai tài khoản nếu chưa được deploy
            if acc.get("state") != "DEPLOYED":
                logger.info("Deploy account...")
                r = self._api("POST", f"{self.PROV}/users/current/accounts/{aid}/deploy")
                if r is None and self._err[0] == 403:
                    logger.error("MetaAPI yêu cầu nạp tiền: https://app.metaapi.cloud/billing")
                    return False
                time.sleep(5)
                
            # 3. Chờ trạng thái tài khoản chuyển sang kết nối broker
            logger.info("Chờ kết nối broker (120s)...")
            for i in range(24):
                d = self._api("GET", f"{self.BASE}/users/current/accounts/{aid}/account-information", t=15)
                if d and "balance" in d:
                    self._acct = _AccountInfo(
                        login=d.get("login",0), server=d.get("server",""),
                        balance=d.get("balance",0), equity=d.get("equity",0),
                        margin=d.get("margin",0), margin_free=d.get("freeMargin",0),
                        leverage=d.get("leverage",0), currency=d.get("currency","USD"))
                    self._ok = True
                    logger.info(f"✅ MetaAPI OK | #{self._acct.login} | Balance: ${self._acct.balance:.2f}")
                    return True
                logger.info(f"   Chờ... ({(i+1)*5}s)")
                time.sleep(5)
            return False

        def acct(self):
            if not self._ok: return None
            d = self._api("GET", f"{self.BASE}/users/current/accounts/{self._aid}/account-information")
            if d and "balance" in d:
                self._acct = _AccountInfo(
                    login=d.get("login",0), server=d.get("server",""),
                    balance=d.get("balance",0), equity=d.get("equity",0),
                    margin=d.get("margin",0), margin_free=d.get("freeMargin",0),
                    leverage=d.get("leverage",0))
            return self._acct

        def sym(self, symbol):
            if not self._ok: return None
            d = self._api("GET", f"{self.BASE}/users/current/accounts/{self._aid}/symbols/{symbol}/specification")
            if d:
                info = _SymbolInfo(name=symbol, point=d.get("point",0.01), digits=d.get("digits",2),
                    trade_tick_value=d.get("tickValue",1.0), trade_tick_size=d.get("tickSize",0.01),
                    volume_step=d.get("lotStep",0.01))
                self._sym_cache[symbol] = info
                return info
            return self._sym_cache.get(symbol)

        def tick(self, symbol):
            if not self._ok: return None
            d = self._api("GET", f"{self.BASE}/users/current/accounts/{self._aid}/symbols/{symbol}/current-price")
            return _SymbolTick(bid=d.get("bid",0), ask=d.get("ask",0)) if d else None

        def candles(self, symbol, tf, start, count):
            if not self._ok: return None
            tf_s = _TF_TO_METAAPI.get(tf, "1h")
            
            # Khởi tạo url historical data từ host client API
            # Ví dụ v1.london.agiliumtrade.ai -> mt-market-data-client-api-v1.london.agiliumtrade.ai
            market_base = self.BASE.replace("mt-client-api", "mt-market-data-client-api")
            url = f"{market_base}/users/current/accounts/{self._aid}/historical-market-data/symbols/{symbol}/timeframes/{tf_s}/candles"
            
            try:
                # Historical market data API có thể cần chờ synchronization
                d = self._api("GET", url, t=45)
                # Lỗi 404 có thể do chưa sub market data, thử lại query param
                if not d and self._err[0] == 404:
                    url += "?limit=1000"
                    d = self._api("GET", url, t=45)
            except Exception as e:
                logger.error(f"Lỗi lấy candles: {e}")
                return None
                
            if not d or not isinstance(d, list): return None
            recs = []
            for c in d[-count:]:
                t_val = c.get("time", c.get("openTime", ""))
                if isinstance(t_val, str):
                    try: ts = int(datetime.fromisoformat(t_val.replace("Z","+00:00")).timestamp())
                    except: ts = 0
                else: ts = int(t_val)
                # MetaAPI format: {"time": "...", "open": 0, "high": 0, "low": 0, "close": 0, "tickVolume": 0}
                recs.append((ts, c.get("open",0), c.get("high",0), c.get("low",0),
                    c.get("close",0), c.get("tickVolume", c.get("volume",0)), 0,
                    c.get("volume", c.get("tickVolume",0))))
            if not recs: return None
            dt = np.dtype([('time','i8'),('open','f8'),('high','f8'),('low','f8'),
                ('close','f8'),('tick_volume','i8'),('spread','i4'),('real_volume','i8')])
            return np.array(recs, dtype=dt)

        def positions(self, symbol=None):
            if not self._ok: return None
            d = self._api("GET", f"{self.BASE}/users/current/accounts/{self._aid}/positions")
            if d is None: return None   # Only None on genuine API error; [] means no positions
            ps = []
            for p in d:
                if symbol and p.get("symbol","") != symbol: continue
                ps.append(_Position(ticket=int(p.get("id",0)),
                    type=0 if "BUY" in p.get("type","").upper() else 1,
                    symbol=p.get("symbol",""), volume=p.get("volume",0),
                    price_open=p.get("openPrice",0), price_current=p.get("currentPrice",0),
                    sl=p.get("stopLoss",0), tp=p.get("takeProfit",0),
                    profit=p.get("profit",0), magic=p.get("magic",0)))
            return ps   # Return [] when no positions (distinguishable from None=error)

        def deals(self, f_ts, t_ts):
            if not self._ok: return None
            f = datetime.fromtimestamp(f_ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
            t = datetime.fromtimestamp(t_ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
            d = self._api("GET", f"{self.BASE}/users/current/accounts/{self._aid}/history-deals/time/{f}/{t}")
            if not d: return None
            ds = []
            for x in d:
                et = x.get("entryType","")
                reason_str = x.get("reason", "")
                deal_reason = DEAL_REASON_CLIENT
                if "TP" in reason_str: deal_reason = DEAL_REASON_TP
                elif "SL" in reason_str: deal_reason = DEAL_REASON_SL
                
                total_profit = x.get("profit",0) + x.get("commission",0) + x.get("swap",0)
                
                # Handle time handle
                t_val = x.get("time", x.get("doneTime", ""))
                if isinstance(t_val, str):
                    try: ts = int(datetime.fromisoformat(t_val.replace("Z","+00:00")).timestamp())
                    except: ts = 0
                else: ts = int(t_val or 0)

                ds.append(_Deal(ticket=int(x.get("id",0)), order=int(x.get("orderId",0)),
                    position_id=int(x.get("positionId",x.get("id",0))),
                    entry=DEAL_ENTRY_OUT if "OUT" in et.upper() else DEAL_ENTRY_IN,
                    price=x.get("price",0), volume=x.get("volume",0),
                    profit=total_profit, symbol=x.get("symbol",""), reason=deal_reason,
                    time=ts))
            return ds if ds else None

        def trade(self, req):
            if not self._ok: return _OrderResult(retcode=-1, comment="Not connected")
            url = f"{self.BASE}/users/current/accounts/{self._aid}/trade"
            act = req.get("action")
            if act == TRADE_ACTION_DEAL:
                td = {"actionType": "ORDER_TYPE_BUY" if req.get("type")==ORDER_TYPE_BUY else "ORDER_TYPE_SELL",
                    "symbol": req.get("symbol",""), "volume": req.get("volume",0.01),
                    "comment": req.get("comment","")}
                if req.get("sl"): td["stopLoss"] = req["sl"]
                if req.get("tp"): td["takeProfit"] = req["tp"]
                if req.get("magic"): td["magic"] = req["magic"]
            elif act == TRADE_ACTION_SLTP:
                td = {"actionType": "POSITION_MODIFY", "positionId": str(req.get("position"))}
                if "sl" in req: td["stopLoss"] = req["sl"]
                if "tp" in req: td["takeProfit"] = req["tp"]
            else:
                return _OrderResult(retcode=-2, comment="Bad action")
            r = self._api("POST", url, data=td, t=30)
            if r is not None:
                oid = r.get("orderId") or r.get("positionId") or r.get("dealId") or r.get("id") or 0
                return _OrderResult(retcode=TRADE_RETCODE_DONE,
                    order=int(oid), price=r.get("openPrice",0))
            return _OrderResult(retcode=self._err[0], comment=self._err[1])

    _c = _Client()

    def initialize(**kwargs):
        token = kwargs.get("token", "")
        account_id = kwargs.get("account_id", "")
        if token and account_id:
            return _c.init(token, account_id)
        logger.error("MetaTrader5 library không có + MetaAPI chưa cấu hình!")
        return False

    def shutdown():
        _c._ok = False

    def last_error():
        return _c._err

    def account_info():
        return _c.acct()

    def symbol_info(symbol):
        return _c.sym(symbol)

    def symbol_info_tick(symbol):
        return _c.tick(symbol)

    def symbol_select(symbol, enable=True):
        return True

    def copy_rates_from_pos(symbol, timeframe, start, count):
        return _c.candles(symbol, timeframe, start, count)

    def positions_get(**kwargs):
        return _c.positions(kwargs.get("symbol"))

    def history_deals_get(from_ts, to_ts):
        return _c.deals(from_ts, to_ts)

    def order_send(request):
        return _c.trade(request)
