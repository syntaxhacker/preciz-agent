import math
from datetime import datetime

import requests

from utils import load_memory, save_memory

KNOWN_MODELS = {
    "openrouter/owl-alpha": {"context": 1_048_576, "max_output": 262_144},
    "openrouter/auto": None,
}


def resolve_context_window(model):
    known = KNOWN_MODELS.get(model)
    if known is not None and "context" in known:
        return known["context"]

    memory = load_memory()
    cached = memory.get("model_cache", {}).get(model)
    if cached and "context" in cached:
        return cached["context"]

    try:
        resp = requests.get("https://openrouter.ai/api/v1/models", timeout=10)
        resp.raise_for_status()
        models = resp.json()
        for m in models.get("data", []):
            if m.get("id") == model:
                ctx = m.get("context_length", 131_072)
                max_out = m.get("max_output", None) or m.get("top_provider", {}).get("max_output", None)
                memory.setdefault("model_cache", {})[model] = {
                    "context": ctx,
                    "max_output": max_out,
                    "cached_at": datetime.now().isoformat(),
                }
                save_memory(memory)
                return ctx
    except Exception:
        pass

    return 131_072


def resolve_max_output(model):
    known = KNOWN_MODELS.get(model)
    if known is not None and "max_output" in known:
        return known["max_output"]

    memory = load_memory()
    cached = memory.get("model_cache", {}).get(model)
    if cached and cached.get("max_output"):
        return cached["max_output"]

    return None


def suggest_max_tokens(model, estimated_input):
    ctx = resolve_context_window(model)
    max_out = resolve_max_output(model)
    overhead = 2000
    buffer_safety = int(ctx * 0.05)
    available = ctx - estimated_input - overhead - buffer_safety
    cap = max_out if max_out else 262144
    return max(2000, min(cap, available))


def estimate_input_tokens(posts):
    total_chars = 2000
    for p in posts:
        total_chars += len(p.get("title", ""))
        total_chars += len(p.get("selftext", ""))
        for c in p.get("comments", []):
            total_chars += len(c.get("body", ""))
    return total_chars // 4


_FREE_MODELS_CACHE = []

def get_free_models(force_refresh=False):
    global _FREE_MODELS_CACHE
    if force_refresh:
        _FREE_MODELS_CACHE = []

    if _FREE_MODELS_CACHE:
        return _FREE_MODELS_CACHE

    memory = load_memory()
    cached = memory.get("free_models")
    cached_at = memory.get("free_models_cached_at")

    if force_refresh:
        memory["free_models_cached_at"] = None
        save_memory(memory)
        cached = None
        cached_at = None

    if cached and cached_at:
        try:
            age = (datetime.now() - datetime.fromisoformat(cached_at)).total_seconds()
            ttl = memory.get("ttl_days", 1) * 86400
            if age < ttl:
                _FREE_MODELS_CACHE = cached
                return cached
        except Exception:
            pass

    try:
        resp = requests.get("https://openrouter.ai/api/v1/models", timeout=15)
        resp.raise_for_status()
        data = resp.json().get("data", [])
        free = [
            m for m in data
            if m.get("pricing", {}).get("prompt") == "0"
            and m.get("pricing", {}).get("completion") == "0"
        ]
        models = sorted(
            ({"id": m["id"], "name": m.get("name", m["id"]), "context": m.get("context_length", 0)} for m in free),
            key=lambda x: x["id"],
        )
        memory["free_models"] = models
        memory["free_models_cached_at"] = datetime.now().isoformat()
        save_memory(memory)
        _FREE_MODELS_CACHE = models
        return models
    except Exception:
        return cached or []


def choose_strategy(posts, model, threshold=0.5):
    if not posts:
        return {"mode": "one_shot", "max_tokens": 4000}
    ctx = resolve_context_window(model)
    est = estimate_input_tokens(posts)
    mt = suggest_max_tokens(model, est)
    if est < ctx * threshold:
        return {"mode": "one_shot", "context_window": ctx, "estimated_tokens": est, "max_tokens": mt}
    per_post = est / len(posts)
    batch_size = max(1, int((ctx * threshold) / per_post))
    num_batches = math.ceil(len(posts) / batch_size)
    return {
        "mode": "batch",
        "batch_size": batch_size,
        "batches": num_batches,
        "context_window": ctx,
        "estimated_tokens": est,
        "max_tokens": mt,
        "synthesis_max_tokens": suggest_max_tokens(model, num_batches * 500),
    }
