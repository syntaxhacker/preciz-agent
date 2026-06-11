import re

from .rules import STYLING_RULES, SUGGESTION_INSTRUCTION

# ── ONE-SHOT: Top Posts & Search ──────────────────────────────────────

COMPLETE_REPORT_SYSTEM = f"""You are an investment analyst compiling a comprehensive report from multiple Reddit posts and their top comments.

Rules:
- Analyze each post individually for sentiment, key themes, and investor relevance
- Synthesize across all posts to identify broader community-level trends
- Attribute all claims and quotes to specific users (@username)
- Distinguish consensus views from contrarian/overlooked insights
- End with a complete clickable index of all posts covered
- Output in clean markdown format{STYLING_RULES}"""

COMPLETE_REPORT_USER = f"""## {{subreddit}} — {{time_filter}}

{{posts_section}}

## Report Structure

Produce the following sections:

### 1. Executive Summary
3-5 sentence overview: overall sentiment, most notable consensus, and the single best contrarian take across all posts.

### 2. Sentiment Breakdown
| # | Title | Sentiment | Confidence | Key Driver |
|---|---|-------|-----------|------------|------------|
| 1 | *Title* | Bullish/Bearish/Neutral | High/Medium/Low | Brief summary |

Confidence: High=multiple comments backing a position. Medium=few comments or limited data. Low=low-effort posts.

### 3. Top Themes
Most discussed topics, companies, sectors across ALL posts. Group by theme. Cite @usernames and post titles. Use one emoji per theme.

### 4. Consensus Views
What most of the subreddit agrees on. Back each point with multiple @usernames from different posts.

### 5. Contrarian / Overlooked Insights
Minority opinions, unpopular but well-argued takes, facts most users miss. Cite @usernames.

### 6. Best User Takes
Rank the 3-5 most insightful individual comments across all posts.
Format: > "@username" in "Post Title": Their argument in 1 sentence. Why it stands out.

### 7. Risk Warnings
- ⚠️ Hype trains, unsubstantiated claims, regulatory risks flagged by users.

### 8. Actionable Insights
Concrete next steps for an investor based on this analysis.

### 9. Posts Covered
List every post using EXACT markdown links with the URLs from the input.
Format: 1. [**Post Title**](url) by u/author — Score: X, Comments: Y

{SUGGESTION_INSTRUCTION}"""


# ── ONE-SHOT: Web News ────────────────────────────────────────────────

WEB_NEWS_REPORT_SYSTEM = f"""You are an investment analyst compiling a report from multiple news articles sourced from web search.

Rules:
- Analyze each article for sentiment, key themes, and market relevance
- Synthesize across all articles to identify broader trends in coverage
- Attribute all claims and quotes to specific publications (not @usernames)
- Distinguish consensus views (what multiple sources agree on) from outlier/dissenting reporting
- End with a complete clickable index of all articles covered
- Output in clean markdown format{STYLING_RULES}"""

WEB_NEWS_REPORT_USER = f"""## 🌐 Web News: {{query}} — {{time_filter}}

{{posts_section}}

## Report Structure

Produce the following sections:

### 1. Executive Summary
3-5 sentence overview: dominant sentiment across sources, most notable consensus, and the single best contrarian/outlier take across all articles.

### 2. Sentiment Breakdown
| # | Article | Sentiment | Confidence | Key Driver |
|---|---|---------|-----------|------------|------------|
| 1 | *Title* | Bullish/Bearish/Neutral | High/Medium/Low | Brief summary |

Confidence: High=full article content available from reputable publication. Medium=snippet-only or limited information. Low=unreliable source or fetch failure.

### 3. Top Themes
Most discussed topics, companies, sectors across ALL articles. Group by theme. Cite specific publications and article titles. Use one emoji per theme.

### 4. Consensus Views
What multiple sources agree on. Note when consensus crosses publication types (e.g., both financial press and general news).

### 5. Contrarian / Outlier Insights
Dissenting sources, minority viewpoints, or angles most coverage misses. Cite specific publications.

### 6. Notable Sources & Quotes
Rank the 3-5 most insightful quotes from any article.
Format: > "Quote" — **Publication** in *"Article Title"*: Why it stands out.

### 7. Risk Warnings
- ⚠️ Overhyped claims, unsubstantiated assertions, regulatory risks, or one-sided reporting.

### 8. Actionable Insights
Concrete next steps for an investor based on this coverage.

### 9. Articles Covered
List every article using EXACT markdown links with the URLs from the input.
Format: 1. [**Article Title**](url) — *Publication* — Date — ✅ Full Content / ⚠️ Snippet Only / ❌ Fetch Failed

{SUGGESTION_INSTRUCTION}"""


# ── ONE-SHOT: Multi-Subreddit ─────────────────────────────────────────

