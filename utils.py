import os
import json
import tempfile
import contextvars
import shutil
from datetime import datetime, timezone, timedelta


_BASE = os.path.dirname(os.path.abspath(__file__))
_DATA_DIR = os.environ.get("PRECIZ_DATA_DIR", _BASE)
current_username = contextvars.ContextVar('current_username', default=None)

SESSIONS_DIR = None
ROUTINES_DIR = None
MEMORY_DIR = None


def _user_data_dir(username=None):
    if username is None:
        username = current_username.get()
    if username is None:
        username = os.environ.get("PRECIZ_DEFAULT_USER", "admin")
    return os.path.join(_DATA_DIR, "data", username)


def memory_path(username=None):
    return os.path.join(_user_data_dir(username), "memory", "memory.json")


def sessions_dir(username=None):
    if SESSIONS_DIR is not None:
        return SESSIONS_DIR
    return os.path.join(_user_data_dir(username), "sessions/")


def routines_dir(username=None):
    if ROUTINES_DIR is not None:
        return ROUTINES_DIR
    return os.path.join(_user_data_dir(username), "routines/")


def reddit_creds_dir(username=None):
    return os.path.join(_user_data_dir(username), "reddit_creds/")


def indmoney_tokens_dir(username=None):
    return os.path.join(_user_data_dir(username), "indmoney_tokens/")


def load_memory():
    _p = memory_path()
    os.makedirs(os.path.dirname(_p), exist_ok=True)
    if not os.path.exists(_p):
        return {"ttl_days": 7, "model_cache": {}}
    try:
        with open(_p) as f:
            return json.load(f)
    except json.JSONDecodeError:
        return {"ttl_days": 7, "model_cache": {}}

def save_memory(memory):
    _p = memory_path()
    os.makedirs(os.path.dirname(_p), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(_p), suffix=".json")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(memory, f, indent=2)
        os.replace(tmp, _p)
    except Exception:
        try:
            os.unlink(tmp)
        except Exception:
            pass
        raise


def save_session(session):
    _d = sessions_dir()
    os.makedirs(_d, exist_ok=True)
    path = os.path.join(_d, f"{session['id']}.json")
    fd, tmp = tempfile.mkstemp(dir=_d, suffix=".json")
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
    _d = sessions_dir()
    path = os.path.join(_d, f"{session_id}.json")
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return json.load(f)

def list_sessions():
    _d = sessions_dir()
    os.makedirs(_d, exist_ok=True)
    sessions = []
    for fname in os.listdir(_d):
        if fname.endswith(".json"):
            try:
                with open(os.path.join(_d, fname)) as f:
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
    _d = sessions_dir()
    path = os.path.join(_d, f"{session_id}.json")
    if os.path.exists(path):
        os.remove(path)

def delete_sessions(ids: list):
    for session_id in ids:
        delete_session(session_id)


def save_routine(routine):
    _d = routines_dir()
    os.makedirs(_d, exist_ok=True)
    path = os.path.join(_d, f"{routine['id']}.json")
    fd, tmp = tempfile.mkstemp(dir=_d, suffix=".json")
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
    _d = routines_dir()
    path = os.path.join(_d, f"{routine_id}.json")
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return json.load(f)

def list_routines():
    _d = routines_dir()
    os.makedirs(_d, exist_ok=True)
    routines = []
    now = datetime.now(timezone.utc)
    for fname in os.listdir(_d):
        if fname.endswith(".json"):
            try:
                with open(os.path.join(_d, fname)) as f:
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
    _d = routines_dir()
    path = os.path.join(_d, f"{routine_id}.json")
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


def save_reddit_credentials(user_id: str, client_id: str, client_secret: str, username: str = "", password: str = ""):
    _d = reddit_creds_dir()
    os.makedirs(_d, exist_ok=True)
    path = os.path.join(_d, f"{user_id}.json")
    fd, tmp = tempfile.mkstemp(dir=_d, suffix=".json")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump({
                "user_id": user_id,
                "client_id": client_id,
                "client_secret": client_secret,
                "username": username,
                "password": password,
                "updated": datetime.now(timezone.utc).isoformat(),
            }, f)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except Exception:
            pass
        raise

def get_reddit_credentials(user_id: str) -> dict | None:
    _d = reddit_creds_dir()
    path = os.path.join(_d, f"{user_id}.json")
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return json.load(f)

def delete_reddit_credentials(user_id: str):
    _d = reddit_creds_dir()
    path = os.path.join(_d, f"{user_id}.json")
    if os.path.exists(path):
        os.remove(path)


def save_indmoney_token(user_id: str, access_token: str):
    _d = indmoney_tokens_dir()
    os.makedirs(_d, exist_ok=True)
    path = os.path.join(_d, f"{user_id}.json")
    fd, tmp = tempfile.mkstemp(dir=_d, suffix=".json")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump({
                "user_id": user_id,
                "access_token": access_token,
                "updated": datetime.now(timezone.utc).isoformat(),
            }, f)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except Exception:
            pass
        raise

def get_indmoney_token(user_id: str) -> str | None:
    _d = indmoney_tokens_dir()
    path = os.path.join(_d, f"{user_id}.json")
    if not os.path.exists(path):
        return None
    with open(path) as f:
        data = json.load(f)
    return data.get("access_token")

def delete_indmoney_token(user_id: str):
    _d = indmoney_tokens_dir()
    path = os.path.join(_d, f"{user_id}.json")
    if os.path.exists(path):
        os.remove(path)


def migrate_legacy_data():
    from auth import register_user, user_count
    if user_count() > 0:
        return
    legacy_dirs = [
        ("sessions", os.path.join(_DATA_DIR, "sessions")),
        ("routines", os.path.join(_DATA_DIR, "routines")),
        ("memory", os.path.join(_DATA_DIR, "memory")),
        ("reddit_creds", os.path.join(_DATA_DIR, "reddit_creds")),
        ("indmoney_tokens", os.path.join(_DATA_DIR, "indmoney_tokens")),
    ]
    admin_username = os.environ.get("PRECIZ_DEFAULT_USER", "admin")
    admin_password = os.environ.get("PRECIZ_ADMIN_PASSWORD", "admin")
    register_user(admin_username, admin_password)
    has_legacy = any(os.path.isdir(d) for _, d in legacy_dirs)
    if not has_legacy:
        return
    admin_dir = os.path.join(_DATA_DIR, "data", admin_username)
    for name, src in legacy_dirs:
        if os.path.isdir(src):
            dst = os.path.join(admin_dir, name)
            shutil.move(src, dst)
    print(f"Migrated legacy data to {admin_dir}")
