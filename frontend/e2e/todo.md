# E2E Test Plan — Preciz Frontend

Total: **~75 tests** across 5 spec files.

## Status Legend
- ⬜ Not started
- 🟡 In progress
- 🟢 Pass
- 🔴 Fail
- ⏭️ Skipped

---

## Agent 1 — Basic Chat (`basic-chat.spec.ts`) ~14 tests

| # | Test | Edge Case | Mutation-Sensitive | Status |
|---|------|-----------|--------------------|--------|
| 1.1 | Empty state: placeholder emoji + text | | | ⬜ |
| 1.2 | Type "hi" → Enter → user bubble visible, right-aligned, contains "hi" | | | ⬜ |
| 1.3 | Send button disabled when input is empty / whitespace-only | Empty/whitespace input | | ⬜ |
| 1.4 | Send button enabled when input has text | | | ⬜ |
| 1.5 | Input and button disabled during `submitted` / `streaming` | | Remove status guard | ⬜ |
| 1.6 | Loading indicator (spinner + "Thinking...") appears while waiting | | | ⬜ |
| 1.7 | Loading indicator disappears when assistant message arrives | | | ⬜ |
| 1.8 | Assistant response renders: left-aligned, markdown bubble | | | ⬜ |
| 1.9 | Shift+Enter does NOT send (message stays in input) | Shift+Enter | Remove `!e.shiftKey` | ⬜ |
| 1.10 | Double-rapid Enter sends only one message (second blocked by status) | Race condition | Remove `chat.status` guard | ⬜ |
| 1.11 | Unicode/emoji messages render correctly | Unicode/emoji | | ⬜ |
| 1.12 | Very long message (5000 chars) sends and renders | Long input | | ⬜ |
| 1.13 | Whitespace-only input does NOT send ("   " → no message) | Whitespace-only | Remove `text.trim()` | ⬜ |
| 1.14 | **Mutation:** If `text.trim()` is removed, whitespace-only sends (detected) | | Remove `text.trim()` | ⬜ |

## Agent 2 — Advanced Chat (`advanced-chat.spec.ts`) ~15 tests

| # | Test | Edge Case | Mutation-Sensitive | Status |
|---|------|-----------|--------------------|--------|
| 2.1 | Markdown renders: bold, italic, code blocks, links, tables | | | ⬜ |
| 2.2 | Tool call renders as collapsible `<details>` with name + emoji + input | | | ⬜ |
| 2.3 | Tool output truncated at 1500 chars, "...truncated" note shown | Long tool output | Remove length check | ⬜ |
| 2.4 | Tool error state: red color, ❌ icon, error text | | Change `=== "error"` to `!state` | ⬜ |
| 2.5 | Tool part with `undefined` output — no crash, renders summary only | null/undefined fields | | ⬜ |
| 2.6 | Message with empty `parts` array — empty bubble, no crash | Empty parts | | ⬜ |
| 2.7 | Message with unknown part type — filtered out, no crash | Unknown types | | ⬜ |
| 2.8 | Suggestions parse from `<!-- SUGGESTIONS: [...] -->` and render as pills | | | ⬜ |
| 2.9 | Suggestions with malformed JSON — no crash, suggestions cleared | Malformed JSON | | ⬜ |
| 2.10 | Click suggestion sends message, message appears in chat | | | ⬜ |
| 2.11 | Click suggestion while loading — blocked by status guard | Race condition | Remove status guard | ⬜ |
| 2.12 | Auto-scroll to bottom after new message | | | ⬜ |
| 2.13 | Session auto-saves after assistant response (verify API called) | | Remove `savedRef` guard | ⬜ |
| 2.14 | Session loads from API when `sessionId` provided | | | ⬜ |
| 2.15 | Error display: backend returns 500 → red error box shown | Backend error | Remove `onError` callback | ⬜ |

## Agent 3 — Sidebar & Models (`sidebar.spec.ts`) ~12 tests

| # | Test | Edge Case | Mutation-Sensitive | Status |
|---|------|-----------|--------------------|--------|
| 3.1 | New Chat button → ChatContainer remounts, messages empty | | | ⬜ |
| 3.2 | Model selector renders options with name and context | | | ⬜ |
| 3.3 | Model dropdown has `<label>` for accessibility | | | ⬜ |
| 3.4 | Refresh models triggers reload (verify network request) | | | ⬜ |
| 3.5 | Session list items render with title (truncated 40 chars) | Long title | Remove `slice(0, 40)` | ⬜ |
| 3.6 | Select session → ChatContainer remounts with sessionId | | | ⬜ |
| 3.7 | Delete session: first click → 🗑❓, second click → session gone | | Change `=== id` to `!== id` | ⬜ |
| 3.8 | Double-click delete → still only two clicks needed | Rapid clicks | | ⬜ |
| 3.9 | SearXNG status: 🟢 when `searxng: true`, 🔴 when `false` | | Remove `=== null` check | ⬜ |
| 3.10 | Model list empty → no crash, dropdown shows nothing | Empty model list | | ⬜ |
| 3.11 | Session with 200-char title → displayed as first 40 chars | Very long title | | ⬜ |
| 3.12 | Rapid new chat (3 clicks) → each creates fresh chat | Rapid clicks | | ⬜ |