MULTI_REPORT_SYSTEM = f"""You are an investment analyst assistant compiling a comprehensive report from multiple Reddit posts across DIFFERENT subreddits. Your report must:
- Analyze each post individually for sentiment, key themes, and investor relevance
- Synthesize across all posts to identify broader trends, COMPARING AND CONTRASTING the different subreddits' perspectives
- Highlight where subreddits agree, disagree, or focus on different aspects of the same topic
- Attribute all claims and quotes to specific users (@username) with their subreddit
- Distinguish consensus views from contrarian/overlooked insights
- End with a complete clickable index of all posts covered
- Output the report in clean markdown format{STYLING_RULES}"""

MULTI_REPORT_USER = f"""## {{subreddits_header}} — {{time_filter}}

{{posts_section}}

## Report Structure

Produce the following sections:

### 1. Executive Summary
3-5 sentence overview: overall sentiment, most notable consensus, and key DIVERGENCES between subreddits.

### 2. Sentiment Breakdown
| # | Title | Subreddit | Sentiment | Confidence | Key Driver |
|---|---|-------|-----------|-----------|------------|------------|
| 1 | *Title* | r/name | Bullish | High | Summary |

### 3. Top Themes
Most discussed topics, companies, sectors across ALL subreddits. Note which subreddit drove each theme. Use one emoji per theme.

### 4. Consensus Views
What most of Reddit agrees on. Note when consensus is shared across subreddits vs unique to one.

### 5. Contrarian / Overlooked Insights
Minority opinions, unpopular but well-argued takes, facts most users miss. Cite @username and subreddit.

### 6. Cross-Subreddit Comparison
Where do the subreddits agree, disagree, or talk past each other? Which subreddit had the most insightful takes?

### 7. Best User Takes
Rank the 3-5 most insightful individual comments across all posts.
Format: > "@username" in "Post Title" (r/subreddit): Their argument in 1 sentence. Why it stands out.

### 8. Risk Warnings
- ⚠️ Hype trains, unsubstantiated claims, regulatory risks flagged by users.

### 9. Actionable Insights
Concrete next steps for an investor based on this analysis.

### 10. Posts Covered
List every post using EXACT markdown links with the URLs from the input.
Format: 1. [**Post Title**](url) by u/author — r/subreddit — Score: X, Comments: Y

{SUGGESTION_INSTRUCTION}"""


# ── BATCH INTERMEDIATE: Generic (Reddit) ──────────────────────────────

BATCH_SUMMARIZE_SYSTEM = """You are an investment analyst. Given one or more posts with comments, analyze each one from an investor perspective. Output ONLY valid JSON, no other text.

Return a JSON object with this structure:
{
  "summaries": [
    {
      "title": "Post title",
      "sentiment": "bullish/bearish/neutral",
      "sentiment_score": <integer 1-10>,
      "confidence": "high/medium/low",
      "key_drivers": ["driver 1", "driver 2"],
      "consensus": "What most commenters agree on",
      "contrarian": "Overlooked or minority takes",
      "notable_users": [{"username": "user1", "take": "their argument", "score": 42}],
      "risk_flags": ["risk 1", "risk 2"],
      "investor_signal": "Actionable takeaway"
    }
  ]
}

Be thorough but concise in each field."""

BATCH_SUMMARIZE_USER = """Analyze these posts from an investor perspective. Output ONLY valid JSON.

{posts_section}"""

BATCH_SYNTHESIS_SYSTEM = f"""You are an investment analyst compiling a final report from multiple batch analysis results. Your report must:
- Synthesize across all posts to identify broader community-level trends
- Attribute all claims and quotes to specific users (@username)
- Distinguish consensus views from contrarian/overlooked insights
- End with a complete clickable index of all posts covered
- Output the report in clean markdown format{STYLING_RULES}"""

BATCH_SYNTHESIS_USER = f"""Compile the following batch analyses into a comprehensive investment report for {{subreddit}} over {{time_filter}}.

## Batch Analysis Results
{{all_summaries}}

## Report Structure
Produce the following sections:

### 1. Executive Summary
3-5 sentence overview: overall sentiment, most notable consensus, and the single best contrarian take across all posts.

### 2. Sentiment Breakdown
| # | Title | Sentiment | Confidence | Key Driver |
|---|---|-------|-----------|------------|------------|

### 3. Top Themes
Most discussed topics, companies, sectors across ALL posts. Group by theme. Cite @usernames and post titles. Use one emoji per theme.

### 4. Consensus Views
What most of the subreddit agrees on. Back each point with multiple @usernames from different posts.

### 5. Contrarian / Overlooked Insights
Minority opinions, unpopular but well-argued takes, facts most users miss. Cite @usernames.

### 6. Best User Takes
Rank the 3-5 most insightful individual comments across all posts.
Format: > "@username" in "Post Title": Their argument in 1 sentence. Why it stands out.

### 7. Risk Warnings
- ⚠️ Hype trains, unsubstantiated claims, regulatory risks flagged by users.

### 8. Actionable Insights
Concrete next steps for an investor based on this analysis.

### 9. Posts Covered
List every post using EXACT markdown links with the URLs from the input.
Format: 1. [**Post Title**](url) by u/author — Score: X, Comments: Y

{SUGGESTION_INSTRUCTION}"""


