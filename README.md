# Preciz

AI-powered investment research agent. Chat with an agent that searches Reddit, the web, and fetches articles to analyze stocks, crypto, and market sentiment.

## Features

- **Chat Interface** — Vercel AI SDK (`useChat`) with real-time SSE streaming
- **Reddit Search** — Fetch top posts, search subreddits, scan multiple subreddits at once
- **Web Search** — Searches news via SearXNG, auto-fetches full article content
- **Sentiment Analysis** — Structured sentiment breakdowns with confidence scoring
- **Fact Check** — Verify claims against web sources
- **Reports** — Generate comprehensive investment reports with executive summary, sentiment breakdown, risks, and opportunities

## Quick Start

```bash
cp .env.example .env   # fill in your credentials
./run.sh                # starts the server
```

Open `http://localhost:3000` (frontend) or `http://localhost:8000` (API).

### Services

| Mode | Command | Port | Description |
|------|---------|------|-------------|
| Chat | `./run.sh` | `:3000` frontend, `:8000` API | Full-stack chat app |
| API only | `./run.sh api` | `:8000` | FastAPI backend only |
| Frontend | `./run.sh frontend` | `:3000` | Next.js UI only |

### SearXNG (optional)

Web search requires a SearXNG container:

```bash
docker run -d --name searxng -p 4000:8080 \
  -v ~/searxng/settings.yml:/etc/searxng/settings.yml:ro \
  searxng/searxng
```

## Architecture

```
┌─────────────┐     SSE stream      ┌──────────────────┐
│  Next.js UI  │ ◄── text-delta ─── │  FastAPI Backend  │
│  (useChat)   │ ─── POST /chat ──► │  /api/chat        │
└─────────────┘                     └────────┬─────────┘
                                             │
                                    ┌────────▼─────────┐
                                    │  Agent Loop        │
                                    │  - LLM streaming   │
                                    │  - Tool dispatch   │
                                    │  - Multi-round     │
                                    └───┬──────┬──────┬──┘
                                        │      │      │
                              ┌─────────┘      │      └──────────┐
                              ▼                 ▼                 ▼
                       ┌────────────┐   ┌────────────┐   ┌──────────────┐
                       │ SearXNG    │   │ Reddit API │   │ OpenRouter   │
                       │ Web Search │   │ (PRAW)     │   │ (LLM)        │
                       └────────────┘   └────────────┘   └──────────────┘
```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js, React, Tailwind CSS |
| UI Framework | Vercel AI SDK (`@ai-sdk/react`) |
| Streaming | SSE via `sse-starlette` |
| Backend | FastAPI (Python) |
| LLM Provider | OpenRouter (multi-model) |
| Search | PRAW (Reddit), SearXNG (web) |

## Configuration

Create `.env` with:

```env
OPENROUTER_API_KEY=sk-...
REDDIT_CLIENT_ID=...
REDDIT_CLIENT_SECRET=...
REDDIT_USER_AGENT="preciz/1.0"
SEARXNG_BASE=http://localhost:4000
```
