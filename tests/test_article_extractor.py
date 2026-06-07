import pytest
import sys
sys.path.insert(0, ".")

from fetcher.article_extractor import _generate_id, _parse_date_generic, fetch_article_content
from unittest.mock import patch, MagicMock, ANY


class TestUtils:
    def test_generate_id(self):
        uid = _generate_id("https://example.com/article")
        assert isinstance(uid, str)
        assert len(uid) == 12

    def test_generate_id_same_url_same_id(self):
        u1 = _generate_id("https://example.com/article")
        u2 = _generate_id("https://example.com/article")
        assert u1 == u2

    def test_generate_id_diff_urls(self):
        u1 = _generate_id("https://example.com/a")
        u2 = _generate_id("https://example.com/b")
        assert u1 != u2


class TestParseDate:
    def test_none(self):
        assert _parse_date_generic(None) is None

    def test_empty(self):
        assert _parse_date_generic("") is None

    def test_full_date(self):
        d = _parse_date_generic("June 04, 2026 10:30")
        assert d is not None
        assert "2026-06-04" in d

    def test_iso_format(self):
        d = _parse_date_generic("2026-06-04T10:30:00")
        assert d is not None
        assert "2026-06-04" in d

    def test_date_only(self):
        d = _parse_date_generic("2026-06-04")
        assert d is not None
        assert d.startswith("2026-06-04")

    def test_ist_suffix(self):
        d = _parse_date_generic("Jun 04, 2026 10:30 IST")
        assert d is not None

    def test_invalid(self):
        assert _parse_date_generic("not-a-date") is None


class TestFetchArticleContent:
    @patch("fetcher.article_extractor._extract_scrapling")
    @patch("fetcher.article_extractor._extract_playwright")
    def test_fallback_on_error(self, mock_pw, mock_scrape):
        mock_scrape.return_value = (None, "some error")
        mock_pw.return_value = (None, "playwright not installed")
        result = fetch_article_content("https://example.com")
        assert result.get("error") == "some error"
        assert result.get("url") == "https://example.com"

    @patch("fetcher.article_extractor._extract_scrapling")
    def test_success_scrapling(self, mock_scrape):
        mock_scrape.return_value = ({
            "id": "abc123",
            "url": "https://example.com",
            "title": "Test Article",
            "content": "Full article text here. " * 10,
            "published": "2026-01-01T00:00:00",
            "method": "scrapling",
        }, None)
        result = fetch_article_content("https://example.com")
        assert result["method"] == "scrapling"
        assert result["title"] == "Test Article"
        assert "Full article text here" in result["content"]

    @patch("fetcher.article_extractor._extract_scrapling")
    @patch("fetcher.article_extractor._extract_playwright")
    def test_playwright_fallback(self, mock_pw, mock_scrape):
        mock_scrape.return_value = (None, "fetch failed")
        mock_pw.return_value = ({
            "id": "def456",
            "url": "https://example.com",
            "title": "PW Article",
            "content": "From playwright. " * 10,
            "published": "2026-01-01T00:00:00",
            "method": "playwright",
        }, None)
        result = fetch_article_content("https://example.com", use_browser=True)
        assert result["method"] == "playwright"
