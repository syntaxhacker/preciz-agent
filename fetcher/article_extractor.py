import re
import json
import hashlib
from datetime import datetime


ID_PREFIX = hashlib.md5


def _generate_id(url: str) -> str:
    return ID_PREFIX(url.encode()).hexdigest()[:12]


def _parse_date_generic(date_str: str):
    if not date_str:
        return None
    date_str = date_str.strip()
    date_str = re.sub(r" IST$", "", date_str).strip()
    for fmt in (
        "%B %d, %Y %H:%M", "%b %d, %Y %H:%M",
        "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d",
        "%b %d, %Y", "%B %d, %Y",
        "%d %b %Y", "%d %B %Y",
    ):
        try:
            return datetime.strptime(date_str, fmt).isoformat()
        except ValueError:
            continue
    return None


def _extract_ld_json(page):
    results = []
    for script in page.css('script[type="application/ld+json"]'):
        text = " ".join(script.css("::text").getall()).strip()
        if not text:
            continue
        text = re.sub(r"[\x00-\x1f]", " ", text)
        try:
            data = json.loads(text)
            if isinstance(data, list):
                results.extend(data)
            elif isinstance(data, dict):
                results.append(data)
        except json.JSONDecodeError:
            pass
    return results


def _extract_from_meta(page):
    title = desc = ""
    for meta in page.css("meta"):
        attrs = meta.attrib if hasattr(meta, "attrib") else {}
        prop = (attrs.get("property", "") or attrs.get("name", "")).lower()
        content = attrs.get("content", "")
        if prop == "og:title" and not title:
            title = content.strip()
        elif prop in ("og:description", "description", "article:description") and not desc:
            desc = content.strip()
    return title, desc


def _generic_extraction(page):
    if not page:
        return "", "", None

    title = (page.css("h1::text").get() or "").strip() or \
            (page.css("h2.title::text").get() or "").strip()

    text = ""
    for sel in ("article p", ".story p", ".content p",
                ".article-body p", ".entry-content p", ".post-content p",
                "div p"):
        paragraphs = page.css(f"{sel}::text").getall()
        if paragraphs:
            cand = "\n\n".join(p.strip() for p in paragraphs if len(p.strip()) > 50)
            if cand:
                text = cand
                break

    published_at = None
    for el in page.css("time::text").getall() + page.css(".date::text").getall():
        parsed = _parse_date_generic(el)
        if parsed:
            published_at = parsed
            break

    if not title or not text:
        ld_data = _extract_ld_json(page)
        meta_title, meta_desc = _extract_from_meta(page)
        if not title:
            for item in ld_data:
                title = item.get("headline") or item.get("name") or ""
                if title:
                    break
            if not title:
                title = meta_title
        if not text:
            for item in ld_data:
                body = item.get("articleBody") or item.get("description") or ""
                if len(body) > 50:
                    text = body
                    break
            if not text:
                text = meta_desc

    return title.strip(), text.strip(), published_at


# ── Fast path: scrapling (curl_cffi, no browser) ──────────────────────

def _extract_scrapling(url: str):
    from scrapling.fetchers import Fetcher
    try:
        page = Fetcher.get(url, impersonate="chrome")
    except Exception as e:
        return None, f"Fetch failed: {e}"

    title, content, published = _generic_extraction(page)
    return {
        "id": _generate_id(url),
        "url": url,
        "title": title,
        "content": content,
        "published": published or datetime.now().isoformat(),
        "method": "scrapling",
    }, None


# ── JS-rendering path: Playwright + system Chrome ─────────────────────

def _load_browser_cookies(domain: str):
    try:
        import rookiepy
        raw = rookiepy.chrome([domain])
        if not list(raw):
            raw = rookiepy.firefox([domain])
        if not list(raw):
            raw = rookiepy.brave([domain])
        if list(raw):
            return [
                {"name": c.get("name", ""), "value": c.get("value", ""),
                 "domain": c.get("domain", domain), "path": c.get("path", "/")}
                for c in raw
            ]
    except Exception:
        pass
    return None


def _extract_playwright(url: str, timeout: int = 15):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None, "playwright not installed"

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                channel="chrome",
                headless=True,
                args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
            )
            ctx = browser.new_context(
                user_agent="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/148.0.0.0 Safari/537.36",
                locale="en-US",
                viewport={"width": 1920, "height": 1080},
            )

            import urllib.parse
            domain = urllib.parse.urlparse(url).netloc
            cookies = _load_browser_cookies(domain)
            if cookies:
                ctx.add_cookies(cookies)

            page = ctx.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=timeout * 1000)

            title = page.title() or ""
            paragraphs = page.query_selector_all("article p, .story p, .content p, .article-body p")
            texts = [el.inner_text().strip() for el in paragraphs if len(el.inner_text().strip()) > 50]
            content = "\n\n".join(texts) if texts else (page.inner_text("body") or "")

            browser.close()
            return {
                "id": _generate_id(url),
                "url": url,
                "title": title.strip(),
                "content": content.strip(),
                "published": datetime.now().isoformat(),
                "method": "playwright",
            }, None
    except Exception as e:
        return None, f"Playwright failed: {e}"


# ── Public API ────────────────────────────────────────────────────────

def fetch_article_content(url: str, use_browser: bool = False):
    if use_browser:
        result, err = _extract_playwright(url)
        if result:
            return result

    result, err = _extract_scrapling(url)
    if result:
        return result

    return {
        "id": _generate_id(url),
        "url": url,
        "error": err or "Extraction failed",
        "title": "",
        "content": "",
        "published": datetime.now().isoformat(),
        "method": "none",
    }
