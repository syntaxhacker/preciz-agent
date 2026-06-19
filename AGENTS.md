# Preciz — AI Investment Research Agent

> Full codebase reference: [codebase.md](./codebase.md)

## Commands

```bash
# Start all services (backend + frontend + SearXNG)
./run.sh start

# Stop all
./run.sh stop

# Dev mode (backend with --reload)
./run.sh dev

# Check status
./run.sh status

# Start only backend
./run.sh backend

# Start only frontend
./run.sh frontend
```

## API Auth (admin)

```bash
# Default admin credentials: admin / admin
TOKEN=$(curl -s -X POST http://localhost:8000/api/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"admin"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['token'])")

# Use with any endpoint
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/routines
```

- Backend: FastAPI on `:8000` (`api_server.py`)
- Frontend: Next.js 16 on `:3000` (`frontend/`), uses Bun as package manager
- SearXNG: Docker container on `:4000`
- Python venv: `.venv/` — always use it (`./venv/bin/python ...` or `.venv/bin/python ...`). Never `pip install` without first checking if the venv exists.

## Environment (`.env`)

| Variable | Required | Purpose |
|----------|----------|---------|
| `REDDIT_CLIENT_ID` | Yes | Reddit script app client ID |
| `REDDIT_CLIENT_SECRET` | Yes | Reddit script app client secret |
| `REDDIT_USER_AGENT` | No | User agent string (default: `redisum/1.0`) |
| `REDDIT_USERNAME` | For auth tools | Reddit account username |
| `REDDIT_PASSWORD` | For auth tools | Reddit account password |
| `OPENROUTER_API_KEY` | Yes | OpenRouter API key for LLM calls |
| `UPSTOX_API_KEY` / `UPSTOX_API_SECRET` | Optional | Upstox trading API |
| `INDMONEY_ACCESS_TOKEN` | Optional | INDmoney portfolio access |

## TypeScript

```bash
cd frontend && bunx tsc --noEmit
```

## Testing

```bash
cd frontend && bunx playwright test
```

### Tool Integration Tests (Chat API)

Validates that all LLM tools (web_search, reddit_top, linkedin_jobs, fact_check, etc.) are properly dispatched and return results through the chat SSE stream:

```bash
# Requires running backend (./run.sh backend or dev)
python scripts/test_all_tools.py
# Custom auth:
python scripts/test_all_tools.py --username myuser --password mypass
# Custom server:
python scripts/test_all_tools.py --url http://localhost:8000
```

Tests greet, web_search, reddit_top, reddit_search, multi_reddit, linkedin_jobs, fact_check, fetch_article, generate_report, and bash date — verifying each tool is called with correct parameters via `tool-input-start` SSE events.

## Conventions

- **Timestamps**: Always display in human-readable format (`timeAgo()` helper — "2m ago", "3h ago", "Jun 8") — never raw ISO strings
- **Model persistence**: Selected model stored in `localStorage` key `preciz-model`, read via `useState` initializer with fallback to `openrouter/owl-alpha`
- **Session saving**: `ChatContainer.tsx` auto-saves when `chat.status === "ready"`. Save logic interleaves text and tool parts in chronological order. Suggestions (`<!-- SUGGESTIONS: [...] -->`) are preserved in saved text
- **Session loading**: Tool messages (`role: "tool_result"`) are merged back into their preceding assistant message so tools render inline
- **Chat routing**: `HashRouter` via react-router-dom. URL pattern: `/#/chat?s=<sessionId>`
- **CSS**: Inline styles via React `style` prop. CSS variables for theming: `--background`, `--foreground`, `--muted`, `--border`, `--radius`, `--sidebar-*`, `--destructive`, etc.

## Key Files

