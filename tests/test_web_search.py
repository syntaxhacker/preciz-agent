import pytest
import sys
from datetime import datetime
from unittest.mock import patch, MagicMock
sys.path.insert(0, ".")

from fetcher.web_search import search_news, _parse_date, SEARXNG_URL


class TestParseDate:
    def test_empty_string(self):
        ts = _parse_date("")
        assert isinstance(ts, float)
        assert ts > 0

    def test_rfc3339_with_tz(self):
        ts = _parse_date("2026-06-04T12:00:00+0000")
        assert isinstance(ts, float)
        assert ts > 0

    def test_rfc3339_no_tz(self):
        ts = _parse_date("2026-06-04T12:00:00")
        assert isinstance(ts, float)

    def test_date_only(self):
        ts = _parse_date("2026-06-04")
        assert isinstance(ts, float)

    def test_with_z_suffix(self):
        ts = _parse_date("2026-06-04T12:00:00Z")
        assert isinstance(ts, float)

    def test_invalid_format(self):
        ts = _parse_date("not-a-date")
        assert isinstance(ts, float)


class TestSearchNews:
    MOCK_RESPONSE = {
        "results": [
            {
                "url": "https://example.com/article1",
                "title": "Markets Rally on Fed Decision",
                "content": "The Federal Reserve held rates steady...",
                "publishedDate": "2026-06-04T10:30:00Z",
                "engine": "google",
            },
            {
                "url": "https://example.com/article2",
                "title": "Tech Stocks Surge",
                "content": "NASDAQ hit new highs driven by AI optimism...",
                "publishedDate": "2026-06-03T08:15:00Z",
                "engine": "bing",
            },
        ]
    }

    @patch("fetcher.web_search.requests.get")
    def test_search_news_returns_list(self, mock_get):
        mock_get.return_value = MagicMock(status_code=200)
        mock_get.return_value.json.return_value = self.MOCK_RESPONSE
        posts = search_news("fed decision", limit=5)
        assert isinstance(posts, list)
        assert len(posts) == 2

    @patch("fetcher.web_search.requests.get")
    def test_search_news_post_structure(self, mock_get):
        mock_get.return_value = MagicMock(status_code=200)
        mock_get.return_value.json.return_value = self.MOCK_RESPONSE
        p = search_news("fed decision", limit=5)[0]
        assert "id" in p
        assert p["title"] == "Markets Rally on Fed Decision"
        assert p["selftext"] == "The Federal Reserve held rates steady..."
        assert p["score"] == 0
        assert p["num_comments"] == 0
        assert p["url"] == "https://example.com/article1"
        assert p["permalink"] == "https://example.com/article1"
        assert p["author"] == "example.com"
        assert isinstance(p["created_utc"], float)

    @patch("fetcher.web_search.requests.get")
    def test_search_news_custom_limit(self, mock_get):
        mock_get.return_value = MagicMock(status_code=200)
        mock_get.return_value.json.return_value = self.MOCK_RESPONSE
        posts = search_news("fed", limit=1)
        assert len(posts) == 1

    @patch("fetcher.web_search.requests.get")
    def test_search_news_custom_url(self, mock_get):
        mock_get.return_value = MagicMock(status_code=200)
        mock_get.return_value.json.return_value = self.MOCK_RESPONSE
        search_news("fed", searxng_url="http://myinstance:8888")
        called_url = mock_get.call_args[0][0]
        assert "myinstance:8888" in called_url

    @patch("fetcher.web_search.requests.get")
    def test_search_news_default_url(self, mock_get):
        mock_get.return_value = MagicMock(status_code=200)
        mock_get.return_value.json.return_value = self.MOCK_RESPONSE
        search_news("fed")
        called_url = mock_get.call_args[0][0]
        assert SEARXNG_URL.rstrip("/") + "/search" in called_url

    @patch("fetcher.web_search.requests.get")
    def test_search_news_params_and_headers(self, mock_get):
        mock_get.return_value = MagicMock(status_code=200)
        mock_get.return_value.json.return_value = self.MOCK_RESPONSE
        search_news("interest rates")
        _, kwargs = mock_get.call_args
        params = kwargs["params"]
        assert params["q"] == "interest rates"
        assert params["format"] == "json"
        assert params["categories"] == "news"
        assert params["language"] == "en-US"
        headers = kwargs["headers"]
        assert "X-Forwarded-For" in headers
        assert "User-Agent" in headers

    @patch("fetcher.web_search.requests.get")
    def test_search_news_error_raises(self, mock_get):
        mock_get.side_effect = ConnectionError("Can't connect")
        with pytest.raises(RuntimeError, match="SearXNG request failed"):
            search_news("fed")

    @patch("fetcher.web_search.requests.get")
    def test_search_news_http_error_raises(self, mock_get):
        mock_get.return_value = MagicMock(status_code=500)
        mock_get.return_value.raise_for_status.side_effect = Exception("HTTP 500")
        with pytest.raises(RuntimeError, match="SearXNG request failed"):
            search_news("fed")

    @patch("fetcher.web_search.requests.get")
    def test_search_news_missing_fields(self, mock_get):
        mock_get.return_value = MagicMock(status_code=200)
        mock_get.return_value.json.return_value = {
            "results": [{"engine": "duckduckgo"}]
        }
        posts = search_news("test", limit=1)
        assert len(posts) == 1
        assert posts[0]["title"] == "Untitled"
        assert posts[0]["selftext"] == ""
        assert posts[0]["url"] == ""

    @patch("fetcher.web_search.requests.get")
    def test_search_news_empty_results(self, mock_get):
        mock_get.return_value = MagicMock(status_code=200)
        mock_get.return_value.json.return_value = {"results": []}
        posts = search_news("nothing")
        assert posts == []

    def test_search_news_default_searxng_url(self):
        assert SEARXNG_URL == "http://localhost:4000"
