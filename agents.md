# Agents — Preciz Architecture

## Agent Loop

The core loop lives in `agent_chat()` (`summarizer/llm_client.py`). It orchestrates multi-round LLM conversations with tool execution:

```
User Message
      │
      ▼
┌──────────────────────────────┐
│ Round 1: LLM Streaming        │
│  - _call_llm_stream()        │
│  - yields chunks progressively│
│  - detects tool calls on-the-fly│
└──────────┬───────────────────┘
           │
     ┌─────┴─────┐
     ▼           ▼
 No Tool     Tool Detected
     │           │
     ▼           ▼
 Final      ┌──────────────────┐
 Response   │ Execute Tools    │
            │ (ThreadPool, 5)  │
            └────────┬─────────┘
                     │
                     ▼
            ┌──────────────────────┐
            │ Round N+: Feed result │
            │ back to LLM, continue │
            └──────────────────────┘
```

### Key Functions

| Function | Location | Role |
|----------|----------|------|
| `agent_chat()` | `llm_client.py:535` | Top-level generator; yields `StreamChunk`, `ToolEvent`, `FinalResponse` |
| `_stream_agent_round()` | `llm_client.py:119` | One LLM round with progressive streaming; detects pure tool calls early |
| `_call_llm_stream()` | `llm_client.py:86` | Raw streaming API call to OpenRouter; yields text deltas |
| `execute_tool()` | `llm_client.py:164` | Dispatches tool name + input to the correct handler |
| `_parse_tool_calls()` | `llm_client.py:427` | Regex-based parser for `<tool=...>`, `<|tool|>`, `<longcat_tool_call>` formats |

## Tools

All tools are defined in `execute_tool()` and dispatched by name:

| Tool | Input Format | Backend |
|------|-------------|---------|
| `web_search` | free-text query | SearXNG + auto article fetch |
| `reddit_top` | `subreddit:time_filter:listing` | PRAW |
| `reddit_search` | `subreddit:query` (blank = all Reddit) | PRAW |
| `multi_reddit` | `sub1,sub2:time_filter:listing` | PRAW |
| `reddit_urls` | newline-separated URLs | PRAW |
| `fetch_article` | single URL | article extractor |
| `fetch_articles` | newline-separated URLs | article extractor (parallel) |
| `generate_report` | JSON config | multi-agent report pipeline |
| `fact_check` | claim text | web search + LLM verification |
| `bash` | date/time command | whitelist-only (date, cal, uptime) |

## Streaming Protocol

The backend sends Server-Sent Events to the frontend:

```
data: {"type":"text-start","id":"..."}
data: {"type":"text-delta","id":"...","delta":"..."}   ← progressive
data: {"type":"text-end","id":"..."}
data: {"type":"tool-input-start","toolCallId":"...","toolName":"..."}
data: {"type":"tool-input-available","toolCallId":"...","input":"..."}
data: {"type":"tool-output-available","toolCallId":"...","output":"..."}
data: {"type":"finish","finishReason":"stop"}
```

The frontend processes these via `DefaultChatTransport` → `processUIMessageStream()` in `@ai-sdk/react`.

## Model

Default model: `openrouter/owl-alpha` (configured in `llm_client.py` `DEFAULT_MODEL`).

System prompt (`prompts.py:AGENT_SYSTEM`) is dynamically prefixed with today's date to ground search queries.

## Streaming Behavior

- **Text responses**: Each LLM token is yielded as a `text-delta` event immediately as it arrives from the API. The frontend appends each delta to the message text progressively.
- **Tool calls**: The first `<tool` or `<longcat` tag is detected early; all subsequent chunks are suppressed (not streamed to frontend). Internal tool tags never leak.
- **Multi-round**: After tool results are appended as user messages, the loop continues with the same progressive streaming behavior.

## Memory

Chat sessions are persisted to `~/.preciz/memory/` as JSON via `save_session()` / `load_session()`. Session metadata includes `id`, `title`, `model`, `created_at`, `updated_at`, and message history.
