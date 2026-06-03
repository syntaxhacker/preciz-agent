import os
import sys
sys.path.insert(0, ".")

from utils import load_memory, save_memory, save_report

class TestMainUtils:
    def test_load_memory_default(self):
        memory = load_memory()
        assert "seen_posts" in memory
        assert "run_log" in memory
        assert isinstance(memory["seen_posts"], list)
        assert isinstance(memory["run_log"], list)

    def test_save_and_load_memory(self):
        test_data = {"seen_posts": ["abc123"], "run_log": [{"subreddit": "test", "date": "now"}]}
        save_memory(test_data)
        loaded = load_memory()
        assert loaded == test_data

    def test_save_report_creates_file(self):
        content = "# Test Report\nSome content"
        filepath = save_report("testsub", "1d", content)
        assert os.path.exists(filepath)
        with open(filepath) as f:
            assert f.read() == content
        os.remove(filepath)

    def test_save_report_filename_format(self):
        filepath = save_report("IndianStreetBets", "1d", "content")
        basename = os.path.basename(filepath)
        assert basename.startswith("IndianStreetBets_1d_")
        assert basename.endswith(".md")
        os.remove(filepath)
