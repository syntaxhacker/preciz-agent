#!/usr/bin/env python3
"""LinkedIn job scraper — CLI wrapper around fetcher/linkedin_jobs.py.

Usage:
    python scripts/linkedin_job_scraper.py                    # run all searches from config
    python scripts/linkedin_job_scraper.py --search ReactJS   # single search
    python scripts/linkedin_job_scraper.py --headless         # headless mode

Output: JSON files in output/jobs/YYYY-MM-DD_HH-MM-SS_<keyword>.json
"""

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from fetcher.linkedin_jobs import scrape_linkedin_jobs

CONFIG_PATH = Path(__file__).parent / "job_scraper_config.json"


def load_config():
    with open(CONFIG_PATH) as f:
        return json.load(f)


def ensure_output_dir(path):
    Path(path).mkdir(parents=True, exist_ok=True)


def save_results(results, keyword, output_dir):
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    safe_name = re.sub(r"[^a-zA-Z0-9]+", "_", keyword).strip("_")
    filename = f"{timestamp}_{safe_name}.json"
    path = Path(output_dir) / filename
    with open(path, "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"  Saved {len(results)} jobs \u2192 {path}")
    return path


def main():
    parser = argparse.ArgumentParser(description="LinkedIn Job Scraper")
    parser.add_argument("--search", "-s", help="Only run this search keyword")
    parser.add_argument("--headless", action="store_true", help="Run headless")
    args = parser.parse_args()

    config = load_config()
    output_dir = config["output_dir"]
    max_pages = config.get("max_pages", 3)
    searches = config["searches"]

    if args.search:
        searches = [
            s
            for s in searches
            if args.search.lower() in s["keyword"].lower()
        ]
        if not searches:
            print(f"No search matches '{args.search}'")
            sys.exit(1)

    ensure_output_dir(output_dir)
    print(f"Output dir: {output_dir}")
    print(
        f"Running {len(searches)} search(es): {[s['keyword'] for s in searches]}"
    )

    for s in searches:
        kw = s["keyword"]
        loc = s.get("location", "")
        print(f"\n{'='*60}")
        print(f"Search: {kw} ({loc})")
        print(f"{'='*60}")
        results = scrape_linkedin_jobs(
            kw, location=loc, max_pages=max_pages, headless=args.headless
        )
        if results:
            save_results(results, kw, output_dir)
        else:
            print("  No results found.")

    print(f"\nDone. All files in {output_dir}/")


if __name__ == "__main__":
    main()
