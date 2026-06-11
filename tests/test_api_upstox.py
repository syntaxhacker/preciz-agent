import os
import sys
import pytest
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fastapi.testclient import TestClient
import utils
from api_server import app


@pytest.fixture(autouse=True)
def isolated_dirs(tmp_path):
    utils.SESSIONS_DIR = str(tmp_path / "sessions")
    utils.ROUTINES_DIR = str(tmp_path / "routines")


@pytest.fixture(autouse=True)
def reset_upstox_client():
    import routers.upstox as upstox_router
    upstox_router._client = None
    yield
    upstox_router._client = None


client = TestClient(app)


class TestUpstoxAsync:
    """Test Upstox router endpoints are async and non-blocking."""

    @pytest.mark.asyncio
    async def test_auth_status_not_configured(self):
        with patch.dict(os.environ, {"UPSTOX_ENABLED": "false"}, clear=True):
            resp = client.get("/api/upstox/auth/status")
            assert resp.status_code == 200
            data = resp.json()
            assert data["connected"] is False
            assert data["valid"] is False
            assert "not configured" in data["message"].lower()

    @pytest.mark.asyncio
    async def test_login_not_configured(self):
        with patch.dict(os.environ, {}, clear=True):
            resp = client.get("/api/upstox/auth/login")
            assert resp.status_code == 503

    @pytest.mark.asyncio
    async def test_callback_poll_no_code(self):
        resp = client.get("/api/upstox/auth/callback-poll")
        assert resp.status_code == 200
        assert resp.json()["code"] is None

    @pytest.mark.asyncio
    async def test_auth_disconnect(self):
        resp = client.post("/api/upstox/auth/disconnect")
        assert resp.status_code == 200
        assert resp.json()["ok"] is True

    @pytest.mark.asyncio
    async def test_auth_callback_not_configured(self):
        with patch.dict(os.environ, {}, clear=True):
            resp = client.post("/api/upstox/auth/callback?code=test123")
            assert resp.status_code == 503

    @pytest.mark.asyncio
    async def test_price_not_configured(self):
        with patch.dict(os.environ, {}, clear=True):
            resp = client.get("/api/upstox/price/RELIANCE")
            assert resp.status_code == 503

    @pytest.mark.asyncio
    async def test_quote_not_configured(self):
        with patch.dict(os.environ, {}, clear=True):
            resp = client.get("/api/upstox/quote/RELIANCE")
            assert resp.status_code == 503

    @pytest.mark.asyncio
    async def test_intraday_not_configured(self):
        with patch.dict(os.environ, {}, clear=True):
            resp = client.get("/api/upstox/intraday/RELIANCE")
            assert resp.status_code == 503

    @pytest.mark.asyncio
    async def test_historical_not_configured(self):
        with patch.dict(os.environ, {}, clear=True):
            resp = client.get("/api/upstox/historical/RELIANCE")
            assert resp.status_code == 503

    @pytest.mark.asyncio
    async def test_funds_not_configured(self):
        with patch.dict(os.environ, {}, clear=True):
            resp = client.get("/api/upstox/funds")
            assert resp.status_code == 503

    @pytest.mark.asyncio
    async def test_positions_not_configured(self):
        with patch.dict(os.environ, {}, clear=True):
            resp = client.get("/api/upstox/positions")
            assert resp.status_code == 503

    @pytest.mark.asyncio
    async def test_place_order_not_configured(self):
        with patch.dict(os.environ, {}, clear=True):
            resp = client.post("/api/upstox/orders", json={
                "symbol": "RELIANCE",
                "transaction_type": "BUY",
                "quantity": 1,
                "confirm": True,
            })
            assert resp.status_code == 503

    @pytest.mark.asyncio
    async def test_place_order_not_confirmed(self):
        with patch.dict(os.environ, {}, clear=True):
            resp = client.post("/api/upstox/orders", json={
                "symbol": "RELIANCE",
                "transaction_type": "BUY",
                "quantity": 1,
                "confirm": False,
            })
            assert resp.status_code == 400
            assert "not confirmed" in resp.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_price_mock_client(self):
        mock_client = MagicMock()
        mock_client.get_price.return_value = 2450.50
        mock_client.load_token.return_value = True
        mock_client.authenticated = True
        mock_client.validate_token.return_value = True

        with patch("routers.upstox._get_client", return_value=mock_client):
            resp = client.get("/api/upstox/price/RELIANCE")
            assert resp.status_code == 200
            data = resp.json()
            assert data["symbol"] == "RELIANCE"
            assert data["price"] == 2450.50

    @pytest.mark.asyncio
    async def test_quote_mock_client(self):
        mock_client = MagicMock()
        mock_client.get_quote.return_value = {
            "symbol": "RELIANCE", "price": 2450.50, "open": 2440, "high": 2460,
            "low": 2430, "volume": 100000, "timestamp": "2026-01-01",
        }
        mock_client.load_token.return_value = True
        mock_client.authenticated = True
        mock_client.validate_token.return_value = True

        with patch("routers.upstox._get_client", return_value=mock_client):
            resp = client.get("/api/upstox/quote/RELIANCE")
            assert resp.status_code == 200
            data = resp.json()
            assert data["symbol"] == "RELIANCE"
            assert data["quote"] is not None
            assert data["quote"]["price"] == 2450.50

    @pytest.mark.asyncio
    async def test_funds_mock_client(self):
        mock_client = MagicMock()
        mock_client.get_funds.return_value = {
            "equity": {"available": 100000, "used": 5000},
            "commodity": {"available": 50000, "used": 0},
        }
        mock_client.load_token.return_value = True
        mock_client.authenticated = True
        mock_client.validate_token.return_value = True

        with patch("routers.upstox._get_client", return_value=mock_client):
            resp = client.get("/api/upstox/funds")
            assert resp.status_code == 200
            data = resp.json()
            assert data["equity"]["available"] == 100000

    @pytest.mark.asyncio
    async def test_positions_mock_client(self):
        mock_client = MagicMock()
        mock_client.get_positions.return_value = [
            {"trading_symbol": "RELIANCE", "net_qty": 10, "unrealised_pl": 500},
        ]
        mock_client.load_token.return_value = True
        mock_client.authenticated = True
        mock_client.validate_token.return_value = True

        with patch("routers.upstox._get_client", return_value=mock_client):
            resp = client.get("/api/upstox/positions")
            assert resp.status_code == 200
            data = resp.json()
            assert len(data["data"]) == 1
            assert data["data"][0]["trading_symbol"] == "RELIANCE"

    @pytest.mark.asyncio
    async def test_intraday_mock_client(self):
        mock_client = MagicMock()
        mock_df = MagicMock()
        mock_df.empty = False
        mock_df.iterrows.return_value = iter([
            (MagicMock(strftime=lambda fmt: "2026-01-01 09:15"), {
                "open": 2440, "high": 2460, "low": 2430, "close": 2450, "volume": 1000, "oi": 0,
            }),
            (MagicMock(strftime=lambda fmt: "2026-01-01 09:16"), {
                "open": 2450, "high": 2470, "low": 2440, "close": 2460, "volume": 2000, "oi": 0,
            }),
        ])
        mock_client.fetch_intraday.return_value = mock_df
        mock_client.load_token.return_value = True
        mock_client.authenticated = True
        mock_client.validate_token.return_value = True

        with patch("routers.upstox._get_client", return_value=mock_client):
            resp = client.get("/api/upstox/intraday/RELIANCE")
            assert resp.status_code == 200
            data = resp.json()
            assert data["symbol"] == "RELIANCE"
            assert len(data["data"]) == 2
            assert "open" in data["data"][0]

    @pytest.mark.asyncio
    async def test_historical_mock_client(self):
        mock_client = MagicMock()
        mock_df = MagicMock()
        mock_df.empty = False
        mock_df.iterrows.return_value = iter([
            (MagicMock(strftime=lambda fmt: "2026-01-01"), {
                "open": 2440, "high": 2460, "low": 2430, "close": 2450, "volume": 10000, "oi": 0,
            }),
            (MagicMock(strftime=lambda fmt: "2026-01-02"), {
                "open": 2450, "high": 2470, "low": 2440, "close": 2460, "volume": 20000, "oi": 0,
            }),
        ])
        mock_client.fetch_historical.return_value = mock_df
        mock_client.load_token.return_value = True
        mock_client.authenticated = True
        mock_client.validate_token.return_value = True

        with patch("routers.upstox._get_client", return_value=mock_client):
            resp = client.get("/api/upstox/historical/RELIANCE")
            assert resp.status_code == 200
            data = resp.json()
            assert data["symbol"] == "RELIANCE"
            assert len(data["data"]) == 2

    @pytest.mark.asyncio
    async def test_place_order_mock_client(self):
        mock_client = MagicMock()
        mock_client.place_order.return_value = {"order_id": "12345", "status": "complete"}
        mock_client.load_token.return_value = True
        mock_client.authenticated = True
        mock_client.validate_token.return_value = True

        with patch("routers.upstox._get_client", return_value=mock_client):
            resp = client.post("/api/upstox/orders", json={
                "symbol": "RELIANCE",
                "transaction_type": "BUY",
                "quantity": 10,
                "order_type": "MARKET",
                "price": 0,
                "trigger_price": 0,
                "product": "D",
                "confirm": True,
            })
            assert resp.status_code == 200
            data = resp.json()
            assert data["order_id"] == "12345"

    @pytest.mark.asyncio
    async def test_auth_status_mock_client(self):
        mock_client = MagicMock()
        mock_client.load_token.return_value = True
        mock_client.authenticated = True
        mock_client.validate_token.return_value = True

        with patch("routers.upstox._get_client", return_value=mock_client):
            resp = client.get("/api/upstox/auth/status")
            assert resp.status_code == 200
            data = resp.json()
            assert data["connected"] is True
            assert data["valid"] is True

    @pytest.mark.asyncio
    async def test_auth_status_token_expired(self):
        mock_client = MagicMock()
        mock_client.load_token.return_value = True
        mock_client.authenticated = True
        mock_client.validate_token.return_value = False

        with patch("routers.upstox._get_client", return_value=mock_client):
            resp = client.get("/api/upstox/auth/status")
            assert resp.status_code == 200
            data = resp.json()
            assert data["connected"] is True
            assert data["valid"] is False
            assert "expired" in data["message"].lower()

    @pytest.mark.asyncio
    async def test_login_mock_client(self):
        with patch.dict(os.environ, {
            "UPSTOX_ENABLED": "true",
            "UPSTOX_API_KEY": "test_key",
            "UPSTOX_API_SECRET": "test_secret",
        }, clear=False):
            resp = client.get("/api/upstox/auth/login")
            assert resp.status_code == 200
            data = resp.json()
            assert "auth_url" in data
            assert "upstox.com" in data["auth_url"]
            assert data["callback_url"] == "http://localhost:5000/callback"

    @pytest.mark.asyncio
    async def test_auth_callback_mock_client(self):
        mock_client = MagicMock()
        mock_auth = MagicMock()
        mock_auth._exchange_code.return_value = "new_token"
        mock_client._auth = mock_auth
        mock_client.load_token.return_value = True
        mock_client.authenticated = True
        mock_client.validate_token.return_value = True

        with patch("routers.upstox._get_client", return_value=mock_client):
            with patch("routers.upstox._require_client", return_value=mock_client):
                resp = client.post("/api/upstox/auth/callback?code=test_code")
                assert resp.status_code == 200
                data = resp.json()
                assert data["connected"] is True
                assert "successful" in data["message"].lower()
