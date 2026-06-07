import os
import json
import uuid
from datetime import datetime, timezone, timedelta
import streamlit as st
import streamlit.components.v1 as components
import requests as _req

from summarizer.llm_client import DEFAULT_MODEL, agent_chat, ToolEvent, StreamChunk, FinalResponse
from summarizer.model_utils import get_free_models

import re

def _md(text):
    """Render markdown with dollar signs escaped (prevents LaTeX math mode breakage).
    Safe to call multiple times — won't double-escape already-escaped $."""
    text = re.sub(r'<!--.*?-->', '', text, flags=re.DOTALL)
    return re.sub(r'(?<!\\)\$', '\\$', text)

def _parse_suggestions(text):
    """Extract suggestions list from hidden HTML comment."""
    m = re.search(r'<!--\s*SUGGESTIONS:\s*(\[.*?\])\s*-->', text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(1))
        except (json.JSONDecodeError, TypeError):
            return None
    return None

TOOL_EMOJI = {
    "reddit_top": "📊", "reddit_search": "📱", "multi_reddit": "📊",
    "reddit_urls": "🔗", "web_search": "🔍", "fetch_article": "📄",
    "fetch_articles": "📄", "generate_report": "📋", "fact_check": "✅",
}

def _parse_web_search_summary(content):
    """Parse web_search result into structured summary."""
    summary = {"type": "web_search", "search_results": [], "fetched": [], "failed": []}
    parts = content.split("---")
    # First part is search results
    if parts:
        for line in parts[0].split("\n"):
            m = re.match(r'- \*\*\[(.+?)\]\((.+?)\)\*\*', line)
            if m:
                summary["search_results"].append({"title": m.group(1), "url": m.group(2)})
    # Remaining parts have fetched articles (after '## Fetched Articles')
    for part in parts[1:]:
        for line in part.split("\n"):
            fail = re.match(r'❌ \*\*(.+?)\*\*\s*[—–-]\s*(.+)', line)
            if fail:
                summary["failed"].append({"url": fail.group(1), "error": fail.group(2)})
                continue
            m = re.match(r'^## \[(.+?)\]\((.+?)\)', line)
            if m:
                summary["fetched"].append({"title": m.group(1), "url": m.group(2)})
        # Extract method from fetched article blocks
        method_m = re.findall(r'\(Extraction method: (\w+), (\d+) chars\)', part)
        for i, (method, clen) in enumerate(method_m):
            if i < len(summary["fetched"]):
                summary["fetched"][i]["method"] = method
                summary["fetched"][i]["chars"] = int(clen)
    return summary

def _parse_fetch_summary(content):
    """Parse fetch_article/fetch_articles result."""
    summary = {"type": "fetch", "fetched": [], "failed": []}
    for block in re.split(r'\n---\n', content):
        fail = re.match(r'❌ \*\*(.+?)\*\*\s*[—–-]\s*(.+)', block.strip())
        if fail:
            summary["failed"].append({"url": fail.group(1), "error": fail.group(2)})
            continue
        m = re.match(r'^#+ \[(.+?)\]\((.+?)\)', block.strip())
        if m:
            entry = {"title": m.group(1), "url": m.group(2)}
            method_m = re.search(r'\(Extraction method: (\w+), (\d+) chars\)', block)
            if method_m:
                entry["method"] = method_m.group(1)
                entry["chars"] = int(method_m.group(2))
            summary["fetched"].append(entry)
    # Single article fetch (fetch_article) has `# Title` not `## [Title](url)`
    if not summary["fetched"] and not summary["failed"]:
        m = re.match(r'^# (.+)', content.strip())
        if m:
            method_m = re.search(r'\(Extraction method: (\w+), (\d+) chars\)', content)
            summary["fetched"].append({
                "title": m.group(1),
                "method": method_m.group(1) if method_m else "unknown",
                "chars": int(method_m.group(2)) if method_m else 0,
            })
    # Single article failure
    fail = re.match(r'❌ \*\*Failed to fetch\*\*.*?\s*[—–-]\s*(.+)', content.strip())
    if fail:
        summary["failed"].append({"url": "", "error": fail.group(1)})
    return summary

