import asyncio
import json
import logging
import os
import re
import threading
import time
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from openai import OpenAI
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse
import jwt

load_dotenv()

from auth import register_user, authenticate_user, verify_token as verify_jwt_token, user_count
from utils import migrate_legacy_data, current_username

load_dotenv()

logger = logging.getLogger("preciz")
logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(name)s:%(message)s")


def auto_create_test_user():
    """Create testuser account on startup so E2E tests can log in."""
    from datetime import datetime, timezone
    from auth import hash_password, _get_db
    from sqlite3 import IntegrityError
    db = _get_db()
    try:
        db.execute(
            "INSERT INTO users (username, password, role, created_at) VALUES (?, ?, ?, ?)",
            ("testuser", hash_password("testpass"), "user", datetime.now(timezone.utc).isoformat()),
        )
        db.commit()
    except IntegrityError:
        pass  # already exists


app = FastAPI(title="Preciz API")

# ── Debug: log process ancestry and shutdown reason ────────────────────────
@app.on_event("startup")
async def _startup_log():
    pid = os.getpid()
    ppid = os.getppid()
    pgid = os.getpgid(pid)
    sid = os.getsid(pid)
    parent_cmd = "?"
    try:
        with open(f"/proc/{ppid}/cmdline") as f:
            parent_cmd = f.read().replace("\0", " ").strip()
    except OSError:
        pass
    logger.info("Process: PID=%d PPID=%d PGID=%d SID=%d parent_cmd=%s", pid, ppid, pgid, sid, parent_cmd)

@app.on_event("shutdown")
async def _shutdown_log():
    logger.warning("Shutting down (PID=%d PPID=%d)", os.getpid(), os.getppid())

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    public_paths = ["/api/health", "/api/auth/status", "/api/login", "/api/register", "/api/verify", "/docs", "/openapi.json"]
    if any(request.url.path.startswith(p) for p in public_paths):
        return await call_next(request)

    auth = request.headers.get("authorization", "")
    if not auth.startswith("Bearer "):
        return JSONResponse(status_code=401, content={"error": "Missing or invalid token"})

    token = auth[7:]
    payload = verify_jwt_token(token)
    if payload is None:
        return JSONResponse(status_code=401, content={"error": "Invalid or expired token"})

    current_username.set(payload["username"])
    response = await call_next(request)
    return response


from routers.indmoney import router as indmoney_router
app.include_router(indmoney_router)
from routers.upstox import router as upstox_router
app.include_router(upstox_router)

# ── Models ──────────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    messages: list
    model: Optional[str] = None
    max_rounds: Optional[int] = 12
    id: Optional[str] = None
    selectedChatModel: Optional[str] = None
    user_id: Optional[str] = None

class RoutineCreate(BaseModel):
    name: str
    prompt: str
    interval_minutes: int = 60

class RoutineRun(BaseModel):
    model: Optional[str] = None

class BatchDeleteRequest(BaseModel):
    ids: list[str]

class SuggestPromptRequest(BaseModel):
    model: Optional[str] = None


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str
    password: str


# ── Auth Endpoints ──────────────────────────────────────────────────────────


@app.post("/api/login")
async def login(req: LoginRequest):
    result, err = authenticate_user(req.username, req.password)
    if err:
        return JSONResponse(status_code=401, content={"error": err})
    return result


@app.post("/api/register")
async def register(req: RegisterRequest):
    result, err = register_user(req.username, req.password)
    if err:
        return JSONResponse(status_code=400, content={"error": err})
    return result


@app.post("/api/verify")
async def verify(req: dict):
    token = req.get("token")
    if not token:
        return JSONResponse(status_code=401, content={"error": "No token"})
    payload = verify_jwt_token(token)
    if not payload:
        return JSONResponse(status_code=401, content={"error": "Invalid token"})
    return {"username": payload["username"], "role": payload.get("role", "user")}


@app.get("/api/auth/status")
async def auth_status():
    return {"auth_required": True}


# ── SSE Chat Streaming ──────────────────────────────────────────────────────

