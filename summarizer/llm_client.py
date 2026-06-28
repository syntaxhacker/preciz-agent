import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from openai import OpenAI
from openai import RateLimitError
from dotenv import load_dotenv
from dataclasses import dataclass
from typing import Generator, Union

load_dotenv()

from .constants import (
    DEFAULT_MODEL, get_provider_for_model, get_provider_config,
    FETCH_COMMENT_LIMIT, FETCH_POST_LIMIT, FETCH_WEB_LIMIT,
    FETCH_MULTI_POST_LIMIT, FETCH_MULTI_COMMENT_LIMIT,
    MIN_COMMENT_SCORE,
    FORMAT_COMMENTS_PER_POST, FORMAT_COMMENT_BODY_CAP, FORMAT_SELFTEXT_CAP, FORMAT_TOTAL_CAP,
    TOOL_RESULT_CONTEXT_CAP, MAX_ROUNDS, AGENT_MAX_TOKENS,
    TOOL_MARKERS, LONGCAT_NAME_MAP, ALL_TOOLS, ALL_TOOLS_PATTERN,
)
_MAX_RETRIES = 3


@dataclass
class StreamChunk:
    """A chunk of streaming text from the LLM."""
    text: str
def get_client(model=None):
    provider = get_provider_for_model(model)
    config = get_provider_config(provider)
    client = OpenAI(
        base_url=config["base_url"],
        api_key=config["api_key"],
        default_headers=config.get("default_headers", {}),
    )
    return client

def _call_llm(messages, model, max_tokens):
    client = get_client(model)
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


def _call_llm_stream(messages, model, max_tokens):
    """Generator: yields text chunks from a streaming LLM call."""
    client = get_client(model)
    model = model or os.getenv("OPENROUTER_MODEL", DEFAULT_MODEL)
    for attempt in range(_MAX_RETRIES):
        try:
            response = client.chat.completions.create(
                model=model, messages=messages, temperature=0.3,
                max_tokens=max_tokens, stream=True,
            )
            for chunk in response:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                if delta and delta.content:
                    yield delta.content
            return
        except RateLimitError:
            if attempt < _MAX_RETRIES - 1:
                time.sleep(2 ** attempt)
                continue
            raise
    raise RuntimeError("Max retries exceeded")


def _stream_and_buffer(messages, model, max_tokens):
    """Call LLM with streaming, buffer all chunks, return (full_text, chunks)."""
    chunks = []
    for chunk in _call_llm_stream(messages, model, max_tokens):
        chunks.append(chunk)
    return "".join(chunks), chunks


def _stream_agent_round(messages, model, max_tokens):
    """Run one LLM round with progressive streaming.
    
    Yields StreamChunk for each text chunk as it arrives from the API.
    Buffers initial text to detect tool call markers ANYWHERE in the response.
    If a tool call is detected (<tool=, <longcat_tool_call>, <|tool|>),
    preamble text before the marker is discarded — no text is yielded.
    For pure text responses, buffered text is yielded incrementally once
    we're confident no tool call follows.
    
    After exhaustion, StopIteration.value = (full_text, all_chunks_list).
    """
    chunks = []
    last_yielded = 0
    has_tool_chars = False
    suppress_output = False
    BUFFER_LIMIT = 500

    for chunk in _call_llm_stream(messages, model, max_tokens):
        chunks.append(chunk)
        if not has_tool_chars and "<" in chunk:
            has_tool_chars = True
        acc = "".join(chunks)

        if not suppress_output:
            # Check if any tool marker appears ANYWHERE in accumulated text
            if has_tool_chars and any(m in acc for m in TOOL_MARKERS):
                suppress_output = True
            elif len(acc) >= BUFFER_LIMIT:
                # No tool marker found within the buffer — flush as normal text
                clean = _strip_tool_tags(acc) if has_tool_chars else acc.strip()
                safe_end = max(len(clean), last_yielded)
                if safe_end > last_yielded:
                    yield StreamChunk(clean[last_yielded:safe_end])
                    last_yielded = safe_end

        time.sleep(0)

    full_text = "".join(chunks)
    if not suppress_output:
        # Normal text response (may be shorter than BUFFER_LIMIT)
        clean = _strip_tool_tags(full_text) if has_tool_chars else full_text.strip()
        if clean and len(clean) > last_yielded:
            yield StreamChunk(clean[last_yielded:])
    return (full_text, chunks, suppress_output)


def _call_llm_json(messages, model):
    client = get_client(model)
    model = model or os.getenv("OPENROUTER_MODEL", DEFAULT_MODEL)
    kwargs = dict(model=model, messages=messages, temperature=0.3, max_tokens=8000)
    # Some models don't support response_format; try without it first
    for attempt in range(_MAX_RETRIES):
        try:
            response = client.chat.completions.create(**kwargs)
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
            data = json.loads(_strip_code_fences(content))
            _attach_usage(data, response)
            return data
        except json.JSONDecodeError:
            if attempt < _MAX_RETRIES - 1:
                time.sleep(2 ** attempt)
                continue
            try:
                content = _call_llm(messages, model, max_tokens=8000)
                return json.loads(_strip_code_fences(content))
            except Exception:
                return {"summaries": []}
        except Exception:
            if attempt < _MAX_RETRIES - 1:
                time.sleep(2 ** attempt)
                continue
            try:
                content = _call_llm(messages, model, max_tokens=8000)
                return json.loads(_strip_code_fences(content))
            except Exception:
                return {"summaries": []}
    raise RuntimeError("Max retries exceeded")


def _attach_usage(data: dict, response):
    """Attach token usage to the returned data dict if available."""
    try:
        usage = response.usage
        if usage:
            data["_usage"] = {
                "prompt_tokens": usage.prompt_tokens or 0,
                "completion_tokens": usage.completion_tokens or 0,
                "total_tokens": usage.total_tokens or (usage.prompt_tokens or 0) + (usage.completion_tokens or 0),
            }
    except Exception:
        pass


def _strip_code_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```json"):
        text = text[7:]
    elif text.startswith("```"):
        text = text[3:]
    if text.endswith("```"):
        text = text[:-3]
    return text.strip()


@dataclass
class ToolEvent:
    tool: str
    input: str
    result: str

@dataclass
class FinalResponse:
    text: str