def _parse_reddit_summary(content):
    """Parse any reddit tool result (reddit_top, multi_reddit, reddit_urls, reddit_search)."""
    summary = {"type": "reddit", "posts": [], "subreddits": {}}
    for line in content.split("\n"):
        m = re.match(r'- \*\*\[(.+?)\]\((.+?)\)\*\* \(u/(.+?), (\d+) pts, (\d+) comments, (.+?)(?: r/(\w+))?\)', line)
        if m:
            title, permalink, author, score, comments, date, sub = m.groups()
            sub = sub or "?"
            summary["posts"].append({
                "title": title, "permalink": permalink, "author": author,
                "score": int(score), "comments": int(comments), "date": date, "sub": sub,
            })
            summary["subreddits"][sub] = summary["subreddits"].get(sub, 0) + 1
    return summary

def _parse_generate_report_summary(content, input_str):
    """Parse generate_report result."""
    summary = {"type": "report", "mode": "?", "subreddit": "?", "insights": 0}
    try:
        params = json.loads(input_str)
        summary["mode"] = params.get("mode", "?")
        summary["subreddit"] = params.get("subreddit", params.get("query", "?"))
    except Exception:
        summary["mode"] = input_str[:40]
    # Count sections in report
    summary["insights"] = len(re.findall(r'^## \d', content, re.MULTILINE))
    return summary

def _parse_fact_check_summary(content):
    """Parse fact_check result."""
    summary = {"type": "fact_check", "verdict": "?", "confidence": "?"}
    m = re.search(r'\*\*Verdict:\*\* (.+)', content)
    if m:
        summary["verdict"] = m.group(1).strip()
    m = re.search(r'\*\*Confidence:\*\* (.+)', content)
    if m:
        summary["confidence"] = m.group(1).strip()
    return summary

def _summarize_tool_result(tool, content, input_str):
    """Parse tool result content into a structured summary dict."""
    if not content:
        return {"type": "empty"}
    if content.lstrip().startswith("❌"):
        return {"type": "error", "error": content[:200]}
    if tool == "web_search":
        return _parse_web_search_summary(content)
    if tool in ("fetch_article", "fetch_articles"):
        return _parse_fetch_summary(content)
    if tool in ("reddit_top", "multi_reddit", "reddit_urls", "reddit_search"):
        return _parse_reddit_summary(content)
    if tool == "generate_report":
        return _parse_generate_report_summary(content, input_str)
    if tool == "fact_check":
        return _parse_fact_check_summary(content)
    return {"type": "other", "preview": content[:150]}

def _tool_summary_md(tool, summary, icon, input_str):
    """Return a clean markdown summary (no ASCII art) for a tool result."""
    t = summary.get("type", "other")
    lines = []

    if t == "error":
        return f"{icon} **{tool}** — {summary.get('error', '')[:300]}"
    if t == "empty":
        return f"{icon} **{tool}** — No results"

    if t == "web_search":
        s = summary
        n_search = len(s["search_results"])
        n_fetched = len(s["fetched"])
        n_failed = len(s["failed"])
        lines.append(f"{icon} **web_search** — `{input_str[:50]}`")
        lines.append(f"  Results: {n_search} · Fetched: {n_fetched} · Failed: {n_failed}")
        for a in s["fetched"]:
            lines.append(f"  ✓ {a['title']}")
        for a in s["failed"]:
            url = a.get("url", "").replace("https://", "").replace("http://", "")
            if len(url) > 45:
                url = url[:42] + "..."
            lines.append(f"  ✗ {url}")

    elif t == "fetch":
        s = summary
        n_fetched = len(s["fetched"])
        n_failed = len(s["failed"])
        lines.append(f"{icon} **{tool}** — {n_fetched} fetched, {n_failed} failed")
        for a in s["fetched"]:
            lines.append(f"  ✓ {a['title']}")
        for a in s["failed"]:
            url = a.get("url", "").replace("https://", "").replace("http://", "")
            if len(url) > 45:
                url = url[:42] + "..."
            lines.append(f"  ✗ {url}")

    elif t == "reddit":
        s = summary
        n_posts = len(s["posts"])
        subs = ", ".join(f"{k}({v})" for k, v in sorted(s["subreddits"].items(), key=lambda x: -x[1]))
        lines.append(f"{icon} **{tool}** — {n_posts} posts ({subs})")
        for p in s["posts"]:
            link = f"[{p['title'][:80]}]({p['permalink']})" if p.get("permalink") else p["title"][:80]
            lines.append(f"- {link} — +{p['score']}, {p['comments']} comments, r/{p['sub']}")

    elif t == "report":
        s = summary
        lines.append(f"{icon} **{tool}** — Mode: {s.get('mode', '?')} · Target: {s.get('subreddit', '?')[:40]}")
        if s.get("insights"):
            lines.append(f"  Sections: {s['insights']}")

    elif t == "fact_check":
        s = summary
        lines.append(f"{icon} **{tool}** — Verdict: **{s.get('verdict', '?')}**")
        lines.append(f"  Confidence: {s.get('confidence', '?')}")

    else:
        lines.append(f"{icon} **{tool}** — {summary.get('preview', '')[:200]}")

    return "\n".join(lines) if lines else f"{icon} **{tool}** — (no summary)"

