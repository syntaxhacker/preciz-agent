"""
Integration tests for chat, suggestions, fact-check, and agent chat.
Mocks external APIs (OpenRouter, SearXNG) to avoid real calls.
"""
import json
import re
import os
import sys
from unittest.mock import patch, MagicMock, ANY
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def _mock_round(reply: str, chunks: list, preamble_suppressed: bool = False):
    """Return a mock generator for _stream_agent_round."""
    def _fn(*_a, **_kw):
        def _gen():
            if reply and not reply.startswith("<"):
                from summarizer.llm_client import StreamChunk
                yield StreamChunk(reply)
            return reply, chunks, preamble_suppressed
        return _gen()
    return _fn


# ── Fixtures ──────────────────────────────────────────────────────────

@pytest.fixture
def mock_posts():
    return [
        {
            "id": "post1",
            "title": "Is AVGO a buy after the drop?",
            "selftext": "Broadcom dropped 14% after earnings despite beating estimates.",
            "score": 120,
            "num_comments": 35,
            "created_utc": 1717500000,
            "url": "https://reddit.com/r/wallstreetbets/comments/post1",
            "permalink": "https://reddit.com/r/wallstreetbets/comments/post1",
            "author": "testuser",
            "comments": [
                {"author": "user1", "score": 15, "body": "I think it's oversold."},
                {"author": "user2", "score": 8, "body": "AI growth is still strong."},
            ],
        },
        {
            "id": "post2",
            "title": "AVGO analysis: Strong fundamentals",
            "selftext": "Revenue up 143% YoY in AI segment.",
            "score": 85,
            "num_comments": 20,
            "created_utc": 1717500000,
            "url": "https://reddit.com/r/wallstreetbets/comments/post2",
            "permalink": "https://reddit.com/r/wallstreetbets/comments/post2",
            "author": "analyst1",
            "comments": [
                {"author": "user3", "score": 12, "body": "Long term hold for sure."},
            ],
        },
    ]


@pytest.fixture
def mock_news_posts():
    return [
        {
            "id": "news1",
            "title": "Broadcom Q2 Earnings Beat Estimates",
            "selftext": "Broadcom reported revenue of $29.4B beating consensus of $28.9B.",
            "score": 0,
            "num_comments": 0,
            "created_utc": 1717500000,
            "url": "https://reuters.com/article/broadcom-q2",
            "permalink": "https://reuters.com/article/broadcom-q2",
            "author": "reuters.com",
            "published": "2026-06-04",
            "_full_content": True,
        },
    ]


def make_mock_llm(content="Test response"):
    """Create a mock OpenAI response object."""
    mock_msg = MagicMock()
    mock_msg.content = content
    mock_choice = MagicMock()
    mock_choice.message = mock_msg
    mock_resp = MagicMock()
    mock_resp.choices = [mock_choice]
    mock_resp.error = None
    return mock_resp


class MockResponse:
    """Mock for requests.Response."""
    def __init__(self, json_data, status_code=200):
        self._json = json_data
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise Exception(f"HTTP {self.status_code}")
    def json(self):
        return self._json


# ── Test 1: Suggestions Parsing ──────────────────────────────────────

class TestSuggestionsParsing:
    """Verify SUGGESTIONS extraction from report text."""

    def test_suggestions_present(self):
        report = """## Report
Some content here.

### 9. Articles Covered
1. [Article](url) — Source — Date
<!-- SUGGESTIONS: ["What are the risks?", "Is it a buy?", "How does valuation look?"] -->
---
*Disclaimer*"""
        match = re.search(r"<!-- SUGGESTIONS:\s*(\[.*?\])\s*-->", report, re.DOTALL)
        assert match is not None
        suggestions = json.loads(match.group(1))
        assert len(suggestions) == 3
        assert "What are the risks?" in suggestions

    def test_suggestions_absent(self):
        report = """## Report
No suggestions block here."""
        match = re.search(r"<!-- SUGGESTIONS:\s*(\[.*?\])\s*-->", report, re.DOTALL)
        assert match is None

    def test_suggestions_with_whitespace(self):
        report = """Content
<!-- SUGGESTIONS:   ["Q1?", "Q2?"]   -->"""
        match = re.search(r"<!-- SUGGESTIONS:\s*(\[.*?\])\s*-->", report, re.DOTALL)
        assert match is not None
        suggestions = json.loads(match.group(1))
        assert suggestions == ["Q1?", "Q2?"]

    def test_strip_suggestions_from_report(self):
        report = """Header
Content
<!-- SUGGESTIONS: ["Q1"] -->
Footer"""
        match = re.search(r"<!-- SUGGESTIONS:\s*(\[.*?\])\s*-->", report, re.DOTALL)
        assert match is not None
        clean = report[:match.start()] + report[match.end():]
        assert "<!-- SUGGESTIONS:" not in clean
        assert "Header" in clean and "Content" in clean and "Footer" in clean


