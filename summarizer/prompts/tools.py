TOOL_DEFINITIONS = [
    {
        "name": "reddit_top",
        "format": "`<tool=reddit_top>subreddit:time_filter:listing</tool>`",
        "examples": [
            "`<tool=reddit_top>wallstreetbets:7d:top</tool>`",
            "`<tool=reddit_top>IndianStreetBets:7d:new</tool>`",
        ],
        "rules": (
            "Fetch posts from a subreddit. Listing: top (default), new, hot, rising, controversial. "
            "time_filter: 1d, 7d, 30d, 1y, all (ignored for new/hot/rising)."
        ),
    },
    {
        "name": "reddit_search",
        "format": "`<tool=reddit_search>subreddit:query</tool>`",
        "examples": [
            "`<tool=reddit_search>wallstreetbets:GME due diligence</tool>`",
            "`<tool=reddit_search>:Rajesh Exports scam</tool>`",
        ],
        "rules": (
            "Search within a subreddit, or search ALL of Reddit (leave subreddit blank)."
        ),
    },
    {
        "name": "multi_reddit",
        "format": "`<tool=multi_reddit>sub1,sub2:time_filter:listing</tool>`",
        "examples": [
            "`<tool=multi_reddit>wallstreetbets,stocks,investing:7d:top</tool>`",
            "`<tool=multi_reddit>IndianStreetBets,stocksindia:7d:new</tool>`",
            "`<tool=multi_reddit>Tollywood,FuckTollywood:30d:top</tool>`",
        ],
        "rules": (
            "Fetch from multiple subreddits at once. Listing: top (default), new, hot, rising, controversial."
        ),
    },
    {
        "name": "reddit_urls",
        "format": "`<tool=reddit_urls>url1\\nurl2</tool>`",
        "examples": [
            "`<tool=reddit_urls>https://reddit.com/r/wallstreetbets/comments/abc123/post-title</tool>`",
        ],
        "rules": (
            "Fetch specific Reddit post URLs (one per line)."
        ),
    },
    {
        "name": "reddit_feed",
        "format": "`<tool=reddit_feed>listing:limit</tool>`",
        "examples": [
            "`<tool=reddit_feed>hot:15</tool>`",
            "`<tool=reddit_feed>new:25</tool>`",
        ],
        "rules": (
            "Fetch your personal Reddit home feed (posts from your subscribed subreddits). "
            "listing: hot (default), new, rising, top, controversial. limit: number of posts (default 15). "
            "Requires REDDIT_USERNAME and REDDIT_PASSWORD in .env."
        ),
    },
    {
        "name": "reddit_mark_read",
        "format": "`<tool=reddit_mark_read>post_id1 post_id2</tool>`",
        "examples": [
            "`<tool=reddit_mark_read>abc123 xyz789</tool>`",
        ],
        "rules": (
            "Hide (mark as read) Reddit posts by their post IDs. Space or comma separated. "
            "Use after summarizing a user's feed to mark processed posts as read. "
            "Requires REDDIT_USERNAME and REDDIT_PASSWORD in .env."
        ),
    },
    {
        "name": "web_search",
        "format": "`<tool=web_search>search query</tool>`",
        "examples": [
            "`<tool=web_search>Nifty 50 levels June 2026</tool>`",
        ],
        "rules": (
            "Search the web for news, articles, data."
        ),
    },
    {
        "name": "fetch_article",
        "format": "`<tool=fetch_article>https://example.com/article</tool>`",
        "examples": [
            "`<tool=fetch_article>https://reuters.com/article/12345</tool>`",
        ],
        "rules": (
            "Extract full article content from a single URL. Use after web_search when you need the full text."
        ),
    },
    {
        "name": "fetch_articles",
        "format": "`<tool=fetch_articles>url1\\nurl2\\nurl3</tool>`",
        "examples": [
            "`<tool=fetch_articles>https://reuters.com/article/abc\\nhttps://cnbc.com/article/xyz</tool>`",
        ],
        "rules": (
            "Extract full article content from MULTIPLE URLs in parallel (newline-separated). "
            "Faster than calling fetch_article repeatedly. Use when the user asks about multiple articles or you need to fetch several sources at once."
        ),
    },
    {
        "name": "generate_report",
        "format": "`<tool=generate_report>{\"mode\":\"...\",...}</tool>`",
        "examples": [
            "`<tool=generate_report>{\"mode\":\"top\",\"subreddit\":\"wallstreetbets\",\"time_filter\":\"7d\",\"limit\":10}</tool>`",
            "`<tool=generate_report>{\"mode\":\"multi\",\"subreddit\":\"IndianStreetBets,stocksindia\",\"time_filter\":\"7d\",\"listing\":\"new\",\"limit\":5}</tool>`",
            "`<tool=generate_report>{\"mode\":\"webnews\",\"query\":\"RBI policy June 2026\",\"limit\":10}</tool>`",
            "`<tool=generate_report>{\"mode\":\"urls\",\"urls\":[\"https://reddit.com/r/x/comments/abc/post1\",\"https://reddit.com/r/x/comments/def/post2\"]}</tool>`",
        ],
        "rules": (
            "Generate a structured 9-section investment report. Modes: top, search, webnews, urls, multi. "
            "Optional field \"listing\": \"top\" (default), \"new\", \"hot\", \"rising\", \"controversial\". "
            "Works with \"top\" and \"multi\" modes. "
            "Use when user asks for a \"full report\", \"detailed analysis\", or \"structured breakdown\"."
        ),
    },
    {
        "name": "fact_check",
        "format": "`<tool=fact_check>claim to verify</tool>`",
        "examples": [
            "`<tool=fact_check>FII selling accelerated in May 2026</tool>`",
        ],
        "rules": (
            "Verify a claim against web sources. Returns CONFIRMED/PARTIALLY_CONFIRMED/CONTRADICTED/INCONCLUSIVE."
        ),
    },
    {
        "name": "linkedin_jobs",
        "format": "`<tool=linkedin_jobs>keyword1, keyword2</tool>`",
        "examples": [
            "`<tool=linkedin_jobs>ReactJS</tool>`",
            "`<tool=linkedin_jobs>Frontend Developer, Technical Lead</tool>`",
            "`<tool=linkedin_jobs>ReactJS, Frontend Developer, Technical Lead</tool>`",
        ],
        "rules": (
            "Scrape LinkedIn job listings for one or more search keywords. "
            "Separate multiple keywords with commas. "
            "Returns up to 25 jobs per keyword with title, company, location, "
            "posted time, applicant count, description snippet, and URL. "
            "CRITICAL: Only call this tool when the user explicitly provides "
            "search keywords or a role to look up. If the user just asks "
            "\"can you use LinkedIn?\" or similar vague questions without "
            "specifying what to search, DO NOT call the tool. Instead, ask "
            "them what role or keywords they'd like you to search for."
        ),
    },
    {
        "name": "leetcode_discuss",
        "format": "`<tool=leetcode_discuss>category</tool>`",
        "examples": [
            "`<tool=leetcode_discuss></tool>`",
            "`<tool=leetcode_discuss>interview-question</tool>`",
            "`<tool=leetcode_discuss>general-discussion</tool>`",
            "`<tool=leetcode_discuss>career</tool>`",
        ],
        "rules": (
            "Scrape recent posts from LeetCode Discuss. "
            "Leave category empty for the main feed, or specify one of: "
            "interview-question, general-discussion, career, competitive-programming. "
            "Returns up to 20 posts with title, tags, votes, comments, author, "
            "and full post content. Use this when the user asks about LeetCode "
            "discussions, coding interview questions, or DSA topics."
        ),
    },
    {
        "name": "bash",
        "format": "`<tool=bash>date/time command</tool>`",
        "examples": [
            "`<tool=bash>date</tool>`",
            "`<tool=bash>date -d \"2026-06-07\" +%A</tool>`",
            "`<tool=bash>cal 2026 6</tool>`",
        ],
        "rules": (
            "Execute a date/time command. Only date, cal, uptime, timedatectl, hwclock are allowed."
        ),
    },
    {
        "name": "indmoney_portfolio",
        "format": "`<tool=indmoney_portfolio>portfolio</tool>`",
        "examples": [
            "`<tool=indmoney_portfolio>portfolio</tool>`",
        ],
        "rules": (
            "Fetch your INDmoney portfolio: user profile, available funds, demat holdings, and open positions."
        ),
    },
    {
        "name": "indmoney_holdings",
        "format": "`<tool=indmoney_holdings>holdings</tool>`",
        "examples": [
            "`<tool=indmoney_holdings>holdings</tool>`",
        ],
        "rules": (
            "Fetch your demat holdings from INDmoney."
        ),
    },
    {
        "name": "indmoney_price",
        "format": "`<tool=indmoney_price>SYMBOL</tool>`",
        "examples": [
            "`<tool=indmoney_price>RELIANCE</tool>`",
            "`<tool=indmoney_price>TATAMOTORS</tool>`",
        ],
        "rules": (
            "Get the last traded price (LTP) for a stock from INDmoney."
        ),
    },
    {
        "name": "indmoney_quote",
        "format": "`<tool=indmoney_quote>SYMBOL</tool>`",
        "examples": [
            "`<tool=indmoney_quote>RELIANCE</tool>`",
            "`<tool=indmoney_quote>HDFCBANK</tool>`",
        ],
        "rules": (
            "Get the full quote (OHLCV, market depth, 52-week high/low) for a stock from INDmoney."
        ),
    },
    {
        "name": "upstox_price",
        "format": "`<tool=upstox_price>SYMBOL</tool>`",
        "examples": [
            "`<tool=upstox_price>RELIANCE</tool>`",
            "`<tool=upstox_price>TATAMOTORS</tool>`",
        ],
        "rules": (
            "Get the current price for a stock from Upstox. Use when user asks for latest price."
        ),
    },
    {
        "name": "upstox_quote",
        "format": "`<tool=upstox_quote>SYMBOL</tool>`",
        "examples": [
            "`<tool=upstox_quote>RELIANCE</tool>`",
            "`<tool=upstox_quote>HDFCBANK</tool>`",
        ],
        "rules": (
            "Get the full OHLCV quote (open, high, low, close, volume) for a stock from Upstox."
        ),
    },
    {
        "name": "upstox_funds",
        "format": "`<tool=upstox_funds>funds</tool>`",
        "examples": [
            "`<tool=upstox_funds>funds</tool>`",
        ],
        "rules": (
            "Fetch your Upstox available funds and margin details."
        ),
    },
    {
        "name": "upstox_positions",
        "format": "`<tool=upstox_positions>positions</tool>`",
        "examples": [
            "`<tool=upstox_positions>positions</tool>`",
        ],
        "rules": (
            "Fetch your Upstox open positions with quantity and P&L."
        ),
    },
    {
        "name": "upstox_intraday",
        "format": "`<tool=upstox_intraday>SYMBOL:INTERVAL</tool>`",
        "examples": [
            "`<tool=upstox_intraday>RELIANCE:5</tool>`",
            "`<tool=upstox_intraday>HDFCBANK:15</tool>`",
        ],
        "rules": (
            "Fetch recent intraday candle data for a stock from Upstox. INTERVAL in minutes (1, 3, 5, 10, 15, 30, 60)."
        ),
    },
    {
        "name": "upstox_option_chain",
        "format": "`<tool=upstox_option_chain>SYMBOL</tool>`",
        "examples": [
            "`<tool=upstox_option_chain>HINDZINC</tool>`",
            "`<tool=upstox_option_chain>RELIANCE:2026-06-30</tool>`",
        ],
        "rules": (
            "Fetch the full option chain (call/put LTP, OI, volume, IV, Greeks) for a stock from Upstox. "
            "Uses nearest expiry by default."
        ),
    },
    {
        "name": "upstox_historical",
        "format": "`<tool=upstox_historical>SYMBOL:INTERVAL</tool>`",
        "examples": [
            "`<tool=upstox_historical>RELIANCE:day</tool>`",
        ],
        "rules": (
            "Fetch historical OHLC price data for a stock from Upstox. INTERVAL: day, week, month. "
            "Defaults to current month if no dates given."
        ),
    },
]


def build_tool_section() -> str:
    """Build the ## Available Tools section for the agent system prompt."""
    lines = [
        "## Available Tools",
        "When you need live data, output EXACTLY one tool tag and nothing else:",
        "",
    ]
    for tool in TOOL_DEFINITIONS:
        lines.append(tool["format"])
        if tool.get("rules"):
            lines.append(f"  - {tool['rules']}")
        for ex in tool.get("examples", []):
            lines.append(f"  - Example: {ex}")
        lines.append("")
    return "\n".join(lines)
