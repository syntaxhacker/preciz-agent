import asyncio
import http.server
import json
import os
import socketserver
import threading
import urllib.parse
from datetime import datetime
from pathlib import Path
from typing import Optional

import requests as _req
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

router = APIRouter(prefix="")

_client = None
_callback_server: Optional[socketserver.TCPServer] = None
_callback_lock = threading.Lock()
_CALLBACK_FILE = "/tmp/upstox_callback_code.txt"


async def _get_client():
    global _client
    if _client is not None:
        return _client
    enabled = os.getenv("UPSTOX_ENABLED", "false").lower() == "true"
    api_key = os.getenv("UPSTOX_API_KEY", "")
    api_secret = os.getenv("UPSTOX_API_SECRET", "")
    if not enabled or not api_key or not api_secret:
        return None
    try:
        from upstox_client import UpstoxClient
        _client = await asyncio.to_thread(UpstoxClient, api_key=api_key, api_secret=api_secret, quiet=True)
        await asyncio.to_thread(_client.load_token)
        return _client
    except Exception:
        return None


async def _require_client():
    client = await _get_client()
    if client is None:
        raise HTTPException(503, "Upstox not configured")
    return client


# ── Auth ──────────────────────────────────────────────────────────────────


@router.get("/api/upstox/auth/status")
async def auth_status():
    client = await _get_client()
    if client is None:
        return {"connected": False, "valid": False, "message": "Not configured"}
    loaded = await asyncio.to_thread(client.load_token)
    if not loaded or not client.authenticated:
        return {"connected": False, "valid": False, "message": "No token"}
    valid = await asyncio.to_thread(client.validate_token)
    return {"connected": True, "valid": valid, "message": "Connected" if valid else "Token expired or invalid"}


@router.get("/api/upstox/auth/login")
async def login():
    global _callback_server
    api_key = os.getenv("UPSTOX_API_KEY", "")
    if not api_key:
        raise HTTPException(503, "Upstox not configured")

    # Start callback listener on port 5000
    await asyncio.to_thread(_clear_callback_code)
    if _callback_server is None:
        await asyncio.to_thread(_start_callback_listener)

    login_url = (
        "https://api.upstox.com/v2/login/authorization/dialog"
        f"?response_type=code&client_id={api_key}"
        "&redirect_uri=http://localhost:5000/callback"
    )
    return {
        "auth_url": login_url,
        "callback_url": "http://localhost:5000/callback",
        "listening": _callback_server is not None,
    }


@router.get("/api/upstox/auth/callback-poll")
async def callback_poll():
    code = await asyncio.to_thread(_read_callback_code)
    if code:
        await asyncio.to_thread(_clear_callback_code)
        return {"code": code}
    return {"code": None}


@router.post("/api/upstox/auth/disconnect")
async def auth_disconnect():
    from pathlib import Path
    token_file = Path(os.path.expanduser("~/.upstox/token.json"))
    if token_file.exists():
        await asyncio.to_thread(token_file.unlink)
    global _client, _callback_server
    _client = None
    await asyncio.to_thread(_stop_callback_listener)
    return {"ok": True}


@router.post("/api/upstox/auth/callback")
async def auth_callback(code: str = Query(...)):
    client = await _require_client()
    try:
        token = await asyncio.to_thread(client._auth._exchange_code, code)
        if token:
            client._auth.access_token = token
            await asyncio.to_thread(client._auth.save_token)
            return {"message": "Authentication successful", "connected": True}
        raise HTTPException(400, "Failed to exchange authorization code")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(502, f"Upstox API error: {e}")


# ── Callback listener helpers ────────────────────────────────────────────


