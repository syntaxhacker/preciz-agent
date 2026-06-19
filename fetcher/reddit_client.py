import os
import praw
from dotenv import load_dotenv
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

load_dotenv()

_reddit = None

def get_reddit(user_id=None):
    username = None
    password = None
    client_id = None
    client_secret = None

    if user_id:
        try:
            from utils import get_reddit_credentials
            creds = get_reddit_credentials(user_id)
            if creds:
                client_id = creds.get("client_id") or client_id
                client_secret = creds.get("client_secret") or client_secret
                username = creds.get("username") or username
                password = creds.get("password") or password
        except Exception:
            pass

    if not client_id:
        client_id = os.getenv("REDDIT_CLIENT_ID")
    if not client_secret:
        client_secret = os.getenv("REDDIT_CLIENT_SECRET")
    if not username:
        username = os.getenv("REDDIT_USERNAME")
    if not password:
        password = os.getenv("REDDIT_PASSWORD")

    kwargs = {
        "client_id": client_id,
        "client_secret": client_secret,
        "user_agent": os.getenv("REDDIT_USER_AGENT", "redisum/1.0"),
    }
    if username and password:
        kwargs["username"] = username
        kwargs["password"] = password

    global _reddit
    if _reddit is None:
        _reddit = praw.Reddit(**kwargs)
    return _reddit

TIME_FILTERS = {
    "1d": "day",
    "5d": "week",
    "7d": "week",
    "30d": "month",
    "1y": "year",
    "all": "all",
}

def _fetch_listing(subreddit, listing, praw_filter, limit):
    """Dispatch to correct PRAW listing method (top/hot/new/rising/controversial)."""
    if listing in ("top", "controversial"):
        return getattr(subreddit, listing)(time_filter=praw_filter, limit=limit)
    return getattr(subreddit, listing)(limit=limit)


def fetch_top_posts(subreddit_name, time_filter, limit=10, listing="top", user_id=None):
    reddit = get_reddit(user_id)
    subreddit = reddit.subreddit(subreddit_name)
    praw_filter = TIME_FILTERS.get(time_filter, "week")
    posts = []
    for submission in _fetch_listing(subreddit, listing, praw_filter, limit):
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
            "subreddit_name": submission.subreddit.display_name,
        })
    return posts

def fetch_top_comments(post_id, limit=10, reply_limit=5, user_id=None, min_score=10):
    reddit = get_reddit(user_id)
    submission = reddit.submission(id=post_id)
    submission.comments.replace_more(limit=16)
    comments = []
    for comment in submission.comments[:limit]:
        if not hasattr(comment, "body") or comment.score < min_score:
            continue
        comment_data = {
            "id": comment.id,
            "body": comment.body[:2000] if comment.body else "",
            "score": comment.score,
            "author": str(comment.author) if comment.author else "[deleted]",
            "replies": [],
        }
        if hasattr(comment, "replies"):
            actual_replies = [r for r in comment.replies if hasattr(r, 'body')][:reply_limit]
            for reply in actual_replies:
                if reply.score < min_score:
                    continue
                comment_data["replies"].append({
                    "id": reply.id,
                    "body": reply.body[:2000] if reply.body else "",
                    "score": reply.score,
                    "author": str(reply.author) if reply.author else "[deleted]",
                })
        comments.append(comment_data)
    return comments

def fetch_posts_with_comments(subreddit_name, time_filter, post_limit=10, comment_limit=10, progress_cb=None, listing="top", user_id=None):
    posts = fetch_top_posts(subreddit_name, time_filter, limit=post_limit, listing=listing, user_id=user_id)
    with ThreadPoolExecutor(max_workers=5) as executor:
        fut_to_post = {executor.submit(fetch_top_comments, p["id"], comment_limit, user_id=user_id): p for p in posts}
        for future in as_completed(fut_to_post):
            post = fut_to_post[future]
            post["comments"] = future.result()
            if progress_cb:
                progress_cb(post["title"], len(post["comments"]))
    posts.sort(key=lambda p: p["score"], reverse=True)
    return posts

def search_all_reddit(query, time_filter, limit=10, comment_limit=5, user_id=None):
    reddit = get_reddit(user_id)
    praw_filter = TIME_FILTERS.get(time_filter, "week")
    posts = []
    for submission in reddit.subreddit("all").search(query, time_filter=praw_filter, limit=limit):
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
            "subreddit_name": submission.subreddit.display_name,
        })
    with ThreadPoolExecutor(max_workers=5) as executor:
        fut_to_post = {executor.submit(fetch_top_comments, p["id"], comment_limit, user_id=user_id): p for p in posts}
        for future in as_completed(fut_to_post):
            fut_to_post[future]["comments"] = future.result()
    posts.sort(key=lambda p: p["score"], reverse=True)
    return posts


def search_posts(subreddit_name, query, time_filter, limit=10, comment_limit=5, user_id=None):
    reddit = get_reddit(user_id)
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
            "subreddit_name": submission.subreddit.display_name,
        })
    with ThreadPoolExecutor(max_workers=5) as executor:
        fut_to_post = {executor.submit(fetch_top_comments, p["id"], comment_limit, user_id=user_id): p for p in posts}
        for future in as_completed(fut_to_post):
            fut_to_post[future]["comments"] = future.result()
    posts.sort(key=lambda p: p["score"], reverse=True)
    return posts

