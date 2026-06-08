import asyncio
import json
import logging
import os
import re
import threading
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAI
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

load_dotenv()

logger = logging.getLogger("preciz")
logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(name)s:%(message)s")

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

# ── Models ──────────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    messages: list
    model: Optional[str] = None
    max_rounds: Optional[int] = 12
    id: Optional[str] = None
    selectedChatModel: Optional[str] = None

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

# ── SSE Chat Streaming ──────────────────────────────────────────────────────

from summarizer.llm_client import agent_chat, StreamChunk, ToolEvent, FinalResponse
from summarizer.model_utils import get_free_models
from utils import load_memory, save_memory, save_session, load_session, list_sessions, delete_session, delete_sessions, analyze_session_for_routine, build_routine_prompt_context
from utils import save_routine, load_routine, list_routines, delete_routine as _delete_routine
import summarizer.llm_client as llm_client

DEFAULT_MODEL = "openrouter/owl-alpha"

DEBUG_IDS: set[str] = set()

def _extract_text(msg: dict) -> str:
    if "parts" in msg:
        parts = [p for p in msg.get("parts", []) if p.get("type") == "text"]
        if len(parts) > 1:
            print(f"[DUBUG] _extract_text: msg has {len(parts)} text parts, total={sum(len(p.get('text','')) for p in parts)}, ids={[p.get('id','?') for p in parts]}")
        return "".join(p.get("text", "") for p in parts)
    return msg.get("content", "")

def _convert_messages(msgs: list) -> list:
    out = []
    for m in msgs:
        role = m.get("role", "user")
        content = _extract_text(m)
        if role == "user":
            out.append({"role": "user", "content": content or "..."})
        elif role == "assistant":
            if content:
                out.append({"role": "assistant", "content": content})
    return out

@app.post("/api/chat")
async def chat_stream(req: ChatRequest):
    model = req.model or req.selectedChatModel or DEFAULT_MODEL
    max_rounds = req.max_rounds or 12
    conv_messages = _convert_messages(req.messages)

    async def event_generator():
        msg_id = str(uuid.uuid4())
        yield {"data": json.dumps({"type": "text-start", "id": msg_id})}
        streamed = False

        queue = asyncio.Queue()
        loop = asyncio.get_running_loop()

        def _run_agent():
            try:
                for event in agent_chat(conv_messages, model=model, max_rounds=max_rounds):
                    loop.call_soon_threadsafe(queue.put_nowait, event)
                loop.call_soon_threadsafe(queue.put_nowait, StopIteration)
            except Exception as e:
                loop.call_soon_threadsafe(queue.put_nowait, e)

        thread = threading.Thread(target=_run_agent, daemon=True)
        thread.start()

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
                yield {"data": json.dumps({"type": "text-delta", "id": msg_id, "delta": event.text})}
            elif isinstance(event, ToolEvent):
                print(f"[DUBUG] ToolEvent: tool={event.tool}, streamed={streamed}, ending msg {msg_id}")
                yield {"data": json.dumps({"type": "text-end", "id": msg_id})}
                tc_id = f"tc_{uuid.uuid4().hex[:12]}"
                yield {"data": json.dumps({
                    "type": "tool-input-start",
                    "toolCallId": tc_id,
                    "toolName": event.tool,
                    "providerExecuted": True,
                })}
                yield {"data": json.dumps({
                    "type": "tool-input-available",
                    "toolCallId": tc_id,
                    "toolName": event.tool,
                    "input": event.input,
                    "providerExecuted": True,
                })}
                yield {"data": json.dumps({
                    "type": "tool-output-available",
                    "toolCallId": tc_id,
                    "output": event.result,
                    "providerExecuted": True,
                })}
                msg_id = str(uuid.uuid4())
                yield {"data": json.dumps({"type": "text-start", "id": msg_id})}
                streamed = False
            elif isinstance(event, FinalResponse):
                if not streamed:
                    print(f"[DUBUG] FinalResponse SENT (not streamed before) for msg {msg_id}, text_len={len(event.text)}")
                    yield {"data": json.dumps({"type": "text-delta", "id": msg_id, "delta": event.text})}
                else:
                    print(f"[DUBUG] FinalResponse SKIPPED (streamed before) for msg {msg_id}, text_len={len(event.text)}")

        yield {"data": json.dumps({"type": "text-end", "id": msg_id})}
        yield {"data": json.dumps({"type": "finish", "finishReason": "stop"})}

    return EventSourceResponse(event_generator())

# ── Models ──────────────────────────────────────────────────────────────────

@app.get("/api/models")
def list_models():
    mem = load_memory()
    free_models = get_free_models(force_refresh=False)
    last_model = mem.get("last_model", DEFAULT_MODEL)
    return {"models": free_models, "last_model": last_model}

# ── Sessions ────────────────────────────────────────────────────────────────

@app.get("/api/sessions")
def list_sessions_api():
    sessions = list_sessions()
    for s in sessions:
        full = load_session(s["id"])
        if full:
            s["routine_eligible"] = analyze_session_for_routine(full)["qualifies"]
        else:
            s["routine_eligible"] = False
    return {"sessions": sessions}

@app.get("/api/sessions/{session_id}")
def get_session(session_id: str):
    s = load_session(session_id)
    if not s:
        raise HTTPException(404, "Session not found")
    return s

@app.delete("/api/sessions/{session_id}")
def remove_session(session_id: str):
    delete_session(session_id)
    return {"ok": True}

@app.post("/api/sessions/delete")
def remove_sessions_batch(req: BatchDeleteRequest):
    delete_sessions(req.ids)
    return {"ok": True}

