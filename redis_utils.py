import json
import os
import asyncio
import contextvars

try:
    import redis.asyncio as aioredis
    HAS_REDIS = True
except ImportError:
    aioredis = None  # type: ignore
    HAS_REDIS = False

from utils import sessions_dir, save_session as file_save, load_session as file_load, list_sessions as file_list, delete_session as file_del

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6380/0")
REDIS_TTL = int(os.environ.get("REDIS_SESSION_TTL", "86400"))

_redis = None
_enabled = False

_username = contextvars.ContextVar('_redis_username', default=None)


def _ensure_username() -> str:
    u = _username.get()
    if u:
        return u
    from utils import current_username
    u = current_username.get()
    if u:
        _username.set(u)
        return u
    u = os.environ.get("PRECIZ_DEFAULT_USER", "admin")
    _username.set(u)
    return u


async def init():
    global _redis, _enabled
    if not HAS_REDIS:
        return
    try:
        _redis = aioredis.from_url(REDIS_URL, decode_responses=True)
        await _redis.ping()
        _enabled = True
        print(f"[redis] Connected {REDIS_URL}")
    except Exception as e:
        _redis = None
        _enabled = False
        print(f"[redis] Not available — using file storage ({e})")


async def close():
    global _redis, _enabled
    if _redis:
        await _redis.aclose()
        _redis = None
        _enabled = False


def _is_enabled():
    if not _enabled or _redis is None:
        return False
    import sys
    utils_mod = sys.modules.get("utils")
    if utils_mod and getattr(utils_mod, 'SESSIONS_DIR', None) is not None:
        return False
    if utils_mod and getattr(utils_mod, 'ROUTINES_DIR', None) is not None:
        return False
    return True


async def save_session(session: dict):
    file_save(session)
    if not _is_enabled():
        return
    sid = session["id"]
    uname = _ensure_username()
    await _redis.set(f"session:{uname}:{sid}", json.dumps(session), ex=REDIS_TTL)
    await _redis.hset(f"session:index:{uname}", sid, json.dumps({
        "id": sid,
        "title": session.get("title", "Untitled"),
        "created": session.get("created", ""),
        "updated": session.get("updated", ""),
        "model": session.get("model", ""),
        "status": session.get("status", "completed"),
        "routine_eligible": _check_routine_eligible(session),
    }))


async def load_session(session_id: str) -> dict | None:
    if _is_enabled():
        uname = _ensure_username()
        data = await _redis.get(f"session:{uname}:{session_id}")
        if data:
            return json.loads(data)
    session = file_load(session_id)
    if session and _is_enabled():
        uname = _ensure_username()
        await _redis.set(f"session:{uname}:{session_id}", json.dumps(session), ex=REDIS_TTL)
    return session


async def list_sessions():
    if _is_enabled():
        uname = _ensure_username()
        entries = await _redis.hgetall(f"session:index:{uname}")
        if entries:
            sessions = []
            for v in entries.values():
                try:
                    sessions.append(json.loads(v))
                except json.JSONDecodeError:
                    pass
            sessions.sort(key=lambda x: x.get("created", ""), reverse=True)
            return sessions
    sessions = file_list()
    if sessions and _is_enabled():
        await _warm_index(sessions)
    return sessions


async def _warm_index(sessions: list[dict]):
    uname = _ensure_username()
    for s in sessions:
        sid = s["id"]
        await _redis.hset(f"session:index:{uname}", sid, json.dumps({
            "id": sid,
            "title": s.get("title", "Untitled"),
            "created": s.get("created", ""),
            "updated": s.get("updated", ""),
            "model": s.get("model", ""),
        }))


async def delete_session(session_id: str):
    file_del(session_id)
    if _is_enabled():
        uname = _ensure_username()
        await _redis.delete(f"session:{uname}:{session_id}")
        await _redis.hdel(f"session:index:{uname}", session_id)


async def delete_sessions(ids: list[str]):
    for sid in ids:
        await delete_session(sid)


def _check_routine_eligible(session: dict) -> bool:
    from utils import ROUTINE_MIN_MESSAGES
    messages = session.get("messages", [])
    msg_count = len(messages)
    tool_call_count = sum(1 for m in messages if m.get("role") == "tool_result")
    return msg_count >= ROUTINE_MIN_MESSAGES and tool_call_count >= 1
