import json
import os
import time
from openai import OpenAI
from openai import RateLimitError
from dotenv import load_dotenv

load_dotenv()

DEFAULT_MODEL = "openrouter/owl-alpha"
_MAX_RETRIES = 3

def get_client():
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise ValueError("OPENROUTER_API_KEY not set in .env")
    return OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key,
        default_headers={
            "HTTP-Referer": "https://github.com/syntaxhacker/redisum",
            "X-Title": "Reddit Investor Summary",
        },
    )

def _call_llm(messages, model, max_tokens):
    client = get_client()
    model = model or os.getenv("OPENROUTER_MODEL", DEFAULT_MODEL)
    for attempt in range(_MAX_RETRIES):
        try:
            response = client.chat.completions.create(
                model=model, messages=messages, temperature=0.3, max_tokens=max_tokens,
            )
            if hasattr(response, "error") and response.error:
                err = response.error
                if attempt < _MAX_RETRIES - 1:
                    wait = 2 ** attempt
                    time.sleep(wait)
                    continue
                raise RuntimeError(f"OpenRouter error after {_MAX_RETRIES} retries: {err}")
            if not response.choices or response.choices[0].message is None:
                raise RuntimeError(f"Empty choices in response: {response}")
            msg = response.choices[0].message
            content = msg.content
            if content is None:
                content = getattr(msg, "reasoning", None)
            if content is None:
                raise RuntimeError(f"Model returned null content (refusal/filter): {response}")
            return content
        except RateLimitError:
            if attempt < _MAX_RETRIES - 1:
                time.sleep(2 ** attempt)
                continue
            raise
    raise RuntimeError("Max retries exceeded")


def _call_llm_json(messages, model):
    client = get_client()
    model = model or os.getenv("OPENROUTER_MODEL", DEFAULT_MODEL)
    for attempt in range(_MAX_RETRIES):
        try:
            response = client.chat.completions.create(
                model=model, messages=messages, temperature=0.3,
                max_tokens=8000, response_format={"type": "json_object"},
            )
            if hasattr(response, "error") and response.error:
                if attempt < _MAX_RETRIES - 1:
                    time.sleep(2 ** attempt)
                    continue
                raise RuntimeError(f"OpenRouter error: {response.error}")
            content = response.choices[0].message.content
            if content is None:
                if attempt < _MAX_RETRIES - 1:
                    time.sleep(2 ** attempt)
                    continue
                raise RuntimeError("Model returned null content")
            return json.loads(content)
        except Exception:
            if attempt < _MAX_RETRIES - 1:
                time.sleep(2 ** attempt)
                continue
            # Fallback: try without response_format
            try:
                content = _call_llm(messages, model, max_tokens=8000)
                return json.loads(content)
            except Exception:
                return {"summaries": []}
    raise RuntimeError("Max retries exceeded")


def summarize_post(post_data, model=None):
    from .prompts import POST_SUMMARY_SYSTEM, POST_SUMMARY_USER

    comments_text = "\n".join(
        f"- {c['author']} (+{c['score']}): {c['body']}"
        for c in post_data.get("comments", [])
    ) or "No comments available."

    return _call_llm(
        messages=[
            {"role": "system", "content": POST_SUMMARY_SYSTEM},
            {"role": "user", "content": POST_SUMMARY_USER.format(
                title=post_data["title"],
                author=post_data.get("author", "[deleted]"),
                score=post_data["score"],
                num_comments=post_data["num_comments"],
                selftext=post_data.get("selftext", "") or "No text content.",
                comments=comments_text,
            )},
        ],
        model=model,
        max_tokens=1500,
    )

def generate_final_report(subreddit, time_filter, analyses, posts_index=None, model=None):
    from .prompts import FINAL_REPORT_SYSTEM, FINAL_REPORT_USER

    analyses_text = "\n\n---\n\n".join(
        f"### Post: {a['title']}\n{a['summary']}" for a in analyses
    )

    if posts_index is None:
        posts_index = "\n".join(
            f"- {a['title']} (no URL)" for a in analyses
        )

    return _call_llm(
        messages=[
            {"role": "system", "content": FINAL_REPORT_SYSTEM},
            {"role": "user", "content": FINAL_REPORT_USER.format(
                subreddit=subreddit, time_filter=time_filter,
                analyses=analyses_text, posts_index=posts_index,
            )},
        ],
        model=model,
        max_tokens=3000,
    )

