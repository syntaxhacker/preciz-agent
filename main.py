import os
from datetime import datetime
import streamlit as st
import streamlit.components.v1 as components
import requests as _req

from fetcher.reddit_client import fetch_posts_with_comments, search_posts, fetch_multi_subreddit, fetch_posts_by_urls
from fetcher.web_search import search_news
from fetcher.article_extractor import fetch_article_content
from summarizer.llm_client import DEFAULT_MODEL, generate_complete_report
from summarizer.model_utils import choose_strategy
from utils import load_memory, save_memory, save_report


def fmt_date(raw):
    if not raw:
        return "—"
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw, fmt).strftime("%b %d, %Y %H:%M")
        except ValueError:
            continue
    return raw[:16]

st.set_page_config(page_title="Reddit Investor Summary", layout="wide")

st.markdown("""
<style>
    section[data-testid="stSidebar"] { width: 18rem !important; }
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
</style>
""", unsafe_allow_html=True)

mem = load_memory()
for k, v in mem.get("last_params", {}).items():
    st.session_state.setdefault(k, v)
st.session_state.setdefault("subreddit", "wallstreetbets")
st.session_state.setdefault("time_filter", "7d")
st.session_state.setdefault("post_limit", 10)
st.session_state.setdefault("comment_limit", 10)
st.session_state.setdefault("model", DEFAULT_MODEL)
st.session_state.setdefault("ttl_days", 7)
st.session_state.setdefault("mode", "📊 Top Posts")
st.session_state.setdefault("query", "")
st.session_state.setdefault("fetch_full", False)
st.session_state.setdefault("urls", "")

with st.sidebar:
    st.title("Redisum")
    mode = st.radio("Mode", ["📊 Top Posts", "🔎 Search", "🌐 Web News", "🔗 Reddit URLs", "⚖️ Multi-Sub"], horizontal=True, key="mode")
    if mode == "🌐 Web News":
        subreddit = st.text_input("Subreddit (optional)", key="subreddit", value="")
        query = st.text_input("Query", key="query", value="")
    elif mode == "🔗 Reddit URLs":
        urls_input = st.text_area("Reddit post URLs (one per line)", key="urls", height=120)
        subreddit = "Custom URLs"
        query = None
    else:
        label = "Subreddits (comma-sep)" if mode == "⚖️ Multi-Sub" else "Subreddit"
        subreddit = st.text_input(label, key="subreddit")
        if mode == "🔎 Search":
            query = st.text_input("Query", key="query")
        else:
            query = None
    if mode == "🌐 Web News":
        post_limit = st.slider("Articles", 3, 50, key="post_limit")
        fetch_full = st.checkbox("📄 Fetch full article content", value=False, key="fetch_full")
        try:
            _r = _req.get(os.getenv("SEARXNG_URL", "http://localhost:4000"), timeout=2)
            st.markdown("🟢 SearXNG connected")
        except Exception:
            st.markdown("🔴 SearXNG disconnected")
        time_filter = "7d"
        comment_limit = 0
    else:
        time_filter = st.selectbox("Range", ["1d", "5d", "7d", "30d", "1y", "all"], key="time_filter")
        post_limit = st.slider("Posts", 3, 50, key="post_limit")
        comment_limit = st.slider("Comments", 3, 20, key="comment_limit")
    model = st.text_input("Model", key="model")
    ttl_days = st.slider("Cache TTL", 1, 30, key="ttl_days")
    run_btn = st.button("Run Analysis", type="primary", use_container_width=True)

tab_report, tab_history = st.tabs(["Report", "History"])

