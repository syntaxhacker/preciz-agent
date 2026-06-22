import os
import sys
import pytest
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fastapi.testclient import TestClient
import utils
import auth
from api_server import app


@pytest.fixture(autouse=True)
def isolated_dirs(tmp_path):
    utils.SESSIONS_DIR = str(tmp_path / "sessions")
    utils.ROUTINES_DIR = str(tmp_path / "routines")


@pytest.fixture(autouse=True)
def auth_token():
    token = auth.create_token("testuser", "user")
    client.headers.update({"Authorization": f"Bearer {token}"})
    return token


client = TestClient(app)


def make_msg(role: str, content: str = "", **kw) -> dict:
    m = {"role": role, "content": content}
    m.update(kw)
    return m


class TestSessionListRoutineEligible:
    """GET /api/sessions should return routine_eligible per session."""

    def test_no_sessions_returns_empty(self):
        resp = client.get("/api/sessions")
        assert resp.status_code == 200
        assert resp.json()["sessions"] == []

    def test_session_below_threshold_no_tool(self):
        s = {
            "id": "s1", "title": "No tools", "created": "", "updated": "",
            "messages": [make_msg("user", "hi"), make_msg("assistant", "hello")],
        }
        utils.save_session(s)
        resp = client.get("/api/sessions")
        data = resp.json()
        assert data["sessions"][0]["routine_eligible"] is False

    def test_session_meets_threshold(self):
        s = {
            "id": "s2", "title": "Has tools", "created": "", "updated": "",
            "messages": [
                make_msg("user", "search something"),
                make_msg("tool_result", "results", tool="web_search", input="q"),
                make_msg("tool_result", "more", tool="reddit_top", input="r/sub"),
                make_msg("tool_result", "report", tool="generate_report", input="{}"),
                make_msg("assistant", "here is the report"),
                make_msg("user", "follow up"),
            ],
        }
        utils.save_session(s)
        resp = client.get("/api/sessions")
        data = resp.json()
        assert data["sessions"][0]["routine_eligible"] is True

    def test_session_with_msg_count_but_no_tool(self):
        s = {
            "id": "s3", "title": "Many but no tools", "created": "", "updated": "",
            "messages": [
                make_msg("user", "a"), make_msg("assistant", "b"),
                make_msg("user", "c"), make_msg("assistant", "d"),
                make_msg("user", "e"), make_msg("assistant", "f"),
            ],
        }
        utils.save_session(s)
        resp = client.get("/api/sessions")
        data = resp.json()
        assert data["sessions"][0]["routine_eligible"] is False

    def test_multiple_sessions_mixed_eligibility(self):
        eligible = {
            "id": "e1", "title": "Eligible", "created": "", "updated": "",
            "messages": [
                make_msg("user", "go"),
                make_msg("tool_result", "res", tool="web_search", input="x"),
                make_msg("tool_result", "res", tool="web_search", input="y"),
                make_msg("tool_result", "res", tool="web_search", input="z"),
                make_msg("assistant", "done"),
                make_msg("user", "more"),
            ],
        }
        not_eligible = {
            "id": "n1", "title": "Not", "created": "", "updated": "",
            "messages": [make_msg("user", "hi"), make_msg("assistant", "bye")],
        }
        utils.save_session(eligible)
        utils.save_session(not_eligible)
        resp = client.get("/api/sessions")
        sessions = resp.json()["sessions"]
        by_id = {s["id"]: s for s in sessions}
        assert by_id["e1"]["routine_eligible"] is True
        assert by_id["n1"]["routine_eligible"] is False

    def test_eligible_flag_survives_session_with_tool_role(self):
        """Sessions saved from Next.js before the tool_result fix had role 'tool'
        instead of 'tool_result'. Verify these don't falsely qualify."""
        s = {
            "id": "nextjs_bad", "title": "Next.js old format", "created": "", "updated": "",
            "messages": [
                make_msg("user", "search"),
                {"role": "tool", "tool": "web_search", "content": "results"},
                make_msg("assistant", "done"),
                make_msg("user", "again"),
                make_msg("assistant", "ok"),
                make_msg("user", "more"),
                make_msg("assistant", "fine"),
            ],
        }
        utils.save_session(s)
        resp = client.get("/api/sessions")
        data = resp.json()
        assert data["sessions"][0]["routine_eligible"] is False


class TestSaveSessionReturnsSuggestion:
    """POST /api/sessions/save should return routine_suggestion."""

    def test_save_eligible_session(self):
        payload = {
            "id": "test1", "title": "Test", "model": "m",
            "created": datetime.now(timezone.utc).isoformat(),
            "updated": datetime.now(timezone.utc).isoformat(),
            "messages": [
                make_msg("user", "first query"),
                make_msg("tool_result", "data", tool="web_search", input="q"),
                make_msg("tool_result", "data", tool="reddit_top", input="r/sub"),
                make_msg("tool_result", "data", tool="fetch_article", input="url"),
                make_msg("assistant", "here's the report"),
                make_msg("user", "follow up"),
            ],
        }
        resp = client.post("/api/sessions/save", json=payload)
        data = resp.json()
        assert data["ok"] is True
        assert data["routine_suggestion"]["qualifies"] is True
        assert data["routine_suggestion"]["message_count"] == 6
        assert data["routine_suggestion"]["tool_call_count"] == 3
        assert data["routine_suggestion"]["suggested_prompt"] == "first query"

    def test_save_not_eligible_session(self):
        payload = {
            "id": "test2", "title": "No tools", "model": "m",
            "created": "", "updated": "",
            "messages": [
                make_msg("user", "hi"),
                make_msg("assistant", "hello"),
            ],
        }
        resp = client.post("/api/sessions/save", json=payload)
        data = resp.json()
        assert data["ok"] is True
        assert data["routine_suggestion"]["qualifies"] is False
        assert data["routine_suggestion"]["suggested_prompt"] == ""
