# Agents — Reddit Investor Summary

## Pipeline Architecture

```
User Input (Streamlit UI)
       │
       ▼
┌─────────────────────────────────────────────┐
│ Agent 1: Reddit Fetcher                     │
│   - Fetch top N posts from subreddit        │
│   - Parallel: fetch top K comments per post │
│     (ThreadPoolExecutor, 5 workers)         │
└────────────────┬────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────┐
│ Agent 2: Post Summarizer (× N in parallel)  │
│   - Each post + its top comments → LLM      │
│   - OpenRouter (free model by default)      │
│   - Investor lens: sentiment, risks, alpha  │
│   - ThreadPoolExecutor, 5 workers           │
└────────────────┬────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────┐
│ Agent 3: Report Synthesizer                 │
│   - All individual summaries → final report │
│   - Detailed markdown: exec summary → risks │
│   - Saved to output/  +  memory.json update │
└─────────────────────────────────────────────┘
```

## Agent Details

### Agent 1 — Reddit Fetcher
- **Input**: `subreddit_name`, `time_filter`, `post_limit`, `comment_limit`
- **Tool**: PRAW (Reddit API, read-only OAuth)
- **Parallelism**: Fetches comments for all posts concurrently (5 threads)
- **Output**: `List[Post]` — each with `id, title, selftext, score, comments[]`

### Agent 2 — Post Summarizer
- **Input**: Single `Post` object with comments
- **Tool**: OpenRouter API (OpenAI SDK, `POST /api/v1/chat/completions`)
- **Model**: Configurable, default `cognitivecomputations/dolphin-mixtral-8x7b`
- **Prompt**: Investor-focused — sentiment, themes, risks, opportunities
- **Parallelism**: N agents run concurrently (5 threads)
- **Output**: `List[Analysis]` — each with `post_title, summary_text`

### Agent 3 — Report Synthesizer
- **Input**: All individual analyses
- **Tool**: OpenRouter API (same client)
- **Prompt**: Merge individual analyses into single structured report
- **Output**: Markdown file → `output/{subreddit}_{timerange}_{date}.md`

## Memory (`memory.json`)
- Tracks `seen_posts` (post IDs) to avoid re-summarizing across runs
- Logs all runs in `run_log` for history view
- Managed by Agent 3 after successful report generation

## Config
| Variable | Source |
|----------|--------|
| Reddit OAuth creds | `.env` → `praw.Reddit()` |
| OpenRouter key | `.env` → `OpenAI(base_url=openrouter)` |
| Model | `.env` or UI override |