from summarizer.llm_client import agent_chat, StreamChunk, ToolEvent, FinalResponse
from summarizer.model_utils import get_free_models, get_local_models
from summarizer.constants import DEFAULT_MODEL, get_provider_for_model, get_provider_config
import utils
import redis_utils
from utils import load_memory, save_memory, analyze_session_for_routine, build_routine_prompt_context
from utils import save_session, load_session, save_routine, load_routine, list_routines, delete_routine as _delete_routine
import summarizer.llm_client as llm_client

DEBUG_IDS: set[str] = set()
_active_sessions: set[str] = set()
_sse_buffers: dict[str, list[str]] = {}
_sse_done: set[str] = set()
_shared_lock = threading.Lock()

def _extract_text(msg: dict) -> str:
    if "parts" in msg:
        parts = [p for p in msg.get("parts", []) if p.get("type") == "text"]
        if len(parts) > 1:
            print(f"[DUBUG] _extract_text: msg has {len(parts)} text parts, total={sum(len(p.get('text','')) for p in parts)}, ids={[p.get('id','?') for p in parts]}")
        return "".join(p.get("text", "") for p in parts)
    return msg.get("content", "")

def _convert_messages(msgs: list) -> list:
    """Convert messages to flat {role, content} format for agent context."""
    out = []
    for m in msgs:
        role = m.get("role", "user")
        content = _extract_text(m)
        if role == "user":
            out.append({"role": "user", "content": content or "..."})
        elif role == "assistant":
            if content:
                out.append({"role": "assistant", "content": content})
        elif role == "tool_result" or role == "tool":
            out.append({
                "role": "tool_result",
                "tool": m.get("tool", "tool"),
                "content": m.get("content", content),
            })
    return out

def _flatten_messages(msgs: list) -> list:
    """Flatten AI SDK parts-format messages into flat {role, content} format."""
    out = []
    for m in msgs:
        role = m.get("role", "user")
        if role == "tool" or role == "tool_result":
            out.append({
                "role": "tool_result",
                "tool": m.get("tool", m.get("toolName", "tool")),
                "input": m.get("input", ""),
                "content": m.get("content", m.get("output", "")),
            })
        elif "parts" in m:
            buf = ""
            for p in m.get("parts", []):
                t = p.get("type", "")
                if t == "text":
                    buf += p.get("text", "")
                elif t == "tool-call":
                    if buf:
                        out.append({"role": role, "content": buf})
                        buf = ""
                elif t == "tool-result":
                    if buf:
                        out.append({"role": role, "content": buf})
                        buf = ""
                    out.append({
                        "role": "tool_result",
                        "tool": p.get("toolName", "tool"),
                        "input": "",
                        "content": p.get("result", ""),
                    })
                elif t.startswith("tool-") or t == "dynamic-tool":
                    if buf:
                        out.append({"role": role, "content": buf})
                        buf = ""
                    out.append({
                        "role": "tool_result",
                        "tool": p.get("toolName", p.get("name", t.replace("tool-", ""))),
                        "input": p.get("input", ""),
                        "content": p.get("output", "") or p.get("result", ""),
                    })
            if buf:
                out.append({"role": role, "content": buf})
        else:
            out.append({"role": role, "content": m.get("content", "")})
    return out

