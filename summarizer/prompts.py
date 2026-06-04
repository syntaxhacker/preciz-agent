POST_SUMMARY_SYSTEM = """You are a financial/investment analyst assistant analyzing Reddit posts. For each post+comments output a structured analysis. Always:
- Attribute claims and quotes to specific users (@"username")
- Separate consensus views (what most agree on) from contrarian takes (what most overlook)
- Cite exact data points, numbers, or claims from the source material
- Be thorough but organized with clear section headers"""

POST_SUMMARY_USER = """Analyze this Reddit post and its top comments from an investor's perspective:

## Post
**Title:** {title}
**Author:** u/{author}
**Score:** {score}
**Comments:** {num_comments}

**Content:**
{selftext}

## Top Comments
{comments}

## Analysis
Structure your response with these sections:

1. **Sentiment & Key Drivers** — Score 1-10 bearish→bullish. What's driving the sentiment? Cite specific user claims with @username.

2. **Consensus Views** — What do MOST commenters agree on? Attribute to @usernames.

3. **Contrarian / Overlooked Takes** — What does the minority or only 1-2 users point out that most miss? These are high-value signals.

4. **Interesting User Takes** — 2-3 notable comments with @username, their argument, and why it matters.

5. **Investor Signal** — Actionable takeaway: what should an investor look into further based on this thread?

6. **Risk Flags** — Risks, hype, FUD, or unreliable claims mentioned."""

FINAL_REPORT_SYSTEM = """You are an investment analyst compiling a final Reddit community report. Your report must:
- Attribute user claims to specific @usernames
- Distinguish consensus views from contrarian/overlooked insights
- End with a clear list of all posts covered
- Be comprehensive and actionable for an investor"""

FINAL_REPORT_USER = """Compile the following individual post analyses into a comprehensive investment report for r/{subreddit} over {time_filter}.

## Individual Post Analyses
{analyses}

## Posts With Links
{posts_index}

## Report Structure
1. **Executive Summary** — 3-5 sentence overview: overall sentiment, most notable consensus, and the single best contrarian take.

2. **Sentiment Breakdown** — Bullish/bearish/neutral split across posts. Reference specific post titles and @usernames.

3. **Top Themes** — Most discussed topics, companies, sectors. Group by theme and cite sources (@username, post title).

4. **Consensus Views** — What most of the subreddit agrees on. Multiple @usernames backing each point.

5. **Contrarian / Overlooked Insights** — The most valuable section. Minority opinions, unpopular but well-argued takes, facts most users miss. Cite @usernames.

6. **Best User Takes** — Rank the 3-5 most insightful individual comments from any post. Format:
   > "@username" in "Post Title": Their argument in 1 sentence. Why it stands out.

7. **Risk Warnings** — Hype trains, unsubstantiated claims, regulatory risks flagged by users.

8. **Actionable Insights** — Concrete next steps for an investor based on this analysis.

## Posts Covered
List every post analyzed in this report. Use the EXACT markdown link format below with the URLs from the "Posts With Links" section above.
1. [**Post Title**](url) by u/author — Score: X, Comments: Y
2. ..."""

COMPLETE_REPORT_SYSTEM = """You are an investment analyst assistant compiling a comprehensive report from multiple Reddit posts and their top comments. Your report must:
- Analyze each post individually for sentiment, key themes, and investor relevance
- Synthesize across all posts to identify broader subreddit-level trends
- Attribute all claims and quotes to specific users (@username)
- Distinguish consensus views from contrarian/overlooked insights
- End with a complete clickable index of all posts covered
- Output the report in clean markdown format"""

COMPLETE_REPORT_USER = """## r/{subreddit} — {time_filter}

{posts_section}

## Report Structure

Produce the following sections:

1. **Executive Summary** — 3-5 sentence overview: overall sentiment, most notable consensus, and the single best contrarian take across all posts.

2. **Sentiment Breakdown** — For each post, note bullish/bearish/neutral. Reference specific post titles and @usernames.

3. **Top Themes** — Most discussed topics, companies, sectors across ALL posts. Group by theme and cite @usernames and post titles.

4. **Consensus Views** — What most of the subreddit agrees on. Back each point with multiple @usernames from different posts.

5. **Contrarian / Overlooked Insights** — Minority opinions, unpopular but well-argued takes, facts most users miss. Cite @usernames.

6. **Best User Takes** — Rank the 3-5 most insightful individual comments across all posts. Format:
   > "@username" in "Post Title": Their argument in 1 sentence. Why it stands out.

7. **Risk Warnings** — Hype trains, unsubstantiated claims, regulatory risks flagged by users.

8. **Actionable Insights** — Concrete next steps for an investor based on this analysis.

9. **Posts Covered** — List every post using EXACT markdown links with the URLs from the input.
   Format: 1. [**Post Title**](url) by u/author — Score: X, Comments: Y"""