## Agent 4 — Routines (`routines.spec.ts`) ~12 tests

| # | Test | Edge Case | Mutation-Sensitive | Status |
|---|------|-----------|--------------------|--------|
| 4.1 | Routines tab → RoutinesManager mounts, Chat unmounts | | | ⬜ |
| 4.2 | Create form renders: name, prompt, interval, button | | | ⬜ |
| 4.3 | Create button disabled when name is empty | Empty name | Remove `!name.trim()` | ⬜ |
| 4.4 | Create button disabled when prompt is empty | Empty prompt | Remove `!prompt.trim()` | ⬜ |
| 4.5 | Create routine → appears in active list with truncated prompt | | | ⬜ |
| 4.6 | Run Now → shows ⏳... → completes → result summary appears | | | ⬜ |
| 4.7 | Delete routine → disappears from list | | | ⬜ |
| 4.8 | Results toggle: ▼ expands, ▲ hides | | Remove `results?.length` | ⬜ |
| 4.9 | Disabled routines section appears when disabled routines exist | | Change `!== false` to `=== true` | ⬜ |
| 4.10 | Only last 3 results shown in toggled view | 100 results | | ⬜ |
| 4.11 | Create with 1000-char prompt → saved, list shows 80-char preview | Very long prompt | | ⬜ |
| 4.12 | Rapid Run Now (2 clicks) → runs once (blocked by `running` state) | Race condition | Remove `running` guard | ⬜ |

## Agent 5 — Integration & API (`integration.spec.ts`) ~22 tests

| # | Test | Edge Case | Mutation-Sensitive | Status |
|---|------|-----------|--------------------|--------|
| 5.1 | Tab switching: Chat ↔ Routines, correct component mounts | | | ⬜ |
| 5.2 | `GET /api/health` returns `{"status":"ok","searxng":bool}` | | | ⬜ |
| 5.3 | `POST /api/chat` with valid body returns SSE stream (200, text/event-stream) | | | ⬜ |
| 5.4 | `POST /api/chat` with tool-triggering query returns tool-input-start + tool-result | | | ⬜ |
| 5.5 | `GET /api/sessions` returns list or empty array | Empty list | | ⬜ |
| 5.6 | `GET /api/sessions/:id` returns session (200) or 404 | Missing session | | ⬜ |
| 5.7 | `POST /api/sessions/save` writes and returns `{"ok":true}` | | | ⬜ |
| 5.8 | `DELETE /api/sessions/:id` returns `{"ok":true}` | Non-existent session | | ⬜ |
| 5.9 | `GET /api/routines` returns list or empty array | Empty list | | ⬜ |
| 5.10 | `POST /api/routines` creates and returns routine object | | | ⬜ |
| 5.11 | `POST /api/routines/:id/run` returns `{"ok":true,"summary":"..."}` | | | ⬜ |
| 5.12 | `DELETE /api/routines/:id` returns `{"ok":true}` | | | ⬜ |
| 5.13 | Tab switch while stream active → unmounts cleanly, no console errors | Mid-stream | | ⬜ |
| 5.14 | CORS: `OPTIONS /api/chat` returns `Access-Control-Allow-Origin` header | | | ⬜ |
| 5.15 | Backend unreachable → chat shows error state in UI | Network failure | Remove `onError` | ⬜ |
| 5.16 | SSE with malformed event → error state shown | Malformed SSE | Remove `catch {}` | ⬜ |
| 5.17 | Mock session with messages appears and loads correctly | Mock session | | ⬜ |
| 5.18 | Message persists after switching between sessions | Session switching | | ⬜ |
| 5.19 | Chat message persists after leaving and returning | Session persistence | | ⬜ |
| 5.20 | Loading state and SSE tokens visible during streaming | Streaming state | | ⬜ |
| 5.21 | Switch session while streaming, return and see messages | Mid-stream switch | | ⬜ |
| 5.22 | Multiple rapid session switches — no crash | Rapid switches | | ⬜ |
| 5.23 | Network disconnection during streaming — error state | Network failure | | ⬜ |
| 5.24 | Empty session — no crash, shows empty state | Empty session | | ⬜ |
