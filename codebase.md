# Preciz — AI Investment Research Agent

## Project Overview

**Preciz** is an AI-powered investment research agent that allows users to chat with an intelligent agent capable of searching Reddit, the web, fetching full articles, and analyzing stocks, crypto, and market sentiment. The agent uses a multi-round tool-calling loop: it reasons about a user's question, calls appropriate tools (Reddit search, web search, article fetching, report generation, fact checking), receives results, and synthesizes a deep, citation-rich response.

Previously called "Redisum" (Reddit Investor Summary), now rebranded as "Preciz."

---

## Tech Stack

### Backend (Python)
- **Web framework**: FastAPI with uvicorn
- **SSE streaming**: `sse-starlette` for Server-Sent Events
- **LLM provider**: OpenRouter (multi-model, OpenAI-compatible API) via the `openai` Python SDK
- **Reddit API**: PRAW (Python Reddit API Wrapper)
- **Web search**: SearXNG (self-hosted meta-search engine, Docker container)
- **Article extraction**: `scrapling` (curl_cffi-based fast HTTP), Playwright (JS-rendering fallback), `rookiepy` (browser cookie extraction)
- **Data validation**: Pydantic v2
- **Storage**: File-based JSON (sessions, routines, memory) — no database
- **Concurrency**: `ThreadPoolExecutor` for parallel tool execution

### Frontend (TypeScript/React)
- **Framework**: Next.js 15 (App Router, `page.tsx` is a client-side-only entry via `dynamic(..., { ssr: false })`)
- **UI library**: React 19
- **AI SDK**: Vercel AI SDK (`@ai-sdk/react` v3, `ai` v6) — `useChat` hook with SSE streaming
- **Styling**: Inline React `style` prop + CSS custom properties (oklch colors) + Tailwind CSS (minimal)
- **Markdown rendering**: `react-markdown` with `remark-gfm`, `rehype-highlight`, `rehype-raw`
- **Routing**: `react-router-dom` v7 with `HashRouter` (URL pattern: `/#/chat?s=<sessionId>`)
- **Icons**: `lucide-react`

### Infrastructure
- **Orchestration**: `run.sh` bash script (start/stop/restart/dev/status)
- **SearXNG**: Docker container on port `:4000`
- **No database**: All data stored as JSON files in `sessions/`, `routines/`, `memory/` directories

---

## Directory Structure

```
redisum/
├── api_server.py              # FastAPI backend (SSE chat, sessions, routines, health)
├── main.py                    # Legacy Streamlit frontend (still present, not primary)
├── utils.py                   # File-based storage (sessions, routines, memory)
├── run.sh                     # Service orchestration script
├── requirements.txt           # Python dependencies
├── .env.example               # Environment variable template
├── AGENTS.md                  # AI agent conventions and key files reference
├── README.md                  # Project documentation
├── FUTURE.md                  # Planned optimizations
├── setup-searxng.md           # SearXNG setup guide
├── e2e_test.py                # End-to-end test (fetch + report)
│
├── summarizer/                # Core AI logic
│   ├── __init__.py
│   ├── llm_client.py          # Agent loop, tool dispatch, LLM calls, streaming
│   ├── model_utils.py         # Model resolution, context windows, strategy selection
│   └── prompts.py             # All system/user prompts (agent, reports, fact-check, etc.)
│
├── fetcher/                   # Data fetching layer
│   ├── __init__.py
│   ├── reddit_client.py       # PRAW wrapper (top posts, search, multi-sub, URLs)
│   ├── web_search.py          # SearXNG news search client
│   └── article_extractor.py   # Article content extraction (scrapling + Playwright)
│
├── frontend/                  # Next.js frontend
│   ├── package.json
│   ├── tsconfig.json
│   ├── next.config.ts         # API proxy rewrite (/api/* -> localhost:8000)
│   ├── tailwind.config.ts
│   ├── globals.css            # Theme variables, animations, markdown styles
│   ├── types.ts               # Shared TypeScript interfaces
│   ├── app/
│   │   ├── layout.tsx         # Root HTML layout
│   │   ├── page.tsx           # Entry point (dynamic import of App, no SSR)
│   │   ├── App.tsx            # Shell: routing, model state, sidebar, tabs
│   │   └── globals.css
│   ├── components/
│   │   ├── ChatContainer.tsx  # useChat hook, session load/save, suggestions, tool interleaving
│   │   ├── ChatMessage.tsx    # Renders user/assistant/tool messages, ToolPart, markdown, citations
│   │   ├── Sidebar.tsx        # Session list, model selector, batch delete, routine creation modal
│   │   ├── RoutinesManager.tsx # Routine CRUD, scheduling, run now, results display
│   │   ├── Greeting.tsx       # Empty-state welcome screen
│   │   ├── Suggestions.tsx    # Follow-up suggestion pills
│   │   ├── Shimmer.tsx        # Animated shimmer text effect
│   │   └── SparklesIcon.tsx   # SVG sparkles icon
│   └── lib/
│       └── api.tsx            # API client (fetch, save, delete sessions/routines/models)
│
├── sessions/                  # File-based session storage (JSON)
├── routines/                  # File-based routine storage (JSON)
├── memory/                    # App memory (model cache, last model, TTL config)
│   └── memory.json
├── tests/                     # Python test suite
│   ├── test_agent.py
│   ├── test_api_routine_suggestion.py
│   ├── test_article_extractor.py
│   ├── test_chat_factcheck.py
│   ├── test_fetcher.py
│   ├── test_main.py
│   ├── test_routines.py
│   ├── test_session.py
│   ├── test_summarizer.py
│   └── test_web_search.py
└── output/                    # Generated reports (gitignored)
```

