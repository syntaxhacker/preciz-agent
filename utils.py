import os
import json
from datetime import datetime

MEMORY_PATH = "memory/memory.json"
OUTPUT_DIR = "output"

def load_memory():
    os.makedirs("memory", exist_ok=True)
    if not os.path.exists(MEMORY_PATH):
        return {"seen_posts": [], "run_log": []}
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