# ── Test 2: Agent Chat ───────────────────────────────────────────────

class TestAgentChat:
    """Verify agent_chat yields ToolEvent and FinalResponse correctly."""

    def test_agent_yields_final_response(self, mock_posts):
        from summarizer.llm_client import agent_chat, FinalResponse, StreamChunk

        with patch("summarizer.llm_client._stream_agent_round",
                   _mock_round("The report says AVGO is a buy.", ["The report says AVGO is a buy."])):
            events = list(agent_chat(
                [{"role": "user", "content": "What does the report say?"}],
                model="test/model",
            ))
            assert len(events) == 2
            assert isinstance(events[0], StreamChunk)
            assert isinstance(events[1], FinalResponse)
            assert "AVGO" in events[1].text

    def test_agent_yields_tool_event(self, mock_posts):
        from summarizer.llm_client import agent_chat, ToolEvent, FinalResponse, StreamChunk

        call_count = [0]
        def side_effect(messages, model, max_tokens):
            call_count[0] += 1
            if call_count[0] == 1:
                return _mock_round("<tool=web_search>AVGO stock price</tool>", ["<tool=web_search>AVGO stock price</tool>"])()
            return _mock_round("AVGO is at $520.", ["AVGO is at $520."])()
        with patch("summarizer.llm_client._stream_agent_round", side_effect=side_effect):
            with patch("summarizer.llm_client.execute_tool", return_value="Search results about AVGO"):
                events = list(agent_chat(
                    [{"role": "user", "content": "What is AVGO price?"}],
                    model="test/model",
                ))
                assert len(events) == 3
                assert isinstance(events[0], ToolEvent)
                assert events[0].tool == "web_search"
                assert isinstance(events[1], StreamChunk)
                assert isinstance(events[2], FinalResponse)

    def test_agent_preserves_history(self, mock_posts):
        from summarizer.llm_client import agent_chat

        mock = MagicMock(side_effect=_mock_round("Reply", ["Reply"]))
        with patch("summarizer.llm_client._stream_agent_round", mock):
            messages = [
                {"role": "user", "content": "First"},
                {"role": "assistant", "content": "Answer"},
                {"role": "user", "content": "Second"},
            ]
            list(agent_chat(messages, model="test/model"))

            call_args = mock.call_args[0]
            # system + 3 messages
            assert len(call_args[0]) == 4

    def test_agent_max_rounds(self):
        from summarizer.llm_client import agent_chat, ToolEvent

        def always_tool(messages, model, max_tokens):
            return _mock_round("<tool=web_search>more</tool>", ["<tool=web_search>more</tool>"])()
        with patch("summarizer.llm_client._stream_agent_round", side_effect=always_tool):
            with patch("summarizer.llm_client.execute_tool", return_value="results"):
                events = list(agent_chat([], model="test/model", max_rounds=3))
                tool_events = [e for e in events if isinstance(e, ToolEvent)]
                # 1 unique tool execution (duplicates are skipped in both main + post-loop)
                assert len(tool_events) == 1


# ── Test 3: Fact Check ───────────────────────────────────────────────

class TestFactCheck:
    @patch("fetcher.web_search.search_news")
    @patch("summarizer.llm_client._call_llm")
    def test_fact_check_with_results(self, mock_llm, mock_search):
        from summarizer.llm_client import execute_tool

        mock_search.return_value = [
            {
                "title": "AVGO Analyst Ratings",
                "selftext": "44 of 47 analysts rate Broadcom a Buy.",
                "url": "https://bloomberg.com/article1",
                "permalink": "https://bloomberg.com/article1",
                "score": 0, "num_comments": 0, "created_utc": 1717500000,
                "author": "bloomberg.com",
            }
        ]
        mock_llm.return_value = "**Verdict:** CONFIRMED\n**Evidence:** ..."

        result = execute_tool("fact_check", "44 of 47 analysts rate AVGO a Buy")
        mock_search.assert_called_once_with("44 of 47 analysts rate AVGO a Buy", limit=10)
        assert "CONFIRMED" in result

    @patch("fetcher.web_search.search_news")
    @patch("summarizer.llm_client._call_llm")
    def test_fact_check_no_results(self, mock_llm, mock_search):
        from summarizer.llm_client import execute_tool

        mock_search.return_value = []
        mock_llm.return_value = "**Verdict:** INCONCLUSIVE"

        result = execute_tool("fact_check", "Unknown claim")
        assert "INCONCLUSIVE" in result


# ── Test 4: One-Shot vs Batch Routing ────────────────────────────────

