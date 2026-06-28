#!/usr/bin/env python3
"""Set up a daily LeetCode Discuss summarization routine.

Creates a routine via the API that runs daily (1440 min interval) and
summarizes ALL new posts from LeetCode Discuss, extracting key takeaways,
patterns, and actionable suggestions.

Usage:
  python scripts/setup_leetcode_routine.py
  python scripts/setup_leetcode_routine.py --url http://localhost:8000
  python scripts/setup_leetcode_routine.py --username admin --password admin
"""

import argparse
import requests

BASE = "http://localhost:8000"
DAILY_INTERVAL = 1440

ROUTINE_NAME = "LeetCode Daily Digest"
ROUTINE_PROMPT = """You are a LeetCode discussion analyst. Your job is to:

1. Use the `leetcode_discuss` tool to fetch ALL recent posts from LeetCode Discuss (main feed).
2. Do NOT leave anything out — read every single post returned.
3. For each post, read the full content carefully.
4. Organize everything into a structured daily digest with these sections:

## 📋 Post Summaries
Summarize EVERY post concisely — title, tags, votes, comments, and the core question or discussion point.

## 🔑 Key Takeaways
What are the most important insights, solutions, patterns, or gotchas mentioned across all posts? Extract concrete advice.

## 🧠 Coding Patterns & Techniques
Highlight any specific algorithms, data structures, or coding techniques discussed. Include code snippets if present.

## ⚠️ Common Mistakes / Pitfalls
What common errors or misunderstandings are people discussing? What should learners watch out for?

## 💡 Actionable Suggestions
Actionable advice for the reader:
- Problems to practice based on today's discussions
- Company-specific interview tips mentioned
- Study strategies or resources recommended
- Time complexity insights shared

## 📊 Discussion Trends
What topics are trending? Which companies are being discussed most? Any patterns in what people are struggling with?

Be thorough. Cover everything. Format the output as clean markdown."""


def main():
    p = argparse.ArgumentParser(description="Set up LeetCode Discuss daily digest routine")
    p.add_argument("--url", default=BASE, help="API base URL")
    p.add_argument("--username", default="admin", help="Login username")
    p.add_argument("--password", default="admin", help="Login password")
    args = p.parse_args()

    print(f"Authenticating to {args.url}...")
    resp = requests.post(
        f"{args.url}/api/login",
        json={"username": args.username, "password": args.password},
    )
    if resp.status_code != 200:
        resp = requests.post(
            f"{args.url}/api/register",
            json={"username": args.username, "password": args.password},
        )
    if resp.status_code != 200:
        print(f"Auth failed: {resp.text[:200]}")
        return 1

    token = resp.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    print(f"Creating routine '{ROUTINE_NAME}' (interval: {DAILY_INTERVAL} min = daily)...")
    resp = requests.post(
        f"{args.url}/api/routines",
        headers=headers,
        json={
            "name": ROUTINE_NAME,
            "prompt": ROUTINE_PROMPT,
            "interval_minutes": DAILY_INTERVAL,
        },
    )

    if resp.status_code == 200:
        data = resp.json()
        print(f"  ✅ Routine created!")
        print(f"     ID: {data['id']}")
        print(f"     Name: {data['name']}")
        print(f"     Interval: {data['interval_minutes']} min (daily)")
        print(f"     Next run: {data['next_run']}")
        print()
        print("To trigger an immediate run:")
        print(f"  curl -X POST {args.url}/api/routines/{data['id']}/run \\")
        print(f"    -H 'Authorization: Bearer {token}' \\")
        print(f"    -H 'Content-Type: application/json' \\")
        print(f"    -d '{{\"model\": \"openrouter/owl-alpha\"}}'")
    else:
        print(f"  ❌ Failed: {resp.text[:300]}")
        return 1

    return 0


if __name__ == "__main__":
    exit(main())