def _handle_web_search(tool_input: str, user_id: str | None) -> str:
    from fetcher.web_search import search_news
    from fetcher.article_extractor import fetch_articles as batch_fetch

    results = search_news(tool_input, limit=FETCH_WEB_LIMIT)
    search_text = _format_tool_results(results, "web")

    urls = list(dict.fromkeys(r.get("url", "") for r in results if r.get("url")))[:3]
    if urls:
        try:
            articles = batch_fetch(urls)
            blocks = []
            for article in articles:
                title = article.get("title", "")
                content = article.get("content", "")[:2000]
                method = article.get("method", "unknown")
                url = article.get("url", "")
                error = article.get("error")
                content_len = len(content)
                if (error and not content) or method == "none":
                    blocks.append(f"❌ **{url}** — {error}")
                else:
                    blocks.append(f"## [{title}]({url})\n\n{content}\n\n(Extraction method: {method}, {content_len} chars)")
            articles_text = "\n\n---\n\n".join(blocks)
            combined = f"{search_text}\n\n---\n\n## Fetched Articles\n\n{articles_text}"
            return combined[:FORMAT_TOTAL_CAP]
        except Exception:
            pass
    return search_text


def _handle_reddit_top(tool_input: str, user_id: str | None) -> str:
    from fetcher.reddit_client import fetch_posts_with_comments
    parts = tool_input.split(":")
    subreddit = parts[0].strip()
    time_filter = parts[1].strip() if len(parts) > 1 else "7d"
    listing = parts[2].strip() if len(parts) > 2 else "top"
    posts = fetch_posts_with_comments(subreddit, time_filter, post_limit=FETCH_POST_LIMIT, comment_limit=FETCH_COMMENT_LIMIT, listing=listing, user_id=user_id)
    return _format_tool_results(posts, "reddit")


def _handle_reddit_search(tool_input: str, user_id: str | None) -> str:
    from fetcher.reddit_client import search_posts, search_all_reddit
    parts = tool_input.split(":", 1)
    subreddit = parts[0].strip()
    query = parts[1].strip() if len(parts) > 1 else ""
    if not subreddit:
        posts = search_all_reddit(query, "7d", limit=FETCH_POST_LIMIT, comment_limit=FETCH_COMMENT_LIMIT, user_id=user_id)
    else:
        posts = search_posts(subreddit, query, "7d", limit=FETCH_POST_LIMIT, comment_limit=FETCH_COMMENT_LIMIT, user_id=user_id)
    return _format_tool_results(posts, "reddit")


def _handle_multi_reddit(tool_input: str, user_id: str | None) -> str:
    from fetcher.reddit_client import fetch_multi_subreddit
    parts = tool_input.split(":")
    subreddits = parts[0].strip()
    time_filter = parts[1].strip() if len(parts) > 1 else "7d"
    listing = parts[2].strip() if len(parts) > 2 else "top"
    posts = fetch_multi_subreddit(subreddits, time_filter, post_limit=FETCH_MULTI_POST_LIMIT, comment_limit=FETCH_MULTI_COMMENT_LIMIT, listing=listing, user_id=user_id)
    return _format_tool_results(posts, "reddit")


def _handle_reddit_urls(tool_input: str, user_id: str | None) -> str:
    from fetcher.reddit_client import fetch_posts_by_urls
    urls = [u.strip() for u in tool_input.split("\n") if u.strip()]
    posts = fetch_posts_by_urls(urls, comment_limit=FETCH_COMMENT_LIMIT, user_id=user_id)
    return _format_tool_results(posts, "reddit")


def _handle_reddit_feed(tool_input: str, user_id: str | None) -> str:
    from fetcher.reddit_client import fetch_home_feed
    parts = tool_input.split(":")
    listing = parts[0].strip() if len(parts) > 0 else "hot"
    limit = int(parts[1].strip()) if len(parts) > 1 and parts[1].strip().isdigit() else 15
    posts = fetch_home_feed(limit=limit, listing=listing, user_id=user_id)
    if not posts:
        return "No posts returned. Ensure REDDIT_USERNAME and REDDIT_PASSWORD are set in .env for authenticated access."
    return _format_tool_results(posts, "reddit")


def _handle_reddit_mark_read(tool_input: str, user_id: str | None) -> str:
    from fetcher.reddit_client import hide_posts
    post_ids = [p.strip() for p in tool_input.replace(",", " ").split() if p.strip()]
    return hide_posts(post_ids, user_id=user_id)


def _handle_fetch_article(tool_input: str, user_id: str | None) -> str:
    from fetcher.article_extractor import fetch_article_content
    article = fetch_article_content(tool_input.strip())
    content = article.get("content", "")
    title = article.get("title", "")
    method = article.get("method", "unknown")
    error = article.get("error")
    content_len = len(content)
    if (error and not content) or (method == "none"):
        return f"❌ **Failed to fetch**: `{tool_input.strip()}` — {error}"
    return f"# {title}\n\n{content}\n\n(Extraction method: {method}, {content_len} chars)"


def _handle_fetch_articles(tool_input: str, user_id: str | None) -> str:
    from fetcher.article_extractor import fetch_articles
    urls = [u.strip() for u in tool_input.split("\n") if u.strip()]
    articles = fetch_articles(urls)
    parts = []
    for article in articles:
        title = article.get("title", "")
        content = article.get("content", "")[:2000]
        method = article.get("method", "unknown")
        url = article.get("url", "")
        error = article.get("error")
        content_len = len(content)
        if (error and not content) or (method == "none"):
            parts.append(f"❌ **{url}** — {error}")
        else:
            parts.append(f"## [{title}]({url})\n\n{content}\n\n(Extraction method: {method}, {content_len} chars)")
    return "\n\n---\n\n".join(parts) or "No articles could be fetched."


def _handle_generate_report(tool_input: str, user_id: str | None) -> str:
    params = json.loads(tool_input)
    return _execute_generate_report(params, user_id=user_id)


def _handle_fact_check(tool_input: str, user_id: str | None) -> str:
    return _execute_fact_check(tool_input)


def _handle_linkedin_jobs(tool_input: str, user_id: str | None) -> str:
    from fetcher.linkedin_jobs import scrape_linkedin_jobs, format_jobs_for_llm
    jobs = scrape_linkedin_jobs(tool_input, location="India", max_pages=1, headless=True)
    return format_jobs_for_llm(jobs)


def _handle_leetcode_discuss(tool_input: str, user_id: str | None) -> str:
    from fetcher.leetcode_discuss import scrape_leetcode_discuss, format_discuss_for_llm
    category = tool_input.strip() if tool_input.strip() else ""
    posts = scrape_leetcode_discuss(
        category=category,
        max_posts=20,
        read_content=True,
        headless=True,
    )
    return format_discuss_for_llm(posts)


def _handle_bash(tool_input: str, user_id: str | None) -> str:
    return _execute_bash(tool_input)