from utils import load_memory, save_memory, save_session, load_session, list_sessions, delete_session, save_routine, load_routine, list_routines, delete_routine

st.set_page_config(page_title="Preciz", layout="wide")

st.markdown("""
<style>
    :root { --sidebar-width: 18rem; }
    section[data-testid="stSidebar"] { width: var(--sidebar-width) !important; }
    section[data-testid="stSidebar"] > div:first-child { padding: 0.3rem 0.8rem !important; }
    section[data-testid="stSidebar"] .stSlider label, 
    section[data-testid="stSidebar"] .stTextInput label,
    section[data-testid="stSidebar"] .stSelectbox label { font-size: 0.75rem !important; margin-bottom: 0 !important; }
    section[data-testid="stSidebar"] .stSlider > div, 
    section[data-testid="stSidebar"] .stTextInput > div,
    section[data-testid="stSidebar"] .stSelectbox > div { margin-bottom: 0 !important; padding-bottom: 0 !important; }
    section[data-testid="stSidebar"] .row-widget { margin: 0.15rem 0 !important; }
    section[data-testid="stSidebar"] .stButton button { padding: 0.2rem 0.5rem !important; font-size: 0.8rem !important; }
    section[data-testid="stSidebar"] hr { margin: 0.3rem 0 !important; }
    section[data-testid="stSidebar"] .stMarkdown { margin: 0.15rem 0 !important; }
    section[data-testid="stSidebar"] .stMarkdown p { font-size: 0.7rem !important; margin: 0 !important; }
    section[data-testid="stSidebar"] h1 { font-size: 1rem !important; margin: 0.2rem 0 !important; }
    .stSlider [data-testid="stThumbValue"] { font-size: 0.7rem !important; }
    .stTextInput input { font-size: 0.8rem !important; padding: 0.2rem 0.4rem !important; }
    .stSelectbox div[data-baseweb="select"] > div { font-size: 0.8rem !important; padding: 0.2rem 0.4rem !important; min-height: 0 !important; }
    .main > div:first-child { padding-bottom: 5.5rem !important; }  /* space for fixed chat input bar at bottom */

    /* Chat input bar: position to the right of sidebar, pinned at bottom */
    [data-testid="stChatInput"] {
        position: fixed !important;
        left: var(--sidebar-width) !important;
        right: 0 !important;
        bottom: 0 !important;
        z-index: 9999 !important;
        background: var(--default-background-color) !important;
        border-top: 1px solid rgba(128,128,128,0.18) !important;
        padding: 0.6rem 1rem !important;
        box-sizing: border-box !important;
        max-width: none !important;
    }
    /* Ensure inner textarea / form spans the available main area width */
    [data-testid="stChatInput"] form,
    [data-testid="stChatInput"] > div {
        max-width: none !important;
        width: 100% !important;
    }
</style>""", unsafe_allow_html=True)