| File | Role |
|------|------|
| `api_server.py` | FastAPI server: SSE streaming, session/routine CRUD, health checks, background scheduler |
| `summarizer/llm_client.py` | Agent loop: multi-round tool calling, LLM streaming, tool execution, anti-loop protections |
| `summarizer/prompts.py` | All system/user prompts for agent, reports, fact-checking |
| `summarizer/model_utils.py` | Model discovery, context window resolution, batch strategy selection |
| `fetcher/reddit_client.py` | PRAW wrapper for Reddit data fetching |
| `fetcher/web_search.py` | SearXNG client for web news search |
| `fetcher/article_extractor.py` | Multi-strategy article content extraction (scrapling + Playwright) |
| `utils.py` | File-based JSON storage for sessions, routines, memory |
| `main.py` | Legacy Streamlit UI (still present, not primary) |
| `frontend/app/App.tsx` | Frontend shell: routing, model state, sidebar, health monitoring |
| `frontend/components/ChatContainer.tsx` | Chat UI: useChat hook, session persistence, suggestions, tool interleaving |
| `frontend/components/ChatMessage.tsx` | Message rendering: markdown, tool cards, citations, Reddit previews |
| `frontend/components/Sidebar.tsx` | Session list, model selector, batch delete, routine creation |
| `frontend/components/RoutinesManager.tsx` | Routine CRUD, scheduling UI, run/results display |
| `frontend/lib/api.tsx` | API client for all backend endpoints |
| `frontend/types.ts` | Shared TypeScript interfaces |
| `frontend/next.config.ts` | API proxy rewrite configuration |
| `run.sh` | Service orchestration (start/stop/restart/dev/status) |

## Agent Architecture

Core loop in `agent_chat()` (`summarizer/llm_client.py`). Multi-round LLM + tool execution.

```
User Message → Round 1: LLM Streaming → No Tool → Final Response
                                      → Tool Detected → Execute Tools (ThreadPool, 5)
                                                        → Round N+: Feed result back, continue
```

### Key Functions

| Function | Location | Role |
|----------|----------|------|
| `agent_chat()` | `llm_client.py:535` | Top-level generator; yields `StreamChunk`, `ToolEvent`, `FinalResponse` |
| `_stream_agent_round()` | `llm_client.py:119` | One LLM round with progressive streaming |
| `_call_llm_stream()` | `llm_client.py:86` | Raw streaming API call to OpenRouter |
| `execute_tool()` | `llm_client.py:164` | Dispatches tool name + input to handler |
| `_parse_tool_calls()` | `llm_client.py:427` | Regex parser for `<tool=...>`, `<\|tool\|>`, `<longcat_tool_call>` formats |

### Tools

| Tool | Input Format | Backend |
|------|-------------|---------|
| `web_search` | free-text query | SearXNG + auto article fetch |
| `reddit_top` | `subreddit:time_filter:listing` | PRAW |
| `reddit_search` | `subreddit:query` (blank = all Reddit) | PRAW |
| `multi_reddit` | `sub1,sub2:time_filter:listing` | PRAW |
| `reddit_urls` | newline-separated URLs | PRAW |
| `reddit_feed` | `listing:limit` | PRAW (auth: REDDIT_USERNAME/PASSWORD) |
| `reddit_mark_read` | space/comma-separated post IDs | PRAW (auth: REDDIT_USERNAME/PASSWORD) |
| `fetch_article` | single URL | article extractor |
| `fetch_articles` | newline-separated URLs | article extractor (parallel) |
| `generate_report` | JSON config | multi-agent report pipeline |
| `fact_check` | claim text | web search + LLM verification |
| `bash` | date/time command | whitelist-only (date, cal, uptime) |

### Streaming Protocol

SSE events from backend to frontend:
```
text-start / text-delta / text-end    ← progressive text
tool-input-start / tool-input-available / tool-output-available
finish (finishReason)
```

### Memory

Sessions persisted to `~/.preciz/memory/` as JSON via `save_session()` / `load_session()`. Fields: `id`, `title`, `model`, `created_at`, `updated_at`, messages.
