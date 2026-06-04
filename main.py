import os
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
import streamlit as st

from fetcher.reddit_client import fetch_posts_with_comments
from summarizer.llm_client import summarize_post, generate_final_report, DEFAULT_MODEL
from utils import load_memory, save_memory, save_report, get_cached_summary, set_cached_summary, clear_cache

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

with st.sidebar:
    st.title("Redisum")
    subreddit = st.text_input("Subreddit", key="subreddit")
    time_filter = st.selectbox("Range", ["1d", "5d", "7d", "30d", "1y", "all"], key="time_filter")
    post_limit = st.slider("Posts", 3, 50, key="post_limit")
    comment_limit = st.slider("Comments", 3, 20, key="comment_limit")
    model = st.text_input("Model", key="model")
    ttl_days = st.slider("Cache TTL", 1, 30, key="ttl_days")
    run_btn = st.button("Run Analysis", type="primary", use_container_width=True)
    st.divider()
    if st.button("🗑 Clear Cache", use_container_width=True):
        clear_cache()
        st.rerun()
    st.caption("Need creds?")
    st.markdown("[Reddit App](https://www.reddit.com/prefs/apps) · [OpenRouter](https://openrouter.ai/keys)")

tab_report, tab_history = st.tabs(["Report", "History"])

with tab_history:
    mem = load_memory()
    if mem["run_log"]:
        for entry in reversed(mem["run_log"]):
            cols = st.columns([2, 1, 1, 0.5, 0.5])
            cols[0].write(f"**r/{entry.get('subreddit', '?')}**")
            cols[1].write(entry.get("period", "—"))
            cols[2].write(entry.get("date", "—"))
            fp = entry.get("file", "")
            cols[3].write(f"[📄](/{fp})" if fp else "—")
            if cols[4].button("↻", key=f"rr_{entry.get('date')}_{entry.get('subreddit')}"):
                for k in ("subreddit","time_filter","post_limit","comment_limit","model","ttl_days"):
                    if k in entry:
                        st.session_state[k] = entry[k]
                st.session_state["auto_run"] = True
                st.rerun()
    else:
        st.info("No runs yet.")

report_placeholder = tab_report.empty()

if run_btn or st.session_state.pop("auto_run", False):
    if not subreddit.strip():
        st.error("Enter a subreddit name.")
        st.stop()

    memory = load_memory()
    report_placeholder.empty()

    with tab_report:
        status = st.status("Fetching posts...", expanded=True)
        status.write(f"📥 Fetching {post_limit} posts from r/{subreddit} ({time_filter})...")
        posts = fetch_posts_with_comments(
            subreddit_name=subreddit.strip(),
            time_filter=time_filter,
            post_limit=post_limit,
            comment_limit=comment_limit,
        )
        for i, p in enumerate(posts):
            st.caption(f"    {i+1}. {p['title'][:55]:55s} ✅ ({len(p['comments'])} comments)")
        status.write(f"✅ Fetched {len(posts)} posts with comments")

        status.write("🧠 Checking cache and summarizing...")
        analyses = []
        cache_hits = 0
        fresh_count = 0
        summary_placeholders = [st.empty() for _ in posts]
        for i, p in enumerate(posts):
            summary_placeholders[i].markdown(f"    {i+1}. {p['title'][:55]:55s} ⏳ checking cache...")

        with ThreadPoolExecutor(max_workers=5) as executor:
            fut_map = {}
            for i, post in enumerate(posts):
                cached = get_cached_summary(post["id"], subreddit, ttl_days)
                if cached:
                    analyses.append({"id": post["id"], "title": post["title"], "summary": cached})
                    cache_hits += 1
                    summary_placeholders[i].markdown(f"    {i+1}. {post['title'][:55]:55s} 📦 cached")
                else:
                    summary_placeholders[i].markdown(f"    {i+1}. {post['title'][:55]:55s} 🧠 LLM processing...")
                    fut = executor.submit(summarize_post, post, model)
                    fut_map[fut] = (post, i)

            if fut_map:
                total_fresh = len(fut_map)
                for future in as_completed(fut_map):
                    post, idx = fut_map[future]
                    try:
                        summary = future.result()
                        set_cached_summary(post["id"], subreddit, post["title"], summary)
                        analyses.append({"id": post["id"], "title": post["title"], "summary": summary})
                        fresh_count += 1
                        summary_placeholders[idx].markdown(f"    {idx+1}. {post['title'][:55]:55s} ✅ ({len(summary)} chars)")
                    except Exception as e:
                        analyses.append({"id": post["id"], "title": post["title"], "summary": f"*Error: {e}*"})
                        summary_placeholders[idx].markdown(f"    {idx+1}. {post['title'][:55]:55s} ❌ error")

        for ph in summary_placeholders:
            ph.empty()

        status.write("📊 Generating final report...")
        posts_index = "\n".join(
            f"- {p['title']} | {p['permalink']} | u/{p['author']} | score={p['score']} | comments={p['num_comments']}"
            for p in posts
        )
        try:
            report = generate_final_report(subreddit, time_filter, analyses, posts_index, model)
        except Exception as e:
            st.error(f"Failed to generate final report: {e}")
            st.stop()

        filepath = save_report(subreddit, time_filter, report)

        run_entry = {
            "subreddit": subreddit,
            "period": time_filter,
            "post_limit": post_limit,
            "comment_limit": comment_limit,
            "model": model,
            "ttl_days": ttl_days,
            "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "file": filepath,
            "posts_analyzed": len(analyses),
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

        status.update(label=f"✅ Complete — {len(analyses)} posts analyzed", state="complete", expanded=False)

        saved = cache_hits * 20
        st.info(f"📊 **{len(analyses)} posts** — {cache_hits} cached, {fresh_count} fresh ⏱ Saved ~{saved}s")

        st.markdown(report)
        with open(filepath) as f:
            st.download_button(
                label="📥 Download Markdown Report",
                data=f.read(),
                file_name=os.path.basename(filepath),
                mime="text/markdown",
                use_container_width=True,
            )