components.html("""
<script>
function positionChatInput() {
    var doc = window.parent.document;
    var sidebar = doc.querySelector('section[data-testid="stSidebar"]');
    // Current Streamlit (1.58+) uses data-testid="stChatInput" for the widget root.
    // Old floating container class no longer exists.
    var input = doc.querySelector('[data-testid="stChatInput"]') ||
                doc.querySelector('.stChatInput') ||
                doc.querySelector('[data-testid*="ChatInput"]');
    if (!input) {
        // legacy fallback
        input = doc.querySelector('.stChatFloatingInputContainer') || doc.querySelector('[data-testid="stChatFloatingInputContainer"]');
    }
    if (sidebar && input) {
        // Climb a few levels to find a good bar container (the stChatInput itself is often the right target now,
        // but some wrappers may constrain width).
        var container = input;
        for (var i = 0; i < 3 && container.parentElement; i++) {
            var p = container.parentElement;
            var testId = p.getAttribute && p.getAttribute('data-testid');
            if (testId && (testId.indexOf('App') !== -1 || testId.indexOf('Main') !== -1 || p.tagName === 'SECTION')) {
                break;
            }
            if (p.offsetWidth > 450) {
                container = p;
                break;
            }
            container = p;
        }
        var left = sidebar.offsetWidth + 'px';
        container.style.position = 'fixed';
        container.style.bottom = '0';
        container.style.left = left;
        container.style.right = '0';
        container.style.zIndex = '9999';
        container.style.background = 'var(--default-background-color)';
        container.style.borderTop = '1px solid rgba(128,128,128,0.18)';
        container.style.padding = '0.6rem 1rem';
        container.style.boxSizing = 'border-box';
        // If we promoted a parent, make sure the actual input widget is happy inside it
        if (input && input !== container) {
            input.style.maxWidth = '100%';
        }
    }
}

function installChatInputPositioning() {
    window.addEventListener('resize', positionChatInput);

    // MutationObserver catches Streamlit reruns, tab switches, streaming inserts etc.
    try {
        var moTarget = window.parent.document.body || window.parent.document.documentElement;
        var observer = new MutationObserver(function() {
            // Debounce a little
            if (window._chatPosTimer) clearTimeout(window._chatPosTimer);
            window._chatPosTimer = setTimeout(positionChatInput, 50);
        });
        observer.observe(moTarget, { childList: true, subtree: true, attributes: false });
    } catch (e) {}

    // Multiple initial shots because Streamlit mounts widgets asynchronously
    setTimeout(positionChatInput, 80);
    setTimeout(positionChatInput, 220);
    setTimeout(positionChatInput, 450);
    setTimeout(positionChatInput, 900);
    setTimeout(positionChatInput, 1600);
}

installChatInputPositioning();
</script>
""", height=0)

mem = load_memory()
st.session_state.setdefault("ttl_days", 7)
st.session_state.setdefault("_suggestions", None)
st.session_state.setdefault("_pending_suggestion", None)
st.session_state.setdefault("session_id", None)
st.session_state.setdefault("chat_messages", [])
st.session_state.setdefault("session_title", None)
st.session_state.setdefault("confirm_delete", None)
st.session_state.setdefault("routines", list_routines())
st.session_state.setdefault("routine_running", None)