with tab_history:
    st.markdown("""
    <style>
        div[data-testid="column"] { gap: 0.3rem !important; }
        div[data-testid="column"] > div { font-size: 0.8rem !important; }
        div[data-testid="stPopover"] button { font-size: 0.75rem !important; padding: 0.1rem 0.3rem !important; min-height: 0 !important; }
        .hist-row .stButton button { font-size: 0.75rem !important; padding: 0.1rem 0.3rem !important; min-height: 0 !important; }
    </style>
    """, unsafe_allow_html=True)
    mem = load_memory()
    if mem["run_log"]:
        last = fmt_date(mem["run_log"][-1].get("date", ""))
        st.caption(f"Last run: {last} · {len(mem['run_log'])} total")
        to_del = []
        for entry in reversed(mem["run_log"]):
            is_err = entry.get("error", False)
            fp = entry.get("file", "")
            uid = f"{fp}_{entry.get('subreddit', '')}"
            cols = st.columns([1.8, 0.8, 1.2, 0.6, 0.6, 0.4])
            prefix = "❌ " if is_err else ""
            cols[0].markdown(f"{prefix}**r/{entry.get('subreddit', '?')}**")
            cols[1].markdown(f"`{entry.get('period', '—')}`")
            cols[2].markdown(f"<span style='font-size:0.72rem'>{fmt_date(entry.get('date', ''))}</span>", unsafe_allow_html=True)
            with cols[3]:
                if fp and os.path.exists(fp):
                    with st.popover("📖"):
                        with open(fp) as f:
                            st.markdown(f.read())
                else:
                    st.write("—")
            if cols[4].button("↻", key=f"rr_{uid}", disabled=is_err):
                for k in ("subreddit","time_filter","post_limit","comment_limit","model","ttl_days"):
                    if k in entry:
                        st.session_state[k] = entry[k]
                st.session_state["auto_run"] = True
                st.rerun()
            if cols[5].button("🗑", key=f"del_{uid}"):
                to_del.append(entry)
        if to_del:
            for d in to_del:
                mem["run_log"].remove(d)
            save_memory(mem)
            st.rerun()
    else:
        st.info("No runs yet.")

report_placeholder = tab_report.empty()

