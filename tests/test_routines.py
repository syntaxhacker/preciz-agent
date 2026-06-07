import os
import sys
import json
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import utils
from utils import save_routine, load_routine, list_routines, delete_routine


ROUTINE = {
    "id": "abc123",
    "name": "Test Routine",
    "prompt": "Generate a report",
    "interval_minutes": 60,
    "enabled": True,
    "last_run": None,
    "next_run": None,
    "created_at": "2026-06-06T12:00:00",
    "results": [],
}


@pytest.fixture(autouse=True)
def clean_routines(tmp_path):
    utils.ROUTINES_DIR = str(tmp_path)


class TestRoutineCRUD:
    def test_save_and_load_routine(self):
        save_routine(ROUTINE)
        loaded = load_routine("abc123")
        assert loaded is not None
        assert loaded["id"] == "abc123"
        assert loaded["name"] == "Test Routine"
        assert loaded["prompt"] == "Generate a report"
        assert loaded["interval_minutes"] == 60
        assert loaded["enabled"] is True
        assert loaded["results"] == []

    def test_load_nonexistent_routine(self):
        result = load_routine("doesnotexist")
        assert result is None

    def test_list_routines(self):
        r1 = {**ROUTINE, "id": "r1", "created_at": "2026-06-05T10:00:00"}
        r2 = {**ROUTINE, "id": "r2", "created_at": "2026-06-06T10:00:00"}
        save_routine(r1)
        save_routine(r2)
        routines = list_routines()
        assert len(routines) == 2
        assert routines[0]["id"] == "r2"
        assert routines[1]["id"] == "r1"

    def test_delete_routine(self):
        save_routine(ROUTINE)
        assert os.path.exists(os.path.join(utils.ROUTINES_DIR, "abc123.json"))
        delete_routine("abc123")
        assert not os.path.exists(os.path.join(utils.ROUTINES_DIR, "abc123.json"))
        assert load_routine("abc123") is None

    def test_save_routine_overwrites(self):
        r_orig = {**ROUTINE, "name": "Original"}
        save_routine(r_orig)
        r_updated = {**ROUTINE, "name": "Updated"}
        save_routine(r_updated)
        loaded = load_routine("abc123")
        assert loaded["name"] == "Updated"