with st.sidebar:
    st.title("🧠 Preciz")

    if st.session_state.pop("_force_refresh", False):
        import summarizer.model_utils as mu
        mu._FREE_MODELS_CACHE = []
        free_models = get_free_models(force_refresh=True)
    else:
        free_models = get_free_models()
    if not free_models:
        free_models = [{"id": DEFAULT_MODEL, "name": DEFAULT_MODEL, "context": 0}]
    model_ids = [m["id"] for m in free_models]
    last_model = mem.get("last_model", DEFAULT_MODEL)
    default_idx = next((i for i, m in enumerate(free_models) if m["id"] == last_model), 0)
    def _fmt_model(mid):
        m = next((m for m in free_models if m["id"] == mid), None)
        if not m:
            return mid
        ctx = m.get("context", 0)
        if ctx >= 1_048_576:
            ctx_str = f" ({ctx // 1_048_576}M)"
        elif ctx >= 1024:
            ctx_str = f" ({ctx // 1024}K)"
        else:
            ctx_str = ""
        return f"{m['name']}{ctx_str}"
    model = st.selectbox(
        "Model",
        options=model_ids,
        index=default_idx,
        format_func=_fmt_model,
        key="model",
    )
    if st.button("🔄 Refresh models", use_container_width=True, help="Fetch latest free models from OpenRouter"):
        st.session_state._force_refresh = True
        st.rerun()

    ttl_days = st.slider("Cache TTL", 1, 30, key="ttl_days")

    if st.button("🗑️ New Chat", use_container_width=True):
        st.session_state.session_id = None
        st.session_state.chat_messages = []
        st.session_state.session_title = None
        st.session_state.confirm_delete = None
        st.rerun()

    try:
        _r = _req.get(os.getenv("SEARXNG_URL", "http://localhost:4000"), timeout=2)
        st.markdown("🟢 SearXNG connected")
    except Exception:
        st.markdown("🔴 SearXNG disconnected")

    st.markdown("---")
    st.markdown("#### 💬 Sessions")
    sessions = list_sessions()
    for s in sessions:
        title = s["title"][:40] + ("..." if len(s["title"]) > 40 else "")
        is_current = st.session_state.session_id == s["id"]
        prefix = "📌 " if is_current else "📂 "
        cols = st.columns([4, 1])
        if cols[0].button(f"{prefix}{title}", key=f"sess_{s['id']}", use_container_width=True):
            loaded = load_session(s["id"])
            if loaded:
                st.session_state.session_id = s["id"]
                st.session_state.chat_messages = loaded.get("messages", [])
                st.session_state.session_title = None
                st.session_state.confirm_delete = None
                st.rerun()
        is_pending = st.session_state.confirm_delete == s["id"]
        btn_label = "🗑❓" if is_pending else "🗑"
        if cols[1].button(btn_label, key=f"del_{s['id']}"):
            if is_pending:
                delete_session(s["id"])
                if st.session_state.session_id == s["id"]:
                    st.session_state.session_id = None
                    st.session_state.chat_messages = []
                    st.session_state.session_title = None
                st.session_state.confirm_delete = None
                st.rerun()
            else:
                st.session_state.confirm_delete = s["id"]
                st.rerun()

chat_tab, routines_tab = st.tabs(["💬 Chat", "⏰ Routines"])

with chat_tab:
    st.markdown("#### 💬 Chat with Preciz")

    chat_messages_area = st.container(height=580)  # tall scroll region; input bar is fixed at viewport bottom via CSS+JS
    with chat_messages_area:
        for msg in st.session_state.chat_messages:
            if msg["role"] == "user":
                with st.chat_message("user"):
                    st.markdown(_md(msg["content"]))
            elif msg["role"] == "tool_result":
                tool = msg["tool"]
                content = msg.get("content", "")
                inp = msg.get("input", "")
                is_err = content.lstrip().startswith("❌")
                icon = "❌" if is_err else TOOL_EMOJI.get(tool, "🔧")
                summary = _summarize_tool_result(tool, content, inp)
                summary_md = _tool_summary_md(tool, summary, icon, inp)
                with st.expander(f"{icon} {tool}: {inp[:60]}", expanded=False):
                    st.markdown(_md(summary_md))
            elif msg["role"] == "assistant":
                with st.chat_message("assistant"):
                    st.markdown(_md(msg["content"]))

    # Suggestions buttons (shown after latest assistant response)
    sug = st.session_state.get("_suggestions")
    if sug:
        cols = st.columns(len(sug))
        for i, s in enumerate(sug):
            if cols[i].button(s, use_container_width=True, key=f"sug_{i}"):
                st.session_state._pending_suggestion = s
                st.session_state._suggestions = None
                st.rerun()

    # Auto-process pending suggestion or read chat input
    pending = st.session_state.pop("_pending_suggestion", None)
    prompt = pending if pending else st.chat_input("Ask about markets, stocks, Reddit trends...")
    if prompt:
        if st.session_state.session_id is None:
            st.session_state.session_id = str(uuid.uuid4())[:8]
            st.session_state.chat_messages = []

        st.session_state.chat_messages.append({"role": "user", "content": prompt})
        try:
            with chat_messages_area:
                with st.chat_message("user"):
                    st.markdown(_md(prompt))

                with st.chat_message("assistant"):
                    status_msg = st.empty()
                    status_msg.markdown("⚡ **Waiting for LLM...**")
                    stream_placeholder = st.empty()
                    stream_buffer = ""

                    for event in agent_chat(st.session_state.chat_messages, model=model):
                        if isinstance(event, ToolEvent):
                            if stream_buffer:
                                stream_placeholder.markdown(_md(stream_buffer))
                                stream_buffer = ""
                            tool = event.tool
                            result = event.result
                            inp = event.input
                            is_err = result.lstrip().startswith("❌")
                            icon = "❌" if is_err else TOOL_EMOJI.get(tool, "🔧")
                            status_msg.markdown(f"{icon} **Running {tool}**: `{inp[:80]}`")
                            summary = _summarize_tool_result(tool, result, inp)
                            summary_md = _tool_summary_md(tool, summary, icon, inp)
                            st.session_state.chat_messages.append({
                                "role": "tool_result",
                                "tool": tool,
                                "input": inp,
                                "content": result,
                            })
                            with st.expander(f"{icon} {tool}: {inp[:60]}", expanded=False):
                                st.markdown(_md(summary_md))
                            status_msg.markdown("🤔 **Thinking...**")

                        elif isinstance(event, StreamChunk):
                            stream_buffer += event.text
                            stream_placeholder.markdown(_md(stream_buffer) + "▌")

                        elif isinstance(event, FinalResponse):
                            stream_placeholder.empty()
                            clean_text = re.sub(r'<!--.*?-->', '', event.text, flags=re.DOTALL)
                            safe = _md(clean_text)
                            st.markdown(safe)
                            st.session_state.chat_messages.append({
                                "role": "assistant",
                                "content": clean_text,
                            })
                            suggestions = _parse_suggestions(event.text)
                            st.session_state._suggestions = suggestions if suggestions else None
        finally:
            if st.session_state.session_title is None:
                st.session_state.session_title = prompt[:50]
            session = {
                "id": st.session_state.session_id,
                "title": st.session_state.session_title,
                "model": model,
                "created": datetime.now().isoformat(),
                "updated": datetime.now().isoformat(),
                "messages": st.session_state.chat_messages,
            }
            existing = load_session(st.session_state.session_id)
            if existing:
                session["created"] = existing.get("created", session["created"])
            save_session(session)
            save_memory({**load_memory(), "last_model": model})

        components.html("""
<script>
if (Notification.permission === "granted") {
    new Notification("Preciz Reply", {
        body: "AI has responded to your question.",
        icon: "https://www.redditstatic.com/desktop2x/img/favicon/favicon-96x96.png"
    });
} else if (Notification.permission !== "denied") {
    Notification.requestPermission().then(function(p) {
        if (p === "granted") {
            new Notification("Preciz Reply", {
                body: "AI has responded to your question.",
                icon: "https://www.redditstatic.com/desktop2x/img/favicon/favicon-96x96.png"
            });
        }
    });
}
</script>
""", height=0)
        st.rerun()

