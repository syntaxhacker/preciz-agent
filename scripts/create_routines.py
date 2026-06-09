#!/usr/bin/env python3
"""Create Indian subreddit routines via the Preciz API."""
import json, sys, urllib.request, urllib.error
from datetime import datetime, timezone

API = "http://localhost:8000/api/routines"

rotuines = [
    # ── Daily (1d = 1440 min) ────────────────────────────────────────────
    {
        "name": "India Today",
        "interval_minutes": 1440,
        "prompt": """Research today's top discussions across Indian national subreddits: r/india, r/indiasocial, r/AskIndia, r/IndiaNostalgia, r/IndiaTrending, r/IncredibleIndia, r/IndianHistory, r/AajMaineJana, r/ZyadaKuchNai. Use multi_reddit to fetch the top posts from the last 24 hours across these communities. Search the web for any notable national news. Provide a concise daily summary covering key discussions, trends, and notable stories. Include the top 3-5 most impactful stories or discussions with context."""
    },
    {
        "name": "Politics Today",
        "interval_minutes": 1440,
        "prompt": """Research today's political discussions across Indian political subreddits: r/IndiaSpeaks, r/unitedstatesofindia, r/indianews, r/indiadiscussion, r/CriticalThinkingIndia. Use multi_reddit to fetch the top posts from the last 24 hours. Search the web for any major political news. Summarize the key political narratives, debates, and news stories. Highlight consensus views and major disagreements. Include the top 3-5 takeaways."""
    },
    {
        "name": "Finance Today",
        "interval_minutes": 1440,
        "prompt": """Research today's top discussions across Indian finance subreddits: r/IndianStockMarket, r/IndiaInvestments, r/personalfinanceindia, r/IndianStreetBets, r/StockMarketIndia, r/IndiaTax, r/mutualfunds, r/FIREIndia, r/CreditCardsIndia, r/IndianStocks. Use multi_reddit to fetch the top posts from the last 24 hours. Search the web for market news and trends. Summarize the key market sentiment, stock discussions, personal finance advice, and notable market movements. Include the top 5 most actionable insights."""
    },
    {
        "name": "Tech Today",
        "interval_minutes": 1440,
        "prompt": """Research today's tech discussions across Indian tech subreddits: r/IndiaTech, r/IndianGaming, r/GadgetsIndia, r/developersIndia, r/Indiangamers. Use multi_reddit to fetch the top posts from the last 24 hours. Search the web for tech news relevant to India. Summarize key discussions around gadgets, software, gaming, developer topics, and tech industry news."""
    },
    {
        "name": "Sports Today",
        "interval_minutes": 1440,
        "prompt": """Research today's sports discussions across Indian sports subreddits: r/IndiaCricket, r/ipl, r/indiansports, r/IndianFootball, r/chessindia. Use multi_reddit to fetch the top posts from the last 24 hours. Search the web for sports news. Summarize key match discussions, tournament updates, player performances, and fan sentiment."""
    },
    {
        "name": "Entertainment Today",
        "interval_minutes": 1440,
        "prompt": """Research today's entertainment discussions across Indian entertainment subreddits: r/bollywood, r/BollywoodMusic, r/IndianOTTbestof, r/MalayalamMovies, r/kollywood, r/tollywood, r/IndianHipHopHeads, r/IndianCinema, r/sharktankindia. Use multi_reddit to fetch the top posts from the last 24 hours. Search the web for entertainment news. Summarize trending discussions, new releases, OTT recommendations, and industry buzz."""
    },
    {
        "name": "City Pulse",
        "interval_minutes": 1440,
        "prompt": """Research today's discussions across Indian city subreddits: r/delhi, r/bangalore, r/mumbai, r/chennai, r/hyderabad, r/pune, r/kolkata. Use multi_reddit to fetch the top posts from the last 24 hours. Summarize key city-specific discussions, civic issues, local events, and notable stories from each metro."""
    },
    {
        "name": "Career Corner",
        "interval_minutes": 1440,
        "prompt": """Research today's career and academic discussions across Indian career subreddits: r/developersIndia, r/StartUpIndia, r/IndiaCareers, r/IndianWorkplace, r/IndiaBusiness, r/smallbusinessindia, r/CATpreparation, r/UPSC, r/JEENEETards. Use multi_reddit to fetch the top posts from the last 24 hours. Search the web for job market news. Summarize key career advice, exam prep discussions, startup stories, and workplace trends."""
    },
    # ── Weekly (5d = 7200 min) ───────────────────────────────────────────
    {
        "name": "India Weekly Digest",
        "interval_minutes": 7200,
        "prompt": """This is a 5-day weekly digest. Research the most important discussions from the past week across all major Indian subreddit categories. Use reddit_top with time_filter 7d for: r/india (national), r/IndianStockMarket (finance), r/IndiaTech (tech), r/IndiaCricket (sports), r/bollywood (entertainment), r/IndiaSpeaks (politics), r/delhi (cities). Use multi_reddit to batch them where possible. Search the web for the week's biggest India news. Compile a comprehensive weekly digest with the top 10 most important stories, discussions, and trends. Group by category (National, Finance, Tech, Sports, Entertainment, Politics, Lifestyle)."""
    },
    {
        "name": "Thinkers Weekly",
        "interval_minutes": 7200,
        "prompt": """This is a 5-day deep dive digest. Research the most thoughtful discussions from the past week across intellectual Indian subreddits: r/CriticalThinkingIndia, r/IndianHistory, r/ISRO, r/Indian_Academia, r/Indianbooks, r/StartUpIndia, r/IndiaCoffee. Use reddit_top with time_filter 7d for each subreddit. Search the web for relevant deep-dive articles. Summarize the most interesting debates, historical analyses, academic discussions, space updates, startup insights, and book recommendations. Focus on depth over breadth — the goal is to capture truly insightful content."""
    },
]


def post(obj):
    data = json.dumps(obj).encode()
    req = urllib.request.Request(API, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        print(f"  ERROR {e.code}: {e.read().decode()[:200]}")
        return None


def main():
    print(f"Creating {len(rotuines)} routines...\n")
    for r in rotuines:
        result = post(r)
        if result:
            print(f"  ✓ {r['name']} (id={result.get('id','?')})")
        else:
            print(f"  ✗ {r['name']} — FAILED")

    print(f"\nDone. {len(rotuines)} routines created.")


if __name__ == "__main__":
    main()
