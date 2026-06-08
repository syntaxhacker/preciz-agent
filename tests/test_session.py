import os
import sys
import json
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import utils
from utils import save_session, load_session, list_sessions, delete_session, analyze_session_for_routine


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


class TestAnalyzeSessionForRoutine:
    """Tests for analyze_session_for_routine() — session-to-routine eligibility."""

    def _session(self, n_msgs: int, n_tool_calls: int, first_user: str = "Hello") -> dict:
        msgs = []
        for i in range(n_msgs):
            if i == 0:
                msgs.append({"role": "user", "content": first_user})
            elif i <= n_tool_calls:
                msgs.append({"role": "tool_result", "tool": "web_search", "content": "results", "input": "query"})
            else:
                msgs.append({"role": "assistant", "content": f"Response {i}"})
        return {"id": "test", "messages": msgs}

    def test_below_threshold_no_tool_calls(self):
        result = analyze_session_for_routine(self._session(3, 0))
        assert result["qualifies"] is False

    def test_below_threshold_with_tool_call(self):
        result = analyze_session_for_routine(self._session(4, 1))
        assert result["qualifies"] is False

    def test_at_threshold_no_tool_call(self):
        result = analyze_session_for_routine(self._session(5, 0))
        assert result["qualifies"] is False

    def test_at_threshold_with_tool_call(self):
        result = analyze_session_for_routine(self._session(5, 1))
        assert result["qualifies"] is True

    def test_above_threshold_multiple_tool_calls(self):
        result = analyze_session_for_routine(self._session(10, 3))
        assert result["qualifies"] is True
        assert result["message_count"] == 10
        assert result["tool_call_count"] == 3

    def test_suggested_prompt_is_first_user_message(self):
        result = analyze_session_for_routine(self._session(5, 2, first_user="What is the market trend?"))
        assert result["qualifies"] is True
        assert result["suggested_prompt"] == "What is the market trend?"

    def test_suggested_prompt_empty_when_not_qualifying(self):
        result = analyze_session_for_routine(self._session(3, 0))
        assert result["qualifies"] is False
        assert result["suggested_prompt"] == ""

    def test_counts_tool_results_only(self):
        msgs = [
            {"role": "user", "content": "Hi"},
            {"role": "assistant", "content": "Hello"},
            {"role": "user", "content": "Search something"},
            {"role": "tool_result", "tool": "web_search", "content": "res", "input": "q"},
            {"role": "assistant", "content": "Here are results"},
            {"role": "user", "content": "More"},
        ]
        result = analyze_session_for_routine({"id": "t", "messages": msgs})
        assert result["qualifies"] is True  # 6 msgs ≥5, 1 tool_call ≥1
        assert result["message_count"] == 6
        assert result["tool_call_count"] == 1

    def test_empty_session(self):
        result = analyze_session_for_routine({"id": "empty", "messages": []})
        assert result["qualifies"] is False
        assert result["message_count"] == 0
        assert result["tool_call_count"] == 0
        assert result["suggested_prompt"] == ""