def _fetch_single_post(url, comment_limit, user_id=None, min_score=10):
    import re
    reddit = get_reddit(user_id)
    url = url.strip()
    if not url:
        return None
    match = re.search(r'/comments/([a-z0-9]+)/', url)
    if not match:
        return None
    try:
        submission = reddit.submission(id=match.group(1))
        submission.comment_limit = comment_limit
        _ = submission.title
        submission.comments.replace_more(limit=32)
        comments = []
        for c in submission.comments[:comment_limit]:
            if not hasattr(c, "body") or c.score < min_score:
                continue
            comment_data = {
                "id": c.id,
                "body": c.body[:2000] if c.body else "",
                "score": c.score,
                "author": str(c.author) if c.author else "[deleted]",
                "replies": [],
            }
            if hasattr(c, "replies"):
                for r in c.replies:
                    if hasattr(r, "body") and r.score >= min_score:
                        comment_data["replies"].append({
                            "id": r.id,
                            "body": r.body[:2000] if r.body else "",
                            "score": r.score,
                            "author": str(r.author) if r.author else "[deleted]",
                        })
            comments.append(comment_data)
        return {
            "id": submission.id,
            "title": submission.title,
            "selftext": submission.selftext[:5000] if submission.selftext else "",
            "score": submission.score,
            "num_comments": submission.num_comments,
            "created_utc": submission.created_utc,
            "url": submission.url,
            "permalink": f"https://reddit.com{submission.permalink}",
            "author": str(submission.author) if submission.author else "[deleted]",
            "subreddit_name": submission.subreddit.display_name,
            "comments": comments,
        }
    except Exception as e:
        print(f"Failed to fetch {url}: {e}")
        return None


def fetch_posts_by_urls(urls, comment_limit=10, user_id=None):
    posts = []
    with ThreadPoolExecutor(max_workers=min(len(urls), 10)) as executor:
        fut_to_url = {executor.submit(_fetch_single_post, u, comment_limit, user_id): u for u in urls}
        for future in as_completed(fut_to_url):
            post = future.result()
            if post:
                posts.append(post)
    posts.sort(key=lambda p: p["score"], reverse=True)
    return posts


def fetch_multi_subreddit(subreddits_str, time_filter, post_limit=10, comment_limit=10, listing="top", user_id=None):
    names = [s.strip() for s in subreddits_str.split(",") if s.strip()]
    all_posts = []
    with ThreadPoolExecutor(max_workers=len(names)) as executor:
        fut_to_name = {
            executor.submit(fetch_posts_with_comments, name, time_filter, post_limit, comment_limit, listing=listing, user_id=user_id): name
            for name in names
        }
        for future in as_completed(fut_to_name):
            name = fut_to_name[future]
            for p in future.result():
                p["subreddit_name"] = name
                all_posts.append(p)
    all_posts.sort(key=lambda p: p["score"], reverse=True)
    return all_posts


HOME_FEED_EXCLUDE = [
    "MadeMeSmile", "ContagiousLaughter", "aww", "HumansBeingBros",
    "spaceporn", "vegetablegardening", "PrequelMemes", "funny",
    "mildlyinteresting", "interestingasfuck",
]

_sub_cache = None

def _get_subscribed_set(user_id=None):
    global _sub_cache
    if _sub_cache is not None:
        return _sub_cache
    try:
        reddit = get_reddit(user_id)
        _sub_cache = set(sub.display_name.lower() for sub in reddit.user.subreddits(limit=None))
    except Exception:
        _sub_cache = set()
    return _sub_cache

def fetch_home_feed(limit=25, listing="hot", comment_limit=5, user_id=None, exclude_subreddits=None):
    """Fetch the authenticated user's Reddit home feed, filtering to only subscribed subreddits."""
    reddit = get_reddit(user_id)

    front = getattr(reddit, "front", None)
    if front is None:
        return []

    if listing == "hot":
        submissions = front.hot(limit=limit)
    elif listing == "new":
        submissions = front.new(limit=limit)
    elif listing == "rising":
        submissions = front.rising(limit=limit)
    elif listing == "controversial":
        submissions = front.controversial(limit=limit)
    elif listing == "top":
        submissions = front.top(limit=limit)
    else:
        submissions = front.hot(limit=limit)

    excluded_set = set(s.lower() for s in (exclude_subreddits or HOME_FEED_EXCLUDE))
    subscribed_set = _get_subscribed_set(user_id)

    posts = []
    for submission in submissions:
        sub_name = submission.subreddit.display_name
        sl = sub_name.lower()
        if sl in excluded_set:
            continue
        if subscribed_set and sl not in subscribed_set:
            continue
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
            "subreddit_name": sub_name,
        })

    with ThreadPoolExecutor(max_workers=5) as executor:
        fut_to_post = {executor.submit(fetch_top_comments, p["id"], comment_limit, user_id=user_id): p for p in posts}
        for future in as_completed(fut_to_post):
            fut_to_post[future]["comments"] = future.result()

    posts.sort(key=lambda p: p["score"], reverse=True)
    return posts


def list_subscribed_subreddits(user_id=None):
    """List all subreddits the authenticated user is subscribed to."""
    reddit = get_reddit(user_id)
    subs = []
    try:
        for sub in reddit.user.subreddits(limit=None):
            subs.append({
                "display_name": sub.display_name,
                "title": sub.title,
                "subscribers": getattr(sub, "subscribers", 0),
                "over18": getattr(sub, "over18", False),
            })
    except Exception as e:
        return f"Error fetching subscriptions: {e}"
    return subs

def hide_posts(post_ids, user_id=None):
    """Hide (mark as read) Reddit posts by ID. Requires authenticated Reddit."""
    reddit = get_reddit(user_id)
    hidden = []
    failed = []
    for pid in post_ids:
        pid = pid.strip()
        if not pid:
            continue
        try:
            submission = reddit.submission(id=pid)
            submission.hide()
            hidden.append(pid)
        except Exception as e:
            failed.append((pid, str(e)))

    result = f"Hid {len(hidden)} post(s)."
    if failed:
        result += f" {len(failed)} failed: {'; '.join(f'{pid}: {err}' for pid, err in failed)}"
    return result
