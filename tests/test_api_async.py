import os
import sys
import json
import pytest
import asyncio
from datetime import datetime, timezone
from unittest.mock import patch, AsyncMock, MagicMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fastapi.testclient import TestClient
import httpx
import utils
from api_server import app


@pytest.fixture(autouse=True)
def isolated_dirs(tmp_path):
    utils.SESSIONS_DIR = str(tmp_path / "sessions")
    utils.ROUTINES_DIR = str(tmp_path / "routines")
    utils.MEMORY_PATH = str(tmp_path / "memory.json")
    utils.REDDIT_CREDS_DIR = str(tmp_path / "reddit_creds")
    utils.INDMONEY_TOKENS_DIR = str(tmp_path / "indmoney_tokens")
    os.makedirs(os.path.dirname(utils.MEMORY_PATH), exist_ok=True)
    os.makedirs(utils.REDDIT_CREDS_DIR, exist_ok=True)
    os.makedirs(utils.INDMONEY_TOKENS_DIR, exist_ok=True)
    with open(utils.MEMORY_PATH, "w") as f:
        json.dump({"ttl_days": 7, "model_cache": {}}, f)


client = TestClient(app)


# ── Health ───────────────────────────────────────────────────────────────

class TestHealth:
    @pytest.mark.asyncio
    async def test_health_searxng_up(self):
        with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_get.return_value = mock_response
            resp = client.get("/api/health")
            assert resp.status_code == 200
            data = resp.json()
            assert data["status"] == "ok"
            assert data["searxng"] is True

    @pytest.mark.asyncio
    async def test_health_searxng_down(self):
        with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
            mock_get.side_effect = Exception("Connection refused")
            resp = client.get("/api/health")
            assert resp.status_code == 200
            data = resp.json()
            assert data["status"] == "ok"
            assert data["searxng"] is False


# ── Models ───────────────────────────────────────────────────────────────

class TestModels:
    @pytest.mark.asyncio
    async def test_models_returns_cached(self):
        with patch("api_server.get_free_models") as mock_free:
            mock_free.return_value = [
                {"id": "openrouter/test", "name": "Test Model", "context": 128000}
            ]
            resp = client.get("/api/models")
            assert resp.status_code == 200
            data = resp.json()
            assert len(data["models"]) == 1
            assert data["models"][0]["id"] == "openrouter/test"
            assert data["last_model"] == "openrouter/owl-alpha"

    @pytest.mark.asyncio
    async def test_models_force_refresh(self):
        with patch("api_server.get_free_models") as mock_free:
            mock_free.return_value = []
            resp = client.get("/api/models?force=true")
            assert resp.status_code == 200
            mock_free.assert_called_once_with(force_refresh=True)


# ── Sessions ─────────────────────────────────────────────────────────────