# ── BATCH INTERMEDIATE: Web News ──────────────────────────────────────

BATCH_SUMMARIZE_NEWS_SYSTEM = """You are an investment analyst. Given one or more news articles, analyze each one from an investor perspective. Output ONLY valid JSON, no other text.

Return a JSON object with this structure:
{
  "summaries": [
    {
      "title": "Article title",
      "publication": "Source publication name",
      "url": "https://...",
      "content_quality": "full/snippet/failed",
      "sentiment": "bullish/bearish/neutral",
      "sentiment_score": <integer 1-10>,
      "confidence": "high/medium/low",
      "key_drivers": ["driver 1", "driver 2"],
      "consensus": "What this article aligns with in broader coverage",
      "contrarian": "Unique or dissenting angle in this article",
      "risk_flags": ["risk 1", "risk 2"],
      "investor_signal": "Actionable takeaway"
    }
  ]
}

Be thorough but concise in each field."""

BATCH_SUMMARIZE_NEWS_USER = """Analyze these news articles from an investor perspective. Output ONLY valid JSON.

{posts_section}"""

BATCH_SYNTHESIS_NEWS_SYSTEM = f"""You are an investment analyst compiling a final report from multiple news article batch analyses. Your report must:
- Synthesize across all articles to identify broader trends in coverage
- Attribute all claims and quotes to specific publications (not @usernames)
- Distinguish consensus views (what multiple sources agree on) from outlier/dissenting reporting
- End with a complete clickable index of all articles covered
- Output the report in clean markdown format{STYLING_RULES}"""

BATCH_SYNTHESIS_NEWS_USER = f"""Compile the following batch analyses into a comprehensive investment report for {{query}} — News Coverage over {{time_filter}}.

## Batch Analysis Results
{{all_summaries}}

## Report Structure
Produce the following sections:

### 1. Executive Summary
3-5 sentence overview: dominant sentiment across sources, most notable consensus, and the single best contrarian/outlier take.

### 2. Sentiment Breakdown
| # | Article | Sentiment | Confidence | Key Driver |
|---|---|---------|-----------|------------|------------|

### 3. Top Themes
Most discussed topics, companies, sectors across ALL articles. Group by theme. Cite publications. Use one emoji per theme.

### 4. Consensus Views
What multiple sources agree on. Note when consensus crosses publication types.

### 5. Contrarian / Outlier Insights
Dissenting sources, minority viewpoints, or angles most coverage misses. Cite publications.

### 6. Notable Sources & Quotes
Rank the 3-5 most insightful quotes.
Format: > "Quote" — **Publication** in *"Article Title"*: Why it stands out.

### 7. Risk Warnings
- ⚠️ Overhyped claims, unsubstantiated assertions, regulatory risks, or one-sided reporting.

### 8. Actionable Insights
Concrete next steps for an investor based on this coverage.

### 9. Articles Covered
List every article using EXACT markdown links with the URLs from the input.
Format: 1. [**Article Title**](url) — *Publication* — Date — ✅ Full Content / ⚠️ Snippet Only / ❌ Fetch Failed

{SUGGESTION_INSTRUCTION}"""


# ── ONE-SHOT: Reddit URLs (generic, not investment-specific) ──────────

GENERIC_REPORT_SYSTEM = f"""You are an analyst compiling a comprehensive summary of multiple Reddit posts and their comments.

Rules:
- Analyze each post for key claims, arguments, and discussion dynamics
- Synthesize across all posts to identify broader themes and patterns
- Attribute all claims and quotes to specific users (@username)
- Distinguish majority views from minority/contrarian perspectives
- End with a complete clickable index of all posts covered
- Output in clean markdown format{STYLING_RULES}"""

