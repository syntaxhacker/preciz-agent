import json
import os
import sys
from unittest.mock import patch, MagicMock
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def _mock_round(reply: str, chunks: list, preamble_suppressed: bool = False):
    """Return a mock generator for _stream_agent_round that yields
    the full reply as a StreamChunk and returns (reply, chunks, preamble_suppressed)."""
    from summarizer.llm_client import StreamChunk
    def _fn(*_a, **_kw):
        def _gen():
            if not reply.startswith("<") and not _is_pure_tool(reply):
                yield StreamChunk(reply)
            return reply, chunks, preamble_suppressed
        return _gen()
    return _fn


def _is_pure_tool(text: str) -> bool:
    return text.startswith("<tool") or text.startswith("<longcat")

from summarizer.llm_client import execute_tool, agent_chat, ToolEvent, FinalResponse, StreamChunk, _format_tool_results


class TestExecuteToolDispatch:
    @patch("fetcher.web_search.search_news")
    def test_web_search(self, mock_search):
        mock_search.return_value = [{"title": "Test", "selftext": "Content", "author": "reuters.com", "published": "2026-06-05", "permalink": "https://example.com", "score": 0, "num_comments": 0, "created_utc": 0}]
        result = execute_tool("web_search", "Nifty 50")
        mock_search.assert_called_once_with("Nifty 50", limit=10)
        assert "Test" in result

    @patch("fetcher.reddit_client.fetch_posts_with_comments")
    def test_reddit_top(self, mock_fetch):
        mock_fetch.return_value = [{"title": "Post1", "author": "user1", "score": 100, "num_comments": 10, "selftext": "text", "comments": [], "permalink": "https://reddit.com/x"}]
        result = execute_tool("reddit_top", "wallstreetbets:7d")
        mock_fetch.assert_called_once_with("wallstreetbets", "7d", post_limit=20, comment_limit=30, listing="top", user_id=None)
        assert "Post1" in result

    @patch("fetcher.reddit_client.fetch_posts_with_comments")
    def test_reddit_top_with_listing(self, mock_fetch):
        mock_fetch.return_value = [{"title": "New Post", "author": "user1", "score": 5, "num_comments": 2, "selftext": "fresh", "comments": [], "permalink": "https://reddit.com/x"}]
        result = execute_tool("reddit_top", "wallstreetbets:7d:new")
        mock_fetch.assert_called_once_with("wallstreetbets", "7d", post_limit=20, comment_limit=30, listing="new", user_id=None)
        assert "New Post" in result

    @patch("fetcher.reddit_client.search_posts")
    def test_reddit_search(self, mock_search):
        mock_search.return_value = [{"title": "DD Post", "author": "user2", "score": 50, "num_comments": 5, "selftext": "dd text", "comments": [], "permalink": "https://reddit.com/x"}]
        result = execute_tool("reddit_search", "wallstreetbets:GME DD")
        mock_search.assert_called_once_with("wallstreetbets", "GME DD", "7d", limit=20, comment_limit=30, user_id=None)
        assert "DD Post" in result

    @patch("fetcher.reddit_client.search_all_reddit")
    def test_reddit_search_global(self, mock_global):
        mock_global.return_value = [{"title": "Global Post", "author": "u4", "score": 100, "num_comments": 8, "selftext": "global text", "comments": [], "permalink": "https://reddit.com/x", "subreddit_name": "stocks"}]
        result = execute_tool("reddit_search", ":Rajesh Exports scam")
        mock_global.assert_called_once_with("Rajesh Exports scam", "7d", limit=20, comment_limit=30, user_id=None)
        assert "Global Post" in result

    @patch("fetcher.reddit_client.fetch_multi_subreddit")
    def test_multi_reddit(self, mock_multi):
        mock_multi.return_value = [{"title": "Multi1", "author": "u1", "score": 80, "num_comments": 8, "selftext": "", "comments": [], "permalink": "https://reddit.com/x", "subreddit_name": "wsb"}]
        result = execute_tool("multi_reddit", "wsb,stocks:7d")
        mock_multi.assert_called_once_with("wsb,stocks", "7d", post_limit=10, comment_limit=20, listing="top", user_id=None)
        assert "Multi1" in result

    @patch("fetcher.reddit_client.fetch_multi_subreddit")
    def test_multi_reddit_with_listing(self, mock_multi):
        mock_multi.return_value = [{"title": "New Multi", "author": "u1", "score": 3, "num_comments": 1, "selftext": "", "comments": [], "permalink": "https://reddit.com/x", "subreddit_name": "wsb"}]
        result = execute_tool("multi_reddit", "wsb,stocks:7d:new")
        mock_multi.assert_called_once_with("wsb,stocks", "7d", post_limit=10, comment_limit=20, listing="new", user_id=None)
        assert "New Multi" in result

    @patch("fetcher.reddit_client.fetch_posts_by_urls")
    def test_reddit_urls(self, mock_urls):
        mock_urls.return_value = [{"title": "URL Post", "author": "u3", "score": 30, "num_comments": 3, "selftext": "", "comments": [], "permalink": "https://reddit.com/x"}]
        result = execute_tool("reddit_urls", "https://reddit.com/r/wsb/comments/abc/post1\nhttps://reddit.com/r/wsb/comments/def/post2")
        mock_urls.assert_called_once()
        assert "URL Post" in result

    @patch("fetcher.article_extractor.fetch_article_content")
    def test_fetch_article(self, mock_article):
        mock_article.return_value = {"title": "Article Title", "content": "Full article text here.", "method": "scrapling"}
        result = execute_tool("fetch_article", "https://example.com/article")
        mock_article.assert_called_once_with("https://example.com/article")
        assert "Article Title" in result
        assert "Full article text" in result

    @patch("fetcher.article_extractor.fetch_articles")
    def test_fetch_articles_batch(self, mock_articles):
        mock_articles.return_value = [
            {"title": "Article 1", "content": "First article body.", "method": "scrapling", "url": "https://example.com/1"},
            {"title": "Article 2", "content": "Second article body.", "method": "scrapling", "url": "https://example.com/2"},
        ]
        result = execute_tool("fetch_articles", "https://example.com/1\nhttps://example.com/2")
        assert "Article 1" in result
        assert "Article 2" in result
        assert "First article body" in result
        assert "Second article body" in result

    def test_unknown_tool(self):
        result = execute_tool("nonexistent_tool", "input")
        assert "Unknown tool" in result