with routines_tab:
    st.markdown("#### ⏰ Routines")

    # --- Check for due routines on page load ---
    if "routines_checked" not in st.session_state:
        st.session_state.routines_checked = True
        now = datetime.now(timezone.utc).isoformat()
        for r in st.session_state.routines:
            if r.get("enabled") and r.get("next_run") and r["next_run"] <= now:
                st.info(f"⏰ Routine **{r['name']}** is due — run it below.")

    col1, col2 = st.columns([1, 1])

    with col1:
        st.markdown("### ➕ New Routine")
        new_name = st.text_input("Name", key="routine_name")
        new_prompt = st.text_area("Prompt/Instructions", key="routine_prompt",
                                  placeholder="e.g. Generate a detailed report of r/IndianStreetBets for today's posts...",
                                  height=120)
        interval_opts = {"Every 15 minutes": 15, "Every 30 minutes": 30, "Every 1 hour": 60,
                         "Every 6 hours": 360, "Daily": 1440, "Weekly": 10080}
        new_interval = st.selectbox("Run every", list(interval_opts.keys()), key="routine_interval")

        if st.button("Create Routine", use_container_width=True, type="primary"):
            if new_name.strip() and new_prompt.strip():
                now_iso = datetime.now(timezone.utc).isoformat()
                routine = {
                    "id": str(uuid.uuid4())[:8],
                    "name": new_name.strip(),
                    "prompt": new_prompt.strip(),
                    "interval_minutes": interval_opts[new_interval],
                    "enabled": True,
                    "last_run": None,
                    "next_run": now_iso,
                    "created_at": now_iso,
                    "results": [],
                }
                save_routine(routine)
                st.session_state.routines = list_routines()
                st.rerun()

    with col2:
        st.markdown("### Active Routines")
        active = [r for r in st.session_state.routines if r.get("enabled")]
        if not active:
            st.caption("No active routines. Create one to get started.")
        for r in active:
            n_runs = len(r.get("results", []))
            last = r.get("last_run", "Never")
            if last and last != "Never":
                try:
                    last_dt = datetime.fromisoformat(last)
                    last = last_dt.strftime("%b %d %I:%M %p")
                except Exception:
                    pass
            interval_min = r.get("interval_minutes", 60)
            if interval_min >= 1440:
                schedule_str = f"Every {interval_min // 1440}d"
            elif interval_min >= 60:
                schedule_str = f"Every {interval_min // 60}h"
            else:
                schedule_str = f"Every {interval_min}m"

            with st.container(border=True):
                st.markdown(f"**{r['name']}**")
                st.caption(f"📝 {r['prompt'][:80]}{'...' if len(r['prompt']) > 80 else ''}")
                col_a, col_b, col_c = st.columns([1, 1, 1])
                if col_a.button("▶ Run Now", key=f"run_{r['id']}", use_container_width=True):
                    st.session_state.routine_running = r["id"]
                    st.rerun()
                if col_b.button("📋 Results", key=f"res_{r['id']}", use_container_width=True):
                    st.session_state[f"_show_results_{r['id']}"] = not st.session_state.get(f"_show_results_{r['id']}", False)
                if col_c.button("🗑", key=f"del_r_{r['id']}"):
                    delete_routine(r["id"])
                    st.session_state.routines = list_routines()
                    st.rerun()
                st.caption(f"⏱ {schedule_str}  │  Last: {last}  │  Runs: {n_runs}")

                if st.session_state.get(f"_show_results_{r['id']}", False):
                    for res in r.get("results", [])[-3:]:
                        st.markdown(f"**{res.get('ran_at', '?')}**")
                        st.markdown(res.get("summary", "")[:500])

    # --- Disabled routines ---
    disabled = [r for r in st.session_state.routines if not r.get("enabled")]
    if disabled:
        st.markdown("### ⏸️ Disabled")
        for r in disabled:
            col_a, col_b = st.columns([4, 1])
            with col_a:
                st.caption(f"**{r['name']}** — {r.get('prompt', '')[:60]}")
            with col_b:
                if st.button("🗑", key=f"del_d_{r['id']}"):
                    delete_routine(r["id"])
                    st.session_state.routines = list_routines()
                    st.rerun()

    # --- Run routine if triggered ---
    run_id = st.session_state.get("routine_running")
    if run_id:
        st.session_state.routine_running = None
        routine = load_routine(run_id)
        if routine:
            st.markdown(f"⚡ **Running routine**: {routine['name']}...")
            with st.spinner(f"Generating report for {routine['name']}..."):
                msgs = [{"role": "user", "content": routine["prompt"]}]
                final_text = ""
                try:
                    for event in agent_chat(msgs, model=model):
                        if isinstance(event, FinalResponse):
                            final_text = event.text
                        elif isinstance(event, StreamChunk):
                            pass  # routine runs in background, no streaming UI
                except Exception as e:
                    final_text = f"❌ Routine error: {e}"

                now_iso = datetime.now(timezone.utc).isoformat()
                interval_min = routine.get("interval_minutes", 60)
                next_dt = datetime.now(timezone.utc) + timedelta(minutes=interval_min)

                routine.setdefault("results", []).append({
                    "ran_at": now_iso,
                    "summary": final_text[:2000],
                })
                routine["last_run"] = now_iso
                routine["next_run"] = next_dt.isoformat()
                save_routine(routine)
                st.session_state.routines = list_routines()

                st.success(f"✅ **{routine['name']}** completed!")
                st.markdown(final_text[:2000])

                # Also add result to current chat
                st.session_state.chat_messages.append({
                    "role": "assistant",
                    "content": f"📋 **Routine Report: {routine['name']}**\n\n{final_text[:3000]}",
                })

                rname = routine['name']
                components.html(f"""
<script>
if (Notification.permission === "granted") {{
    new Notification("Preciz Report Ready", {{
        body: "Routine {rname} completed.",
        icon: "https://www.redditstatic.com/desktop2x/img/favicon/favicon-96x96.png"
    }});
}}
</script>
""", height=0)
                st.rerun()
