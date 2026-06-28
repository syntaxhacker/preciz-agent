"""LeetCode Discuss scraper — uses rookiepy for session cookies + Playwright.

Fetches recent posts from LeetCode's discuss page with titles, votes,
comment counts, and full post content. Designed for daily summarization routines.
"""

import re
import time
from datetime import datetime, timezone

from playwright.sync_api import sync_playwright

LEETCODE_DOMAIN = "leetcode.com"
DISCUSS_URL = "https://leetcode.com/discuss/"
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) "
    "AppleWebKit/537.36 Chrome/148.0.0.0 Safari/537.36"
)


def _load_leetcode_cookies():
    """Grab LeetCode session cookies from Chrome via rookiepy."""
    try:
        import rookiepy
        raw = rookiepy.chrome([LEETCODE_DOMAIN])
        if not raw:
            raw = rookiepy.firefox([LEETCODE_DOMAIN])
        if not raw:
            raw = rookiepy.brave([LEETCODE_DOMAIN])
        cookies = []
        for c in raw:
            domain = c.get("domain", LEETCODE_DOMAIN).lstrip(".")
            path = c.get("path", "/")
            cookies.append({
                "name": c.get("name", ""),
                "value": c.get("value", ""),
                "url": f"https://{domain}{path}",
            })
        return cookies
    except Exception:
        return []


def _collect_post_anchors(page) -> list:
    """Return all post anchor elements visible on the discuss page."""
    page.wait_for_timeout(3000)
    anchors = page.locator("a[href*='/discuss/post/']")
    count = anchors.count()
    return [anchors.nth(i) for i in range(count)]


def _parse_listing_text(text: str) -> dict:
    """Parse the inner_text of a post anchor into structured fields.

    LeetCode discuss feed renders each post as:
        AuthorName
        TimeAgo
        Title
        Description...
        Votes
        Views
        Comments
    """
    post = {
        "title": "",
        "author": "",
        "time": "",
        "description": "",
        "votes": "",
        "views": "",
        "comments": "",
        "url": "",
    }

    lines = [l.strip() for l in text.split("\n") if l.strip()]
    if not lines:
        return post

    if len(lines) >= 3:
        post["author"] = lines[0]
        post["time"] = lines[1]
        post["title"] = lines[2]

    if len(lines) >= 4:
        desc_lines = lines[3:]
        for i, line in enumerate(desc_lines):
            if re.match(r'^[\d,]+(\.\d+)?[KkMmBbTt]?$', line.strip().replace(",", "")):
                stats = desc_lines[i:]
                post["description"] = "\n".join(desc_lines[:i]).strip()
                if len(stats) >= 1:
                    post["votes"] = stats[0]
                if len(stats) >= 2:
                    post["views"] = stats[1]
                if len(stats) >= 3:
                    post["comments"] = stats[2]
                break
        else:
            all_rest = "\n".join(desc_lines).strip()
            nums_at_end = re.findall(r'([\d,]+(?:\.\d+)?[KkMmBbTt]?)\s*$', all_rest)
            if len(nums_at_end) >= 3:
                post["description"] = all_rest
                post["votes"] = nums_at_end[-3]
                post["views"] = nums_at_end[-2]
                post["comments"] = nums_at_end[-1]
            else:
                post["description"] = all_rest

    return post


def _extract_content_from_post_page(page, href: str) -> str:
    """Navigate to a single post page and extract its full text content."""
    full_url = f"https://leetcode.com{href}" if href.startswith("/") else href
    try:
        page.goto(full_url, wait_until="domcontentloaded", timeout=20000)
        page.wait_for_timeout(3000)
    except Exception:
        return ""

    text = page.inner_text("body")
    lines = [l.strip() for l in text.split("\n") if l.strip()]

    markers = [
        "Upvote",
        "Upvoted",
        "Comments (" ,
        "Comments",
        "Reply",
        "Write your comment...",
        "Sort by",
    ]

    content_start = 0
    content_end = len(lines)

    for i, line in enumerate(lines):
        if line in ("Edit", "Delete") and i > 0:
            content_start = i + 1
            break

    for i in range(content_start, len(lines)):
        if any(line.startswith(m) for m in markers):
            content_end = i
            break

    content_parts = lines[content_start:content_end]
    content = "\n".join(content_parts).strip()

    if len(content) < 50:
        mid = len(lines) // 2
        content = "\n".join(lines[max(0, mid - 20):min(len(lines), mid + 20)])

    return content[:8000]


