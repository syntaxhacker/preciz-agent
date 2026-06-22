import os
import sys
import tempfile
sys.path.insert(0, ".")

from utils import load_memory, save_memory, save_session, load_session, list_sessions, delete_session
import utils

DEFAULT_MEMORY = {"ttl_days": 7, "model_cache": {}}


class TestMainUtils:
    def setup_method(self):
        save_memory(DEFAULT_MEMORY)

    def test_load_memory_default(self):
        memory = load_memory()
        assert "ttl_days" in memory
        assert "model_cache" in memory
        assert isinstance(memory["model_cache"], dict)
        assert "run_log" not in memory
        assert "post_cache" not in memory

    def test_save_and_load_memory(self):
        test_data = {"ttl_days": 7, "model_cache": {"test/model": {"context": 131072}}}
        save_memory(test_data)
        loaded = load_memory()
        assert loaded == test_data


class TestSessions:
    def setup_method(self):
        self._orig_dir = utils.SESSIONS_DIR
        utils.SESSIONS_DIR = tempfile.mkdtemp()

    def teardown_method(self):
        import shutil
        shutil.rmtree(utils.SESSIONS_DIR)
        utils.SESSIONS_DIR = self._orig_dir

    def test_save_and_load(self):
        session = {"id": "abc", "title": "Test", "created": "2026-06-05", "updated": "2026-06-05", "messages": []}
        save_session(session)
        loaded = load_session("abc")
        assert loaded["id"] == "abc"
        assert loaded["title"] == "Test"

    def test_list_sessions(self):
        save_session({"id": "x1", "title": "S1", "created": "2026-06-05", "updated": "2026-06-05", "messages": []})
        save_session({"id": "x2", "title": "S2", "created": "2026-06-06", "updated": "2026-06-06", "messages": []})
        sessions = list_sessions()
        assert len(sessions) == 2
        assert sessions[0]["id"] == "x2"

    def test_delete_session(self):
        save_session({"id": "d1", "title": "Del", "created": "", "updated": "", "messages": []})
        assert load_session("d1") is not None
        delete_session("d1")
        assert load_session("d1") is None
