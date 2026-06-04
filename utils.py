import os
import json
from datetime import datetime, timedelta

MEMORY_PATH = "memory/memory.json"
OUTPUT_DIR = "output"

def load_memory():
    os.makedirs("memory", exist_ok=True)
    if not os.path.exists(MEMORY_PATH):
        return {"ttl_days": 7, "post_cache": {}, "run_log": [], "model_cache": {}}
    with open(MEMORY_PATH) as f:
        return json.load(f)

def save_memory(memory):
    with open(MEMORY_PATH, "w") as f:
        json.dump(memory, f, indent=2)

def save_report(subreddit, time_filter, content):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    date_str = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    filename = f"{OUTPUT_DIR}/{subreddit}_{time_filter}_{date_str}.md"
    with open(filename, "w") as f:
        f.write(content)
    return filename

def get_cached_summary(post_id, subreddit, ttl_days):
    memory = load_memory()
    try:
        entry = memory["post_cache"][subreddit][post_id]
        cached_at = datetime.fromisoformat(entry["cached_at"])
        if (datetime.now() - cached_at).days < ttl_days:
            return entry["summary"]
    except (KeyError, TypeError, ValueError):
        pass
    return None

def set_cached_summary(post_id, subreddit, title, summary):
    memory = load_memory()
    memory["post_cache"].setdefault(subreddit, {})[post_id] = {
        "title": title,
        "summary": summary,
        "cached_at": datetime.now().isoformat()
    }
    save_memory(memory)

def clear_cache():
    memory = load_memory()
    memory["post_cache"] = {}
    save_memory(memory)
