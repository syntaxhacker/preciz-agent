import os
import sys
import pytest
from unittest.mock import patch, MagicMock, AsyncMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fastapi.testclient import TestClient
import utils
from api_server import app


@pytest.fixture(autouse=True)
def isolated_dirs(tmp_path):
    utils.SESSIONS_DIR = str(tmp_path / "sessions")
    utils.ROUTINES_DIR = str(tmp_path / "routines")
    utils.INDMONEY_TOKENS_DIR = str(tmp_path / "indmoney_tokens")
    os.makedirs(utils.INDMONEY_TOKENS_DIR, exist_ok=True)


client = TestClient(app)


class TestIndmoneyAsync:
    """Test INDmoney router endpoints are async and non-blocking."""

    @pytest.mark.asyncio
    async def test_status_not_enabled(self):
        with patch.dict(os.environ, {}, clear=True):
            resp = client.get("/api/indmoney/status")
            assert resp.status_code == 200
            data = resp.json()
            assert data["connected"] is False

    @pytest.mark.asyncio
    async def test_status_with_user_id(self):
        resp = client.get("/api/indmoney/status?user_id=nonexistent")
        assert resp.status_code == 200
        assert resp.json()["connected"] is False

    @pytest.mark.asyncio
    async def test_save_token(self):
        resp = client.post("/api/indmoney/token", json={
            "user_id": "test_user",
            "access_token": "test_token_123",
        })
        assert resp.status_code == 200
        assert resp.json()["ok"] is True
        token = utils.get_indmoney_token("test_user")
        assert token == "test_token_123"

    @pytest.mark.asyncio
    async def test_save_token_missing_fields(self):
        resp = client.post("/api/indmoney/token", json={
            "user_id": "test_user",
        })
        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_disconnect(self):
        utils.save_indmoney_token("disc_user", "token")
        resp = client.post("/api/indmoney/disconnect", json={"user_id": "disc_user"})
        assert resp.status_code == 200
        assert resp.json()["ok"] is True
        assert utils.get_indmoney_token("disc_user") is None

    @pytest.mark.asyncio
    async def test_profile_not_configured(self):
        with patch.dict(os.environ, {}, clear=True):
            resp = client.get("/api/indmoney/profile")
            assert resp.status_code == 503
            assert "not configured" in resp.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_funds_not_configured(self):
        with patch.dict(os.environ, {}, clear=True):
            resp = client.get("/api/indmoney/funds")
            assert resp.status_code == 503

    @pytest.mark.asyncio
    async def test_holdings_not_configured(self):
        with patch.dict(os.environ, {}, clear=True):
            resp = client.get("/api/indmoney/holdings")
            assert resp.status_code == 503

    @pytest.mark.asyncio
    async def test_positions_not_configured(self):
        with patch.dict(os.environ, {}, clear=True):
            resp = client.get("/api/indmoney/positions")
            assert resp.status_code == 503

    @pytest.mark.asyncio
    async def test_price_not_configured(self):
        with patch.dict(os.environ, {}, clear=True):
            resp = client.get("/api/indmoney/price/RELIANCE")
            assert resp.status_code == 503

    @pytest.mark.asyncio
    async def test_quote_not_configured(self):
        with patch.dict(os.environ, {}, clear=True):
            resp = client.get("/api/indmoney/quote/RELIANCE")
            assert resp.status_code == 503

    @pytest.mark.asyncio
    async def test_order_not_configured(self):
        with patch.dict(os.environ, {}, clear=True):
            resp = client.post("/api/indmoney/orders", json={
                "symbol": "RELIANCE",
                "transaction_type": "BUY",
                "quantity": 1,
                "confirm": True,
            })
            assert resp.status_code == 503

    @pytest.mark.asyncio
    async def test_order_not_confirmed(self):
        with patch.dict(os.environ, {}, clear=True):
            resp = client.post("/api/indmoney/orders", json={
                "symbol": "RELIANCE",
                "transaction_type": "BUY",
                "quantity": 1,
                "confirm": False,
            })
            assert resp.status_code == 400
            assert "not confirmed" in resp.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_order_book_not_configured(self):
        with patch.dict(os.environ, {}, clear=True):
            resp = client.get("/api/indmoney/orders/book")
            assert resp.status_code == 503

    @pytest.mark.asyncio
    async def test_profile_mock_client(self):
        mock_client = MagicMock()
        mock_client.fetch_user_profile.return_value = {"name": "Test User", "email": "test@example.com"}
        
        with patch("fetcher.indmoney_client.get_indmoney_client", return_value=mock_client):
            with patch("fetcher.indmoney_client.is_enabled", return_value=True):
                resp = client.get("/api/indmoney/profile")
                assert resp.status_code == 200
                data = resp.json()
                assert data["name"] == "Test User"

    @pytest.mark.asyncio
    async def test_price_mock_client(self):
        mock_client = MagicMock()
        mock_client.get_price.return_value = 2450.50
        
        with patch("fetcher.indmoney_client.get_indmoney_client", return_value=mock_client):
            with patch("fetcher.indmoney_client.is_enabled", return_value=True):
                resp = client.get("/api/indmoney/price/RELIANCE")
                assert resp.status_code == 200
                data = resp.json()
                assert data["symbol"] == "RELIANCE"
                assert data["ltp"] == 2450.50

    @pytest.mark.asyncio
    async def test_funds_mock_client(self):
        mock_client = MagicMock()
        mock_client.fetch_funds.return_value = {"equity": 100000, "commodity": 50000}
        
        with patch("fetcher.indmoney_client.get_indmoney_client", return_value=mock_client):
            with patch("fetcher.indmoney_client.is_enabled", return_value=True):
                resp = client.get("/api/indmoney/funds")
                assert resp.status_code == 200
                data = resp.json()
                assert data["equity"] == 100000

    @pytest.mark.asyncio
    async def test_holdings_mock_client(self):
        mock_client = MagicMock()
        mock_df = MagicMock()
        mock_df.empty = False
        mock_df.to_dict.return_value = [
            {"symbol": "RELIANCE", "quantity": 10, "avg_price": 2400},
        ]
        mock_client.fetch_holdings.return_value = mock_df
        
        with patch("fetcher.indmoney_client.get_indmoney_client", return_value=mock_client):
            with patch("fetcher.indmoney_client.is_enabled", return_value=True):
                resp = client.get("/api/indmoney/holdings")
                assert resp.status_code == 200
                data = resp.json()
                assert len(data) == 1
                assert data[0]["symbol"] == "RELIANCE"

    @pytest.mark.asyncio
    async def test_positions_mock_client(self):
        mock_client = MagicMock()
        mock_df = MagicMock()
        mock_df.empty = False
        mock_df.to_dict.return_value = [
            {"symbol": "RELIANCE", "quantity": 5, "pnl": 500},
        ]
        mock_client.fetch_positions.return_value = mock_df
        
        with patch("fetcher.indmoney_client.get_indmoney_client", return_value=mock_client):
            with patch("fetcher.indmoney_client.is_enabled", return_value=True):
                resp = client.get("/api/indmoney/positions")
                assert resp.status_code == 200
                data = resp.json()
                assert len(data) == 1
                assert data[0]["symbol"] == "RELIANCE"

    @pytest.mark.asyncio
    async def test_quote_mock_client(self):
        mock_client = MagicMock()
        mock_client.get_quote.return_value = {"symbol": "RELIANCE", "ltp": 2450, "change": 1.5}
        
        with patch("fetcher.indmoney_client.get_indmoney_client", return_value=mock_client):
            with patch("fetcher.indmoney_client.is_enabled", return_value=True):
                resp = client.get("/api/indmoney/quote/RELIANCE")
                assert resp.status_code == 200
                data = resp.json()
                assert data["symbol"] == "RELIANCE"
                assert data["ltp"] == 2450

    @pytest.mark.asyncio
    async def test_order_book_mock_client(self):
        mock_client = MagicMock()
        mock_df = MagicMock()
        mock_df.empty = False
        mock_df.to_dict.return_value = [
            {"order_id": "123", "symbol": "RELIANCE", "status": "complete"},
        ]
        mock_client.fetch_order_book.return_value = mock_df
        
        with patch("fetcher.indmoney_client.get_indmoney_client", return_value=mock_client):
            with patch("fetcher.indmoney_client.is_enabled", return_value=True):
                resp = client.get("/api/indmoney/orders/book")
                assert resp.status_code == 200
                data = resp.json()
                assert len(data) == 1
                assert data[0]["order_id"] == "123"

    @pytest.mark.asyncio
    async def test_place_order_mock_client(self):
        mock_client = MagicMock()
        mock_client.place_order.return_value = {"order_id": "456", "status": "pending"}
        
        with patch("fetcher.indmoney_client.get_indmoney_client", return_value=mock_client):
            with patch("fetcher.indmoney_client.is_enabled", return_value=True):
                resp = client.post("/api/indmoney/orders", json={
                    "symbol": "RELIANCE",
                    "transaction_type": "BUY",
                    "quantity": 10,
                    "order_type": "MARKET",
                    "price": 0,
                    "product": "CNC",
                    "confirm": True,
                })
                assert resp.status_code == 200
                data = resp.json()
                assert data["order_id"] == "456"