class TestExecuteGenerateReport:
    @patch("fetcher.reddit_client.fetch_posts_with_comments")
    @patch("summarizer.llm_client.generate_complete_report")
    def test_top_mode(self, mock_report, mock_fetch):
        mock_fetch.return_value = [{"title": "P1", "score": 10, "num_comments": 5, "author": "u1", "selftext": "", "comments": [], "permalink": "https://reddit.com/x"}]
        mock_report.return_value = "# Report\nContent"
        result = execute_tool("generate_report", '{"mode":"top","subreddit":"wsb","time_filter":"7d","limit":5}')
        mock_fetch.assert_called_once()
        mock_report.assert_called_once()
        assert "Report" in result

    @patch("fetcher.web_search.search_news")
    @patch("summarizer.llm_client.generate_complete_report")
    def test_webnews_mode(self, mock_report, mock_search):
        mock_search.return_value = [{"title": "N1", "score": 0, "num_comments": 0, "author": "reuters.com", "selftext": "", "permalink": "https://example.com", "created_utc": 0}]
        mock_report.return_value = "# News Report"
        result = execute_tool("generate_report", '{"mode":"webnews","query":"RBI policy","limit":5}')
        mock_search.assert_called_once()
        assert "News Report" in result


class TestFormatToolResults:
    def test_reddit_format(self):
        results = [{"title": "Post1", "author": "user1", "score": 100, "num_comments": 10, "selftext": "Body text", "comments": [{"author": "c1", "score": 10, "body": "Comment text"}]}]
        out = _format_tool_results(results, "reddit")
        assert "Post1" in out
        assert "user1" in out
        assert "100" in out
        assert "Comment text" in out

    def test_web_format(self):
        results = [{"title": "Article1", "author": "reuters.com", "published": "2026-06-05", "selftext": "Snippet text"}]
        out = _format_tool_results(results, "web")
        assert "Article1" in out
        assert "reuters.com" in out
        assert "Snippet text" in out

    def test_empty_results(self):
        out = _format_tool_results([], "reddit")
        assert "No results" in out

    def test_truncation(self):
        results = [{"title": "X" * 5000, "author": "u1", "score": 1, "num_comments": 0, "selftext": "Y" * 5000, "comments": []}]
        out = _format_tool_results(results, "reddit")
        assert len(out) <= 16000  # 15000 + truncation message