@app.post("/api/chat")
async def chat_stream(req: ChatRequest):
    model = req.model or req.selectedChatModel or DEFAULT_MODEL
    max_rounds = req.max_rounds or 12
    conv_messages = _convert_messages(req.messages)
    session_id = req.id
    user_id = req.user_id

    if session_id:
        with _shared_lock:
            _active_sessions.add(session_id)
            _sse_buffers[session_id] = []
            _sse_done.discard(session_id)
        existing = load_session(session_id)
        if not existing:
            save_session({
                "id": session_id,
                "title": "Chat",
                "status": "running",
                "messages": _flatten_messages(req.messages),
                "created": datetime.now(timezone.utc).isoformat(),
                "updated": datetime.now(timezone.utc).isoformat(),
            })

    def _buffer_event(data: dict):
        if session_id:
            with _shared_lock:
                if session_id in _sse_buffers:
                    _sse_buffers[session_id].append(data)

    def _sse(data: dict) -> dict:
        _buffer_event(data)
        return {"data": json.dumps(data)}

    async def event_generator():
        msg_id = str(uuid.uuid4())
        yield _sse({"type": "text-start", "id": msg_id})
        streamed = False

        queue = asyncio.Queue()
        loop = asyncio.get_running_loop()

        response_text = ""
        new_messages: list[dict] = []
        current_text = ""

        def _flush_text():
            nonlocal current_text
            if current_text.strip():
                new_messages.append({"role": "assistant", "content": current_text.strip()})
            current_text = ""

        def _run_agent():
            nonlocal response_text, current_text
            try:
                for event in agent_chat(conv_messages, model=model, max_rounds=max_rounds, user_id=user_id):
                    if isinstance(event, StreamChunk):
                        current_text += event.text
                    elif isinstance(event, ToolEvent):
                        _flush_text()
                        new_messages.append({
                            "role": "tool_result",
                            "tool": event.tool,
                            "input": event.input,
                            "content": event.result,
                        })
                    elif isinstance(event, FinalResponse):
                        if current_text.strip():
                            response_text = event.text
                        else:
                            response_text = event.text
                            current_text = event.text
                    loop.call_soon_threadsafe(queue.put_nowait, event)
                    # Yield GIL so main event loop can process HTTP requests
                    time.sleep(0)
                _flush_text()
                loop.call_soon_threadsafe(queue.put_nowait, StopIteration)
            except Exception as e:
                loop.call_soon_threadsafe(queue.put_nowait, e)
            finally:
                if session_id:
                    existing = load_session(session_id) or {}
                    all_msgs = _flatten_messages(req.messages) + new_messages
                    save_session({
                        "id": session_id,
                        "title": existing.get("title", "Chat"),
                        "model": existing.get("model", model),
                        "created": existing.get("created", datetime.now(timezone.utc).isoformat()),
                        "status": "completed" if response_text else "interrupted",
                        "messages": all_msgs,
                        "updated": datetime.now(timezone.utc).isoformat(),
                    })
                    try:
                        from utils import analyze_session_for_routine, update_memory_from_session
                        update_memory_from_session({
                            "id": session_id,
                            "messages": all_msgs,
                        })
                        routine_suggestion = analyze_session_for_routine({
                            "id": session_id,
                            "messages": all_msgs,
                        })
                        if routine_suggestion.get("qualifies"):
                            print(f"[SAVE] session {session_id} qualifies for routine suggestion")
                    except Exception:
                        pass
                with _shared_lock:
                    _active_sessions.discard(session_id)
                    _sse_done.add(session_id)

        thread = threading.Thread(target=_run_agent, daemon=True)
        thread.start()

        try:
            while True:
                item = await queue.get()
                if item is StopIteration:
                    break
                if isinstance(item, Exception):
                    print(f"[ERROR] agent_chat: {item}")
                    break
                event = item

                if isinstance(event, StreamChunk):
                    streamed = True
                    yield _sse({"type": "text-delta", "id": msg_id, "delta": event.text})
                elif isinstance(event, ToolEvent):
                    print(f"[DUBUG] ToolEvent: tool={event.tool}, streamed={streamed}, ending msg {msg_id}")
                    yield _sse({"type": "text-end", "id": msg_id})
                    tc_id = f"tc_{uuid.uuid4().hex[:12]}"
                    yield _sse({
                        "type": "tool-input-start",
                        "toolCallId": tc_id,
                        "toolName": event.tool,
                        "providerExecuted": True,
                    })
                    yield _sse({
                        "type": "tool-input-available",
                        "toolCallId": tc_id,
                        "toolName": event.tool,
                        "input": event.input,
                        "providerExecuted": True,
                    })
                    yield _sse({
                        "type": "tool-output-available",
                        "toolCallId": tc_id,
                        "output": event.result,
                        "providerExecuted": True,
                    })
                    msg_id = str(uuid.uuid4())
                    yield _sse({"type": "text-start", "id": msg_id})
                    streamed = False
                elif isinstance(event, FinalResponse):
                    if not streamed:
                        print(f"[DUBUG] FinalResponse SENT (not streamed before) for msg {msg_id}, text_len={len(event.text)}")
                        yield _sse({"type": "text-delta", "id": msg_id, "delta": event.text})
                    else:
                        print(f"[DUBUG] FinalResponse SKIPPED (streamed before) for msg {msg_id}, text_len={len(event.text)}")

            yield _sse({"type": "text-end", "id": msg_id})
            yield _sse({"type": "finish", "finishReason": "stop"})
        except asyncio.CancelledError:
            # Client disconnected — agent thread keeps running in background
            # Thread's finally block saves session when done
            raise

    return EventSourceResponse(event_generator())


