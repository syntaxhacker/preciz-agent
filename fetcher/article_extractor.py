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


# ── Cookie loading (shared) ───────────────────────────────────────────

def _chrome_cookies(domain: str):
    """Try Chrome, then Firefox, then Brave. Returns raw rookiepy cookies or None."""
    try:
        import rookiepy
        # Try bare domain (catches subdomain-level cookies like datadome)
        candidates = [domain]
        if domain.startswith("www."):
            candidates.append(domain[4:])  # thestreet.com
        # Collect cookies from ALL candidates, return the richest set
        best = None
        best_count = 0
        for d in candidates:
            raw = rookiepy.chrome([d])
            if not list(raw):
                raw = rookiepy.firefox([d])
            if not list(raw):
                raw = rookiepy.brave([d])
            count = len(list(raw)) if raw else 0
            if count > best_count:
                best = raw
                best_count = count
        return best
    except Exception:
        pass
    return None


# ── Fast path: scrapling (curl_cffi, no browser) ──────────────────────

def _extract_scrapling(url: str):
    import urllib.parse
    from scrapling.fetchers import Fetcher

    domain = urllib.parse.urlparse(url).netloc
    kwargs = {"impersonate": "chrome"}

    raw = _chrome_cookies(domain)
    if raw:
        try:
            import rookiepy
            kwargs["cookies"] = rookiepy.to_cookiejar(raw)
        except Exception:
            pass

    try:
        page = Fetcher.get(url, **kwargs)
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
    """Return cookies as Playwright-compatible list of dicts."""
    raw = _chrome_cookies(domain)
    if raw:
        cookies = []
        for c in raw:
            cookie = {
                "name": c.get("name", ""),
                "value": c.get("value", ""),
                "domain": c.get("domain", domain),
                "path": c.get("path", "/"),
            }
            cookie_domain = cookie["domain"].lstrip('.')
            cookie_path = cookie["path"]
            cookie["url"] = f"https://{cookie_domain}{cookie_path}"
            cookies.append(cookie)
        return cookies
    return None


def _extract_playwright(url: str, timeout: int = 15):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None, "playwright not installed"

    browser = None
    ctx = None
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
    finally:
        if ctx:
            ctx.close()
        if browser:
            browser.close()


# ── Public API ────────────────────────────────────────────────────────

def _is_error_page(title, content):
    if not content or len(content.strip()) < 100:
        return True
    indicators = [
        "access denied", "403 forbidden", "401 unauthorized",
        "please enable javascript", "enable cookies",
        "your request has been blocked", "sorry, you have been blocked",
        "we detected unusual traffic", "cf-ray", "cloudflare",
        "unable to load", "just a moment",
    ]
    lower = (title + " " + content[:500]).lower()
    return any(ind in lower for ind in indicators)


def fetch_articles(urls: list[str], use_browser: bool = False) -> list[dict]:
    from concurrent.futures import ThreadPoolExecutor, as_completed
    results = []
    with ThreadPoolExecutor(max_workers=min(len(urls), 10)) as executor:
        fut_to_url = {executor.submit(fetch_article_content, u, use_browser): u for u in urls}
        for future in as_completed(fut_to_url):
            results.append(future.result())
    return results


def fetch_article_content(url: str, use_browser: bool = False):
    pw_err = None
    if use_browser:
        result, err = _extract_playwright(url)
        if result:
            return result

    result, err = _extract_scrapling(url)
    if result and not _is_error_page(result.get("title", ""), result.get("content", "")):
        return result

    # Fallback: Playwright when scrapling returned an error/block page
    if not err or "playwright" not in str(err):
        pw_result, pw_err = _extract_playwright(url)
        if pw_result and not _is_error_page(pw_result.get("title", ""), pw_result.get("content", "")):
            return pw_result

    if result and not _is_error_page(result.get("title", ""), result.get("content", "")):
        return result
    error_msg = err or pw_err or "Extraction failed"
    return {
        "id": _generate_id(url),
        "url": url,
        "error": error_msg,
        "title": result.get("title", "") if result else "",
        "content": result.get("content", "") if result else "",
        "published": datetime.now().isoformat(),
        "method": result.get("method", "none") if result else "none",
    }
