import os

from dotenv import load_dotenv

load_dotenv()

_client = None
_client_user_id = None


def _get_token(user_id=None):
    if user_id:
        from utils import get_indmoney_token
        token = get_indmoney_token(user_id)
        if token:
            return token
    return os.getenv("INDMONEY_ACCESS_TOKEN", "")


def get_indmoney_client(user_id=None):
    global _client, _client_user_id
    enabled = os.getenv("INDMONEY_ENABLED", "false").lower() == "true"
    if not enabled and not user_id:
        return None
    token = _get_token(user_id)
    if not token:
        return None
    if _client is None or _client_user_id != user_id:
        from indmoney_client import INDmoneyClient
        _client = INDmoneyClient(access_token=token, quiet=True)
        _client_user_id = user_id
    return _client


def is_enabled(user_id=None) -> bool:
    return get_indmoney_client(user_id) is not None


def check_indmoney_status(user_id=None) -> dict:
    token = _get_token(user_id)
    if not token:
        return {"connected": False, "valid": False, "message": "No token configured"}
    enabled = os.getenv("INDMONEY_ENABLED", "false").lower() == "true"
    if not enabled:
        return {"connected": False, "valid": False, "message": "INDmoney not enabled (set INDMONEY_ENABLED=true)"}
    try:
        from indmoney_client import INDmoneyClient
        client = INDmoneyClient(access_token=token, quiet=True)
        profile = client.fetch_user_profile()
        if profile:
            name = profile.get("name", profile.get("email", ""))
            return {"connected": True, "valid": True, "message": f"Connected as {name}"}
        return {"connected": True, "valid": True, "message": "Connected"}
    except ValueError as e:
        return {"connected": True, "valid": False, "message": f"Token expired: {e}"}
    except Exception as e:
        err = str(e)
        if "expired" in err.lower() or "401" in err or "unauthorized" in err.lower():
            return {"connected": True, "valid": False, "message": "Token expired or invalid"}
        return {"connected": False, "valid": False, "message": f"Error: {err}"}


def format_portfolio(user_id=None) -> str:
    client = get_indmoney_client(user_id)
    if not client:
        return "INDmoney is not configured."
    parts = []
    try:
        profile = client.fetch_user_profile()
        if profile:
            parts.append("── Profile ──")
            if isinstance(profile, dict):
                for k in ("name", "email", "mobile"):
                    v = profile.get(k)
                    if v is not None:
                        parts.append(f"{k}: {v}")
    except Exception as e:
        parts.append(f"Profile error: {e}")

    try:
        funds = client.fetch_funds()
        if funds:
            parts.append("── Funds ──")
            if isinstance(funds, dict):
                for k, v in funds.items():
                    parts.append(f"{k}: {v}")
    except Exception as e:
        parts.append(f"Funds error: {e}")

    try:
        holdings = client.fetch_holdings()
        if holdings is not None and not holdings.empty:
            parts.append("── Holdings ──")
            for _, row in holdings.iterrows():
                sym = row.get("symbol", row.get("trading_symbol", "?"))
                qty = row.get("total_qty", row.get("quantity", row.get("qty", 0)))
                avg = row.get("avg_price", row.get("average_price", row.get("avg_price", 0)))
                parts.append(f"{sym} x{qty} @ \u20b9{avg}")
    except Exception as e:
        parts.append(f"Holdings error: {e}")

    try:
        positions = client.fetch_positions()
        if positions is not None and not positions.empty:
            parts.append("── Positions ──")
            for _, row in positions.iterrows():
                sym = row.get("symbol", row.get("trading_symbol", "?"))
                qty = row.get("net_qty", row.get("quantity", row.get("qty", 0)))
                pl = row.get("unrealised_pl", row.get("unrealized_pl", row.get("unrealised_pl", 0)))
                parts.append(f"{sym} x{qty} P&L: \u20b9{pl}")
    except Exception as e:
        parts.append(f"Positions error: {e}")

    return "\n".join(parts) if parts else "No portfolio data available."


def format_price(symbol: str, user_id=None) -> str:
    client = get_indmoney_client(user_id)
    if not client:
        return "INDmoney is not configured."
    try:
        price = client.get_price(symbol)
        if price is None:
            return f"{symbol}: price unavailable"
        return f"{symbol} LTP: \u20b9{price:.2f}"
    except Exception as e:
        return f"INDmoney API error: {e}"


def format_quote(symbol: str, user_id=None) -> str:
    client = get_indmoney_client(user_id)
    if not client:
        return "INDmoney is not configured."
    try:
        quote = client.get_quote(symbol)
        if quote is None:
            return f"{symbol}: quote unavailable"
        if isinstance(quote, dict):
            lines = [f"── {symbol} Quote ──"]
            for k, v in quote.items():
                lines.append(f"{k}: {v}")
            return "\n".join(lines)
        return str(quote)
    except Exception as e:
        return f"INDmoney API error: {e}"


def format_holdings(user_id=None) -> str:
    client = get_indmoney_client(user_id)
    if not client:
        return "INDmoney is not configured."
    try:
        df = client.fetch_holdings()
        if df is None or df.empty:
            return "No holdings data."
        lines = ["── Holdings ──"]
        cols = list(df.columns)
        lines.append(" | ".join(cols))
        for _, row in df.iterrows():
            lines.append(" | ".join(str(row[c]) for c in cols))
        return "\n".join(lines)
    except Exception as e:
        return f"INDmoney API error: {e}"
