"""Test nodriver against TheStreet (DataDome) and compare with Playwright."""
import asyncio
import time
import os

CHROME_PROFILE = os.path.expanduser("~/.config/google-chrome")

TEST_URLS = [
    ("TheStreet (DataDome)", "https://www.thestreet.com/stock-market-today/stock-market-today-dow-jones-sp-500-nasdaq-updates-june-05-2026"),
    ("Barron's (paywall)", "https://www.barrons.com/articles/nvidia-stock-price-catalyst-pc-ai-df97b2c0"),
    ("MSN (JS-rendered)", "https://www.msn.com/en-us/money/general/nvidia-ceo-jensen-huang-delivers-fantastic-news-for-software-stock-investors/ar-AA24M6X3"),
]


def extract_with_nodriver(url: str, use_profile: bool = False) -> dict:
    """Fetch and extract article content using nodriver."""
    start = time.time()
    try:
        import nodriver as nd
    except ImportError:
        return {"error": "nodriver not installed", "method": "none", "content": "", "time": 0}

    async def _fetch():
        kwargs = dict(headless=True, sandbox=False)
        if use_profile:
            kwargs["user_data_dir"] = CHROME_PROFILE
        browser = await nd.start(**kwargs)
        try:
            tab = await browser.get(url)
            await tab.sleep(8)

            html = await tab.get_content()
            eval_result = await tab.evaluate("document.title")
            title = str(eval_result) if eval_result else ""

            eval_body = await tab.evaluate("document.body ? document.body.innerText : ''")
            body_text = str(eval_body) if eval_body else ""

            eval_article = await tab.evaluate("""
                (() => {
                    const selectors = ['article', '.article-body', '.content', '.story', '.entry-content', 'main'];
                    for (const sel of selectors) {
                        const el = document.querySelector(sel);
                        if (el && el.innerText.trim().length > 100) return el.innerText.trim();
                    }
                    return document.body ? document.body.innerText.trim() : '';
                })()
            """)
            article_text = str(eval_article) if eval_article else ""

            content = (article_text or body_text or "").strip()
            return {
                "title": title.strip(),
                "content": content,
                "method": "nodriver" + ("+profile" if use_profile else ""),
                "url": url,
                "html_length": len(html) if html else 0,
            }
        finally:
            try:
                browser.stop()
            except Exception:
                pass

    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        result = loop.run_until_complete(_fetch())
        loop.close()
        result["time"] = round(time.time() - start, 1)
        return result
    except Exception as e:
        return {
            "error": f"nodriver failed: {e}",
            "method": "none",
            "content": "",
            "time": round(time.time() - start, 1),
            "url": url,
        }


def extract_with_playwright(url: str) -> dict:
    """Fetch using our current Playwright approach."""
    from fetcher.article_extractor import _extract_playwright
    start = time.time()
    result, err = _extract_playwright(url, 15)
    elapsed = round(time.time() - start, 1)
    if result:
        result["time"] = elapsed
        return result
    return {"error": err or "Failed", "method": "none", "content": "", "time": elapsed, "url": url}


def _fmt(r: dict) -> str:
    content_len = len(r.get("content") or "")
    ok = "✅" if content_len > 100 else "❌"
    err = r.get("error", "")
    title = r.get("title", "")[:70]
    meta = f"  err={err[:70]}" if err else f"  {title}"
    return f"  {ok} {content_len:>6}c  {r.get('time', 0):>5.1f}s{meta}"


if __name__ == "__main__":
    print(f"{'='*80}")
    print(f"{'URL':<40}  {'Tool':<16}  {'St':<3}  {'Chars':<5}  {'Time':<6}  Detail")
    print(f"{'='*80}")

    for label, url in TEST_URLS:
        print(f"\n--- {label} ---")

        nd_result = extract_with_nodriver(url, use_profile=False)
        print(f"  nodriver     {_fmt(nd_result)}")

        ndp_result = extract_with_nodriver(url, use_profile=True)
        print(f"  nodriver+prof {_fmt(ndp_result)}")

        pw_result = extract_with_playwright(url)
        print(f"  playwright   {_fmt(pw_result)}")