@app.post("/api/sessions/save")
def save_session_api(data: dict):
    msg_count = len(data.get("messages", []))
    for i, m in enumerate(data.get("messages", [])):
        c = m.get("content", "")
        first_100 = c[:100].replace("\n", "\\n")
        print(f"[DUBUG] save_session {data.get('id','?')} msg[{i}] role={m.get('role')} content_len={len(c)} start={first_100[:60]}")
    save_session(data)
    suggestion = analyze_session_for_routine(data)
    return {"ok": True, "routine_suggestion": suggestion}

@app.post("/api/sessions/{session_id}/suggest-prompt")
async def suggest_routine_prompt(session_id: str, body: SuggestPromptRequest):
    session = load_session(session_id)
    if not session:
        raise HTTPException(404, "Session not found")
    context = build_routine_prompt_context(session)
    model = body.model or load_memory().get("last_model", "openrouter/owl-alpha")
    system_prompt = (
        "You generate routine prompts. Given a conversation, write a short routine prompt "
        "(under 200 words) telling an AI what to research, which tools to use, what to report. "
        "Use plain text with numbered steps. "
        "Do NOT use markdown (** bold, headers, etc). "
        "Do NOT include any labels like 'Routine Prompt:' or 'Prompt:'. "
        "Do NOT wrap in quotes. Output ONLY the prompt text, nothing else."
    )
    try:
        client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=os.getenv("OPENROUTER_API_KEY"),
        )
        resp = client.chat.completions.create(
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
def list_routines_api():
    return {"routines": list_routines()}

@app.post("/api/routines")
def create_routine(r: RoutineCreate):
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
    save_routine(routine)
    return routine

class UpdateRoutineRequest(BaseModel):
    name: Optional[str] = None
    prompt: Optional[str] = None
    interval_minutes: Optional[int] = None
    enabled: Optional[bool] = None
    clear_results: Optional[bool] = None

@app.delete("/api/routines/{routine_id}")
def remove_routine(routine_id: str):
    _delete_routine(routine_id)
    return {"ok": True}

@app.patch("/api/routines/{routine_id}")
def update_routine(routine_id: str, body: UpdateRoutineRequest):
    routine = load_routine(routine_id)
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
    save_routine(routine)
    return routine

class RunRoutineRequest(BaseModel):
    model: Optional[str] = None

@app.post("/api/routines/{routine_id}/run")
async def run_routine(routine_id: str, body: RunRoutineRequest):
    routine = load_routine(routine_id)
    if not routine:
        raise HTTPException(404, "Routine not found")
    model = body.model or load_memory().get("last_model", DEFAULT_MODEL)
    loop = asyncio.get_event_loop()
    final_text, session_id = await loop.run_in_executor(None, _run_routine_agent, routine, model)
    now_iso = datetime.now(timezone.utc).isoformat()
    interval_min = routine.get("interval_minutes", 60)
    routine.setdefault("results", []).append({
        "ran_at": now_iso, "summary": final_text[:2000], "session_id": session_id,
    })
    routine["last_run"] = now_iso
    routine["next_run"] = (datetime.now(timezone.utc) + timedelta(minutes=interval_min)).isoformat()
    save_routine(routine)
    return {"ok": True, "summary": final_text[:500], "session_id": session_id}

# ── Health ──────────────────────────────────────────────────────────────────

import requests as _req

@app.get("/api/health")
def health():
    searxng_ok = False
    try:
        r = _req.get(os.getenv("SEARXNG_URL", "http://localhost:4000"), timeout=2)
        searxng_ok = r.status_code == 200
    except Exception:
        pass
    return {"status": "ok", "searxng": searxng_ok}

# ── Routine execution helper ────────────────────────────────────────────────
def _run_routine_agent(routine: dict, model: str) -> tuple[str, str]:
    """Run agent_chat for a routine, save session, return (final_text, session_id)."""
    messages = [{"role": "user", "content": routine["prompt"]}]
    final_text = ""
    try:
        for event in agent_chat(messages, model=model):
            if isinstance(event, FinalResponse):
                final_text = event.text
    except Exception as e:
        final_text = f"Error: {e}"
    session_id = uuid.uuid4().hex[:12]
    flat = [
        {"role": "user", "content": routine["prompt"]},
        {"role": "assistant", "content": final_text},
    ]
    save_session({
        "id": session_id,
        "title": f"Routine: {routine.get('name', '')}",
        "model": model,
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
            for r in list_routines():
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
            model = load_memory().get("last_model", DEFAULT_MODEL)
            loop = asyncio.get_event_loop()
            final_text, session_id = await loop.run_in_executor(None, _run_routine_agent, r, model)
            now_iso = datetime.now(timezone.utc).isoformat()
            interval = r.get("interval_minutes", 60)
            r.setdefault("results", []).append({
                "ran_at": now_iso, "summary": final_text[:2000], "session_id": session_id,
            })
            r["last_run"] = now_iso
            r["next_run"] = (datetime.now(timezone.utc) + timedelta(minutes=interval)).isoformat()
            save_routine(r)
            _pending_ids.discard(rid)
            logger.info("Scheduler: completed routine %s (%s) session=%s", rid, r.get("name"), session_id)
        except Exception as e:
            _pending_ids.discard(rid)
            logger.error("Scheduler: failed routine %s: %s", rid, e)

@app.on_event("startup")
async def _start_scheduler():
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
    logger.info("Routine scheduler stopped")

# ── Run ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("API_PORT", "8000"))
    uvicorn.run("api_server:app", host="0.0.0.0", port=port, reload=True)
