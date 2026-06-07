import json
import os
import uuid
from datetime import datetime, timezone
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

load_dotenv()

app = FastAPI(title="Preciz API")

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
    model: str
    max_rounds: Optional[int] = 12

class RoutineCreate(BaseModel):
    name: str
    prompt: str
    interval_minutes: int = 60

class RoutineRun(BaseModel):
    model: Optional[str] = None

# ── SSE Chat Streaming ──────────────────────────────────────────────────────

from summarizer.llm_client import agent_chat, StreamChunk, ToolEvent, FinalResponse
from summarizer.model_utils import get_free_models
from utils import load_memory, save_memory, save_session, load_session, list_sessions, delete_session
from utils import save_routine, load_routine, list_routines, delete_routine as _delete_routine
import summarizer.llm_client as llm_client

DEFAULT_MODEL = "openrouter/owl-alpha"

@app.post("/api/chat")
async def chat_stream(req: ChatRequest):
    model = req.model or DEFAULT_MODEL
    max_rounds = req.max_rounds or 12

    async def event_generator():
        for event in agent_chat(req.messages, model=model, max_rounds=max_rounds):
            if isinstance(event, StreamChunk):
                yield {"event": "chunk", "data": json.dumps({"text": event.text})}
            elif isinstance(event, ToolEvent):
                yield {"event": "tool", "data": json.dumps({"tool": event.tool, "input": event.input, "result": event.result})}
            elif isinstance(event, FinalResponse):
                yield {"event": "final", "data": json.dumps({"text": event.text})}
        yield {"event": "done", "data": "{}"}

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
    return {"sessions": list_sessions()}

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

@app.post("/api/sessions/save")
def save_session_api(data: dict):
    save_session(data)
    return {"ok": True}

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
        "next_run": None,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "results": [],
    }
    save_routine(routine)
    return routine

@app.delete("/api/routines/{routine_id}")
def remove_routine(routine_id: str):
    _delete_routine(routine_id)
    return {"ok": True}

class RunRoutineRequest(BaseModel):
    model: Optional[str] = None

@app.post("/api/routines/{routine_id}/run")
def run_routine(routine_id: str, body: RunRoutineRequest):
    routine = load_routine(routine_id)
    if not routine:
        raise HTTPException(404, "Routine not found")
    model = body.model or load_memory().get("last_model", DEFAULT_MODEL)
    messages = [{"role": "user", "content": routine["prompt"]}]
    final_text = ""
    try:
        for event in agent_chat(messages, model=model):
            if isinstance(event, FinalResponse):
                final_text = event.text
            elif isinstance(event, ToolEvent):
                pass
            elif isinstance(event, StreamChunk):
                pass
    except Exception as e:
        final_text = f"Error: {e}"
    now_iso = datetime.now(timezone.utc).isoformat()
    interval_min = routine.get("interval_minutes", 60)
    from datetime import timedelta
    next_dt = datetime.now(timezone.utc) + timedelta(minutes=interval_min)
    routine.setdefault("results", []).append({"ran_at": now_iso, "summary": final_text[:2000]})
    routine["last_run"] = now_iso
    routine["next_run"] = next_dt.isoformat()
    save_routine(routine)
    return {"ok": True, "summary": final_text[:500]}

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

# ── Run ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("API_PORT", "8000"))
    uvicorn.run("api_server:app", host="0.0.0.0", port=port, reload=True)
