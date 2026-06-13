#!/usr/bin/env python3
"""Create LinkedIn job scraper routines via the Preciz API.

Usage:
    python scripts/create_job_scraper_routine.py              # create all routines
    python scripts/create_job_scraper_routine.py --api URL    # custom API URL
"""
import argparse
import json
import urllib.request
import urllib.error

ROUTINES = [
    {
        "name": "LinkedIn Jobs — Daily Digest",
        "interval_minutes": 1440,
        "prompt": (
            "Scrape LinkedIn jobs for the following keywords in India: "
            "ReactJS, Technical Lead, Frontend Developer. "
            "For each keyword, get the top job listings with title, company, location, "
            "posted time, applicant count, and a brief description. "
            "Format the results as a clean daily digest grouped by keyword. "
            "Highlight the most notable opportunities including company reputation, "
            "salary indicators (if mentioned), remote/work-from-home options, "
            "and Easy Apply listings."
        ),
    },
    {
        "name": "LinkedIn Jobs — Weekly Digest",
        "interval_minutes": 10080,
        "prompt": (
            "This is a 7-day weekly digest. "
            "Scrape LinkedIn jobs for the following keywords in India: "
            "ReactJS, Technical Lead, Frontend Developer. "
            "For each keyword, get the top job listings with title, company, location, "
            "posted time, applicant count, and brief description. "
            "Compile a weekly report covering: "
            "1) New job trends in each category "
            "2) Companies that are hiring the most "
            "3) Remote vs on-site opportunities "
            "4) Salary ranges where mentioned "
            "5) Easy Apply listings "
            "6) Top recommendations based on company quality and role fit."
        ),
    },
]


def post(obj, api_url):
    data = json.dumps(obj).encode()
    req = urllib.request.Request(
        api_url, data=data, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        print(f"  ERROR {e.code}: {e.read().decode()[:200]}")
        return None


def main():
    parser = argparse.ArgumentParser(
        description="Create LinkedIn job scraper routines"
    )
    parser.add_argument(
        "--api",
        default="http://localhost:8000",
        help="API base URL (default: http://localhost:8000)",
    )
    args = parser.parse_args()

    api_url = args.api.rstrip("/") + "/api/routines"

    print(f"Creating {len(ROUTINES)} job scraper routines...\n")
    for r in ROUTINES:
        result = post(r, api_url)
        if result:
            print(f"  \u2713 {r['name']} (id={result.get('id', '?')})")
        else:
            print(f"  \u2717 {r['name']} \u2014 FAILED")

    print(f"\nDone. {len(ROUTINES)} routines created.")
    print("\nNext steps:")
    print(f"  1. Ensure the backend is running ({args.api})")
    print("  2. Routines will run automatically based on their interval")
    print("  3. View results in the frontend Routines panel")


if __name__ == "__main__":
    main()
