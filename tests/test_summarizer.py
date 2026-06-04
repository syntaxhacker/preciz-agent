import pytest
import sys
sys.path.insert(0, ".")

from summarizer.prompts import POST_SUMMARY_SYSTEM, POST_SUMMARY_USER, FINAL_REPORT_SYSTEM, FINAL_REPORT_USER

class TestPrompts:
    def test_post_summary_system_not_empty(self):
        assert len(POST_SUMMARY_SYSTEM) > 50

    def test_post_summary_user_renders(self):
        result = POST_SUMMARY_USER.format(
            title="Test Post",
            author="testuser",
            score=100,
            num_comments=10,
            selftext="Test content",
            comments="- user1: great post",
        )
        assert "Test Post" in result
        assert "testuser" in result
        assert "great post" in result
        assert "100" in result

    def test_post_summary_user_no_selftext(self):
        result = POST_SUMMARY_USER.format(
            title="Empty Post",
            author="anon",
            score=5,
            num_comments=0,
            selftext="",
            comments="No comments available.",
        )
        assert "Empty Post" in result

    def test_final_report_system_not_empty(self):
        assert len(FINAL_REPORT_SYSTEM) > 20

    def test_final_report_user_renders(self):
        analyses = [
            {"title": "Post 1", "summary": "Bullish on tech"},
            {"title": "Post 2", "summary": "Bearish on crypto"},
        ]
        result = FINAL_REPORT_USER.format(
            subreddit="investing",
            time_filter="7d",
            analyses="\n\n---\n\n".join(
                f"### Post: {a['title']}\n{a['summary']}" for a in analyses
            ),
            posts_index="- Post 1 | https://reddit.com/r/x/comments/1 | u/a | score=10 | comments=2",
        )
        assert "investing" in result
        assert "7d" in result
        assert "Post 1" in result
        assert "Post 2" in result
        assert "reddit.com" in result


class TestLlmClient:
    def test_get_client(self):
        from summarizer.llm_client import get_client
        client = get_client()
        assert client is not None
        assert client.base_url.host == "openrouter.ai"

    def test_summarize_post_real(self):
        from summarizer.llm_client import summarize_post
        post_data = {
            "id": "test123",
            "title": "Tesla stock analysis - potential upside",
            "author": "investor99",
            "score": 1500,
            "num_comments": 45,
            "selftext": "Looking at TSLA recent performance, I think there is significant upside potential given their new product pipeline and expanding margins. The market seems to be undervaluing their energy division.",
            "comments": [
                {"id": "c1", "author": "bull2024", "score": 120, "body": "Strongly agree, TSLA is way undervalued right now. Their energy business alone is worth more than current valuation."},
                {"id": "c2", "author": "bear_king", "score": 80, "body": "Valuation is still too high relative to traditional automakers. Competition is catching up fast."},
            ],
        }
        summary = summarize_post(post_data, model="openrouter/owl-alpha")
        assert summary is not None
        assert len(summary) > 50
        assert any(w in summary.lower() for w in ["tesla", "tsla", "sentiment", "bull", "bear"])

    def test_generate_final_report_real(self):
        from summarizer.llm_client import generate_final_report
        analyses = [
            {"id": "1", "title": "Tesla Analysis", "summary": "**Sentiment**: Bullish (7/10). Key themes: EV market, competition. Investor signal: positive outlook on TSLA energy division."},
            {"id": "2", "title": "Market Crash Fears", "summary": "**Sentiment**: Bearish (3/10). Key themes: recession, rate cuts. Investor signal: caution advised in short term."},
        ]
        report = generate_final_report("investing", "7d", analyses, model="openrouter/owl-alpha")
        assert report is not None
        assert len(report) > 100
        assert "Executive Summary" in report or "Sentiment" in report or "investing" in report.lower()