@app.get("/api/chat/stream/{session_id}")
async def stream_session(session_id: str):
    with _shared_lock:
        found = session_id in _sse_buffers or session_id in _sse_done
    if not found:
        raise HTTPException(404, "Session not found or not running")

    async def replay():
        idx = 0
        with _shared_lock:
            buf = _sse_buffers.get(session_id)
        try:
            while True:
                current_len = len(buf) if buf else 0
                while idx < current_len:
                    yield {"data": json.dumps(buf[idx])}
                    idx += 1
                with _shared_lock:
                    if session_id in _sse_done:
                        break
                await asyncio.sleep(0.3)
        finally:
            with _shared_lock:
                _sse_buffers.pop(session_id, None)
                _sse_done.discard(session_id)

    return EventSourceResponse(replay())


# ── Models ──────────────────────────────────────────────────────────────────

@app.get("/api/models")
async def list_models(force: bool = False):
    mem = await asyncio.to_thread(load_memory)
    openrouter_models = await asyncio.to_thread(get_free_models, force_refresh=force)
    local_models = await asyncio.to_thread(get_local_models)
    all_models = openrouter_models + local_models
    last_model = mem.get("last_model", DEFAULT_MODEL)
    return {"models": all_models, "last_model": last_model}

# ── Sessions ────────────────────────────────────────────────────────────────

@app.get("/api/sessions")
async def list_sessions_api():
    sessions = await redis_utils.list_sessions()
    for s in sessions:
        with _shared_lock:
            is_active = s["id"] in _active_sessions
        if is_active:
            s["status"] = "running"
        else:
            full = await redis_utils.load_session(s["id"])
            if full:
                s["status"] = full.get("status", "completed")
                s["routine_eligible"] = analyze_session_for_routine(full)["qualifies"]
            else:
                s["status"] = "completed"
                s["routine_eligible"] = False
    return {"sessions": sessions}

@app.get("/api/sessions/search")
async def search_sessions(q: str = ""):
    if not q.strip():
        return await list_sessions_api()
    ql = q.lower()
    sessions_dir = utils.SESSIONS_DIR
    os.makedirs(sessions_dir, exist_ok=True)
    results = []
    for fname in os.listdir(sessions_dir):
        if not fname.endswith(".json"):
            continue
        try:
            with open(os.path.join(sessions_dir, fname)) as f:
                s = json.load(f)
        except Exception:
            continue
        text = json.dumps(s).lower()
        if ql in text:
            results.append({
                "id": s["id"],
                "title": s.get("title", "Untitled"),
                "created": s.get("created", ""),
                "updated": s.get("updated", ""),
            })
    results.sort(key=lambda x: x.get("updated", ""), reverse=True)
    return {"sessions": results}

@app.get("/api/sessions/{session_id}/export")
async def export_session(session_id: str):
    s = await asyncio.to_thread(load_session, session_id)
    if not s:
        raise HTTPException(404, "Session not found")
    lines = [f"# {s.get('title', 'Chat')}", "", f"*Created: {s.get('created', '')}*", ""]
    for m in s.get("messages", []):
        role = m.get("role", "user")
        content = m.get("content", "")
        if role == "user":
            lines.extend(["## User", "", content, ""])
        elif role == "assistant":
            lines.extend(["## Assistant", "", content, ""])
        elif role == "tool_result" or role == "tool":
            tool = m.get("tool", "tool")
            inp = m.get("input", "")
            out = m.get("content", "")
            lines.extend([f"### Tool: {tool}", "", f"**Input:** {inp}", "", "**Output:**", "", "```", out[:2000], "```", ""])
    return Response(
        content="\n".join(lines),
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="{session_id}.md"'},
    )

