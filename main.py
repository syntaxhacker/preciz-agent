import os
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
import streamlit as st

from fetcher.reddit_client import fetch_posts_with_comments
from summarizer.llm_client import summarize_post, generate_final_report, DEFAULT_MODEL
from utils import load_memory, save_memory, save_report

st.set_page_config(page_title="Reddit Investor Summary", layout="wide")

with st.sidebar:
    st.title("Reddit Investor Summary")
    subreddit = st.text_input("Subreddit", value="wallstreetbets")
    time_filter = st.selectbox("Time Range", ["1d", "5d", "7d", "30d", "1y", "all"], index=2)
    post_limit = st.slider("Posts to Analyze", 3, 50, 10)
    comment_limit = st.slider("Top Comments per Post", 3, 20, 10)
    model = st.text_input("OpenRouter Model", value=DEFAULT_MODEL)
    run_btn = st.button("Run Analysis", type="primary", use_container_width=True)

    st.divider()
    st.caption("Need creds?")
    st.markdown("[Reddit App](https://www.reddit.com/prefs/apps) → create app → copy **client_id** (under name) and **secret**")
    st.markdown("[OpenRouter Keys](https://openrouter.ai/keys) → create key → paste here")

tab_report, tab_history = st.tabs(["Report", "History"])

with tab_history:
    memory = load_memory()
    if memory["run_log"]:
        for entry in reversed(memory["run_log"]):
            cols = st.columns([2, 1, 1, 2])
            cols[0].write(f"**r/{entry.get('subreddit', '?')}**")
            cols[1].write(entry.get("period", "—"))
            cols[2].write(entry.get("date", "—"))
            filepath = entry.get("file", "")
            cols[3].write(f"[📄 {filepath}](/{filepath})" if filepath else "—")
    else:
        st.info("No runs yet.")

report_placeholder = tab_report.empty()

if run_btn:
    if not subreddit.strip():
        st.error("Enter a subreddit name.")
        st.stop()

    memory = load_memory()
    report_placeholder.empty()

    with tab_report:
        status = st.status("Fetching posts...", expanded=True)

        status.write("📥 Fetching top posts from Reddit...")
        posts = fetch_posts_with_comments(
            subreddit_name=subreddit.strip(),
            time_filter=time_filter,
            post_limit=post_limit,
            comment_limit=comment_limit,
        )
        status.write(f"✅ Fetched {len(posts)} posts with comments")

        new_posts = [p for p in posts if p["id"] not in memory["seen_posts"]]
        if not new_posts:
            status.update(label="No new posts to summarize", state="complete")
            st.info("All posts already summarized. Try a different time range or subreddit.")
            st.stop()

        status.write(f"🧠 Summarizing {len(new_posts)} new posts in parallel...")
        analyses = []
        progress_bar = st.progress(0, text="Summarizing posts...")

        with ThreadPoolExecutor(max_workers=5) as executor:
            fut_map = {executor.submit(summarize_post, p, model): p for p in new_posts}
            for i, future in enumerate(as_completed(fut_map)):
                post = fut_map[future]
                try:
                    summary = future.result()
                    analyses.append({"id": post["id"], "title": post["title"], "summary": summary})
                except Exception as e:
                    analyses.append({"id": post["id"], "title": post["title"], "summary": f"*Error: {e}*"})
                progress_bar.progress((i + 1) / len(fut_map), text=f"Summarized {i+1}/{len(fut_map)} posts")

        status.write("📊 Generating final report...")
        try:
            report = generate_final_report(subreddit, time_filter, analyses, model)
        except Exception as e:
            st.error(f"Failed to generate final report: {e}")
            st.stop()

        filepath = save_report(subreddit, time_filter, report)

        seen_ids = set(memory["seen_posts"])
        seen_ids.update(a["id"] for a in analyses)
        memory["seen_posts"] = list(seen_ids)
        memory["run_log"].append({
            "subreddit": subreddit,
            "period": time_filter,
            "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "file": filepath,
            "posts_analyzed": len(analyses),
            "model": model,
        })
        save_memory(memory)

        status.update(label=f"✅ Complete — {len(analyses)} posts analyzed", state="complete", expanded=False)
        progress_bar.empty()

        st.markdown(report)
        with open(filepath) as f:
            st.download_button(
                label="📥 Download Markdown Report",
                data=f.read(),
                file_name=os.path.basename(filepath),
                mime="text/markdown",
                use_container_width=True,
            )
