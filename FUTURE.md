# Future Optimizations

## 1. Batch posts into a single LLM call

**Problem:** Currently 1 LLM call per post (e.g., 5 posts = ~100s total). The LLM round-trip
overhead dominates runtime.

**Fix:** Concatenate all posts + their comments into one prompt. Ask the model to analyze each
post in a structured format (e.g. a JSON array), then parse and render individually. This cuts
from N sequential round-trips to 1.

**Estimated gain:** 5 posts → ~30s instead of ~100s (3x faster).

---

## 2. Async I/O instead of threads

**Problem:** `ThreadPoolExecutor` works but adds overhead for pure I/O-bound API calls.

**Fix:** Use `httpx.AsyncClient` + `asyncio.gather()` with the `AsyncOpenAI` client from the
openai SDK. This allows true concurrent I/O with lower overhead. The Streamlit runner requires
`add_script_run_ctx()` for proper cancellation support.

**Estimated gain:** Minor (~10%), but enables cleaner streaming patterns.

---

## 3. Progressive UI rendering

**Problem:** The Streamlit UI waits for all posts to finish before showing anything to the user.

**Fix:** Pre-allocate `st.empty()` placeholders per post. As each `asyncio` task completes,
write that post's summary into its placeholder. Show a "Results so far" section that grows in
real time. Use session state to track which posts are done.

**Estimated gain:** Perceived performance improves dramatically — user sees first result in
~15s instead of waiting 2 min for all.
