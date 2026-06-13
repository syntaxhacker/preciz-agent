"""LinkedIn job scraper — reusable module for use by tools and scripts.

Uses rookiepy to grab session cookies from Chrome, so you stay logged in.
"""

import json
import re
import time
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import quote

from playwright.sync_api import sync_playwright

LINKEDIN_DOMAIN = "linkedin.com"
BASE_URL = "https://www.linkedin.com/jobs/search/"
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) "
    "AppleWebKit/537.36 Chrome/148.0.0.0 Safari/537.36"
)


def _load_linkedin_cookies():
    """Grab LinkedIn session cookies from Chrome via rookiepy."""
    try:
        import rookiepy
        raw = rookiepy.chrome([LINKEDIN_DOMAIN])
        if not raw:
            raw = rookiepy.firefox([LINKEDIN_DOMAIN])
        if not raw:
            raw = rookiepy.brave([LINKEDIN_DOMAIN])
        cookies = []
        for c in raw:
            domain = c.get("domain", LINKEDIN_DOMAIN).lstrip(".")
            path = c.get("path", "/")
            cookies.append({
                "name": c.get("name", ""),
                "value": c.get("value", ""),
                "url": f"https://{domain}{path}",
            })
        return cookies
    except Exception:
        return []


def _scroll_job_list(page):
    """Scroll the job list panel to trigger lazy loading."""
    list_panel = page.locator(".jobs-search-results-list")
    if list_panel.count() == 0:
        page.evaluate("window.scrollBy(0, 600)")
        page.wait_for_timeout(1500)
        return
    prev_count = -1
    for _ in range(15):
        list_panel.evaluate("el => el.scrollBy(0, el.scrollHeight)")
        page.wait_for_timeout(1200)
        cards = page.locator(".job-card-container--clickable")
        count = cards.count()
        if count == prev_count:
            break
        prev_count = count


def _extract_job_card_basic(card):
    """Extract basic info from a job card in the list panel."""
    data = {}
    for field, selectors in {
        "title": [
            ".job-card-list__title",
            ".artdeco-entity-lockup__title",
            "a span[aria-hidden]",
        ],
        "company": [
            ".job-card-container__company-name",
            ".artdeco-entity-lockup__subtitle",
            ".job-card-container__primary-description",
        ],
        "meta": [
            ".job-card-container__metadata-wrapper",
            ".artdeco-entity-lockup__caption",
        ],
    }.items():
        for sel in selectors:
            try:
                el = card.locator(sel).first
                if el.count():
                    data[field] = el.inner_text().strip()
                    break
            except Exception:
                pass
        if field not in data:
            data[field] = ""
    try:
        data["linkedin_job_id"] = (
            card.get_attribute("data-job-id")
            or card.get_attribute("data-occludable-job-id")
            or ""
        )
    except Exception:
        data["linkedin_job_id"] = ""
    return data


def _extract_job_detail(page):
    """Extract full job details from the right detail panel."""
    detail = {}

    try:
        detail["title"] = page.locator("h1").first.inner_text().strip()
    except Exception:
        detail["title"] = ""

    for sel in [
        ".job-details-jobs-unified-top-card__company-name",
        ".jobs-unified-top-card__company-name",
        ".job-details-jobs-unified-top-card__company a",
    ]:
        try:
            el = page.locator(sel).first
            if el.count():
                detail["company"] = el.inner_text().strip()
                break
        except Exception:
            pass
    if "company" not in detail:
        detail["company"] = ""

    for sel in [
        ".job-details-jobs-unified-top-card__company-name a",
        ".jobs-unified-top-card__company-name a",
    ]:
        try:
            detail["company_url"] = (
                page.locator(sel).first.get_attribute("href") or ""
            )
            break
        except Exception:
            pass
    if "company_url" not in detail:
        detail["company_url"] = ""

    try:
        detail["location"] = (
            page.locator(
                ".job-details-jobs-unified-top-card__primary-description-container"
            )
            .first.inner_text()
            .strip()
        )
    except Exception:
        detail["location"] = ""

    try:
        detail["description"] = (
            page.locator(
                ".jobs-description-content__text, "
                ".jobs-box__html-content, "
                ".jobs-description"
            )
            .first.inner_text()
            .strip()
        )
    except Exception:
        detail["description"] = ""

    for sel in [
        ".job-details-jobs-unified-top-card__posted-date",
        ".jobs-unified-top-card__posted-date",
    ]:
        try:
            el = page.locator(sel).first
            if el.count():
                detail["posted_time"] = el.inner_text().strip()
                break
        except Exception:
            pass
    if "posted_time" not in detail:
        detail["posted_time"] = ""

    for sel in [
        ".job-details-jobs-unified-top-card__applicant-count",
        ".jobs-unified-top-card__applicant-count",
    ]:
        try:
            el = page.locator(sel).first
            if el.count():
                detail["applicants"] = el.inner_text().strip()
                break
        except Exception:
            pass
    if "applicants" not in detail:
        detail["applicants"] = ""

    criteria = []
    for sel in [
        ".job-details-jobs-unified-top-card__job-insight",
        ".jobs-unified-top-card__job-insight",
    ]:
        try:
            items = page.locator(sel)
            for i in range(items.count()):
                t = items.nth(i).inner_text().strip()
                if t and t not in criteria:
                    criteria.append(t)
        except Exception:
            pass
    if criteria:
        detail["criteria"] = criteria

    try:
        detail["job_url"] = page.url
    except Exception:
        detail["job_url"] = ""

    _parse_location_field(detail)

    return detail