---

## Key Components

### `api_server.py` — FastAPI Backend

The central backend with SSE streaming, session/routine CRUD, health checks, and a background scheduler.

| Endpoint | Method | Purpose |
|---|---|---|
| `/api/chat` | POST | SSE streaming chat — runs agent loop in a thread, streams events |
| `/api/models` | GET | Lists free OpenRouter models with context windows |
| `/api/sessions` | GET | Lists all saved sessions |
| `/api/sessions/{id}` | GET | Loads a single session |
| `/api/sessions/save` | POST | Saves a session (with routine eligibility analysis) |
| `/api/sessions/{id}` | DELETE | Deletes a session |
| `/api/sessions/delete` | POST | Batch delete sessions |
| `/api/sessions/{id}/suggest-prompt` | POST | Uses LLM to generate a routine prompt from a session |
| `/api/routines` | GET/POST | List/create routines |
| `/api/routines/{id}` | PATCH/DELETE | Update/delete routines |
| `/api/routines/{id}/run` | POST | Manually run a routine |
| `/api/health` | GET | Health check (includes SearXNG connectivity) |

### `summarizer/llm_client.py` — Agent Loop

The brain of the application (~967 lines). Key elements:

- **`agent_chat(messages, model, max_rounds)`**: Main agent generator that:
  1. Streams the LLM response via `_stream_agent_round()`
  2. Parses tool calls from the response (`_parse_tool_calls()`)
  3. Executes tools in parallel via `ThreadPoolExecutor`
  4. Feeds tool results back into the conversation
  5. Repeats for up to `max_rounds` (default 12)

- **Tool call format parsing**: Supports three formats:
  - `<tool=name>input</tool>` (standard)
  - `<|tool|>name<|end|>input<|end|>` (Nemotron format)
  - `<longcat_tool_call>...</longcat_tool_call>` (owl-alpha format with named args)

- **Available tools**: `web_search`, `reddit_top`, `reddit_search`, `multi_reddit`, `reddit_urls`, `fetch_article`, `fetch_articles`, `generate_report`, `fact_check`, `bash`

- **Anti-loop protections**:
  - Deduplication of identical tool+input pairs
  - Detection of same-tool-name streaks (forces progress after 3 consecutive calls)
  - Bluff detection (LLM says "I'll search..." without calling a tool)
  - Malformed tool call detection with corrective feedback

### `summarizer/prompts.py` — System Prompts

All carefully crafted prompts including:
- `AGENT_SYSTEM`: Main agent system prompt with tools, response format, citation rules
- Report generation prompts (one-shot and batch)
- `FACT_CHECK_SYSTEM`: Fact-checking prompt
- All report prompts include `STYLING_RULES` for consistent formatting

### `summarizer/model_utils.py` — Model Management

- `get_free_models()`: Fetches free models from OpenRouter, caches with configurable TTL
- `resolve_context_window()`: Determines context window for a model
- `choose_strategy()`: Decides one-shot vs. batch processing based on data size
- `suggest_max_tokens()`: Calculates optimal max_tokens

### `fetcher/reddit_client.py` — Reddit Data

PRAW wrapper with parallel comment fetching. Functions:
- `fetch_posts_with_comments()` — fetches posts with parallel comment fetching
- `search_posts()` — search within a subreddit
- `search_all_reddit()` — global Reddit search
- `fetch_multi_subreddit()` — parallel fetch from multiple subreddits
- `fetch_posts_by_urls()` — fetch specific Reddit URLs

### `fetcher/web_search.py` — Web Search

Simple SearXNG client querying the local instance for news articles.

### `fetcher/article_extractor.py` — Article Extraction

Multi-strategy extraction:
1. **Fast path**: `scrapling` (curl_cffi-based, Chrome impersonation) with browser cookies
2. **Fallback**: Playwright with system Chrome, headless, JS-rendering
3. **Error detection**: Identifies blocked/error pages (Cloudflare, 403, etc.)
4. **Content extraction**: Generic CSS selectors, LD+JSON metadata, OpenGraph meta tags

### `utils.py` — File-Based Storage

Simple JSON file storage with atomic writes:
- `sessions/` directory: One JSON file per session
- `routines/` directory: One JSON file per routine
- `memory/memory.json`: App-wide memory (model cache, last model, TTL)
- `analyze_session_for_routine()`: Determines if a session qualifies for routine creation

### Frontend

**`App.tsx`**: Shell component with HashRouter, model state (localStorage), tab navigation, API health monitoring.

