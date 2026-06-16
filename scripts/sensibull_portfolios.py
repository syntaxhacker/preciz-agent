"""Scrape Sensibull draft portfolios using Chrome cookies."""
import json
import sys
from playwright.sync_api import sync_playwright


def _load_cookies(*domains):
    import rookiepy
    all_cookies = []
    for domain in domains:
        for browser_fn in (rookiepy.chrome, rookiepy.firefox, rookiepy.brave):
            try:
                raw = list(browser_fn([domain]))
                if raw:
                    for c in raw:
                        all_cookies.append({
                            "name": c["name"],
                            "value": c["value"],
                            "domain": c.get("domain", f".{domain}"),
                            "path": c.get("path", "/"),
                        })
                    break
            except Exception:
                continue
    return all_cookies


def _api_json(page, url):
    try:
        resp = page.request.get(url, timeout=15000)
        if resp.ok:
            return resp.json()
    except Exception:
        pass
    return None


def main():
    # Load cookies for both domains
    cookies = _load_cookies("sensibull.com", "web.sensibull.com")
    print(f"Loaded {len(cookies)} cookies")

    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="chrome",
            headless=True,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/148.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080},
            locale="en-US",
        )
        if cookies:
            context.add_cookies(cookies)

        page = context.new_page()
        base_url = "https://web.sensibull.com"

        print(f"\n--- {base_url} ---")
        page.goto(base_url, wait_until="networkidle", timeout=30000)
        print(f"  Title: {page.title()}")
        print(f"  URL: {page.url}")

        body_text = page.inner_text("body")
        if "login" in body_text.lower() and "sign" in body_text.lower():
            print("  ⚠️  Still shows login page — cookies may be expired or invalid")
            print("  Body preview:", body_text[:500])
            browser.close()
            sys.exit(1)

        print("  ✅ Logged in — exploring...")

        # Try known API endpoints for portfolios
        api_urls = [
            f"{base_url}/api/portfolios",
            f"{base_url}/api/v1/portfolios",
            f"{base_url}/api/v1/drafts",
            f"{base_url}/api/v1/strategies",
            f"{base_url}/api/v1/user/portfolios",
            "https://api.sensibull.com/v1/portfolios",
            "https://api.sensibull.com/v1/drafts",
            "https://api.sensibull.com/v1/user/portfolios",
        ]

        found_data = None
        for url in api_urls:
            data = _api_json(page, url)
            if data is not None:
                print(f"\n  📡 {url}")
                print(f"     Response: {json.dumps(data, indent=2)[:3000]}")
                found_data = data
                break

        # Try SPA routes
        routes = [
            "/portfolio",
            "/drafts",
            "/my-strategies",
            "/strategies",
            "/app/portfolio",
            "/app/drafts",
        ]

        for route in routes:
            url = f"{base_url}{route}"
            print(f"\n--- {url} ---")
            try:
                page.goto(url, wait_until="networkidle", timeout=20000)
            except Exception as e:
                print(f"  Timeout: {e}")
                continue
            print(f"  URL: {page.url}")
            print(f"  Title: {page.title()}")

            body = page.inner_text("body")
            lines = [l.strip() for l in body.split("\n") if l.strip()]
            for line in lines[:40]:
                if len(line) > 200:
                    line = line[:200] + "..."
                print(f"    {line}")

            if not found_data:
                # Try to find JSON in the page
                try:
                    text = page.inner_text("pre")
                    if text:
                        print(f"  <pre>: {text[:1000]}")
                except:
                    pass

        if not found_data:
            print("\n⚠️  No API data found. Dumping page HTML structure...")
            html = page.content()
            scripts = page.query_selector_all("script")
            for s in scripts:
                src = s.get_attribute("src")
                if src and ("api" in src.lower() or "portfolio" in src.lower()):
                    print(f"  Script: {src}")

        browser.close()


if __name__ == "__main__":
    main()