def _start_callback_listener():
    global _callback_server
    _stop_callback_listener()
    try:

        class CallbackHandler(http.server.SimpleHTTPRequestHandler):
            def do_GET(handler_self):
                if "/callback" in handler_self.path:
                    query = urllib.parse.urlparse(handler_self.path).query
                    params = urllib.parse.parse_qs(query)
                    if "code" in params:
                        _write_callback_code(params["code"][0])
                        handler_self.send_response(200)
                        handler_self.send_header("Content-type", "text/html")
                        handler_self.end_headers()
                        handler_self.wfile.write(
                            b"<html><body><h1>Authentication successful!</h1>"
                            b"<p>You can close this window now.</p></body></html>"
                        )
                        threading.Thread(target=_shutdown_after_callback).start()
                    else:
                        handler_self.send_response(400)
                        handler_self.end_headers()
                else:
                    handler_self.send_response(404)
                    handler_self.end_headers()

            def log_message(self, fmt, *args):
                pass

        def _shutdown_after_callback():
            import time
            time.sleep(0.5)
            _stop_callback_listener()

        class ReuseAddrTCPServer(socketserver.TCPServer):
            allow_reuse_address = True
        _callback_server = ReuseAddrTCPServer(("localhost", 5000), CallbackHandler)
        _callback_server.timeout = 120
        thread = threading.Thread(target=_callback_server.serve_forever, daemon=True)
        thread.start()
    except Exception:
        _callback_server = None


def _stop_callback_listener():
    global _callback_server
    if _callback_server is not None:
        try:
            _callback_server.shutdown()
            _callback_server.server_close()
        except Exception:
            pass
        _callback_server = None


def _write_callback_code(code: str):
    try:
        with open(_CALLBACK_FILE, "w") as f:
            f.write(code)
    except Exception:
        pass


def _read_callback_code() -> Optional[str]:
    try:
        with open(_CALLBACK_FILE) as f:
            return f.read().strip()
    except Exception:
        return None


def _clear_callback_code():
    try:
        os.unlink(_CALLBACK_FILE)
    except Exception:
        pass


# ── Market Data ───────────────────────────────────────────────────────────


@router.get("/api/upstox/price/{symbol}")
async def get_price(symbol: str):
    client = await _require_client()
    try:
        price = await asyncio.to_thread(client.get_price, symbol.upper())
        return {"symbol": symbol.upper(), "price": price}
    except Exception as e:
        raise HTTPException(502, f"Upstox API error: {e}")


@router.get("/api/upstox/quote/{symbol}")
async def get_quote(symbol: str):
    client = await _require_client()
    try:
        data = await asyncio.to_thread(client.get_quote, symbol.upper())
        if data is None:
            return {"symbol": symbol.upper(), "quote": None}
        return {"symbol": symbol.upper(), "quote": data}
    except Exception as e:
        raise HTTPException(502, f"Upstox API error: {e}")


@router.get("/api/upstox/option-chain/{symbol}")
async def get_option_chain(symbol: str, expiry_date: str = ""):
    client = await _require_client()
    try:
        key = await asyncio.to_thread(client.get_instrument_key, symbol.upper())
        if not key:
            return {"symbol": symbol.upper(), "data": []}

        if not expiry_date:
            resp = await asyncio.to_thread(
                _req.get,
                f"https://api.upstox.com/v2/option/contract?instrument_key={key}",
                headers=client._auth.get_headers(),
                timeout=15,
            )
            if resp.status_code == 200:
                contracts = resp.json().get("data", [])
                expiries = sorted(set(c.get("expiry") for c in contracts if c.get("expiry")))
                if expiries:
                    expiry_date = expiries[0]
        if not expiry_date:
            return {"symbol": symbol.upper(), "data": []}

        resp = await asyncio.to_thread(
            _req.get,
            f"https://api.upstox.com/v2/option/chain?instrument_key={key}&expiry_date={expiry_date}",
            headers=client._auth.get_headers(),
            timeout=15,
        )
        if resp.status_code != 200:
            return {"symbol": symbol.upper(), "expiry": expiry_date, "data": []}
        data = resp.json().get("data", [])
        rows = []
        for item in data:
            strike = item.get("strike_price")
            ce = item.get("call_options", {})
            pe = item.get("put_options", {})
            ce_md = ce.get("market_data", {})
            pe_md = pe.get("market_data", {})
            ce_g = ce.get("option_greeks", {})
            pe_g = pe.get("option_greeks", {})
            rows.append({
                "strike": strike,
                "underlying_spot": item.get("underlying_spot_price"),
                "pcr": item.get("pcr"),
                "call": {
                    "ltp": ce_md.get("ltp"), "oi": ce_md.get("oi"),
                    "volume": ce_md.get("volume"), "iv": ce_g.get("iv"),
                    "delta": ce_g.get("delta"), "theta": ce_g.get("theta"),
                    "gamma": ce_g.get("gamma"), "vega": ce_g.get("vega"),
                },
                "put": {
                    "ltp": pe_md.get("ltp"), "oi": pe_md.get("oi"),
                    "volume": pe_md.get("volume"), "iv": pe_g.get("iv"),
                    "delta": pe_g.get("delta"), "theta": pe_g.get("theta"),
                    "gamma": pe_g.get("gamma"), "vega": pe_g.get("vega"),
                },
            })
        return {"symbol": symbol.upper(), "expiry": expiry_date, "data": rows}
    except Exception as e:
        raise HTTPException(502, f"Upstox API error: {e}")