def generate_complete_report(posts, subreddit, time_filter, model=None, mode="top", query=None, subreddits=None):
    from .model_utils import choose_strategy

    mode_map = {
        "📊 Top Posts": "top",
        "🔎 Search": "search",
        "🌐 Web News": "webnews",
        "🔗 Reddit URLs": "urls",
        "⚖️ Multi-Sub": "multi",
    }
    mode = mode_map.get(mode, mode)

    strategy = choose_strategy(posts, model)

    if strategy["mode"] == "one_shot":
        return _generate_one_shot(posts, subreddit, time_filter, model, strategy, mode=mode, query=query, subreddits=subreddits)
    else:
        return _generate_batch(posts, subreddit, time_filter, model, strategy, mode=mode, query=query, subreddits=subreddits)


def _generate_one_shot(posts, subreddit, time_filter, model, strategy, mode="top", query=None, subreddits=None):
    from .prompts import (
        COMPLETE_REPORT_SYSTEM, COMPLETE_REPORT_USER,
        WEB_NEWS_REPORT_SYSTEM, WEB_NEWS_REPORT_USER,
        MULTI_REPORT_SYSTEM, MULTI_REPORT_USER,
    )

    MAX_COMMENT_CHARS = 1000
    post_blocks = []
    for i, p in enumerate(posts, 1):
        sub_tag = f" | r/{p.get('subreddit_name', subreddit)}" if mode == "multi" else ""
        if mode == "webnews":
            quality = p.get("_full_content", False)
            badge = "✅ Full Content" if quality else "⚠️ Snippet Only"
            published = p.get("published", p.get("created_utc", ""))
            if isinstance(published, (int, float)):
                from datetime import datetime
                published = datetime.fromtimestamp(published).strftime("%Y-%m-%d")
            post_block = f"""### {i}. {p['title']}
**Source:** {p.get('author', 'news')} | **Published:** {published} | **Quality:** {badge}
**URL:** {p.get('permalink', 'N/A')}

**Content:**
{p.get('selftext', '') or 'No content available.'}"""
        else:
            comments_lines = []
            for c in p.get("comments", []):
                body = c.get("body", "")
                if len(body) > MAX_COMMENT_CHARS:
                    body = body[:MAX_COMMENT_CHARS] + "... [truncated]"
                comments_lines.append(
                    f"- u/{c.get('author', '[deleted]')} (+{c.get('score', 0)}): {body}"
                )
            comments_text = "\n".join(comments_lines) or "No comments available."
            post_block = f"""### Post {i}: {p['title']}
**Author:** u/{p.get('author', '[deleted]')} | **Score:** {p['score']} | **Comments:** {p['num_comments']}{sub_tag}
**URL:** {p.get('permalink', 'N/A')}

**Content:**
{p.get('selftext', '') or 'No text content.'}

**Top Comments:**
{comments_text}"""
        post_blocks.append(post_block)

    posts_section = "\n\n".join(post_blocks)

    if mode in ("search", "urls") and query:
        header = f"🔍 '{query}' in r/{subreddit}"
    elif mode == "webnews" and query:
        header = f"🌐 Web News: {query}"
    elif mode == "multi":
        names = [s.strip() for s in subreddits.split(",") if s.strip()] if subreddits else [subreddit]
        header = "📊 " + " + ".join(f"r/{n}" for n in names)
    else:
        header = f"r/{subreddit}"

    if mode == "webnews":
        sys_prompt = WEB_NEWS_REPORT_SYSTEM
        user_prompt = WEB_NEWS_REPORT_USER.format(
            query=query or subreddit, time_filter=time_filter, posts_section=posts_section,
        )
    elif mode == "multi":
        sys_prompt = MULTI_REPORT_SYSTEM
        user_prompt = MULTI_REPORT_USER.format(
            subreddits_header=header, time_filter=time_filter, posts_section=posts_section,
        )
    elif mode == "urls":
        from .prompts import GENERIC_REPORT_SYSTEM, GENERIC_REPORT_USER
        sys_prompt = GENERIC_REPORT_SYSTEM
        user_prompt = GENERIC_REPORT_USER.format(
            subreddit=header, time_filter=time_filter, posts_section=posts_section,
        )
    else:
        sys_prompt = COMPLETE_REPORT_SYSTEM
        user_prompt = COMPLETE_REPORT_USER.format(
            subreddit=header, time_filter=time_filter, posts_section=posts_section,
        )

    return _call_llm(
        messages=[{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_prompt}],
        model=model,
        max_tokens=strategy["max_tokens"],
    )