def _parse_location_field(detail: dict):
    """Extract clean location, posted_time, applicants from the mixed location field.

    LinkedIn stores them all in one container. Pattern:
        <location> · <posted> · <applicants>\n<extra>
    """
    raw = detail.get("location", "").strip()
    if not raw:
        return

    if not detail.get("posted_time") and not detail.get("applicants"):
        parts = raw.split("\n", 1)
        first_line = parts[0].strip()
        rest = parts[1].strip() if len(parts) > 1 else ""

        segments = [s.strip() for s in first_line.split("·")]
        segments = [s for s in segments if s]

        if len(segments) >= 3:
            detail["location"] = segments[0]
            if not detail.get("posted_time"):
                detail["posted_time"] = segments[1]
            if not detail.get("applicants"):
                detail["applicants"] = segments[2]
        elif len(segments) == 2:
            detail["location"] = segments[0]
            if not detail.get("posted_time"):
                if any(w in segments[1].lower() for w in ["ago", "repost", "hour", "day", "week", "month", "minute"]):
                    detail["posted_time"] = segments[1]

        if rest:
            detail["location_extra"] = rest


def scrape_linkedin_jobs(
    keywords: str | list[str],
    location: str = "India",
    max_pages: int = 1,
    headless: bool = True,
) -> list[dict]:
    """Scrape LinkedIn job listings for one or more search keywords.

    Args:
        keywords: Single keyword string, comma-separated, or a list of keywords.
        location: Location filter.
        max_pages: Pages of results to scrape per keyword (1 = ~25 jobs).
        headless: Run browser headless.

    Returns:
        List of job dicts with fields: title, company, company_url, location,
        description, posted_time, applicants, criteria, job_url, meta,
        linkedin_job_id, search_keyword, scraped_at.
    """
    if isinstance(keywords, str):
        keywords = [k.strip() for k in keywords.split(",") if k.strip()]
    if not keywords:
        return []

    all_results: list[dict] = []
    launch_args = [
        "--disable-blink-features=AutomationControlled",
        "--no-sandbox",
    ]

    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="chrome",
            headless=headless,
            args=launch_args,
        )
        try:
            for keyword in keywords:
                ctx = browser.new_context(
                    user_agent=USER_AGENT,
                    locale="en-US",
                    viewport={"width": 1920, "height": 1080},
                )
                cookies = _load_linkedin_cookies()
                if cookies:
                    ctx.add_cookies(cookies)

                page = ctx.new_page()
                results: list[dict] = []

                params = quote(
                    f"{keyword} {location}" if location else keyword
                )
                url = f"{BASE_URL}?keywords={params}&origin=JOB_SEARCH_PAGE_SEARCH_BUTTON"

                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=30000)
                    page.wait_for_timeout(3000)

                    if "login" in page.url.lower():
                        results.append({
                            "error": "Not logged into LinkedIn",
                            "search_keyword": keyword,
                        })
                        all_results.extend(results)
                        page.close()
                        ctx.close()
                        continue

                    for page_num in range(1, max_pages + 1):
                        _scroll_job_list(page)
                        page.wait_for_timeout(1500)

                        cards = page.locator(".job-card-container--clickable")
                        card_count = cards.count()
                        if card_count == 0:
                            break

                        for idx in range(card_count):
                            card = cards.nth(idx)
                            basic = _extract_job_card_basic(card)

                            try:
                                card.click()
                                page.wait_for_timeout(2500)

                                detail = _extract_job_detail(page)
                                detail.update(basic)
                                detail["search_keyword"] = keyword
                                detail["scraped_at"] = (
                                    datetime.now(timezone.utc).isoformat()
                                )
                                results.append(detail)
                            except Exception as e:
                                results.append({
                                    **basic,
                                    "search_keyword": keyword,
                                    "error": str(e),
                                    "scraped_at": (
                                        datetime.now(timezone.utc).isoformat()
                                    ),
                                })

                        next_btn = page.locator(
                            "button.artdeco-pagination__button--next:not([disabled])"
                        )
                        if next_btn.count() and page_num < max_pages:
                            try:
                                next_btn.first.click()
                                page.wait_for_timeout(3000)
                            except Exception:
                                break
                        else:
                            break
                except Exception as e:
                    results.append({
                        "error": str(e),
                        "search_keyword": keyword,
                    })

                page.close()
                ctx.close()
                all_results.extend(results)
        finally:
            browser.close()

    return all_results


def format_jobs_for_llm(jobs: list[dict], max_jobs: int = 25) -> str:
    """Format job results into a readable text block for the LLM."""
    if not jobs:
        return "No job results found."

    lines = [f"Found {len(jobs)} job(s):\n"]

    for i, job in enumerate(jobs):
        if i >= max_jobs:
            lines.append(
                f"\n... and {len(jobs) - max_jobs} more jobs truncated."
            )
            break

        if "error" in job and not job.get("title"):
            lines.append(
                f"  {i + 1}. ❌ **Error for '{job.get('search_keyword', '?')}'**: {job['error']}"
            )
            continue

        lines.append(f"  {i + 1}. **{job.get('title', '?')}**")
        lines.append(f"     Company: {job.get('company', '?')}")
        lines.append(f"     Location: {job.get('location', '?')}")

        posted = job.get("posted_time", "")
        applicants = job.get("applicants", "")
        meta = job.get("meta", "")
        extras = " | ".join(
            filter(None, [posted, applicants, meta])
        )
        if extras:
            lines.append(f"     {extras}")

        criteria = job.get("criteria")
        if criteria:
            lines.append(
                f"     Criteria: {' | '.join(criteria[:3])}"
            )

        desc = job.get("description", "")
        if desc:
            short = re.sub(r"\s+", " ", desc)[:300]
            lines.append(f"     Description: {short}...")

        job_url = job.get("job_url", "")
        if job_url:
            lines.append(f"     URL: {job_url}")

        lines.append("")

    return "\n".join(lines)