@app.get("/api/sessions/{session_id}")
async def get_session(session_id: str):
    s = await redis_utils.load_session(session_id)
    if not s:
        raise HTTPException(404, "Session not found")
    return s

@app.delete("/api/sessions/{session_id}")
async def remove_session(session_id: str):
    await redis_utils.delete_session(session_id)
    return {"ok": True}

@app.post("/api/sessions/delete")
async def remove_sessions_batch(req: BatchDeleteRequest):
    await redis_utils.delete_sessions(req.ids)
    return {"ok": True}

@app.post("/api/sessions/save")
async def save_session_api(data: dict):
    msg_count = len(data.get("messages", []))
    for i, m in enumerate(data.get("messages", [])):
        c = m.get("content", "")
        first_100 = c[:100].replace("\n", "\\n")
        print(f"[DUBUG] save_session {data.get('id','?')} msg[{i}] role={m.get('role')} content_len={len(c)} start={first_100[:60]}")
    await redis_utils.save_session(data)
    suggestion = analyze_session_for_routine(data)
    return {"ok": True, "routine_suggestion": suggestion}

@app.post("/api/sessions/{session_id}/suggest-prompt")
async def suggest_routine_prompt(session_id: str, body: SuggestPromptRequest):
    session = await asyncio.to_thread(load_session, session_id)
    if not session:
        raise HTTPException(404, "Session not found")
    context = build_routine_prompt_context(session)
    model = body.model or (await asyncio.to_thread(load_memory)).get("last_model", "openrouter/owl-alpha")
    system_prompt = (
        "You generate routine prompts. Given a conversation, write a short routine prompt "
        "(under 200 words) telling an AI what to research, which tools to use, what to report. "
        "Use plain text with numbered steps. "
        "Do NOT use markdown (** bold, headers, etc). "
        "Do NOT include any labels like 'Routine Prompt:' or 'Prompt:'. "
        "Do NOT wrap in quotes. Output ONLY the prompt text, nothing else."
    )
    try:
        from openai import AsyncOpenAI
        provider = get_provider_for_model(model)
        config = get_provider_config(provider)
        client = AsyncOpenAI(
            base_url=config["base_url"],
            api_key=config["api_key"],
        )
        resp = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Generate a routine prompt from this conversation:\n\n{context}"},
            ],
            temperature=0.3,
            max_tokens=300,
        )
        prompt = resp.choices[0].message.content.strip()
        prompt = re.sub(r'^[\*\s]*(Routine Prompt|Prompt)[:\s]*[\*\s]*', '', prompt, flags=re.IGNORECASE)
        prompt = re.sub(r'\*\*', '', prompt)
        prompt = prompt.strip()
    except Exception as e:
        prompt = f"Error generating prompt: {e}"
    return {"prompt": prompt}

# ── Routines ────────────────────────────────────────────────────────────────

@app.get("/api/routines")
async def list_routines_api():
    return {"routines": await asyncio.to_thread(list_routines)}

@app.post("/api/routines")
async def create_routine(r: RoutineCreate):
    existing = [ex for ex in await asyncio.to_thread(list_routines) if ex.get("name") == r.name]
    if existing:
        ex = existing[0]
        ex["prompt"] = r.prompt
        ex["interval_minutes"] = r.interval_minutes
        ex["enabled"] = True
        await asyncio.to_thread(save_routine, ex)
        return ex
    routine = {
        "id": str(uuid.uuid4())[:8],
        "name": r.name,
        "prompt": r.prompt,
        "interval_minutes": r.interval_minutes,
        "enabled": True,
        "last_run": None,
        "next_run": (datetime.now(timezone.utc) + timedelta(minutes=r.interval_minutes)).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "results": [],
    }
    await asyncio.to_thread(save_routine, routine)
    return routine

class UpdateRoutineRequest(BaseModel):
    name: Optional[str] = None
    prompt: Optional[str] = None
    interval_minutes: Optional[int] = None
    enabled: Optional[bool] = None
    clear_results: Optional[bool] = None

@app.delete("/api/routines/{routine_id}")
async def remove_routine(routine_id: str):
    await asyncio.to_thread(_delete_routine, routine_id)
    return {"ok": True}