class TestStrategyRouting:
    """Verify one-shot vs batch paths are chosen correctly."""

    def test_one_shot_routing(self, mock_posts):
        from summarizer.llm_client import generate_complete_report

        with patch("summarizer.model_utils.choose_strategy") as mock_cs:
            mock_cs.return_value = {"mode": "one_shot", "max_tokens": 4000}
            with patch("summarizer.llm_client._generate_one_shot") as mock_os:
                mock_os.return_value = "one-shot report"
                result = generate_complete_report(
                    mock_posts, "test", "7d", model="test/model", mode="top",
                )
                assert result == "one-shot report"
                mock_os.assert_called_once()

    def test_batch_routing(self, mock_posts):
        from summarizer.llm_client import generate_complete_report

        with patch("summarizer.model_utils.choose_strategy") as mock_cs:
            mock_cs.return_value = {"mode": "batch", "batch_size": 2, "max_tokens": 4000}
            with patch("summarizer.llm_client._generate_batch") as mock_batch:
                mock_batch.return_value = "batch report"
                result = generate_complete_report(
                    mock_posts, "test", "7d", model="test/model", mode="webnews",
                )
                assert result == "batch report"
                mock_batch.assert_called_once()


# ── Test 5: Post Block Formatting ────────────────────────────────────

class TestPostBlockFormatting:
    """Verify _format_post_blocks renders correctly for each mode."""

    def test_webnews_format(self, mock_news_posts):
        from summarizer.llm_client import _format_post_blocks

        blocks = _format_post_blocks(mock_news_posts, mode="webnews")
        assert len(blocks) == 1
        assert "**Source:** reuters.com" in blocks[0]
        assert "**Quality:** ✅ Full Content" in blocks[0]
        assert "**Published:**" in blocks[0]
        assert "**Score:" not in blocks[0]  # webnews shouldn't have score

    def test_reddit_format(self, mock_posts):
        from summarizer.llm_client import _format_post_blocks

        blocks = _format_post_blocks(mock_posts, mode="top")
        assert len(blocks) == 2
        assert "**Author:** u/testuser" in blocks[0]
        assert "**Score:** 120" in blocks[0]
        assert "**Comments:** 35" in blocks[0]
        assert "**Top Comments:**" in blocks[0]
        assert "u/user1 (+15)" in blocks[0]


# ── Test 6: Safety/Edge Cases ────────────────────────────────────────

class TestSafetyEdgeCases:
    """Edge cases: empty posts, missing fields, etc."""

    def test_empty_posts_list(self):
        from summarizer.llm_client import _format_post_blocks
        blocks = _format_post_blocks([], mode="webnews")
        assert blocks == []

    def test_post_missing_fields(self):
        from summarizer.llm_client import _format_post_blocks
        posts = [{"title": "Test", "score": 0, "num_comments": 0, "comments": []}]
        blocks = _format_post_blocks(posts, mode="top")
        assert len(blocks) == 1
        assert "u/[deleted]" in blocks[0]  # fallback for missing author
        assert "No text content." in blocks[0]

    def test_invalid_suggestions_json(self):
        """Malformed SUGGESTIONS should not crash."""
        report = """<!-- SUGGESTIONS: [invalid json here -->"""
        match = re.search(r"<!-- SUGGESTIONS:\s*(\[.*?\])\s*-->", report, re.DOTALL)
        if match:
            try:
                suggestions = json.loads(match.group(1))
            except (json.JSONDecodeError, Exception):
                suggestions = []
            assert suggestions == []

    def test_very_long_title_truncation(self):
        """Titles should be truncated at 80 chars in progress bar."""
        from summarizer.llm_client import _format_post_blocks
        long_title = "A" * 200
        posts = [{"title": long_title, "score": 0, "num_comments": 0}]
        blocks = _format_post_blocks(posts, mode="webnews")
        # title is not truncated in the block itself, only in progress bar display
        assert len(blocks[0]) > 100  # full title present


# ── Test 7: Header Generation ────────────────────────────────────────

class TestHeaderGeneration:
    """Verify report headers are correct for each mode."""

    def test_urls_mode_header(self):
        """urls mode with query should show 🔍 prefix."""
        from summarizer.llm_client import _build_report_header
        header = _build_report_header("urls", "test", "test query", None)
        assert "🔍" in header
        assert "test query" in header

    def test_webnews_mode_header(self):
        from summarizer.llm_client import _build_report_header
        header = _build_report_header("webnews", "news", "RBI policy", None)
        assert "🌐" in header
        assert "RBI policy" in header

    def test_multi_mode_header(self):
        from summarizer.llm_client import _build_report_header
        header = _build_report_header("multi", "wsb", None, "wsb,stocks")
        assert "📊" in header
        assert "r/wsb" in header
        assert "r/stocks" in header

    def test_top_mode_header(self):
        from summarizer.llm_client import _build_report_header
        header = _build_report_header("top", "wallstreetbets", None, None)
        assert header == "r/wallstreetbets"