if run_btn or st.session_state.pop("auto_run", False):
    if mode not in ("🌐 Web News", "🔗 Reddit URLs") and not subreddit.strip():
        st.error("Enter a subreddit name.")
        st.stop()

    if mode == "🔗 Reddit URLs":
        urls = [u.strip() for u in st.session_state.get("urls", "").split("\n") if u.strip()]
        if not urls:
            st.error("Enter at least one Reddit post URL.")
            st.stop()
    elif mode in ("🔎 Search", "🌐 Web News") and not (query or "").strip():
        st.error("Enter a search query.")
        st.stop()

    memory = load_memory()
    report_placeholder.empty()

    with tab_report:
        status = st.status("Fetching posts...", expanded=True)

        if mode == "🌐 Web News":
            status.write(f"🌐 Searching news for '{query}'...")
            try:
                posts = search_news(query.strip(), limit=post_limit)
            except Exception as e:
                st.error(f"SearXNG error: {e}. Make sure SearXNG is running (default: http://localhost:4000)")
                st.stop()
        elif mode == "🔗 Reddit URLs":
            status.write(f"🔗 Fetching {len(urls)} Reddit posts...")
            posts = fetch_posts_by_urls(urls, comment_limit=comment_limit)
        elif mode == "🔎 Search":
            status.write(f"🔎 Searching '{query}' in r/{subreddit} ({time_filter})...")
            posts = search_posts(subreddit.strip(), query.strip(), time_filter, post_limit, comment_limit)
        elif mode == "⚖️ Multi-Sub":
            status.write(f"📊 Fetching top posts from {subreddit} ({time_filter})...")
            posts = fetch_multi_subreddit(subreddit, time_filter, post_limit, comment_limit)
        else:
            status.write(f"📥 Fetching {post_limit} posts from r/{subreddit} ({time_filter})...")
            posts = fetch_posts_with_comments(
                subreddit_name=subreddit.strip(),
                time_filter=time_filter,
                post_limit=post_limit,
                comment_limit=comment_limit,
            )
        if mode == "🌐 Web News":
            st.caption(f"🌐 {len(posts)} news articles")
            status.write(f"✅ Fetched {len(posts)} news articles")
        else:
            for i, p in enumerate(posts):
                n = len(p.get("comments", []))
                st.caption(f"    {i+1}. {p['title']} ✅ ({n} comments)")
            status.write(f"✅ Fetched {len(posts)} posts")

        if mode == "🌐 Web News" and st.session_state.get("fetch_full", False):
            status.write("📄 Fetching full article content...")
            total_snippets = sum(len(p.get("selftext", "")) for p in posts)
            bar = st.progress(0, text="")
            success = 0
            n = len(posts)
            for i, p in enumerate(posts):
                url = p.get("url") or p.get("permalink", "")
                if url:
                    article = fetch_article_content(url)
                    if article.get("content"):
                        p["selftext"] = article["content"]
                        p["_full_content"] = True
                        p["_title_from_scrape"] = article.get("title", "")
                        success += 1
                pct = (i + 1) / n
                blocks = "█" * (i + 1) + "░" * (n - i - 1)
                bar.progress(pct, text=f"[{blocks}] {i+1}/{n} — {p['title'][:80]}")
            total_full = sum(len(p.get("selftext", "")) for p in posts)
            diff = total_full - total_snippets
            bar.empty()
            status.write(f"📄 ✅ Full: {success}, ⚠️ Snippet: {n-success}  ({'+' if diff >= 0 else ''}{diff:,} chars)")

        strat = choose_strategy(posts, model)
        if strat["mode"] == "one_shot":
            status.write(f"📊 One-shot (all {len(posts)} posts, ~{strat.get('estimated_tokens', 0):,} tokens)")
        else:
            status.write(f"📊 Batch mode ({strat['batches']} rounds of ~{strat['batch_size']} posts, ~{strat.get('estimated_tokens', 0):,} tokens)")

        status.update(label="🧠 Generating complete report...")
        status.write("🧠 Calling LLM with posts...")

        report = None
        try:
            report = generate_complete_report(
                posts, (subreddit or "").strip() or ("Web News" if mode == "🌐 Web News" else "Custom URLs"),
                time_filter, model,
                mode=mode, query=query,
                subreddits=subreddit if mode == "⚖️ Multi-Sub" else None,
            )
        except Exception as e:
            st.error(f"Failed to generate report: {e}")

        filepath = save_report(subreddit, time_filter, report or "*LLM call failed*")

        run_entry = {
            "subreddit": subreddit,
            "period": time_filter,
            "post_limit": post_limit,
            "comment_limit": comment_limit,
            "model": model,
            "ttl_days": ttl_days,
            "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "file": filepath,
            "posts_analyzed": len(posts),
            "error": report is None,
        }
        memory["run_log"].append(run_entry)
        memory["last_params"] = {
            "subreddit": run_entry["subreddit"],
            "time_filter": run_entry["period"],
            "post_limit": run_entry["post_limit"],
            "comment_limit": run_entry["comment_limit"],
            "model": run_entry["model"],
            "ttl_days": run_entry["ttl_days"],
        }
        save_memory(memory)

        if report is None:
            status.update(label=f"❌ Report failed — {len(posts)} posts fetched", state="error", expanded=False)
            st.stop()

        status.update(label=f"✅ Complete — {len(posts)} posts analyzed", state="complete", expanded=False)

        st.markdown(report)
        with open(filepath) as f:
            st.download_button(
                label="📥 Download Markdown Report",
                data=f.read(),
                file_name=os.path.basename(filepath),
                mime="text/markdown",
                use_container_width=True,
            )

        label = query if mode in ("🌐 Web News", "🔎 Search") else (f"{len(urls)} URLs" if mode == "🔗 Reddit URLs" else f"r/{subreddit}")
        body_type = "URLs" if mode == "🔗 Reddit URLs" else ("articles" if mode == "🌐 Web News" else "posts")
        components.html(f"""
<script>
if (Notification.permission === "granted") {{
    new Notification("Redisum Report Ready", {{
        body: "{label} ({time_filter}) — {len(posts)} {body_type}",
        icon: "https://www.redditstatic.com/desktop2x/img/favicon/favicon-96x96.png"
    }});
}} else if (Notification.permission !== "denied") {{
    Notification.requestPermission().then(function(p) {{
        if (p === "granted") {{
            new Notification("Redisum Report Ready", {{
                body: "{label} ({time_filter}) — {len(posts)} {body_type}",
                icon: "https://www.redditstatic.com/desktop2x/img/favicon/favicon-96x96.png"
            }});
        }}
    }});
}}
</script>
""", height=0)