@app.patch("/api/routines/{routine_id}")
async def update_routine(routine_id: str, body: UpdateRoutineRequest):
    routine = await asyncio.to_thread(load_routine, routine_id)
    if not routine:
        raise HTTPException(404, "Routine not found")
    if body.name is not None:
        routine["name"] = body.name
    if body.prompt is not None:
        routine["prompt"] = body.prompt
    if body.interval_minutes is not None:
        routine["interval_minutes"] = body.interval_minutes
        if routine.get("last_run"):
            routine["next_run"] = (datetime.fromisoformat(routine["last_run"]) + timedelta(minutes=body.interval_minutes)).isoformat()
    if body.enabled is not None:
        routine["enabled"] = body.enabled
    if body.clear_results:
        routine["results"] = []
        routine["last_run"] = None
    await asyncio.to_thread(save_routine, routine)
    return routine

class RunRoutineRequest(BaseModel):
    model: Optional[str] = None

@app.post("/api/routines/{routine_id}/run")
async def run_routine(routine_id: str, body: RunRoutineRequest):
    routine = await asyncio.to_thread(load_routine, routine_id)
    if not routine:
        raise HTTPException(404, "Routine not found")
    model = body.model or (await asyncio.to_thread(load_memory)).get("last_model", DEFAULT_MODEL)
    final_text, session_id = await asyncio.to_thread(_run_routine_agent, routine, model)
    fresh = await asyncio.to_thread(load_routine, routine_id) or routine
    now_iso = datetime.now(timezone.utc).isoformat()
    interval_min = fresh.get("interval_minutes", 60)
    fresh.setdefault("results", []).append({
        "ran_at": now_iso, "summary": final_text[:2000], "session_id": session_id,
    })
    fresh["last_run"] = now_iso
    fresh["next_run"] = (datetime.now(timezone.utc) + timedelta(minutes=interval_min)).isoformat()
    await asyncio.to_thread(save_routine, fresh)
    return {"ok": True, "summary": final_text[:500], "session_id": session_id}

# ── Health ──────────────────────────────────────────────────────────────────

import httpx

@app.get("/api/health")
async def health():
    searxng_ok = False
    try:
        async with httpx.AsyncClient() as client:
            r = await client.get(os.getenv("SEARXNG_URL", "http://localhost:4000"), timeout=2.0)
            searxng_ok = r.status_code == 200
    except Exception:
        pass
    return {"status": "ok", "searxng": searxng_ok}

# ── Reddit Credentials (BYOK) ─────────────────────────────────────────────

@app.get("/api/auth/reddit/status")
async def reddit_status(user_id: str = ""):
    """Check if user has provided Reddit credentials."""
    if not user_id:
        return {"connected": False}
    from utils import get_reddit_credentials
    creds = await asyncio.to_thread(get_reddit_credentials, user_id)
    return {"connected": creds is not None}

@app.post("/api/auth/reddit/credentials")
async def reddit_save_credentials(data: dict):
    """Save user's Reddit script app credentials."""
    user_id = data.get("user_id", "")
    client_id = data.get("client_id", "")
    client_secret = data.get("client_secret", "")
    if not user_id or not client_id or not client_secret:
        raise HTTPException(400, "user_id, client_id, and client_secret are required")
    from utils import save_reddit_credentials
    await asyncio.to_thread(save_reddit_credentials, user_id, client_id, client_secret)
    return {"ok": True}

@app.post("/api/auth/reddit/disconnect")
async def reddit_disconnect(data: dict):
    """Remove stored Reddit credentials for a user."""
    user_id = data.get("user_id", "")
    if user_id:
        from utils import delete_reddit_credentials
        await asyncio.to_thread(delete_reddit_credentials, user_id)
    return {"ok": True}

