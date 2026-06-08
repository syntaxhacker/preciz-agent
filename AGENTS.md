# Preciz — AI Investment Research Agent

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
```

- Backend: FastAPI on `:8000` (`api_server.py`)
- Frontend: Next.js on `:3000` (`frontend/`)
- SearXNG: Docker container on `:4000`

## TypeScript

```bash
cd frontend && npx tsc --noEmit
```

## Testing

```bash
cd frontend && npx playwright test
```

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
| `frontend/app/App.tsx` | Shell, routing, model state, localStorage |
| `frontend/components/ChatContainer.tsx` | useChat, session load/save, suggestions, tool interleaving |
| `frontend/components/ChatMessage.tsx` | Renders user/assistant/tool messages, ToolPart, markdown |
| `frontend/components/Sidebar.tsx` | Session list, model selector, batch delete, routine creation |
| `frontend/components/RoutinesManager.tsx` | Routine CRUD, scheduling |
| `frontend/lib/api.tsx` | API client for sessions, models, routines |
| `api_server.py` | FastAPI SSE streaming, session CRUD endpoints |
| `summarizer/llm_client.py` | Agent loop, tool execution, streaming generators |
| `utils.py` | File-based session/routine storage |
| `types.ts` | Shared TypeScript interfaces |