def _handle_indmoney(tool_input: str, user_id: str | None, formatter: str) -> str:
    from fetcher.indmoney_client import is_enabled
    if not is_enabled(user_id):
        return "INDmoney is not configured. Ask the user to add their INDmoney token in Settings."
    from fetcher import indmoney_client
    fn = getattr(indmoney_client, formatter)
    if tool_input:
        return fn(tool_input.strip().upper(), user_id=user_id)
    return fn(user_id=user_id)


def _handle_upstox_price(tool_input: str, user_id: str | None) -> str:
    return _execute_upstox_price(tool_input.strip().upper())


def _handle_upstox_quote(tool_input: str, user_id: str | None) -> str:
    return _execute_upstox_quote(tool_input.strip().upper())


def _handle_upstox_funds(tool_input: str, user_id: str | None) -> str:
    return _execute_upstox_funds()


def _handle_upstox_positions(tool_input: str, user_id: str | None) -> str:
    return _execute_upstox_positions()


def _handle_upstox_intraday(tool_input: str, user_id: str | None) -> str:
    parts = tool_input.split(":", 1)
    symbol = parts[0].strip().upper()
    interval = parts[1].strip() if len(parts) > 1 else "5"
    return _execute_upstox_intraday(symbol, interval)


def _handle_upstox_option_chain(tool_input: str, user_id: str | None) -> str:
    parts = tool_input.split(":", 1)
    symbol = parts[0].strip().upper()
    expiry = parts[1].strip() if len(parts) > 1 else ""
    return _execute_upstox_option_chain(symbol, expiry)


def _handle_upstox_historical(tool_input: str, user_id: str | None) -> str:
    parts = tool_input.split(":", 1)
    symbol = parts[0].strip().upper()
    interval = parts[1].strip() if len(parts) > 1 else "day"
    return _execute_upstox_historical(symbol, interval)


TOOL_HANDLERS = {
    "web_search": _handle_web_search,
    "reddit_top": _handle_reddit_top,
    "reddit_search": _handle_reddit_search,
    "multi_reddit": _handle_multi_reddit,
    "reddit_urls": _handle_reddit_urls,
    "reddit_feed": _handle_reddit_feed,
    "reddit_mark_read": _handle_reddit_mark_read,
    "fetch_article": _handle_fetch_article,
    "fetch_articles": _handle_fetch_articles,
    "generate_report": _handle_generate_report,
    "fact_check": _handle_fact_check,
    "linkedin_jobs": _handle_linkedin_jobs,
    "leetcode_discuss": _handle_leetcode_discuss,
    "bash": _handle_bash,
    "indmoney_portfolio": lambda inp, uid: _handle_indmoney(inp, uid, "format_portfolio"),
    "indmoney_price": lambda inp, uid: _handle_indmoney(inp, uid, "format_price"),
    "indmoney_quote": lambda inp, uid: _handle_indmoney(inp, uid, "format_quote"),
    "indmoney_holdings": lambda inp, uid: _handle_indmoney(inp, uid, "format_holdings"),
    "upstox_price": _handle_upstox_price,
    "upstox_quote": _handle_upstox_quote,
    "upstox_funds": _handle_upstox_funds,
    "upstox_positions": _handle_upstox_positions,
    "upstox_intraday": _handle_upstox_intraday,
    "upstox_option_chain": _handle_upstox_option_chain,
    "upstox_historical": _handle_upstox_historical,
}


def execute_tool(tool_name: str, tool_input: str, user_id: str | None = None) -> str:
    handler = TOOL_HANDLERS.get(tool_name)
    if handler is None:
        return f"Unknown tool: {tool_name}"
    return handler(tool_input, user_id)


def _get_upstox_client():
    import os
    enabled = os.getenv("UPSTOX_ENABLED", "false").lower() == "true"
    api_key = os.getenv("UPSTOX_API_KEY", "")
    api_secret = os.getenv("UPSTOX_API_SECRET", "")
    if not enabled or not api_key or not api_secret:
        return None
    try:
        from upstox_client import UpstoxClient
        client = UpstoxClient(api_key=api_key, api_secret=api_secret, quiet=True)
        client.load_token()
        if not client.authenticated:
            return None
        return client
    except Exception:
        return None


def _execute_upstox_price(symbol: str) -> str:
    client = _get_upstox_client()
    if client is None:
        return "Upstox is not configured. Ask the user to set UPSTOX_API_KEY, UPSTOX_API_SECRET, and UPSTOX_ENABLED=true in .env, then authenticate."
    try:
        price = client.get_price(symbol)
        if price is None:
            return f"{symbol}: price unavailable"
        return f"{symbol} LTP: \u20b9{price:.2f}"
    except Exception as e:
        return f"Upstox API error: {e}"


def _execute_upstox_quote(symbol: str) -> str:
    client = _get_upstox_client()
    if client is None:
        return "Upstox is not configured."
    try:
        q = client.get_quote(symbol)
        if q is None:
            return f"{symbol}: quote unavailable"
        lines = [f"── {symbol} Quote ──"]
        for k in ("symbol", "price", "open", "high", "low", "volume", "timestamp"):
            v = q.get(k)
            if v is not None:
                label = "LTP" if k == "price" else k.capitalize()
                lines.append(f"{label}: {v}")
        return "\n".join(lines)
    except Exception as e:
        return f"Upstox API error: {e}"


def _execute_upstox_funds() -> str:
    client = _get_upstox_client()
    if client is None:
        return "Upstox is not configured."
    try:
        data = client.get_funds()
        if data is None:
            return "Funds data unavailable"
        lines = ["── Upstox Funds & Margin ──"]
        if isinstance(data, dict):
            for section, vals in data.items():
                lines.append(f"  {section}:")
                if isinstance(vals, dict):
                    for k, v in vals.items():
                        lines.append(f"    {k}: {v}")
                else:
                    lines.append(f"    {vals}")
        return "\n".join(lines)
    except Exception as e:
        return f"Upstox API error: {e}"


def _execute_upstox_positions() -> str:
    client = _get_upstox_client()
    if client is None:
        return "Upstox is not configured."
    try:
        positions = client.get_positions()
        if not positions:
            return "No open positions."
        lines = ["── Upstox Positions ──"]
        for p in positions:
            sym = p.get("trading_symbol", p.get("symbol", "?"))
            qty = p.get("quantity", p.get("net_qty", 0))
            pl = p.get("unrealised_pl", p.get("pnl", 0))
            lines.append(f"{sym} x{qty} P&L: \u20b9{pl}")
        return "\n".join(lines)
    except Exception as e:
        return f"Upstox API error: {e}"