@router.get("/api/upstox/intraday/{symbol}")
async def get_intraday(symbol: str, interval: str = "1"):
    client = await _require_client()
    try:
        df = await asyncio.to_thread(client.fetch_intraday, symbol.upper(), interval=interval)
        if df is None or df.empty:
            return {"symbol": symbol.upper(), "interval": interval, "data": []}
        records = []
        for idx, row in df.iterrows():
            records.append({
                "datetime": idx.strftime("%Y-%m-%d %H:%M") if hasattr(idx, "strftime") else str(idx),
                "open": row["open"], "high": row["high"], "low": row["low"],
                "close": row["close"], "volume": row["volume"], "oi": row.get("oi", 0),
            })
        return {"symbol": symbol.upper(), "interval": interval, "data": records}
    except Exception as e:
        raise HTTPException(502, f"Upstox API error: {e}")


@router.get("/api/upstox/historical/{symbol}")
async def get_historical(
    symbol: str,
    interval: str = "day",
    from_date: str = "",
    to_date: str = "",
):
    client = await _require_client()
    try:
        if not from_date:
            from_date = (datetime.now().replace(day=1)).strftime("%Y-%m-%d")
        if not to_date:
            to_date = datetime.now().strftime("%Y-%m-%d")
        df = await asyncio.to_thread(
            client.fetch_historical,
            symbol.upper(),
            interval=interval,
            from_date=from_date,
            to_date=to_date,
        )
        if df is None or df.empty:
            return {"symbol": symbol.upper(), "interval": interval, "data": []}
        records = []
        for idx, row in df.iterrows():
            records.append({
                "datetime": idx.strftime("%Y-%m-%d") if hasattr(idx, "strftime") else str(idx),
                "open": row["open"], "high": row["high"], "low": row["low"],
                "close": row["close"], "volume": row["volume"], "oi": row.get("oi", 0),
            })
        return {"symbol": symbol.upper(), "interval": interval, "data": records}
    except Exception as e:
        raise HTTPException(502, f"Upstox API error: {e}")


# ── Account ───────────────────────────────────────────────────────────────


@router.get("/api/upstox/funds")
async def get_funds():
    client = await _require_client()
    try:
        data = await asyncio.to_thread(client.get_funds)
        return data or {}
    except Exception as e:
        raise HTTPException(502, f"Upstox API error: {e}")


@router.get("/api/upstox/positions")
async def get_positions():
    client = await _require_client()
    try:
        data = await asyncio.to_thread(client.get_positions)
        return {"data": data or []}
    except Exception as e:
        raise HTTPException(502, f"Upstox API error: {e}")


# ── Orders ────────────────────────────────────────────────────────────────


class UpstoxOrderRequest(BaseModel):
    symbol: str
    transaction_type: str
    quantity: int
    order_type: str = "MARKET"
    price: float = 0
    trigger_price: float = 0
    product: str = "D"
    confirm: bool = False


@router.post("/api/upstox/orders")
async def place_order(req: UpstoxOrderRequest):
    if not req.confirm:
        raise HTTPException(400, "Order not confirmed. Set confirm=true to proceed.")
    client = await _require_client()
    try:
        result = await asyncio.to_thread(
            client.place_order,
            symbol=req.symbol.upper(),
            transaction_type=req.transaction_type.upper(),
            quantity=req.quantity,
            order_type=req.order_type.upper(),
            price=req.price,
            trigger_price=req.trigger_price,
            product=req.product,
        )
        return result or {}
    except Exception as e:
        raise HTTPException(502, f"Upstox API error: {e}")