# ── Routine execution helper ────────────────────────────────────────────────
def _run_routine_agent(routine: dict, model: str) -> tuple[str, str]:
    """Run agent_chat for a routine, save session, return (final_text, session_id)."""
    messages = [{"role": "user", "content": routine["prompt"]}]
    final_text = ""
    new_messages: list[dict] = []
    current_text = ""
    try:
        for event in agent_chat(messages, model=model):
            if isinstance(event, StreamChunk):
                current_text += event.text
            elif isinstance(event, ToolEvent):
                if current_text.strip():
                    new_messages.append({"role": "assistant", "content": current_text.strip()})
                    current_text = ""
                new_messages.append({
                    "role": "tool_result",
                    "tool": event.tool,
                    "input": event.input,
                    "content": event.result,
                })
            elif isinstance(event, FinalResponse):
                final_text = event.text
                current_text = event.text
        if current_text.strip():
            new_messages.append({"role": "assistant", "content": current_text.strip()})
    except Exception as e:
        final_text = f"Error: {e}"
    session_id = uuid.uuid4().hex[:12]
    flat = [{"role": "user", "content": routine["prompt"]}] + new_messages
    save_session({
        "id": session_id,
        "title": f"Routine: {routine.get('name', '')}",
        "model": model,
        "status": "error" if final_text.startswith("Error:") else "completed",
        "created": datetime.now(timezone.utc).isoformat(),
        "updated": datetime.now(timezone.utc).isoformat(),
        "messages": flat,
    })
    return final_text, session_id

# ── Background scheduler ─────────────────────────────────────────────────────
_routine_queue: asyncio.Queue[dict] = asyncio.Queue()
_pending_ids: set[str] = set()
_scheduler_task: Optional[asyncio.Task] = None

async def _scheduler_loop():
    """Check every 30s for due routines and enqueue them."""
    while True:
        try:
            now = datetime.now(timezone.utc)
            routines = await asyncio.to_thread(list_routines)
            for r in routines:
                rid = r["id"]
                if not r.get("enabled") or not r.get("next_run"):
                    _pending_ids.discard(rid)
                    continue
                next_dt = datetime.fromisoformat(r["next_run"])
                if next_dt <= now and rid not in _pending_ids:
                    _pending_ids.add(rid)
                    logger.info("Scheduler: enqueuing routine %s (%s)", rid, r.get("name"))
                    await _routine_queue.put(r)
                elif next_dt > now:
                    _pending_ids.discard(rid)
        except Exception as e:
            logger.error("Scheduler error: %s", e)
        await asyncio.sleep(30)

async def _worker_loop():
    """Process routine queue — one at a time to avoid overload."""
    while True:
        r = await _routine_queue.get()
        rid = r["id"]
        try:
            mem = await asyncio.to_thread(load_memory)
            model = mem.get("last_model", DEFAULT_MODEL)
            loop = asyncio.get_event_loop()
            final_text, session_id = await loop.run_in_executor(None, _run_routine_agent, r, model)
            fresh = await asyncio.to_thread(load_routine, rid) or r
            now_iso = datetime.now(timezone.utc).isoformat()
            interval = fresh.get("interval_minutes", 60)
            fresh.setdefault("results", []).append({
                "ran_at": now_iso, "summary": final_text[:2000], "session_id": session_id,
            })
            fresh["last_run"] = now_iso
            fresh["next_run"] = (datetime.now(timezone.utc) + timedelta(minutes=interval)).isoformat()
            await asyncio.to_thread(save_routine, fresh)
            _pending_ids.discard(rid)
            logger.info("Scheduler: completed routine %s (%s) session=%s", rid, fresh.get("name"), session_id)
        except Exception as e:
            _pending_ids.discard(rid)
            logger.error("Scheduler: failed routine %s: %s", rid, e)

@app.on_event("startup")
async def _start_scheduler():
    migrate_legacy_data()
    auto_create_test_user()
    try:
        asyncio.create_task(redis_utils.init())
    except Exception:
        pass
    global _scheduler_task
    _scheduler_task = asyncio.create_task(_scheduler_loop())
    asyncio.create_task(_worker_loop())
    logger.info("Routine scheduler started (poll every 30s)")

@app.on_event("shutdown")
async def _stop_scheduler():
    global _scheduler_task
    if _scheduler_task:
        _scheduler_task.cancel()
        try:
            await _scheduler_task
        except asyncio.CancelledError:
            pass
    try:
        await redis_utils.close()
    except Exception:
        pass
    logger.info("Routine scheduler stopped")

# ── Run ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("API_PORT", "8000"))
    uvicorn.run("api_server:app", host="0.0.0.0", port=port, reload=True)
