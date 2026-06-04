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
            content = response.choices[0].message.content
            if content is None:
                raise RuntimeError(f"Model returned null content (refusal/filter): {response}")
            return content
        except RateLimitError:
            if attempt < _MAX_RETRIES - 1:
                time.sleep(2 ** attempt)
                continue
            raise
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
