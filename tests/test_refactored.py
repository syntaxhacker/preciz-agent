import json
import os
import sys
from unittest.mock import patch, MagicMock

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from summarizer.llm_client import (
    _normalize_tool_args,
    _build_report_header,
    _execute_and_yield_tools,
    TOOL_HANDLERS,
    execute_tool,
    ToolEvent,
)


# ── _normalize_tool_args ─────────────────────────────────────────────

class TestNormalizeToolArgs:
    def test_web_search_uses_query(self):
        name, inp = _normalize_tool_args("web_search", {"query": "nifty 50"})
        assert name == "web_search"
        assert inp == "nifty 50"

    def test_fetch_article_uses_url(self):
        name, inp = _normalize_tool_args("fetch_article", {"url": "https://example.com"})
        assert name == "fetch_article"
        assert inp == "https://example.com"

    def test_fact_check_uses_claim(self):
        name, inp = _normalize_tool_args("fact_check", {"claim": "earth is flat"})
        assert name == "fact_check"
        assert inp == "earth is flat"

    def test_reddit_top_formats_colon_string(self):
        name, inp = _normalize_tool_args("reddit_top", {"subreddit": "wsb", "time_filter": "7d"})
        assert name == "reddit_top"
        assert inp == "wsb:7d"

    def test_reddit_top_defaults(self):
        name, inp = _normalize_tool_args("reddit_top", {})
        assert inp == "wallstreetbets:7d"

    def test_reddit_search_formats_colon_string(self):
        name, inp = _normalize_tool_args("reddit_search", {"subreddit": "stocks", "query": "GME"})
        assert inp == "stocks:GME"

    def test_linkedin_jobs_uses_query(self):
        name, inp = _normalize_tool_args("linkedin_jobs", {"query": "python developer"})
        assert inp == "python developer"

    def test_linkedin_jobs_falls_back_to_keywords(self):
        name, inp = _normalize_tool_args("linkedin_jobs", {"keywords": "data engineer"})
        assert inp == "data engineer"

    def test_generate_report_json_serializes(self):
        args = {"mode": "top", "subreddit": "wsb"}
        name, inp = _normalize_tool_args("generate_report", args)
        assert name == "generate_report"
        assert json.loads(inp) == args

    def test_bash_uses_raw_args_str(self):
        name, inp = _normalize_tool_args("bash", {}, raw_args_str="date +%Y")
        assert inp == "date +%Y"

    def test_unknown_tool_json_serializes(self):
        args = {"foo": "bar"}
        name, inp = _normalize_tool_args("some_tool", args)
        assert json.loads(inp) == args


# ── _build_report_header ─────────────────────────────────────────────

class TestBuildReportHeader:
    def test_search_mode_with_query(self):
        header = _build_report_header("search", "wsb", "GME DD", None)
        assert "🔍" in header
        assert "GME DD" in header
        assert "r/wsb" in header

    def test_webnews_mode_with_query(self):
        header = _build_report_header("webnews", "news", "RBI policy", None)
        assert "🌐" in header
        assert "RBI policy" in header

    def test_multi_mode_with_subreddits(self):
        header = _build_report_header("multi", "wsb", None, "wsb,stocks,investing")
        assert "📊" in header
        assert "r/wsb" in header
        assert "r/stocks" in header
        assert "r/investing" in header

    def test_multi_mode_no_subreddits_falls_back(self):
        header = _build_report_header("multi", "wsb", None, None)
        assert "📊" in header
        assert "r/wsb" in header

    def test_top_mode_default(self):
        header = _build_report_header("top", "wallstreetbets", None, None)
        assert header == "r/wallstreetbets"

    def test_urls_mode_with_query(self):
        header = _build_report_header("urls", "test", "test query", None)
        assert "🔍" in header
        assert "test query" in header


# ── TOOL_HANDLERS dispatch ───────────────────────────────────────────

class TestToolHandlers:
    def test_all_tools_registered(self):
        from summarizer.constants import ALL_TOOLS
        for tool in ALL_TOOLS:
            assert tool in TOOL_HANDLERS, f"{tool} not in TOOL_HANDLERS"

    def test_indmoney_tools_registered(self):
        assert "indmoney_portfolio" in TOOL_HANDLERS
        assert "indmoney_price" in TOOL_HANDLERS
        assert "indmoney_quote" in TOOL_HANDLERS
        assert "indmoney_holdings" in TOOL_HANDLERS

    def test_upstox_tools_registered(self):
        assert "upstox_price" in TOOL_HANDLERS
        assert "upstox_quote" in TOOL_HANDLERS
        assert "upstox_funds" in TOOL_HANDLERS
        assert "upstox_positions" in TOOL_HANDLERS
        assert "upstox_intraday" in TOOL_HANDLERS
        assert "upstox_option_chain" in TOOL_HANDLERS
        assert "upstox_historical" in TOOL_HANDLERS

    def test_unknown_tool_returns_error(self):
        result = execute_tool("nonexistent_tool", "input")
        assert "Unknown tool" in result


# ── _execute_and_yield_tools ─────────────────────────────────────────

class TestExecuteAndYieldTools:
    def test_yields_tool_events(self):
        with patch("summarizer.llm_client.execute_tool", return_value="result text"):
            llm_msgs = []
            gen = _execute_and_yield_tools(
                [("web_search", "query")], None, llm_msgs,
            )
            events = list(gen)
            assert len(events) == 1
            assert isinstance(events[0], ToolEvent)
            assert events[0].tool == "web_search"
            assert events[0].result == "result text"

    def test_appends_messages_to_llm_msgs(self):
        with patch("summarizer.llm_client.execute_tool", return_value="result"):
            llm_msgs = []
            list(_execute_and_yield_tools(
                [("web_search", "q")], None, llm_msgs,
            ))
            assert len(llm_msgs) == 2
            assert llm_msgs[0]["role"] == "assistant"
            assert "<tool=web_search>q</tool>" in llm_msgs[0]["content"]
            assert llm_msgs[1]["role"] == "user"
            assert "result" in llm_msgs[1]["content"]

    def test_custom_continuation_msg(self):
        with patch("summarizer.llm_client.execute_tool", return_value="r"):
            llm_msgs = []
            list(_execute_and_yield_tools(
                [("bash", "date")], None, llm_msgs,
                continuation_msg="STOP now.",
            ))
            assert "STOP now." in llm_msgs[1]["content"]

    def test_preamble_note_appended(self):
        with patch("summarizer.llm_client.execute_tool", return_value="r"):
            llm_msgs = []
            list(_execute_and_yield_tools(
                [("web_search", "q")], None, llm_msgs,
                preamble_note="\n\nNOTE: fix preamble",
            ))
            assert "NOTE: fix preamble" in llm_msgs[1]["content"]

    def test_tool_error_handled(self):
        with patch("summarizer.llm_client.execute_tool", side_effect=Exception("fail")):
            llm_msgs = []
            events = list(_execute_and_yield_tools(
                [("web_search", "q")], None, llm_msgs,
            ))
            assert len(events) == 1
            assert "Tool error" in events[0].result

    def test_multiple_tools_parallel(self):
        call_count = [0]
        def mock_execute(name, inp, uid):
            call_count[0] += 1
            return f"result for {name}"

        with patch("summarizer.llm_client.execute_tool", side_effect=mock_execute):
            llm_msgs = []
            events = list(_execute_and_yield_tools(
                [("web_search", "q1"), ("reddit_top", "wsb:7d")], None, llm_msgs,
            ))
            assert len(events) == 2
            assert call_count[0] == 2
