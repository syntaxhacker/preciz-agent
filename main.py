import os
from datetime import datetime
import streamlit as st
import streamlit.components.v1 as components

from fetcher.reddit_client import fetch_posts_with_comments
from summarizer.llm_client import DEFAULT_MODEL, generate_complete_report
from utils import load_memory, save_memory, save_report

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
    st.caption("Need creds?")
    st.markdown("[Reddit App](https://www.reddit.com/prefs/apps) · [OpenRouter](https://openrouter.ai/keys)")

tab_report, tab_history = st.tabs(["Report", "History"])

with tab_history:
    mem = load_memory()
    if mem["run_log"]:
        for entry in reversed(mem["run_log"]):
            is_err = entry.get("error", False)
            cols = st.columns([2, 1, 1, 0.5, 0.5])
            prefix = "❌ " if is_err else ""
            cols[0].write(f"{prefix}**r/{entry.get('subreddit', '?')}**")
            cols[1].write(entry.get("period", "—"))
            cols[2].write(entry.get("date", "—"))
            fp = entry.get("file", "")
            cols[3].write(f"[📄](/{fp})" if fp else "—")
            if cols[4].button("↻", key=f"rr_{entry.get('date')}_{entry.get('subreddit')}", disabled=is_err):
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

        status.update(label="🧠 Generating complete report...")
        status.write("🧠 Calling LLM with all posts + comments...")

        report = None
        try:
            report = generate_complete_report(posts, subreddit, time_filter, model)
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

        components.html(f"""
<script>
if (Notification.permission === "granted") {{
    new Notification("Redisum Report Ready", {{
        body: "r/{subreddit} ({time_filter}) — {len(posts)} posts analyzed",
        icon: "https://www.redditstatic.com/desktop2x/img/favicon/favicon-96x96.png"
    }});
}} else if (Notification.permission !== "denied") {{
    Notification.requestPermission().then(function(p) {{
        if (p === "granted") {{
            new Notification("Redisum Report Ready", {{
                body: "r/{subreddit} ({time_filter}) — {len(posts)} posts analyzed",
                icon: "https://www.redditstatic.com/desktop2x/img/favicon/favicon-96x96.png"
            }});
        }}
    }});
}}
</script>
""", height=0)
