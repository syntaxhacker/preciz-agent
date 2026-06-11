import os
import json
import tempfile
from datetime import datetime, timezone, timedelta


_BASE = os.path.dirname(os.path.abspath(__file__))
MEMORY_PATH = os.path.join(_BASE, "memory", "memory.json")

def load_memory():
    os.makedirs(os.path.dirname(MEMORY_PATH), exist_ok=True)
    if not os.path.exists(MEMORY_PATH):
        return {"ttl_days": 7, "model_cache": {}}
    with open(MEMORY_PATH) as f:
        return json.load(f)

def save_memory(memory):
    with open(MEMORY_PATH, "w") as f:
        json.dump(memory, f, indent=2)

SESSIONS_DIR = os.path.join(_BASE, "sessions")

def save_session(session):
    os.makedirs(SESSIONS_DIR, exist_ok=True)
    path = os.path.join(SESSIONS_DIR, f"{session['id']}.json")
    fd, tmp = tempfile.mkstemp(dir=SESSIONS_DIR, suffix=".json")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(session, f, indent=2)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except Exception:
            pass
        raise

def load_session(session_id):
    path = os.path.join(SESSIONS_DIR, f"{session_id}.json")
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return json.load(f)

def list_sessions():
    os.makedirs(SESSIONS_DIR, exist_ok=True)
    sessions = []
    for fname in os.listdir(SESSIONS_DIR):
        if fname.endswith(".json"):
            try:
                with open(os.path.join(SESSIONS_DIR, fname)) as f:
                    s = json.load(f)
                    sessions.append({
                        "id": s["id"],
                        "title": s.get("title", "Untitled"),
                        "created": s.get("created", ""),
                        "updated": s.get("updated", ""),
                        "model": s.get("model", ""),
                    })
            except (json.JSONDecodeError, KeyError):
                continue
    sessions.sort(key=lambda x: x.get("created", ""), reverse=True)
    return sessions

def delete_session(session_id):
    path = os.path.join(SESSIONS_DIR, f"{session_id}.json")
    if os.path.exists(path):
        os.remove(path)

def delete_sessions(ids: list):
    for session_id in ids:
        delete_session(session_id)

ROUTINES_DIR = os.path.join(_BASE, "routines")

def save_routine(routine):
    os.makedirs(ROUTINES_DIR, exist_ok=True)
    path = os.path.join(ROUTINES_DIR, f"{routine['id']}.json")
    fd, tmp = tempfile.mkstemp(dir=ROUTINES_DIR, suffix=".json")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(routine, f, indent=2)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except Exception:
            pass
        raise

def load_routine(routine_id):
    path = os.path.join(ROUTINES_DIR, f"{routine_id}.json")
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return json.load(f)

def list_routines():
    os.makedirs(ROUTINES_DIR, exist_ok=True)
    routines = []
    now = datetime.now(timezone.utc)
    for fname in os.listdir(ROUTINES_DIR):
        if fname.endswith(".json"):
            try:
                with open(os.path.join(ROUTINES_DIR, fname)) as f:
                    r = json.load(f)
                if r.get("enabled", False):
                    interval = r.get("interval_minutes", 60)
                    next_iso = r.get("next_run")
                    if not next_iso:
                        base = r.get("last_run") or r.get("created_at")
                        if base:
                            next_dt = datetime.fromisoformat(base) + timedelta(minutes=interval)
                            r["next_run"] = next_dt.isoformat()
                routines.append(r)
            except (json.JSONDecodeError, KeyError, ValueError):
                continue
    routines.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return routines

def delete_routine(routine_id):
    path = os.path.join(ROUTINES_DIR, f"{routine_id}.json")
    if os.path.exists(path):
        os.remove(path)

ROUTINE_MIN_MESSAGES = 5

