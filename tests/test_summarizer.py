import pytest
import sys
sys.path.insert(0, ".")


class TestPrompts:
    def test_agent_system_not_empty(self):
        from summarizer.prompts import AGENT_SYSTEM
        assert len(AGENT_SYSTEM) > 100
        assert "reddit_top" in AGENT_SYSTEM
        assert "web_search" in AGENT_SYSTEM
        assert "generate_report" in AGENT_SYSTEM

    def test_styling_rules_not_empty(self):
        from summarizer.prompts import STYLING_RULES
        assert len(STYLING_RULES) > 50


class TestLlmClient:
    def test_get_client(self):
        from summarizer.llm_client import get_client
        client = get_client()
        assert client is not None
        assert client.base_url.host == "openrouter.ai"