def scrape_leetcode_discuss(
    category: str = "",
    max_posts: int = 20,
    read_content: bool = True,
    headless: bool = True,
) -> list[dict]:
    """Scrape recent posts from LeetCode Discuss.

    Args:
        category: Optional category filter (e.g. "interview-question",
                  "general-discussion", "career", "competitive-programming").
                  Empty string fetches the main /discuss/ feed.
        max_posts: Maximum number of posts to scrape.
        read_content: If True, navigate to each post and extract full content.
        headless: Run browser headless.

    Returns:
        List of post dicts with fields: title, author, time, description,
        votes, views, comments, url, content, scraped_at.
    """
    target_url = DISCUSS_URL
    if category:
        target_url = f"{DISCUSS_URL}?category={category}"

    launch_args = [
        "--disable-blink-features=AutomationControlled",
        "--no-sandbox",
    ]

    all_posts: list[dict] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="chrome",
            headless=headless,
            args=launch_args,
        )
        try:
            ctx = browser.new_context(
                user_agent=USER_AGENT,
                locale="en-US",
                viewport={"width": 1920, "height": 1080},
            )
            ctx.add_init_script("""
                Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            """)
            cookies = _load_leetcode_cookies()
            if cookies:
                ctx.add_cookies(cookies)

            page = ctx.new_page()

            try:
                page.goto("https://leetcode.com/", wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(8000)

                if "login" in page.url.lower():
                    all_posts.append({"error": "Not logged into LeetCode"})
                    page.close()
                    ctx.close()
                    browser.close()
                    return all_posts

                page.goto(target_url, wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(5000)

                anchors = _collect_post_anchors(page)

                if not anchors:
                    all_posts.append({"error": "No posts found on discuss page"})
                    page.close()
                    ctx.close()
                    browser.close()
                    return all_posts

                seen_urls = set()
                for anchor in anchors[:max_posts]:
                    try:
                        href = anchor.get_attribute("href") or ""
                        if href in seen_urls:
                            continue
                        seen_urls.add(href)

                        text = anchor.inner_text().strip()
                        if not text:
                            continue

                        post = _parse_listing_text(text)
                        full_url = f"https://leetcode.com{href}" if href.startswith("/") else href
                        post["url"] = full_url

                        if post.get("title"):
                            all_posts.append(post)

                        if len(all_posts) >= max_posts:
                            break
                    except Exception:
                        pass

                if read_content and all_posts:
                    for i, post in enumerate(all_posts):
                        href = post.get("url", "")
                        if href:
                            content = _extract_content_from_post_page(page, href)
                            if content:
                                post["content"] = content

                for post in all_posts:
                    post["scraped_at"] = datetime.now(timezone.utc).isoformat()

            except Exception as e:
                if not all_posts:
                    all_posts.append({"error": str(e)})

            page.close()
            ctx.close()
        finally:
            browser.close()

    return all_posts


def format_discuss_for_llm(posts: list[dict], max_posts: int = 25) -> str:
    """Format LeetCode discuss results into a readable text block for the LLM."""
    if not posts:
        return "No LeetCode discuss posts found."

    if "error" in posts[0] and not posts[0].get("title"):
        return f"LeetCode Discuss error: {posts[0]['error']}"

    lines = [f"Found {len(posts)} LeetCode Discuss post(s):\n"]

    for i, post in enumerate(posts):
        if i >= max_posts:
            lines.append(f"\n... and {len(posts) - max_posts} more posts truncated.")
            break

        lines.append(f"  {i + 1}. **{post.get('title', '?')}**")

        meta_parts = []
        if post.get("votes"):
            meta_parts.append(f"Votes: {post['votes']}")
        if post.get("views"):
            meta_parts.append(f"Views: {post['views']}")
        if post.get("comments"):
            meta_parts.append(f"Comments: {post['comments']}")
        if meta_parts:
            lines.append(f"     {' | '.join(meta_parts)}")

        if post.get("author"):
            lines.append(f"     Author: {post['author']}")
        if post.get("time"):
            lines.append(f"     Posted: {post['time']}")

        desc = post.get("description", "")
        if desc:
            short = re.sub(r"\s+", " ", desc)[:300]
            lines.append(f"     Description: {short}...")

        url = post.get("url", "")
        if url:
            lines.append(f"     URL: {url}")

        content = post.get("content", "")
        if content:
            short = re.sub(r"\s+", " ", content)[:500]
            lines.append(f"     Content: {short}...")

        lines.append("")

    return "\n".join(lines)