class TestAgentChat:
    def test_yields_final_response(self):
        with patch("summarizer.llm_client._stream_agent_round",
                   _mock_round("Hello! How can I help?", ["Hello! How can I help?"])):
            events = list(agent_chat([{"role": "user", "content": "Hi"}], model="test/model"))
            assert len(events) == 2
            assert isinstance(events[0], StreamChunk)
            assert isinstance(events[1], FinalResponse)
            assert events[1].text == "Hello! How can I help?"

    def test_yields_tool_event_then_response(self):
        call_count = [0]
        def side_effect(messages, model, max_tokens):
            call_count[0] += 1
            if call_count[0] == 1:
                return _mock_round("<tool=web_search>test query</tool>", ["<tool=web_search>test query</tool>"])()
            return _mock_round("Based on the search results...", ["Based on the search results..."])()
        with patch("summarizer.llm_client._stream_agent_round", side_effect=side_effect):
            with patch("summarizer.llm_client.execute_tool", return_value="Search results here"):
                events = list(agent_chat([{"role": "user", "content": "search for test"}], model="test/model"))
                assert len(events) == 3
                assert isinstance(events[0], ToolEvent)
                assert events[0].tool == "web_search"
                assert events[0].input == "test query"
                assert isinstance(events[1], StreamChunk)
                assert isinstance(events[2], FinalResponse)

    def test_max_rounds(self):
        def always_tool(messages, model, max_tokens):
            return _mock_round("<tool=web_search>more</tool>", ["<tool=web_search>more</tool>"])()
        with patch("summarizer.llm_client._stream_agent_round", side_effect=always_tool):
            with patch("summarizer.llm_client.execute_tool", return_value="results"):
                events = list(agent_chat([{"role": "user", "content": "search"}], model="test/model", max_rounds=3))
                tool_events = [e for e in events if isinstance(e, ToolEvent)]
                final_events = [e for e in events if isinstance(e, FinalResponse)]
                # 1 unique tool execution (duplicates are skipped in both main + post-loop)
                assert len(tool_events) == 1
                assert len(final_events) == 1

    def test_tool_error_handled(self):
        call_count = [0]
        def side_effect(messages, model, max_tokens):
            call_count[0] += 1
            if call_count[0] == 1:
                return _mock_round("<tool=web_search>query</tool>", ["<tool=web_search>query</tool>"])()
            return _mock_round("Got it.", ["Got it."])()
        with patch("summarizer.llm_client._stream_agent_round", side_effect=side_effect):
            with patch("summarizer.llm_client.execute_tool", side_effect=Exception("Network error")):
                events = list(agent_chat([{"role": "user", "content": "search"}], model="test/model"))
                assert len(events) == 3
                assert "Tool error" in events[0].result


class TestFactCheckTool:
    @patch("fetcher.web_search.search_news")
    @patch("summarizer.llm_client._call_llm")
    def test_fact_check_via_execute_tool(self, mock_llm, mock_search):
        mock_search.return_value = [{"title": "Fact article", "selftext": "Evidence here.", "permalink": "https://example.com", "url": "https://example.com", "author": "ex.com"}]
        mock_llm.return_value = "**Verdict:** CONFIRMED"
        result = execute_tool("fact_check", "claim to verify")
        mock_search.assert_called_once_with("claim to verify", limit=10)
        assert "CONFIRMED" in result
