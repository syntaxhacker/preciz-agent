import asyncio
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="")


async def _require_client(user_id: str = ""):
    from fetcher.indmoney_client import get_indmoney_client, is_enabled
    if not await asyncio.to_thread(is_enabled, user_id):
        raise HTTPException(503, "INDmoney not configured")
    client = await asyncio.to_thread(get_indmoney_client, user_id)
    if client is None:
        raise HTTPException(503, "INDmoney not configured")
    return client


@router.get("/api/indmoney/status")
async def get_status(user_id: str = ""):
    from fetcher.indmoney_client import check_indmoney_status, is_enabled
    if user_id:
        return await asyncio.to_thread(check_indmoney_status, user_id)
    return await asyncio.to_thread(check_indmoney_status)


@router.post("/api/indmoney/token")
async def save_token(data: dict):
    user_id = data.get("user_id", "")
    access_token = data.get("access_token", "")
    if not user_id or not access_token:
        raise HTTPException(400, "user_id and access_token are required")
    from utils import save_indmoney_token
    await asyncio.to_thread(save_indmoney_token, user_id, access_token)
    return {"ok": True}


@router.post("/api/indmoney/disconnect")
async def delete_token(data: dict):
    user_id = data.get("user_id", "")
    if user_id:
        from utils import delete_indmoney_token
        await asyncio.to_thread(delete_indmoney_token, user_id)
    return {"ok": True}


@router.get("/api/indmoney/profile")
async def get_profile(user_id: str = ""):
    client = await _require_client(user_id)
    try:
        data = await asyncio.to_thread(client.fetch_user_profile)
        return data or {}
    except Exception as e:
        raise HTTPException(502, f"INDmoney API error: {e}")


@router.get("/api/indmoney/funds")
async def get_funds(user_id: str = ""):
    client = await _require_client(user_id)
    try:
        data = await asyncio.to_thread(client.fetch_funds)
        return data or {}
    except Exception as e:
        raise HTTPException(502, f"INDmoney API error: {e}")


@router.get("/api/indmoney/holdings")
async def get_holdings(user_id: str = ""):
    client = await _require_client(user_id)
    try:
        df = await asyncio.to_thread(client.fetch_holdings)
        if df is None or df.empty:
            return []
        return df.to_dict(orient="records")
    except Exception as e:
        raise HTTPException(502, f"INDmoney API error: {e}")


@router.get("/api/indmoney/positions")
async def get_positions(user_id: str = ""):
    client = await _require_client(user_id)
    try:
        df = await asyncio.to_thread(client.fetch_positions)
        if df is None or df.empty:
            return []
        return df.to_dict(orient="records")
    except Exception as e:
        raise HTTPException(502, f"INDmoney API error: {e}")


@router.get("/api/indmoney/price/{symbol}")
async def get_price(symbol: str, user_id: str = ""):
    client = await _require_client(user_id)
    try:
        price = await asyncio.to_thread(client.get_price, symbol)
        return {"symbol": symbol, "ltp": price}
    except Exception as e:
        raise HTTPException(502, f"INDmoney API error: {e}")


@router.get("/api/indmoney/quote/{symbol}")
async def get_quote(symbol: str, user_id: str = ""):
    client = await _require_client(user_id)
    try:
        data = await asyncio.to_thread(client.get_quote, symbol)
        return data or {}
    except Exception as e:
        raise HTTPException(502, f"INDmoney API error: {e}")


class OrderRequest(BaseModel):
    symbol: str
    transaction_type: str
    quantity: int
    order_type: str = "MARKET"
    price: float = 0
    product: str = "CNC"
    confirm: bool = False


@router.post("/api/indmoney/orders")
async def place_order(req: OrderRequest):
    if not req.confirm:
        raise HTTPException(400, "Order not confirmed. Set confirm=true to proceed.")
    client = await _require_client()
    try:
        result = await asyncio.to_thread(
            client.place_order,
            symbol=req.symbol,
            transaction_type=req.transaction_type,
            quantity=req.quantity,
            order_type=req.order_type,
            price=req.price,
            product=req.product,
        )
        return result or {}
    except Exception as e:
        raise HTTPException(502, f"INDmoney API error: {e}")


@router.get("/api/indmoney/orders/book")
async def get_order_book():
    client = await _require_client()
    try:
        df = await asyncio.to_thread(client.fetch_order_book)
        if df is None or df.empty:
            return []
        return df.to_dict(orient="records")
    except Exception as e:
        raise HTTPException(502, f"INDmoney API error: {e}")