def analyze_session_for_routine(session: dict) -> dict:
    messages = session.get("messages", [])
    msg_count = len(messages)
    tool_call_count = sum(1 for m in messages if m.get("role") == "tool_result")
    first_user_msg = ""
    for m in messages:
        if m.get("role") == "user":
            first_user_msg = m.get("content", "")
            break
    qualifies = msg_count >= ROUTINE_MIN_MESSAGES and tool_call_count >= 1
    return {
        "qualifies": qualifies,
        "message_count": msg_count,
        "tool_call_count": tool_call_count,
        "suggested_prompt": first_user_msg if qualifies else "",
    }

def build_routine_prompt_context(session: dict) -> str:
    messages = session.get("messages", [])
    user_msgs = []
    tool_types = set()
    for m in messages:
        if m.get("role") == "user":
            user_msgs.append(m.get("content", ""))
        elif m.get("role") == "tool_result":
            tool_types.add(m.get("tool", ""))
    context = "User messages:\n"
    for i, msg in enumerate(user_msgs):
        context += f"{i+1}. {msg[:200]}\n"
    if tool_types:
        context += f"\nTools used: {', '.join(sorted(tool_types))}"
    return context

def update_memory_from_session(session: dict):
    mem = load_memory()
    feedback = mem.setdefault("tool_feedback", {})
    for m in session.get("messages", []):
        if m.get("role") == "tool_result":
            tool = m.get("tool", "unknown")
            content = m.get("content", "")
            entry = feedback.setdefault(tool, {"success": 0, "error": 0, "total": 0})
            entry["total"] += 1
            if "error" in content[:100].lower() or "failed" in content[:100].lower():
                entry["error"] += 1
            else:
                entry["success"] += 1
    mem["tool_feedback"] = feedback
    save_memory(mem)

def build_memory_context() -> str:
    mem = load_memory()
    feedback = mem.get("tool_feedback", {})
    if not feedback:
        return ""
    parts = ["## Learning from Past Sessions\nBased on previous tool calls:"]
    for tool, stats in sorted(feedback.items()):
        rate = stats["success"] / max(stats["total"], 1) * 100
        parts.append(f"- {tool}: {stats['success']}/{stats['total']} successful ({rate:.0f}%)")
    return "\n".join(parts)


REDDIT_CREDS_DIR = os.path.join(_BASE, "reddit_creds")

def save_reddit_credentials(user_id: str, client_id: str, client_secret: str):
    os.makedirs(REDDIT_CREDS_DIR, exist_ok=True)
    path = os.path.join(REDDIT_CREDS_DIR, f"{user_id}.json")
    with open(path, "w") as f:
        json.dump({
            "user_id": user_id,
            "client_id": client_id,
            "client_secret": client_secret,
            "updated": datetime.now(timezone.utc).isoformat(),
        }, f)

def get_reddit_credentials(user_id: str) -> dict | None:
    path = os.path.join(REDDIT_CREDS_DIR, f"{user_id}.json")
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return json.load(f)

def delete_reddit_credentials(user_id: str):
    path = os.path.join(REDDIT_CREDS_DIR, f"{user_id}.json")
    if os.path.exists(path):
        os.remove(path)


INDMONEY_TOKENS_DIR = os.path.join(_BASE, "indmoney_tokens")

def save_indmoney_token(user_id: str, access_token: str):
    os.makedirs(INDMONEY_TOKENS_DIR, exist_ok=True)
    path = os.path.join(INDMONEY_TOKENS_DIR, f"{user_id}.json")
    with open(path, "w") as f:
        json.dump({
            "user_id": user_id,
            "access_token": access_token,
            "updated": datetime.now(timezone.utc).isoformat(),
        }, f)

def get_indmoney_token(user_id: str) -> str | None:
    path = os.path.join(INDMONEY_TOKENS_DIR, f"{user_id}.json")
    if not os.path.exists(path):
        return None
    with open(path) as f:
        data = json.load(f)
    return data.get("access_token")

def delete_indmoney_token(user_id: str):
    path = os.path.join(INDMONEY_TOKENS_DIR, f"{user_id}.json")
    if os.path.exists(path):
        os.remove(path)
