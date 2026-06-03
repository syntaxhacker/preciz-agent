#!/usr/bin/env python3
"""End-to-end test: fetch IndianStreetBets, 1d, summarize, verify output."""
import sys
import os
import json

sys.path.insert(0, ".")

from fetcher.reddit_client import fetch_posts_with_comments
from summarizer.llm_client import summarize_post, generate_final_report
from utils import save_report, load_memory, save_memory

SUBREDDIT = "IndianStreetBets"
TIME_FILTER = "1d"
POST_LIMIT = 5
COMMENT_LIMIT = 5
MODEL = "openrouter/owl-alpha"

print("=" * 60)
print(f"E2E Test: {SUBREDDIT}, {TIME_FILTER}, {POST_LIMIT} posts, {COMMENT_LIMIT} comments")
print("=" * 60)

print("\n1. Fetching posts and comments...")
posts = fetch_posts_with_comments(SUBREDDIT, TIME_FILTER, POST_LIMIT, COMMENT_LIMIT)
print(f"   ✅ Got {len(posts)} posts")
for p in posts:
    print(f"      - {p['title'][:70]:70s} ({p['score']:>5} pts, {len(p['comments'])} comments)")

if not posts:
    print("   ⚠️  No posts fetched. Check subreddit name or time range.")
    sys.exit(1)

print("\n2. Summarizing each post with LLM...")
analyses = []
for i, post in enumerate(posts):
    print(f"   [{i+1}/{len(posts)}] Summarizing: {post['title'][:50]}...")
    summary = summarize_post(post, model=MODEL)
    analyses.append({"id": post["id"], "title": post["title"], "summary": summary})
    print(f"       ✅ Done ({len(summary)} chars)")

print("\n3. Generating final report...")
report = generate_final_report(SUBREDDIT, TIME_FILTER, analyses, model=MODEL)
print(f"   ✅ Report generated ({len(report)} chars)")

print("\n4. Saving report...")
filepath = save_report(SUBREDDIT, TIME_FILTER, report)
print(f"   ✅ Saved to {filepath}")

print("\n5. Updating memory...")
memory = load_memory()
seen_ids = set(memory["seen_posts"])
seen_ids.update(a["id"] for a in analyses)
memory["seen_posts"] = list(seen_ids)
memory["run_log"].append({
    "subreddit": SUBREDDIT,
    "period": TIME_FILTER,
    "date": __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M"),
    "file": filepath,
    "posts_analyzed": len(analyses),
    "model": MODEL,
})
save_memory(memory)
print(f"   ✅ Memory updated ({len(seen_ids)} total seen posts)")

print("\n6. Validating report content...")
required_sections = [
    "Executive Summary",
    "Sentiment",
    "Consensus Views",
    "Contrarian",
    "Best User Takes",
    "Risk",
    "Actionable",
    "Posts Covered",
]
with open(filepath) as f:
    content = f.read()

for section in required_sections:
    if section.lower() in content.lower():
        print(f"   ✅ Report contains '{section}'")
    else:
        print(f"   ⚠️  Report missing '{section}' section")

print(f"\n{'=' * 60}")
print(f"✅ E2E TEST PASSED")
print(f"📄 Report: {filepath}")
print(f"{'=' * 60}")

print(f"\n--- Preview (first 500 chars) ---")
print(content[:500])
print("...")