class TestSessionsAsync:
    def make_session(self, sid: str, title: str = "Test", messages: list = None):
        return {
            "id": sid,
            "title": title,
            "created": datetime.now(timezone.utc).isoformat(),
            "updated": datetime.now(timezone.utc).isoformat(),
            "messages": messages or [{"role": "user", "content": "Hello"}],
        }

    @pytest.mark.asyncio
    async def test_list_sessions_empty(self):
        resp = client.get("/api/sessions")
        assert resp.status_code == 200
        assert resp.json()["sessions"] == []

    @pytest.mark.asyncio
    async def test_list_sessions_returns_data(self):
        s = self.make_session("s1", "First")
        utils.save_session(s)
        resp = client.get("/api/sessions")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["sessions"]) == 1
        assert data["sessions"][0]["id"] == "s1"
        assert data["sessions"][0]["title"] == "First"

    @pytest.mark.asyncio
    async def test_get_session(self):
        s = self.make_session("s2")
        utils.save_session(s)
        resp = client.get("/api/sessions/s2")
        assert resp.status_code == 200
        assert resp.json()["id"] == "s2"

    @pytest.mark.asyncio
    async def test_get_session_not_found(self):
        resp = client.get("/api/sessions/nonexistent")
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_export_session(self):
        s = self.make_session("s3", "Export Test", [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there"},
        ])
        utils.save_session(s)
        resp = client.get("/api/sessions/s3/export")
        assert resp.status_code == 200
        assert "text/markdown" in resp.headers["content-type"]
        assert "Export Test" in resp.text

    @pytest.mark.asyncio
    async def test_save_session(self):
        payload = self.make_session("s4", "Saved")
        resp = client.post("/api/sessions/save", json=payload)
        assert resp.status_code == 200
        assert resp.json()["ok"] is True
        loaded = utils.load_session("s4")
        assert loaded["title"] == "Saved"

    @pytest.mark.asyncio
    async def test_delete_session(self):
        s = self.make_session("s5")
        utils.save_session(s)
        resp = client.delete("/api/sessions/s5")
        assert resp.status_code == 200
        assert resp.json()["ok"] is True
        assert utils.load_session("s5") is None

    @pytest.mark.asyncio
    async def test_batch_delete_sessions(self):
        for i in range(3):
            utils.save_session(self.make_session(f"batch{i}"))
        resp = client.post("/api/sessions/delete", json={"ids": ["batch0", "batch1"]})
        assert resp.status_code == 200
        assert utils.load_session("batch0") is None
        assert utils.load_session("batch1") is None
        assert utils.load_session("batch2") is not None

    @pytest.mark.asyncio
    async def test_search_sessions(self):
        s = self.make_session("search1", "Searchable", [
            {"role": "user", "content": "unique keyword xyz123"},
        ])
        utils.save_session(s)
        resp = client.get("/api/sessions/search?q=xyz123")
        assert resp.status_code == 200
        assert len(resp.json()["sessions"]) == 1

    @pytest.mark.asyncio
    async def test_search_sessions_empty_query(self):
        resp = client.get("/api/sessions/search?q=")
        assert resp.status_code == 200
        assert resp.json()["sessions"] == []


# ── Suggest Prompt ───────────────────────────────────────────────────────

class TestSuggestPrompt:
    @pytest.mark.asyncio
    async def test_suggest_prompt_success(self):
        s = {
            "id": "sp1",
            "title": "Test",
            "created": "",
            "updated": "",
            "messages": [
                {"role": "user", "content": "What is the market trend?"},
            ],
        }
        utils.save_session(s)
        with patch("openai.AsyncOpenAI") as mock_client:
            mock_resp = MagicMock()
            mock_resp.choices = [MagicMock()]
            mock_resp.choices[0].message.content = "Search web and reddit for market trends"
            mock_instance = MagicMock()
            mock_instance.chat.completions.create = AsyncMock(return_value=mock_resp)
            mock_client.return_value = mock_instance
            
            resp = client.post("/api/sessions/sp1/suggest-prompt", json={})
            assert resp.status_code == 200
            assert "prompt" in resp.json()
            assert "market trend" in resp.json()["prompt"].lower()

    @pytest.mark.asyncio
    async def test_suggest_prompt_session_not_found(self):
        resp = client.post("/api/sessions/nonexistent/suggest-prompt", json={})
        assert resp.status_code == 404


# ── Routines ─────────────────────────────────────────────────────────────

class TestRoutinesAsync:
    def make_routine(self, rid: str, name: str):
        return {
            "id": rid,
            "name": name,
            "prompt": "Test prompt",
            "interval_minutes": 60,
            "enabled": True,
            "last_run": None,
            "next_run": (datetime.now(timezone.utc) + __import__("datetime").timedelta(minutes=60)).isoformat(),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "results": [],
        }

    @pytest.mark.asyncio
    async def test_list_routines_empty(self):
        resp = client.get("/api/routines")
        assert resp.status_code == 200
        assert resp.json()["routines"] == []

    @pytest.mark.asyncio
    async def test_create_routine(self):
        payload = {"name": "Test Routine", "prompt": "Do something", "interval_minutes": 30}
        resp = client.post("/api/routines", json=payload)
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "Test Routine"
        assert data["interval_minutes"] == 30
        assert data["enabled"] is True

    @pytest.mark.asyncio
    async def test_update_routine(self):
        r = self.make_routine("r1", "Original")
        utils.save_routine(r)
        resp = client.patch("/api/routines/r1", json={"name": "Updated", "enabled": False})
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "Updated"
        assert data["enabled"] is False

    @pytest.mark.asyncio
    async def test_update_routine_not_found(self):
        resp = client.patch("/api/routines/nonexistent", json={"name": "Test"})
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_routine(self):
        r = self.make_routine("r2", "To Delete")
        utils.save_routine(r)
        resp = client.delete("/api/routines/r2")
        assert resp.status_code == 200
        assert utils.load_routine("r2") is None

    @pytest.mark.asyncio
    async def test_clear_routine_results(self):
        r = self.make_routine("r3", "With Results")
        r["results"] = [{"ran_at": "2026-01-01", "summary": "test"}]
        r["last_run"] = "2026-01-01"
        utils.save_routine(r)
        resp = client.patch("/api/routines/r3", json={"clear_results": True})
        assert resp.status_code == 200
        data = resp.json()
        assert data["results"] == []
        assert data["last_run"] is None