def _execute_upstox_intraday(symbol: str, interval: str = "5") -> str:
    client = _get_upstox_client()
    if client is None:
        return "Upstox is not configured."
    try:
        df = client.fetch_intraday(symbol, interval=interval)
        if df is None or df.empty:
            return f"{symbol}: no intraday data available"
        lines = [f"── {symbol} Intraday ({interval}min) ──"]
        lines.append(f"{'Time':<20} {'Open':>10} {'High':>10} {'Low':>10} {'Close':>10} {'Vol':>10}")
        for idx, row in df.tail(20).iterrows():
            t = idx.strftime("%H:%M") if hasattr(idx, "strftime") else str(idx)
            lines.append(f"{t:<20} {row['open']:>10.2f} {row['high']:>10.2f} {row['low']:>10.2f} {row['close']:>10.2f} {row['volume']:>10.0f}")
        return "\n".join(lines)
    except Exception as e:
        return f"Upstox API error: {e}"


def _execute_upstox_option_chain(symbol: str, expiry: str = "") -> str:
    client = _get_upstox_client()
    if client is None:
        return "Upstox is not configured."
    try:
        import requests as _req
        key = client.get_instrument_key(symbol)
        if not key:
            return f"{symbol}: instrument not found"
        headers = client._auth.get_headers()
        if not expiry:
            resp = _req.get(f"https://api.upstox.com/v2/option/contract?instrument_key={key}", headers=headers, timeout=15)
            if resp.status_code == 200:
                contracts = resp.json().get("data", [])
                expiries = sorted(set(c.get("expiry") for c in contracts if c.get("expiry")))
                if expiries:
                    expiry = expiries[0]
        if not expiry:
            return f"{symbol}: no option contracts found"
        resp = _req.get(
            f"https://api.upstox.com/v2/option/chain?instrument_key={key}&expiry_date={expiry}",
            headers=headers, timeout=15,
        )
        if resp.status_code != 200:
            return f"{symbol}: option chain unavailable"
        data = resp.json().get("data", [])
        if not data:
            return f"{symbol}: no option chain data for {expiry}"
        lines = [f"── {symbol} Option Chain ({expiry}) ──"]
        lines.append(f"{'Strike':>7} | {'CE LTP':>8} | {'CE OI':>10} | {'CE Vol':>8} | {'CE IV':>6} | {'PE LTP':>8} | {'PE OI':>10} | {'PE Vol':>8} | {'PE IV':>6}")
        lines.append("-" * 95)
        for item in data:
            strike = item.get("strike_price", 0)
            spot = item.get("underlying_spot_price", 0)
            ce = item.get("call_options", {})
            pe = item.get("put_options", {})
            ce_md = ce.get("market_data", {})
            pe_md = pe.get("market_data", {})
            ce_g = ce.get("option_greeks", {})
            pe_g = pe.get("option_greeks", {})
            ce_ltp = ce_md.get("ltp", 0) or 0
            pe_ltp = pe_md.get("ltp", 0) or 0
            if ce_ltp or pe_ltp or (ce_md.get("oi", 0) or 0) > 0 or (pe_md.get("oi", 0) or 0) > 0:
                lines.append(
                    f"{strike:>7.0f} | {ce_ltp:>8.1f} | {ce_md.get('oi',0):>10.0f} | {ce_md.get('volume',0):>8.0f} | {ce_g.get('iv',0):>5.1f}% | "
                    f"{pe_ltp:>8.1f} | {pe_md.get('oi',0):>10.0f} | {pe_md.get('volume',0):>8.0f} | {pe_g.get('iv',0):>5.1f}%"
                )
        lines.append(f"\nSpot: \u20b9{spot} | PCR: {data[0].get('pcr', 'N/A')}")
        return "\n".join(lines)
    except Exception as e:
        return f"Upstox API error: {e}"


def _execute_upstox_historical(symbol: str, interval: str = "day") -> str:
    client = _get_upstox_client()
    if client is None:
        return "Upstox is not configured."
    try:
        from datetime import datetime
        from_date = datetime.now().replace(day=1).strftime("%Y-%m-%d")
        to_date = datetime.now().strftime("%Y-%m-%d")
        df = client.fetch_historical(symbol, interval=interval, from_date=from_date, to_date=to_date)
        if df is None or df.empty:
            return f"{symbol}: no historical data for {interval}"
        lines = [f"── {symbol} Historical ({interval}) ──"]
        lines.append(f"{'Date':<15} {'Open':>10} {'High':>10} {'Low':>10} {'Close':>10} {'Volume':>10}")
        for idx, row in df.iterrows():
            d = idx.strftime("%Y-%m-%d") if hasattr(idx, "strftime") else str(idx)
            lines.append(f"{d:<15} {row['open']:>10.2f} {row['high']:>10.2f} {row['low']:>10.2f} {row['close']:>10.2f} {row['volume']:>10.0f}")
        return "\n".join(lines)
    except Exception as e:
        return f"Upstox API error: {e}"