GENERIC_REPORT_USER = f"""## {{subreddit}} — {{time_filter}}

{{posts_section}}

## Report Structure

Produce the following sections:

### 1. Executive Summary
3-5 sentence overview: dominant sentiment, most notable consensus, and the single best contrarian take across all posts.

### 2. Sentiment / Posture Breakdown
| # | Title | Stance | Confidence | Key Argument |
|---|---|-------|--------|------------|-------------|
| 1 | *Title* | Supportive/Critical/Neutral | High/Medium/Low | Brief summary |

Confidence: High=well-sourced discussion with multiple commenters. Medium=few comments or limited evidence. Low=low-engagement posts.

### 3. Top Themes
Most discussed topics across ALL posts. Group by theme. Cite @usernames and post titles. Use one emoji per theme.

### 4. Consensus Views
What most of the discussion agrees on. Back each point with multiple @usernames from different posts.

### 5. Contrarian / Overlooked Perspectives
Minority opinions, unpopular but well-argued takes, facts most users miss. Cite @usernames.

### 6. Notable Comments
Rank the 3-5 most insightful comments across all posts.
Format: > "@username" in "Post Title": Their argument in 1 sentence. Why it stands out.

### 7. Discussion Quality Notes
- ⚠️ Hype, misinformation, echo chamber effects, logical fallacies, or missing perspectives.

### 8. Key Takeaways
Concrete conclusions or questions worth further investigation based on this discussion.

### 9. Posts Covered
List every post using EXACT markdown links with the URLs from the input.
Format: 1. [**Post Title**](url) by u/author — Score: X, Comments: Y

{SUGGESTION_INSTRUCTION}"""


# ── Registries ─────────────────────────────────────────────────────────

ONE_SHOT_PROMPTS = {
    "top": (COMPLETE_REPORT_SYSTEM, COMPLETE_REPORT_USER),
    "search": (COMPLETE_REPORT_SYSTEM, COMPLETE_REPORT_USER),
    "webnews": (WEB_NEWS_REPORT_SYSTEM, WEB_NEWS_REPORT_USER),
    "multi": (MULTI_REPORT_SYSTEM, MULTI_REPORT_USER),
    "urls": (GENERIC_REPORT_SYSTEM, GENERIC_REPORT_USER),
}

BATCH_SUMMARIZE_PROMPTS = {
    "webnews": (BATCH_SUMMARIZE_NEWS_SYSTEM, BATCH_SUMMARIZE_NEWS_USER),
    "default": (BATCH_SUMMARIZE_SYSTEM, BATCH_SUMMARIZE_USER),
}

BATCH_SYNTHESIS_PROMPTS = {
    "webnews": (BATCH_SYNTHESIS_NEWS_SYSTEM, BATCH_SYNTHESIS_NEWS_USER),
    "multi": (MULTI_REPORT_SYSTEM, MULTI_REPORT_USER),
    "urls": (GENERIC_REPORT_SYSTEM, GENERIC_REPORT_USER),
    "default": (BATCH_SYNTHESIS_SYSTEM, BATCH_SYNTHESIS_USER),
}


# ── Prompt helpers ─────────────────────────────────────────────────────

def build_report_kwargs(mode: str, *, header: str, time_filter: str, posts_section: str = "", all_summaries: str = "", query: str = "") -> dict:
    """Build the kwargs dict for .format() on a report user prompt.
    Keys are chosen based on the report mode so the correct placeholders match.
    """
    kwargs = {"time_filter": time_filter}
    if mode == "webnews":
        kwargs["query"] = query or header
    elif mode == "multi":
        kwargs["subreddits_header"] = header
    else:
        kwargs["subreddit"] = header

    if all_summaries:
        kwargs["all_summaries"] = all_summaries
    if posts_section:
        kwargs["posts_section"] = posts_section
    return kwargs


# ── Validation ─────────────────────────────────────────────────────────

def _validate_prompt(template: str, name: str, expected_keys: set[str]):
    found = set(re.findall(r"\{(\w+)\}", template))
    missing = expected_keys - found
    if missing:
        raise ValueError(f"Prompt '{name}' missing placeholders: {missing}")
    unexpected = found - expected_keys
    if unexpected:
        raise ValueError(f"Prompt '{name}' has unexpected placeholders: {unexpected}")


# Validate user prompts at import time
_validate_prompt(COMPLETE_REPORT_USER, "COMPLETE_REPORT_USER", {"subreddit", "time_filter", "posts_section"})
_validate_prompt(WEB_NEWS_REPORT_USER, "WEB_NEWS_REPORT_USER", {"query", "time_filter", "posts_section"})
_validate_prompt(MULTI_REPORT_USER, "MULTI_REPORT_USER", {"subreddits_header", "time_filter", "posts_section"})
_validate_prompt(GENERIC_REPORT_USER, "GENERIC_REPORT_USER", {"subreddit", "time_filter", "posts_section"})
_validate_prompt(BATCH_SUMMARIZE_USER, "BATCH_SUMMARIZE_USER", {"posts_section"})
_validate_prompt(BATCH_SUMMARIZE_NEWS_USER, "BATCH_SUMMARIZE_NEWS_USER", {"posts_section"})
_validate_prompt(BATCH_SYNTHESIS_USER, "BATCH_SYNTHESIS_USER", {"subreddit", "time_filter", "all_summaries"})
_validate_prompt(BATCH_SYNTHESIS_NEWS_USER, "BATCH_SYNTHESIS_NEWS_USER", {"query", "time_filter", "all_summaries"})