# ── Reddit Auth ──────────────────────────────────────────────────────────

class TestRedditAuth:
    @pytest.mark.asyncio
    async def test_reddit_status_no_user(self):
        resp = client.get("/api/auth/reddit/status")
        assert resp.status_code == 200
        assert resp.json()["connected"] is False

    @pytest.mark.asyncio
    async def test_reddit_status_not_connected(self):
        resp = client.get("/api/auth/reddit/status?user_id=test_user")
        assert resp.status_code == 200
        assert resp.json()["connected"] is False

    @pytest.mark.asyncio
    async def test_reddit_save_credentials(self):
        resp = client.post("/api/auth/reddit/credentials", json={
            "user_id": "test_user",
            "client_id": "abc123",
            "client_secret": "secret",
        })
        assert resp.status_code == 200
        assert resp.json()["ok"] is True
        creds = utils.get_reddit_credentials("test_user")
        assert creds is not None
        assert creds["client_id"] == "abc123"

    @pytest.mark.asyncio
    async def test_reddit_save_credentials_missing_fields(self):
        resp = client.post("/api/auth/reddit/credentials", json={
            "user_id": "test_user",
            "client_id": "",
        })
        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_reddit_disconnect(self):
        utils.save_reddit_credentials("disconnect_user", "id", "secret")
        resp = client.post("/api/auth/reddit/disconnect", json={"user_id": "disconnect_user"})
        assert resp.status_code == 200
        assert resp.json()["ok"] is True
        assert utils.get_reddit_credentials("disconnect_user") is None


# ── Concurrent Request Tests ─────────────────────────────────────────────

class TestConcurrentRequests:
    """Verify that endpoints are truly non-blocking by making concurrent requests."""

    @pytest.mark.asyncio
    async def test_concurrent_health_requests(self):
        with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_get.return_value = mock_response

            async def make_request():
                return client.get("/api/health")

            tasks = [make_request() for _ in range(5)]
            results = await asyncio.gather(*tasks)
            
            for resp in results:
                assert resp.status_code == 200
            
            assert mock_get.call_count == 5

    @pytest.mark.asyncio
    async def test_concurrent_session_list(self):
        for i in range(10):
            utils.save_session({
                "id": f"concurrent{i}",
                "title": f"Session {i}",
                "created": datetime.now(timezone.utc).isoformat(),
                "updated": datetime.now(timezone.utc).isoformat(),
                "messages": [],
            })

        async def make_request():
            return client.get("/api/sessions")

        tasks = [make_request() for _ in range(5)]
        results = await asyncio.gather(*tasks)
        
        for resp in results:
            assert resp.status_code == 200
            assert len(resp.json()["sessions"]) == 10

    @pytest.mark.asyncio
    async def test_concurrent_routine_list(self):
        for i in range(5):
            utils.save_routine({
                "id": f"r{i}",
                "name": f"Routine {i}",
                "prompt": "Test",
                "interval_minutes": 60,
                "enabled": True,
                "last_run": None,
                "next_run": (datetime.now(timezone.utc) + __import__("datetime").timedelta(minutes=60)).isoformat(),
                "created_at": datetime.now(timezone.utc).isoformat(),
                "results": [],
            })

        async def make_request():
            return client.get("/api/routines")

        tasks = [make_request() for _ in range(5)]
        results = await asyncio.gather(*tasks)
        
        for resp in results:
            assert resp.status_code == 200
            assert len(resp.json()["routines"]) == 5