def _execute_bash(command: str) -> str:
    """Execute a bash command. Limited to date/time operations only for safety."""
    import subprocess
    import shlex

    # Whitelist of allowed date/time commands
    allowed_prefixes = [
        "date", "cal", "uptime", "timedatectl", "tzselect",
        "hwclock", "ntpq", "chronyc", "ntpd",
    ]

    # Parse the command to check if it's allowed
    parts = shlex.split(command.strip())
    if not parts:
        return "Error: Empty command"

    cmd_name = parts[0]

    # Check if the command is in the whitelist
    if not any(cmd_name.startswith(prefix) for prefix in allowed_prefixes):
        return f"Error: Command '{cmd_name}' is not allowed. Only date/time commands are permitted: {', '.join(allowed_prefixes)}"

    # Additional safety: block dangerous flags and characters
    dangerous_flags = ["-rf", "--recursive", "-rm", "|", "&&", "||", ";", ">", "<", ">>"]
    for flag in dangerous_flags:
        if flag in command:
            return f"Error: Dangerous pattern '{flag}' detected in command."

    dangerous_chars = ["`", "$(", "${", "\n", "\r"]
    for ch in dangerous_chars:
        if ch in command:
            return f"Error: Dangerous character pattern '{ch}' detected in command."

    try:
        result = subprocess.run(
            parts,
            shell=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        output = result.stdout.strip()
        error = result.stderr.strip()

        if result.returncode != 0:
            return f"Command failed (exit code {result.returncode}): {error or 'No error output'}"

        return output or "(no output)"
    except subprocess.TimeoutExpired:
        return "Error: Command timed out after 10 seconds"
    except Exception as e:
        return f"Error executing command: {e}"


def _format_tool_results(results, kind):
    from datetime import datetime as _dt

    def _fmt_date(r):
        ts = r.get("created_utc")
        if ts:
            try:
                return _dt.fromtimestamp(ts).strftime("%Y-%m-%d")
            except Exception:
                pass
        return "?"

    lines = []
    for r in results:
        if kind == "reddit":
            comments_preview = ""
            for c in r.get("comments", []):
                if c.get("score", 0) < MIN_COMMENT_SCORE:
                    continue
                if len(comments_preview) > FORMAT_COMMENT_BODY_CAP:
                    break
                body = c.get("body", "")
                if len(body) > FORMAT_COMMENT_BODY_CAP:
                    body = body[:FORMAT_COMMENT_BODY_CAP] + "..."
                comments_preview += f"\n  - u/{c.get('author','?')} (+{c.get('score',0)}): {body}"
                for reply in c.get("replies", [])[:5]:
                    if reply.get("score", 0) < MIN_COMMENT_SCORE:
                        continue
                    reply_body = reply.get("body", "")
                    if len(reply_body) > FORMAT_COMMENT_BODY_CAP:
                        reply_body = reply_body[:FORMAT_COMMENT_BODY_CAP] + "..."
                    comments_preview += f"\n    ↳ u/{reply.get('author','?')} (+{reply.get('score',0)}): {reply_body}"
            selftext = r.get("selftext", "")
            if len(selftext) > FORMAT_SELFTEXT_CAP:
                selftext = selftext[:FORMAT_SELFTEXT_CAP] + "..."
            sub_tag = f" r/{r.get('subreddit_name', '')}" if r.get("subreddit_name") else ""
            permalink = r.get("permalink", "")
            title = r.get("title", "Untitled")
            link_title = f"[{title}]({permalink})" if permalink else title
            lines.append(
                f"- **{link_title}** (u/{r.get('author','?')}, {r.get('score',0)} pts, {r.get('num_comments',0)} comments, {_fmt_date(r)}{sub_tag})\n"
                f"  {selftext}{comments_preview}"
            )
        else:
            url = r.get("url", r.get("permalink", ""))
            selftext = r.get("selftext", "")
            if len(selftext) > FORMAT_SELFTEXT_CAP:
                selftext = selftext[:FORMAT_SELFTEXT_CAP] + "..."
            lines.append(
                f"- **[{r.get('title', 'Untitled')}]({url})** ({r.get('author','?')}, {_fmt_date(r)})\n"
                f"  {selftext}"
            )
    text = "\n\n".join(lines) or "No results."
    return text[:FORMAT_TOTAL_CAP] + ("\n...(truncated)" if len(text) > FORMAT_TOTAL_CAP else "")


def _execute_generate_report(params, user_id=None):
    from fetcher.reddit_client import (
        fetch_posts_with_comments, search_posts,
        fetch_multi_subreddit, fetch_posts_by_urls,
    )
    from fetcher.web_search import search_news

    mode = params.get("mode", "top")
    subreddit = params.get("subreddit", "wallstreetbets")
    time_filter = params.get("time_filter", "7d")
    limit = params.get("limit", 10)
    query = params.get("query")
    urls = params.get("urls", [])
    listing = params.get("listing", "top")

    if mode == "top":
        posts = fetch_posts_with_comments(subreddit, time_filter, post_limit=limit, comment_limit=FETCH_COMMENT_LIMIT, listing=listing, user_id=user_id)
    elif mode == "search":
        posts = search_posts(subreddit, query or "", time_filter, limit=limit, comment_limit=FETCH_COMMENT_LIMIT, user_id=user_id)
    elif mode == "webnews":
        posts = search_news(query or subreddit, limit=limit)
    elif mode == "urls":
        posts = fetch_posts_by_urls(urls, comment_limit=FETCH_COMMENT_LIMIT, user_id=user_id)
    elif mode == "multi":
        posts = fetch_multi_subreddit(subreddit, time_filter, post_limit=limit, comment_limit=FETCH_MULTI_COMMENT_LIMIT, listing=listing, user_id=user_id)
    else:
        return f"Unknown report mode: {mode}"

    report = generate_complete_report(
        posts, subreddit, time_filter,
        model=None, mode=mode, query=query,
    )
    return report


def _execute_fact_check(claim):
    from fetcher.web_search import search_news
    from .prompts import FACT_CHECK_SYSTEM
    search_results = search_news(claim, limit=FETCH_WEB_LIMIT)
    context_lines = []
    for p in search_results:
        context_lines.append(f"- [{p.get('title', 'Untitled')}]({p.get('permalink', p.get('url', ''))})")
        context_lines.append(f"  {p.get('selftext', '')[:1000]}")
    context = "\n".join(context_lines) or "No search results found."
    user = f"## Claim to Check\n{claim}\n\n## Web Search Results\n{context}"
    return _call_llm(
        messages=[
            {"role": "system", "content": FACT_CHECK_SYSTEM},
            {"role": "user", "content": user},
        ],
        model="openrouter/owl-alpha",
        max_tokens=1500,
    )


def _normalize_tool_args(tool_name: str, arg_dict: dict, raw_args_str: str | None = None) -> tuple[str, str]:
    """Convert a tool name + argument dict into the canonical (tool_name, input_string) pair."""
    if tool_name in ("web_search", "fetch_article", "fact_check"):
        return tool_name, arg_dict.get("query", arg_dict.get("url", arg_dict.get("claim", "")))
    if tool_name == "reddit_top":
        sub = arg_dict.get("subreddit", "wallstreetbets")
        time_filter = arg_dict.get("time_filter", "7d")
        return tool_name, f"{sub}:{time_filter}"
    if tool_name == "reddit_search":
        sub = arg_dict.get("subreddit", "")
        query = arg_dict.get("query", "")
        return tool_name, f"{sub}:{query}"
    if tool_name == "linkedin_jobs":
        query = arg_dict.get("query") or arg_dict.get("keywords") or ""
        return tool_name, query
    if tool_name == "generate_report":
        return tool_name, json.dumps(arg_dict)
    if tool_name == "bash" and raw_args_str is not None:
        return tool_name, raw_args_str
    return tool_name, json.dumps(arg_dict)


def _parse_tool_calls(reply):
    """Parse tool calls from LLM response, supporting multiple formats."""
    # Format 1: <tool=name>input</tool> or <tool=name>input (missing close tag)
    matches = re.findall(r"<tool=(\w+)>(.*?)(?:</tool>|<\|end\|>|$)", reply, re.DOTALL)
    if matches:
        return [(name, inp.strip()) for name, inp in matches]

    # Format 2: <|tool|>name<|end|>input<|end|> (nemotron format)
    nemotron = re.findall(r"<\|tool\|>(\w+)\s*<\|end\|>\s*(.*?)<\|end\|>", reply, re.DOTALL)
    if nemotron:
        return [(name.strip(), inp.strip()) for name, inp in nemotron]

    # Format 3: unclosed <tool=name>... (missing </tool>)
    unclosed = re.findall(r"<tool=(\w+)>\s*(.*?)\s*$", reply, re.DOTALL)
    if unclosed:
        return [(name, inp.strip()) for name, inp in unclosed if inp.strip()]

    # Format 4: <longcat_tool_call>... (owl-alpha format)
    longcat = re.search(r"<longcat_tool_call>(.*?)(?:</longcat_tool_call>|$)", reply, re.DOTALL)
    if longcat:
        content = longcat.group(1)
        name_match = re.search(
            r"<longcat_arg_key>name</longcat_arg_key>\s*<longcat_arg_value>(\w+)</longcat_arg_value>",
            content,
        )
        if not name_match:
            fallback = re.match(r"\s*(\w+)>\s*(.*)", content, re.DOTALL)
            if fallback and fallback.group(1) != "name":
                raw_text = fallback.group(2).strip()
                raw_text = re.sub(r"<[^>]+>", "", raw_text).strip()
                raw_text = re.sub(r"\s+handle$", "", raw_text).strip()
                return [(fallback.group(1), raw_text)]
            # Ultra-fallback: strip all tags, extract key-value pairs
            # from even badly malformed XML (mismatched tags, missing values, etc.)
            stripped = re.sub(r"<[^>]+>", "\n", content)
            lines = [l.strip() for l in stripped.split("\n") if l.strip()]
            known_keys = {"name", "question", "dataset"}
            tool = "rag_qa"
            question = ""
            dataset = "developer-portfolio"
            for i, line in enumerate(lines):
                if line not in known_keys:
                    continue
                if i + 1 < len(lines) and lines[i + 1] not in known_keys:
                    val = lines[i + 1]
                    if line == "name":
                        tool = LONGCAT_NAME_MAP.get(val, val)
                    elif line == "question":
                        question = val
                    elif line == "dataset":
                        dataset = val
            if not question:
                vals = [l for l in lines if l not in known_keys]
                if vals:
                    question = " ".join(vals)
            if question:
                return [_normalize_tool_args(tool, {"question": question, "dataset": dataset})]
            return []
        raw_name = name_match.group(1)
        tool_name = LONGCAT_NAME_MAP.get(raw_name, raw_name)
        args = re.findall(
            r"<longcat_arg_key>(\w+)</longcat_arg_key>\s*<longcat_arg_value>(.*?)</longcat_arg_value>",
            content, re.DOTALL,
        )
        arg_dict = {k: v.strip() for k, v in args}
        return [_normalize_tool_args(tool_name, arg_dict)]

    # Format 5: <|tool_call_start|>[name(key='val', ...)]<|tool_call_end|>
    bracket = re.search(
        r"<\|tool_call_start\|>\s*\[(\w+)\((.+?)\)\]\s*<\|tool_call_end\|>",
        reply, re.DOTALL,
    )
    if bracket:
        raw_name = bracket.group(1)
        args_str = bracket.group(2).strip()
        tool_name = LONGCAT_NAME_MAP.get(raw_name, raw_name)
        arg_pairs = re.findall(r"(\w+)=['\"](.*?)['\"]", args_str)
        arg_dict = {k: v.strip() for k, v in arg_pairs}
        if not arg_pairs:
            return [(tool_name, args_str)]
        return [_normalize_tool_args(tool_name, arg_dict, raw_args_str=args_str)]

    # Format 6: <tool_call>{"name":"...","arguments":{...}}</tool_call> (OpenAI JSON format)
    json_call = re.search(
        r"<tool_call>\s*\{.*?\"name\"\s*:\s*\"(\w+)\".*?\"arguments\"\s*:\s*(\{.*?\})\s*\}\s*</tool_call>",
        reply, re.DOTALL,
    )
    if json_call:
        raw_name = json_call.group(1)
        tool_name = LONGCAT_NAME_MAP.get(raw_name, raw_name)
        try:
            arg_dict = json.loads(json_call.group(2))
        except json.JSONDecodeError:
            arg_dict = {}
        return [_normalize_tool_args(tool_name, arg_dict)]

    return []


def _strip_tool_tags(text):
    """Remove any tool call tags and fake tool result sections from text."""
    text = re.sub(r"<tool=\w+>.*(?:</tool>|<\|end\|>)", "", text, flags=re.DOTALL)
    text = re.sub(r"<\|tool\|>.*(?:<\|end\|>)", "", text, flags=re.DOTALL)
    text = re.sub(r"<\|end\|>", "", text, flags=re.DOTALL)
    text = re.sub(r"<longcat_tool_call>.*?(?:</longcat_tool_call>|$)", "", text, flags=re.DOTALL)
    text = re.sub(r"<\|tool_call_start\|>.*?<\|tool_call_end\|>", "", text, flags=re.DOTALL)
    text = re.sub(r"<tool_call>.*?</tool_call>", "", text, flags=re.DOTALL)
    text = re.sub(r"## Tool Result \(.*?\).*?(?=\n#|\n\*\*|\Z)", "", text, flags=re.DOTALL)
    text = re.sub(r"^Here is the data from .*?:\s*\n", "", text, flags=re.MULTILINE)
    return text.strip()


def _is_search_bluff(text):
    """Detect if LLM described intent to search but didn't call any tool."""
    if not text:
        return False
    bluff = re.search(
        r"I['']?ll\s+(search|check|look|find|fetch|get|gather|pull|scrape)"
        r"|let me\s+(search|check|look|find|fetch|see|try)"
        r"|I (will|can|could|would)\s+(search|check|look|find|fetch)"
        r"|I'm going to\s+(search|check|look|find)"
        r"|give me a moment"
        r"|one moment",
        text, re.IGNORECASE,
    )
    return bluff is not None


def _detect_malformed_tool(reply):
    """Detect attempted but malformed tool calls and return corrective feedback."""
    # Malformed longcat: <longcat_tool_call> but content doesn't parse
    if re.search(r"<longcat_tool_call>", reply):
        content = re.search(r"<longcat_tool_call>(.*?)(?:</longcat_tool_call>|$)", reply, re.DOTALL)
        if content:
            inner = content.group(1).strip()
            has_args = re.search(r"<longcat_arg_key>|<longcat_arg_value>", inner)
            if not has_args:
                # LLM put raw text inside longcat tags
                # Try to extract tool name from the raw text
                tool_hint = re.match(r"(\w+)", inner)
                name = tool_hint.group(1) if tool_hint else "tool"
                return (
                    f"Malformed <longcat_tool_call>. Use proper format:\n"
                    f"<longcat_tool_call>\n"
                    f"<longcat_arg_key>name</longcat_arg_key> <longcat_arg_value>{name}</longcat_arg_value>\n"
                    f"<longcat_arg_key>query</longcat_arg_key> <longcat_arg_value>your input here</longcat_arg_value>\n"
                    f"</longcat_tool_call>\n"
                    f"Or use the simpler format: <tool={name}>your input</tool>"
                )

    # Missing opening <tool= : text like "web_search>query" or "tool>query"
    m = re.match(r"^(\w+)>(.+)", reply.strip())
    if m:
        name, inp = m.group(1), m.group(2).strip()
        return (
            f"Tool call format error. You wrote `{name}>...` instead of "
            f"`<tool={name}>{inp}</tool>`. Use the correct tag format."
        )

    # <tool without = : like "<tool web_search>query"
    m = re.search(r"<tool\s+(\w+)>(.+)", reply)
    if m:
        name, inp = m.group(1), m.group(2).strip()
        return (
            f"Tool call format error. Use `<tool={name}>{inp}</tool>` "
            f"(with `=` not space before the tool name)."
        )

    # <tool=name ... but missing closing >
    m = re.search(r"<tool=(\w+)\s+(.+)", reply)
    if m:
        name, rest = m.group(1), m.group(2).strip()
        return (
            f"Tool call format error. Use `<tool={name}>input</tool>`. "
            f"No extra text inside the opening tag."
        )

    # Tool name with input but no tags at all
    m = re.match(r"^\s*(" + ALL_TOOLS_PATTERN + r")\s*[:>]\s*(.+)", reply.strip(), re.IGNORECASE)
    if m:
        name, inp = m.group(1), m.group(2).strip()
        return (
            f"Tool call format error. Use `<tool={name}>{inp}</tool>`. "
            f"Wrap the tool call in proper tags."
        )

    return None


def _execute_and_yield_tools(new_calls, user_id, llm_msgs, continuation_msg="Continue your response.", preamble_note=None):
    """Execute tools in parallel, yield ToolEvents, and append results to llm_msgs.

    Returns the results dict mapping (name, input) -> result_text.
    """
    results = {}
    with ThreadPoolExecutor(max_workers=min(len(new_calls), 5)) as pool:
        futures = {pool.submit(execute_tool, name, inp, user_id): (name, inp) for name, inp in new_calls}
        for future in as_completed(futures):
            name, inp = futures[future]
            try:
                result_text = future.result()
            except Exception as e:
                result_text = f"Tool error: {e}"
            results[(name, inp)] = result_text
            yield ToolEvent(name, inp, result_text)

    for name, inp in new_calls:
        result_text = results[(name, inp)]
        llm_msgs.append({"role": "assistant", "content": f"<tool={name}>{inp}</tool>"})
        msg = f"## Tool Result ({name})\n{result_text}\n\n{continuation_msg}"
        if preamble_note:
            msg += preamble_note
        llm_msgs.append({"role": "user", "content": msg})

    time.sleep(0)


def agent_chat(messages, model=None, max_rounds=MAX_ROUNDS, user_id=None):
    from datetime import datetime
    from .prompts import AGENT_SYSTEM

    today = datetime.now().strftime("%B %d, %Y")
    from utils import build_memory_context
    mem_ctx = build_memory_context()
    sys_content = f"Today is {today}.\n\n{AGENT_SYSTEM}"
    if mem_ctx:
        sys_content += f"\n\n{mem_ctx}"
    llm_msgs = [{"role": "system", "content": sys_content}]
    for m in messages:
        if m["role"] == "user":
            llm_msgs.append({"role": "user", "content": m["content"]})
        elif m["role"] == "assistant":
            llm_msgs.append({"role": "assistant", "content": m["content"]})
        elif m["role"] == "tool_result":
            llm_msgs.append({
                "role": "user",
                "content": f"Here is the data from {m.get('tool', 'a tool')}:\n\n{m.get('content', '')[:TOOL_RESULT_CONTEXT_CAP]}"
            })

    seen_tools = set()
    same_tool_streak = 0
    last_tool = None

    preamble_flagged = False

    for _ in range(max_rounds):
        try:
            reply, reply_chunks, preamble_suppressed = yield from _stream_agent_round(llm_msgs, model=model, max_tokens=AGENT_MAX_TOKENS)
            preamble_flagged = preamble_suppressed
        except RateLimitError:
            yield FinalResponse("❌ **Rate limited** — this model is temporarily overloaded. Try a different model or retry later.")
            return
        except Exception as e:
            yield FinalResponse(f"❌ **LLM error**: {e}")
            return

        # Yield GIL so main event loop can process HTTP requests
        time.sleep(0)

        tool_calls = _parse_tool_calls(reply)
        if not tool_calls:
            clean = _strip_tool_tags(reply)
            # Detect malformed tool call and send corrective feedback
            correction = _detect_malformed_tool(reply)
            if correction:
                llm_msgs.append({"role": "user", "content": correction})
                continue
            # Detect LLM bluff: describes intent to search but didn't call a tool
            if _is_search_bluff(clean):
                llm_msgs.append({"role": "user", "content": "STOP describing intent. Output ONLY a tool tag like <tool=web_search>query</tool> or <tool=reddit_search>:query</tool>. No words before or after."})
                continue
            yield FinalResponse(clean if clean else reply)
            return

        # Deduplicate: exact same tool+input pair
        # + detect same-tool-name streak (agent varying query slightly to loop)
        new_calls = []
        forced = False
        for name, inp in tool_calls:
            key = (name, inp)
            if key in seen_tools:
                llm_msgs.append({
                    "role": "user",
                    "content": f"You already called `{name}` with `{inp}` and got results above. Use the data you already have and respond to the user. Do NOT call the same tool again."
                })
                forced = True
            else:
                # Track same-tool streak (e.g. reddit_search with slightly different queries)
                if name == last_tool:
                    same_tool_streak += 1
                else:
                    same_tool_streak = 0
                last_tool = name

                if same_tool_streak >= 2:
                    # Called same tool type 3+ times in a row — force proceed
                    llm_msgs.append({
                        "role": "user",
                        "content": f"You've called `{name}` multiple times with different queries. Use the data you already have and respond to the user. Do NOT search again."
                    })
                    forced = True
                else:
                    seen_tools.add(key)
                    new_calls.append((name, inp))

        if forced or not new_calls:
            continue

        preamble_note = None
        if preamble_flagged:
            preamble_note = "\n\nCORRECTIVE NOTE: You included introductory text before the tool call. In future responses, output ONLY the tool tag — no words before or after."
            preamble_flagged = False

        yield from _execute_and_yield_tools(new_calls, user_id, llm_msgs, preamble_note=preamble_note)

        # Yield GIL after tool execution so main event loop can process HTTP requests
        time.sleep(0)

    for _ in range(2):
        try:
            reply, reply_chunks, _ = yield from _stream_agent_round(llm_msgs, model=model, max_tokens=AGENT_MAX_TOKENS)
        except Exception as e:
            yield FinalResponse(f"❌ **LLM error**: {e}")
            return
        tool_calls = _parse_tool_calls(reply)
        if not tool_calls:
            break
        # Deduplicate against already-seen tools
        new_calls = [(n, i) for n, i in tool_calls if (n, i) not in seen_tools]
        if not new_calls:
            break
        seen_tools.update(new_calls)
        yield from _execute_and_yield_tools(
            new_calls, user_id, llm_msgs,
            continuation_msg="You MUST now respond to the user in natural language. Do NOT call any more tools.",
        )
    clean = _strip_tool_tags(reply)
    yield FinalResponse(clean if clean else reply)


def _build_report_header(mode: str, subreddit: str, query: str | None, subreddits: str | None) -> str:
    """Build the display header for a report based on mode."""
    if mode in ("search", "urls") and query:
        return f"🔍 '{query}' in r/{subreddit}"
    if mode == "webnews" and query:
        return f"🌐 Web News: {query}"
    if mode == "multi":
        names = [s.strip() for s in subreddits.split(",") if s.strip()] if subreddits else [subreddit]
        return "📊 " + " + ".join(f"r/{n}" for n in names)
    return f"r/{subreddit}"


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
    from .prompts import ONE_SHOT_PROMPTS, build_report_kwargs

    post_blocks = _format_post_blocks(posts, mode=mode, subreddit=subreddit)
    posts_section = "\n\n".join(post_blocks)
    header = _build_report_header(mode, subreddit, query, subreddits)

    sys_prompt, user_prompt_template = ONE_SHOT_PROMPTS[mode]
    user_prompt = user_prompt_template.format(
        **build_report_kwargs(mode, header=header, time_filter=time_filter, posts_section=posts_section, query=query),
    )

    return _call_llm(
        messages=[{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_prompt}],
        model=model,
        max_tokens=strategy["max_tokens"],
    )


def _generate_batch(posts, subreddit, time_filter, model, strategy, mode="top", query=None, subreddits=None):
    from .prompts import BATCH_SUMMARIZE_PROMPTS, BATCH_SYNTHESIS_PROMPTS, build_report_kwargs
    batch_size = strategy["batch_size"]
    all_summaries = []

    header = _build_report_header(mode, subreddit, query, subreddits)

    for start in range(0, len(posts), batch_size):
        batch = posts[start:start + batch_size]
        post_blocks = _format_post_blocks(batch, mode=mode, subreddit=subreddit)
        posts_section = "\n\n".join(post_blocks)
        batch_sys, batch_user_template = BATCH_SUMMARIZE_PROMPTS.get("webnews" if mode == "webnews" else "default")
        result = _call_llm_json(
            messages=[
                {"role": "system", "content": batch_sys},
                {"role": "user", "content": batch_user_template.format(
                    **build_report_kwargs(mode, header=header, time_filter=time_filter, posts_section=posts_section),
                )},
            ],
            model=model,
        )
        all_summaries.extend(result.get("summaries", []))

    all_summaries_text = json.dumps(all_summaries, indent=2)

    synthesis_sys, synthesis_user_template = BATCH_SYNTHESIS_PROMPTS.get(mode, BATCH_SYNTHESIS_PROMPTS["default"])
    synthesis_user = synthesis_user_template.format(
        **build_report_kwargs(
            mode, header=header, time_filter=time_filter,
            all_summaries=all_summaries_text, posts_section=all_summaries_text, query=query,
        ),
    )

    return _call_llm(
        messages=[{"role": "system", "content": synthesis_sys}, {"role": "user", "content": synthesis_user}],
        model=model,
        max_tokens=strategy.get("synthesis_max_tokens", strategy["max_tokens"]),
    )


def _format_post_blocks(posts, mode="top", subreddit=""):
    MAX_COMMENT_CHARS = 1500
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
            blocks.append(f"""### {i}. {p.get('title', 'Untitled')}
**Source:** {p.get('author', 'news')} | **Published:** {published} | **Quality:** {badge}
**URL:** {p.get('permalink', 'N/A')}

**Content:**
{p.get('selftext', '') or 'No content available.'}""")
        else:
            comments_lines = []
            for c in p.get("comments", []):
                if c.get("score", 0) < MIN_COMMENT_SCORE:
                    continue
                body = c.get("body", "")
                if len(body) > MAX_COMMENT_CHARS:
                    body = body[:MAX_COMMENT_CHARS] + "... [truncated]"
                comments_lines.append(
                    f"- u/{c.get('author', '[deleted]')} (+{c.get('score', 0)}): {body}"
                )
                for reply in c.get("replies", [])[:5]:
                    if reply.get("score", 0) < MIN_COMMENT_SCORE:
                        continue
                    reply_body = reply.get("body", "")
                    if len(reply_body) > MAX_COMMENT_CHARS:
                        reply_body = reply_body[:MAX_COMMENT_CHARS] + "... [truncated]"
                    comments_lines.append(
                        f"  ↳ u/{reply.get('author', '[deleted]')} (+{reply.get('score', 0)}): {reply_body}"
                    )
            comments_text = "\n".join(comments_lines) or "No comments available."
            blocks.append(f"""### Post {i}: {p.get('title', 'Untitled')}
**Author:** u/{p.get('author', '[deleted]')} | **Score:** {p.get('score', 0)} | **Comments:** {p.get('num_comments', 0)}{sub_tag}
**URL:** {p.get('permalink', 'N/A')}

**Content:**
{p.get('selftext', '') or 'No text content.'}

**Top Comments:**
{comments_text}""")
    return blocks
