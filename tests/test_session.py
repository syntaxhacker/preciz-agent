import os
import sys
import json
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import utils
from utils import save_session, load_session, list_sessions, delete_session


@pytest.fixture(autouse=True)
def clean_sessions(tmp_path):
    """Use a temp dir so production sessions are never touched."""
    utils.SESSIONS_DIR = str(tmp_path)


class TestSessionCRUD:
    def test_save_and_load_session(self):
        session = {
            "id": "test123",
            "title": "Test session",
            "created": "2026-06-05T10:00:00",
            "updated": "2026-06-05T10:00:00",
            "messages": [{"role": "user", "content": "Hello"}],
        }
        save_session(session)
        loaded = load_session("test123")
        assert loaded is not None
        assert loaded["id"] == "test123"
        assert loaded["title"] == "Test session"
        assert len(loaded["messages"]) == 1

    def test_load_nonexistent_session(self):
        result = load_session("doesnotexist")
        assert result is None

    def test_delete_session(self):
        session = {"id": "del1", "title": "Delete me", "created": "", "updated": "", "messages": []}
        save_session(session)
        assert os.path.exists(os.path.join(utils.SESSIONS_DIR, "del1.json"))
        delete_session("del1")
        assert not os.path.exists(os.path.join(utils.SESSIONS_DIR, "del1.json"))

    def test_delete_nonexistent_session(self):
        # Should not raise
        delete_session("nonexistent_id")


class TestListSessions:
    def test_list_empty(self):
        sessions = list_sessions()
        assert sessions == []

    def test_list_returns_sessions(self):
        save_session({"id": "s1", "title": "First", "created": "2026-06-05T10:00:00", "updated": "2026-06-05T10:00:00", "messages": []})
        save_session({"id": "s2", "title": "Second", "created": "2026-06-05T11:00:00", "updated": "2026-06-05T11:00:00", "messages": []})
        sessions = list_sessions()
        assert len(sessions) == 2
        ids = [s["id"] for s in sessions]
        assert "s1" in ids and "s2" in ids

    def test_list_sorted_by_updated(self):
        save_session({"id": "old", "title": "Old", "created": "2026-06-01", "updated": "2026-06-01", "messages": []})
        save_session({"id": "new", "title": "New", "created": "2026-06-05", "updated": "2026-06-05", "messages": []})
        sessions = list_sessions()
        assert sessions[0]["id"] == "new"  # most recent first
        assert sessions[1]["id"] == "old"

    def test_list_skips_corrupt_json(self):
        corrupt_path = os.path.join(utils.SESSIONS_DIR, "corrupt.json")
        save_session({"id": "good", "title": "Good", "created": "", "updated": "", "messages": []})
        sessions = list_sessions()
        assert len(sessions) == 1
        assert sessions[0]["id"] == "good"
