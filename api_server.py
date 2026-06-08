import json
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAI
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

        for event in agent_chat(conv_messages, model=model, max_rounds=max_rounds):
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
async def run_routine(routine_id: str, body: RunRoutineRequest):
    routine = load_routine(routine_id)
    if not routine:
        raise HTTPException(404, "Routine not found")
    model = body.model or load_memory().get("last_model", DEFAULT_MODEL)
    messages = [{"role": "user", "content": routine["prompt"]}]
    final_text = ""
    try:
        import asyncio
        loop = asyncio.get_event_loop()
        def _run_agent():
            result = ""
            for event in agent_chat(messages, model=model):
                if isinstance(event, FinalResponse):
                    result = event.text
            return result
        final_text = await loop.run_in_executor(None, _run_agent)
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
