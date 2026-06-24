# Preciz SDK

Preciz is an investment research agent with live tool access (Reddit, web search, fact-checking, article extraction, reports). This package provides a Python SDK and CLI interface.

## Quick Start

```bash
pip install git+https://github.com/syntaxhacker/preciz-agent.git@cli-sdk

# Or locally:
pip install -e /path/to/redisum
```

Create a `.env` file in your project root:

```
OPENROUTER_API_KEY=sk-or-v1-...
```

## Usage

### CLI

```bash
preciz ask "What's the sentiment on Hindustan Zinc?"
preciz ask --stream "Nifty 50 this week?"
preciz chat "Analyze Fed policy impact"
preciz chat "Follow up" --session <id>
preciz sessions
preciz sessions --get <id>
preciz models
preciz models --free
preciz execute web_search "FII inflows 2026"
preciz execute reddit_top "wallstreetbets:7d:top"
preciz execute fact_check "RBI repo rate cut"
```

### SDK

```python
from preciz import Preciz, StreamChunk, ToolEvent, FinalResponse

p = Preciz()

# Sync — get final answer
result = p.ask("What's happening with NVDA?")

# Streaming events
for event in p.ask_stream("Tell me about oil prices"):
    if isinstance(event, StreamChunk):
        print(event.text, end="")
    elif isinstance(event, ToolEvent):
        print(f"\n🔧 {event.tool}: {event.input[:50]}...")
    elif isinstance(event, FinalResponse):
        print(f"\n✅ {event.text}")

# Multi-turn with session auto-save
for event in p.chat("Analyze the market"):
    ...

# Execute tools directly
p.execute("web_search", "RBI monetary policy June 2026")
p.execute("reddit_top", "IndianStreetBets:7d:top")

# Session management
p.sessions()
p.session_get("session-id")
p.session_delete("session-id")
p.session_rename("session-id", "New Title")

# Model discovery
p.models()
p.models_free()
```

### SDK Reference

| Method | Returns | Description |
|---|---|---|
| `Preciz(model, user_id, session_auto_save)` | — | Constructor |
| `.ask(query)` | `str` | Ask a question, return final answer |
| `.ask_stream(query)` | Generator | Streaming events |
| `.chat(message, session_id)` | Generator | Multi-turn with auto-save |
| `.chat_stream(messages)` | Generator | Raw passthrough to `agent_chat()` |
| `.execute(tool, input)` | `str` | Run a tool directly |
| `.sessions()` | `list[dict]` | List saved sessions |
| `.session_get(id)` | `dict\|None` | Get session details |
| `.session_delete(id)` | `None` | Delete session |
| `.session_rename(id, title)` | `dict\|None` | Rename session |
| `.models()` | `list[dict]` | All available models |
| `.models_free()` | `list[dict]` | Free OpenRouter models |
| `.models_local()` | `list[dict]` | Local llama.cpp models |

### Events (for streaming)

| Event | Fields | Description |
|---|---|---|
| `StreamChunk` | `text: str` | Partial text from LLM |
| `ToolEvent` | `tool, input, result: str` | Tool execution result |
| `FinalResponse` | `text: str` | Final answer text |

## Configuration

| File | Purpose |
|---|---|
| `./.env` | API keys (loaded first) |
| `~/.preciz/.env` | Fallback env |
| `~/.preciz/config.json` | Defaults: `{"default_model":"...", "user_id":"...", "session_auto_save":true}` |

### Required Env

| Variable | Description |
|---|---|
| `OPENROUTER_API_KEY` | OpenRouter API key |

### Optional Env

| Variable | Description |
|---|---|
| `REDDIT_CLIENT_ID` | Reddit script app client ID |
| `REDDIT_CLIENT_SECRET` | Reddit script app client secret |
| `REDDIT_USERNAME` | Reddit account (for feed/auth tools) |
| `REDDIT_PASSWORD` | Reddit account password |
| `LLM_BASE_URL` | Local llama.cpp server URL |
| `LLM_API_KEY` | Local model API key (if needed) |
| `PRECIZ_DATA_DIR` | Override data directory |

## Tools

| Tool | Description |
|---|---|
| `web_search` | Search web via SearXNG |
| `reddit_top` | `subreddit:time_filter:listing` |
| `reddit_search` | `subreddit:query` (blank = all Reddit) |
| `multi_reddit` | `sub1,sub2:time_filter:listing` |
| `reddit_urls` | Newline-separated Reddit post URLs |
| `reddit_feed` | Personal home feed (requires auth) |
| `reddit_mark_read` | Hide posts by IDs |
| `fetch_article` | Extract article content from URL |
| `fetch_articles` | Batch extract multiple URLs |
| `fact_check` | Verify claim against web sources |
| `generate_report` | Generate structured investment report |
| `bash` | Date/time commands only |

## Development

```bash
git clone https://github.com/syntaxhacker/preciz-agent.git
cd redisum
pip install -e ".[dev]"
pytest tests/test_preciz.py -v
```