def _generate_batch(posts, subreddit, time_filter, model, strategy, mode="top", query=None, subreddits=None):
    from .prompts import (
        BATCH_SUMMARIZE_SYSTEM, BATCH_SUMMARIZE_USER,
        BATCH_SUMMARIZE_NEWS_SYSTEM, BATCH_SUMMARIZE_NEWS_USER,
        BATCH_SYNTHESIS_SYSTEM, BATCH_SYNTHESIS_USER,
        BATCH_SYNTHESIS_NEWS_SYSTEM, BATCH_SYNTHESIS_NEWS_USER,
    )
    batch_size = strategy["batch_size"]
    all_summaries = []

    for start in range(0, len(posts), batch_size):
        batch = posts[start:start + batch_size]
        post_blocks = _format_post_blocks(batch, mode=mode, subreddit=subreddit)
        posts_section = "\n\n".join(post_blocks)
        batch_sys = BATCH_SUMMARIZE_NEWS_SYSTEM if mode == "webnews" else BATCH_SUMMARIZE_SYSTEM
        batch_user = BATCH_SUMMARIZE_NEWS_USER if mode == "webnews" else BATCH_SUMMARIZE_USER
        result = _call_llm_json(
            messages=[
                {"role": "system", "content": batch_sys},
                {"role": "user", "content": batch_user.format(
                    posts_section=posts_section,
                )},
            ],
            model=model,
        )
        all_summaries.extend(result.get("summaries", []))

    all_summaries_text = json.dumps(all_summaries, indent=2)

    if mode in ("search", "urls") and query:
        header = f"🔍 '{query}' in r/{subreddit}"
    elif mode == "webnews" and query:
        header = f"🌐 Web News: {query}"
    elif mode == "multi":
        names = [s.strip() for s in subreddits.split(",") if s.strip()] if subreddits else [subreddit]
        header = "📊 " + " + ".join(f"r/{n}" for n in names)
    else:
        header = f"r/{subreddit}"

    if mode == "webnews":
        synthesis_sys = BATCH_SYNTHESIS_NEWS_SYSTEM
        synthesis_user = BATCH_SYNTHESIS_NEWS_USER.format(
            query=query or subreddit, time_filter=time_filter,
            all_summaries=all_summaries_text,
        )
    elif mode == "multi":
        from .prompts import MULTI_REPORT_SYSTEM, MULTI_REPORT_USER
        synthesis_sys = MULTI_REPORT_SYSTEM
        synthesis_user = MULTI_REPORT_USER.format(
            subreddits_header=header, time_filter=time_filter, posts_section=all_summaries_text,
        )
    elif mode == "urls":
        from .prompts import GENERIC_REPORT_SYSTEM, GENERIC_REPORT_USER
        synthesis_sys = GENERIC_REPORT_SYSTEM
        synthesis_user = GENERIC_REPORT_USER.format(
            subreddit=header, time_filter=time_filter, posts_section=all_summaries_text,
        )
    else:
        synthesis_sys = BATCH_SYNTHESIS_SYSTEM
        synthesis_user = BATCH_SYNTHESIS_USER.format(
            subreddit=header, time_filter=time_filter,
            all_summaries=all_summaries_text,
        )

    return _call_llm(
        messages=[{"role": "system", "content": synthesis_sys}, {"role": "user", "content": synthesis_user}],
        model=model,
        max_tokens=strategy.get("synthesis_max_tokens", strategy["max_tokens"]),
    )


def _format_post_blocks(posts, mode="top", subreddit=""):
    MAX_COMMENT_CHARS = 1000
    blocks = []
    for i, p in enumerate(posts, 1):
        sub_tag = f" | r/{p.get('subreddit_name', subreddit)}" if mode == "multi" else ""
        if mode == "webnews":
            quality = p.get("_full_content", False)
            badge = "✅ Full Content" if quality else "⚠️ Snippet Only"
            published = p.get("published", p.get("created_utc", ""))
            if isinstance(published, (int, float)):
                from datetime import datetime
                published = datetime.fromtimestamp(published).strftime("%Y-%m-%d")
            blocks.append(f"""### {i}. {p['title']}
**Source:** {p.get('author', 'news')} | **Published:** {published} | **Quality:** {badge}
**URL:** {p.get('permalink', 'N/A')}

**Content:**
{p.get('selftext', '') or 'No content available.'}""")
        else:
            comments_lines = []
            for c in p.get("comments", []):
                body = c.get("body", "")
                if len(body) > MAX_COMMENT_CHARS:
                    body = body[:MAX_COMMENT_CHARS] + "... [truncated]"
                comments_lines.append(
                    f"- u/{c.get('author', '[deleted]')} (+{c.get('score', 0)}): {body}"
                )
            comments_text = "\n".join(comments_lines) or "No comments available."
            blocks.append(f"""### Post {i}: {p['title']}
**Author:** u/{p.get('author', '[deleted]')} | **Score:** {p['score']} | **Comments:** {p['num_comments']}{sub_tag}
**URL:** {p.get('permalink', 'N/A')}

**Content:**
{p.get('selftext', '') or 'No text content.'}

**Top Comments:**
{comments_text}""")
    return blocks
