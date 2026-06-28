import os
from dotenv import load_dotenv

load_dotenv()

# ── Provider configuration ──────────────────────────────────────────────────

DEFAULT_MODEL = "openrouter/owl-alpha"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

PROVIDERS = {
    "openrouter": {
        "display": "OpenRouter",
        "base_url": OPENROUTER_BASE_URL,
        "api_key_env": "OPENROUTER_API_KEY",
        "api_key_required": True,
        "default_model": DEFAULT_MODEL,
        "model_prefix": "openrouter/",
    },
    "local": {
        "display": "Local",
        "base_url_env": "LLM_BASE_URL",
        "api_key_env": "LLM_API_KEY",
        "api_key_required": False,
        "default_model_env": "LLM_MODEL",
        "model_prefix": "local/",
    },
}


def get_provider_for_model(model: str | None) -> str:
    if model and model.startswith("local/"):
        return "local"
    return "openrouter"


def get_provider_config(provider: str) -> dict:
    cfg = PROVIDERS[provider]
    if provider == "openrouter":
        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            raise ValueError("OPENROUTER_API_KEY not set in .env")
        return {
            "base_url": OPENROUTER_BASE_URL,
            "api_key": api_key,
            "default_headers": {
                "HTTP-Referer": "https://github.com/syntaxhacker/redisum",
                "X-Title": "Reddit Investor Summary",
            },
        }
    elif provider == "local":
        base_url = os.getenv("LLM_BASE_URL", "")
        if not base_url:
            raise ValueError("LLM_BASE_URL not set in .env for local provider")
        return {
            "base_url": base_url,
            "api_key": os.getenv("LLM_API_KEY") or "not-needed",
            "default_headers": {},
        }
    raise ValueError(f"Unknown provider: {provider}")


# ── Fetch limits ────────────────────────────────────────────────────────────

FETCH_COMMENT_LIMIT = 30
FETCH_POST_LIMIT = 20
FETCH_WEB_LIMIT = 10
FETCH_MULTI_POST_LIMIT = 10
FETCH_MULTI_COMMENT_LIMIT = 20

# ── Comment filtering ───────────────────────────────────────────────────────

MIN_COMMENT_SCORE = 10

# ── Formatting caps ─────────────────────────────────────────────────────────

FORMAT_COMMENTS_PER_POST = 20
FORMAT_COMMENT_BODY_CAP = 1500
FORMAT_SELFTEXT_CAP = 4000
FORMAT_TOTAL_CAP = 30000

# ── Agent context ───────────────────────────────────────────────────────────

TOOL_RESULT_CONTEXT_CAP = 6000
MAX_ROUNDS = 12
AGENT_MAX_TOKENS = 4000

# ── Tool call markers ───────────────────────────────────────────────────────

TOOL_MARKERS = ("<tool=", "<longcat_tool_call>", "<|tool|>", "<|tool_call_start|>", "<tool_call>")

# ── Longcat → internal name mapping ─────────────────────────────────────────

LONGCAT_NAME_MAP = {
    "get_top_posts": "reddit_top",
    "search_posts": "reddit_search",
    "search_web": "web_search",
    "fetch_article": "fetch_article",
    "generate_report": "generate_report",
    "fact_check": "fact_check",
    "multi_reddit": "multi_reddit",
    "reddit_urls": "reddit_urls",
    "linkedin_jobs": "linkedin_jobs",
    "leetcode_discuss": "leetcode_discuss",
    "reddit_feed": "reddit_feed",
    "hide_posts": "reddit_mark_read",
    "rag_qa": "rag_qa",
}

# ── All known tool names ────────────────────────────────────────────────────

ALL_TOOLS = [
    "web_search", "reddit_top", "reddit_search", "multi_reddit",
    "reddit_urls", "fetch_article", "fetch_articles",
    "generate_report", "fact_check", "linkedin_jobs", "leetcode_discuss", "bash",
    "reddit_feed", "reddit_mark_read", "rag_qa",
]

ALL_TOOLS_PATTERN = "|".join(ALL_TOOLS)
