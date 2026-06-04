import os
import praw
from dotenv import load_dotenv
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

load_dotenv()

_reddit = None

def get_reddit():
    global _reddit
    if _reddit is None:
        _reddit = praw.Reddit(
            client_id=os.getenv("REDDIT_CLIENT_ID"),
            client_secret=os.getenv("REDDIT_CLIENT_SECRET"),
            user_agent=os.getenv("REDDIT_USER_AGENT", "redisum/1.0"),
        )
    return _reddit

TIME_FILTERS = {
    "1d": "day",
    "5d": "week",
    "7d": "week",
    "30d": "month",
    "1y": "year",
    "all": "all",
}

def fetch_top_posts(subreddit_name, time_filter, limit=10):
    reddit = get_reddit()
    subreddit = reddit.subreddit(subreddit_name)
    praw_filter = TIME_FILTERS.get(time_filter, "week")
    posts = []
    for submission in subreddit.top(time_filter=praw_filter, limit=limit):
        posts.append({
            "id": submission.id,
            "title": submission.title,
            "selftext": submission.selftext[:5000] if submission.selftext else "",
            "score": submission.score,
            "num_comments": submission.num_comments,
            "created_utc": submission.created_utc,
            "url": submission.url,
            "permalink": f"https://reddit.com{submission.permalink}",
            "author": str(submission.author) if submission.author else "[deleted]",
        })
    return posts

def fetch_top_comments(post_id, limit=10):
    reddit = get_reddit()
    submission = reddit.submission(id=post_id)
    submission.comments.replace_more(limit=0)
    comments = []
    for comment in submission.comments[:limit]:
        comments.append({
            "id": comment.id,
            "body": comment.body[:2000] if hasattr(comment, "body") and comment.body else "",
            "score": comment.score,
            "author": str(comment.author) if comment.author else "[deleted]",
        })
    return comments

def fetch_posts_with_comments(subreddit_name, time_filter, post_limit=10, comment_limit=10, progress_cb=None):
    posts = fetch_top_posts(subreddit_name, time_filter, limit=post_limit)
    with ThreadPoolExecutor(max_workers=5) as executor:
        fut_to_post = {executor.submit(fetch_top_comments, p["id"], comment_limit): p for p in posts}
        for future in as_completed(fut_to_post):
            post = fut_to_post[future]
            post["comments"] = future.result()
            if progress_cb:
                progress_cb(post["title"], len(post["comments"]))
    posts.sort(key=lambda p: p["score"], reverse=True)
    return posts

def search_posts(subreddit_name, query, time_filter, limit=10, comment_limit=5):
    reddit = get_reddit()
    subreddit = reddit.subreddit(subreddit_name)
    praw_filter = TIME_FILTERS.get(time_filter, "week")
    posts = []
    for submission in subreddit.search(query, time_filter=praw_filter, limit=limit):
        posts.append({
            "id": submission.id,
            "title": submission.title,
            "selftext": submission.selftext[:5000] if submission.selftext else "",
            "score": submission.score,
            "num_comments": submission.num_comments,
            "created_utc": submission.created_utc,
            "url": submission.url,
            "permalink": f"https://reddit.com{submission.permalink}",
            "author": str(submission.author) if submission.author else "[deleted]",
        })
    with ThreadPoolExecutor(max_workers=5) as executor:
        fut_to_post = {executor.submit(fetch_top_comments, p["id"], comment_limit): p for p in posts}
        for future in as_completed(fut_to_post):
            fut_to_post[future]["comments"] = future.result()
    posts.sort(key=lambda p: p["score"], reverse=True)
    return posts

def fetch_posts_by_urls(urls, comment_limit=10):
    reddit = get_reddit()
    import re
    posts = []
    for url in urls:
        url = url.strip()
        if not url:
            continue
        match = re.search(r'/comments/([a-z0-9]+)/', url)
        if not match:
            continue
        try:
            submission = reddit.submission(id=match.group(1))
            submission.comment_limit = comment_limit
            _ = submission.title  # force fetch
            comments = []
            for c in submission.comments.list()[:comment_limit]:
                if hasattr(c, "body"):
                    comments.append({
                        "id": c.id,
                        "body": c.body[:2000],
                        "score": c.score,
                        "author": str(c.author) if c.author else "[deleted]",
                    })
            posts.append({
                "id": submission.id,
                "title": submission.title,
                "selftext": submission.selftext[:5000] if submission.selftext else "",
                "score": submission.score,
                "num_comments": submission.num_comments,
                "created_utc": submission.created_utc,
                "url": submission.url,
                "permalink": f"https://reddit.com{submission.permalink}",
                "author": str(submission.author) if submission.author else "[deleted]",
                "comments": comments,
            })
        except Exception as e:
            print(f"Failed to fetch {url}: {e}")
    posts.sort(key=lambda p: p["score"], reverse=True)
    return posts


def fetch_multi_subreddit(subreddits_str, time_filter, post_limit=10, comment_limit=10):
    names = [s.strip() for s in subreddits_str.split(",") if s.strip()]
    all_posts = []
    with ThreadPoolExecutor(max_workers=len(names)) as executor:
        fut_to_name = {
            executor.submit(fetch_posts_with_comments, name, time_filter, post_limit, comment_limit): name
            for name in names
        }
        for future in as_completed(fut_to_name):
            name = fut_to_name[future]
            for p in future.result():
                p["subreddit_name"] = name
                all_posts.append(p)
    all_posts.sort(key=lambda p: p["score"], reverse=True)
    return all_posts