**`ChatContainer.tsx`**: Core chat component using Vercel AI SDK's `useChat` hook. Auto-saves sessions when ready. Handles session loading by merging trailing tool messages into preceding assistant messages. Parses `<!-- SUGGESTIONS: [...] -->` from responses.

**`ChatMessage.tsx`**: Message rendering with editable user messages, sparkles icon + markdown for assistant messages, collapsible tool cards, Reddit post previews, and citation formatting.

**`Sidebar.tsx`**: Session management with model selector, relative timestamps, batch delete mode, and routine creation modal.

**`RoutinesManager.tsx`**: Routine CRUD, scheduling UI, run now, results history, clone routine.

**`lib/api.tsx`**: API client wrapping all backend endpoints.

---

## Service Interaction Flow

```
User Browser (localhost:3000)
    |
    | (Next.js dev server, proxies /api/* to :8000)
    |
    v
FastAPI Backend (localhost:8000)
    |
    | POST /api/chat (SSE stream)
    |
    v
agent_chat() generator (ThreadPoolExecutor thread)
    |
    |--- LLM call via OpenRouter API
    |    (streams text chunks back as StreamChunk events)
    |
    |--- Tool call detected?
    |    |
    |    v
    |   execute_tool() dispatcher
    |    |
    |    |--- reddit_* -> PRAW -> Reddit API
    |    |--- web_search -> SearXNG (localhost:4000)
    |    |--- fetch_article(s) -> scrapling/Playwright
    |    |--- generate_report -> fetcher + LLM synthesis
    |    |--- fact_check -> web_search + LLM
    |    |--- bash -> subprocess (whitelisted commands only)
    |    |
    |    v
    |   ToolEvent yielded -> SSE stream to frontend
    |
    |--- Tool results fed back into conversation
    |
    |--- Repeat up to max_rounds (12)
    |
    v
FinalResponse yielded -> SSE text-delta stream to frontend
```

---

## Build/Run Commands

### Starting Services
```bash
cp .env.example .env          # Fill in credentials
./run.sh                      # Start backend + frontend
./run.sh start                # Same as above
./run.sh dev                  # Backend with --reload for development
./run.sh stop                 # Stop all services
./run.sh status               # Check running status
./run.sh backend              # Start only the API server
./run.sh frontend             # Start only the Next.js frontend
```

### Frontend Development
```bash
cd frontend && npx tsc --noEmit     # Type checking
cd frontend && npx playwright test  # E2E tests
```

### Ports
- Frontend: `localhost:3000` (Next.js)
- Backend API: `localhost:8000` (FastAPI + uvicorn)
- SearXNG: `localhost:4000` (Docker)

### Environment Variables (`.env`)
```
REDDIT_CLIENT_ID=...
REDDIT_CLIENT_SECRET=...
REDDIT_USER_AGENT=redisum/1.0
OPENROUTER_API_KEY=sk-or-v1-...
OPENROUTER_MODEL=openrouter/owl-alpha
SEARXNG_URL=http://localhost:4000
```

---

## Notable Patterns and Conventions

1. **SSE Bridge Pattern**: The backend bridges a synchronous Python generator (`agent_chat`) to an async SSE endpoint using `asyncio.Queue` + `threading.Thread`. This allows blocking LLM calls and tool execution without blocking the event loop.

2. **Tool Call as Text Protocol**: The agent uses a text-based tool call protocol (`<tool=name>input</tool>`) rather than structured function calling. This makes it model-agnostic but requires careful parsing and anti-loop protections.

3. **Adaptive Report Strategy**: `choose_strategy()` dynamically decides between one-shot LLM calls (small datasets) and batch processing with synthesis (large data exceeding context window).

4. **Multi-Layer Article Extraction**: Tries fast HTTP first (scrapling with Chrome impersonation + browser cookies), then falls back to Playwright for JS-rendered pages. Detects error/blocked pages.

5. **File-Based Persistence**: No database — all state is stored as JSON files. Atomic writes via `tempfile.mkstemp` + `os.replace` prevent corruption.

6. **Inline Styles Over CSS Files**: The frontend uses React inline `style` props with CSS custom properties (oklch colors) for theming. Tailwind is present but minimal.

7. **Vercel AI SDK Integration**: The frontend uses `useChat` from `@ai-sdk/react` which handles SSE streaming, message state, and chat transport. The backend's SSE format matches the AI SDK's expected protocol.

8. **Session Interleaving**: When saving sessions, tool results are interleaved chronologically with assistant text. When loading, trailing tool messages are merged back into their preceding assistant message for inline rendering.

9. **Suggestions via HTML Comments**: The LLM embeds follow-up suggestions as `<!-- SUGGESTIONS: ["q1", "q2"] -->` in responses. The frontend parses these and renders them as clickable pills.

10. **Citation Formatting**: The agent system prompt enforces inline numbered citations `[N](URL)` with a `## Sources` section. The frontend converts these to clickable anchor links.

11. **Routine Suggestion from Sessions**: Sessions with 5+ messages and 1+ tool calls qualify for routine creation. The backend uses the LLM to generate a routine prompt from conversation context.

12. **Background Scheduler**: An asyncio-based scheduler polls every 30 seconds for due routines, enqueues them, and processes them one at a time.
