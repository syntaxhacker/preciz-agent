import pytest
import sys
sys.path.insert(0, ".")

from fetcher.reddit_client import (
    get_reddit,
    fetch_top_posts,
    fetch_top_comments,
    fetch_posts_with_comments,
    TIME_FILTERS,
)

class TestRedditClient:
    def test_time_filters_valid(self):
        assert TIME_FILTERS["1d"] == "day"
        assert TIME_FILTERS["5d"] == "week"
        assert TIME_FILTERS["7d"] == "week"
        assert TIME_FILTERS["30d"] == "month"
        assert TIME_FILTERS["1y"] == "year"
        assert TIME_FILTERS["all"] == "all"

    def test_time_filters_invalid(self):
        with pytest.raises(KeyError):
            TIME_FILTERS["invalid"]

    def test_get_reddit_returns_instance(self):
        reddit = get_reddit()
        assert reddit is not None
        assert reddit.read_only is True

    def test_fetch_top_posts_returns_list(self):
        posts = fetch_top_posts("wallstreetbets", "1d", limit=3)
        assert isinstance(posts, list)
        assert len(posts) == 3
        for p in posts:
            assert "id" in p
            assert "title" in p
            assert "score" in p
            assert "num_comments" in p
            assert "created_utc" in p
            assert "url" in p
            assert "author" in p
            assert isinstance(p["title"], str)
            assert len(p["title"]) > 0
            assert isinstance(p["score"], int)

    def test_fetch_top_posts_with_invalid_subreddit(self):
        with pytest.raises(Exception):
            fetch_top_posts("thissubredditdoesnotexist12345", "1d", limit=3)

    def test_fetch_top_comments_returns_list(self):
        posts = fetch_top_posts("wallstreetbets", "1d", limit=1)
        if posts:
            comments = fetch_top_comments(posts[0]["id"], limit=5)
            assert isinstance(comments, list)
            for c in comments:
                assert "id" in c
                assert "body" in c
                assert "score" in c
                assert "author" in c

    def test_fetch_posts_with_comments_includes_comments(self):
        posts = fetch_posts_with_comments("wallstreetbets", "1d", post_limit=2, comment_limit=3)
        assert len(posts) == 2
        for p in posts:
            assert "comments" in p
            assert isinstance(p["comments"], list)
            assert len(p["comments"]) > 0

    def test_fetch_progress_callback(self):
        titles = []
        counts = []
        posts = fetch_posts_with_comments(
            "wallstreetbets", "1d", post_limit=3, comment_limit=3,
            progress_cb=lambda t, c: (titles.append(t), counts.append(c)),
        )
        assert len(titles) == 3
        assert len(counts) == 3
        assert all(isinstance(t, str) and len(t) > 0 for t in titles)
        assert all(isinstance(c, int) for c in counts)
