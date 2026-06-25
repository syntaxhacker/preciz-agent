import os
import json
import time
import uuid
from datetime import datetime, timezone
from typing import Generator

from summarizer.llm_client import agent_chat, StreamChunk, ToolEvent, FinalResponse, execute_tool
from summarizer.constants import DEFAULT_MODEL
from summarizer.model_utils import get_free_models, get_local_models
from utils import save_session, load_session, list_sessions, delete_session

from .config import load_dotenv, get_settings
from .exceptions import PrecizError


class Preciz:
    def __init__(self, model: str | None = None, user_id: str | None = None, session_auto_save: bool | None = None):
        load_dotenv()
        self._settings = get_settings()
        self.model = model or self._settings.default_model
        self.user_id = user_id or self._settings.user_id
        self.session_auto_save = session_auto_save if session_auto_save is not None else self._settings.session_auto_save

    def ask(self, query: str, session_id: str | None = None) -> str:
        events = list(self.chat_stream([{"role": "user", "content": query}]))
        text = ""
        for event in events:
            if isinstance(event, FinalResponse):
                text += event.text
        return text

    def ask_json(self, messages: list, model: str | None = None) -> dict:
        """Send messages with system prompt, get parsed JSON response."""
        from summarizer.llm_client import _call_llm_json
        return _call_llm_json(messages, model=model or self.model)

    def ask_stream(self, query: str) -> Generator:
        messages = [{"role": "user", "content": query}]
        yield from self.chat_stream(messages)

    def chat_stream(self, messages: list, model: str | None = None, max_rounds: int = 12) -> Generator:
        yield from agent_chat(messages, model=model or self.model, max_rounds=max_rounds, user_id=self.user_id)

    def chat(self, message: str, session_id: str | None = None) -> Generator:
        session = None
        messages = []
        if session_id:
            session = load_session(session_id)
            if session:
                for m in session.get("messages", []):
                    messages.append(m)

        messages.append({"role": "user", "content": message})
        text_parts = []
        for event in self.chat_stream(messages):
            if isinstance(event, StreamChunk):
                text_parts.append(event.text)
            elif isinstance(event, FinalResponse):
                text_parts.append(event.text)
            yield event

        full_text = "".join(text_parts)

        if self.session_auto_save:
            now = datetime.now(timezone.utc).isoformat()
            if session is None:
                title = message[:60]
                if len(message) > 60:
                    title += "..."
                session = {
                    "id": session_id or str(uuid.uuid4()),
                    "title": title,
                    "model": self.model,
                    "created": now,
                    "updated": now,
                    "messages": [],
                }
            else:
                session["updated"] = now

            session["messages"].append({"role": "user", "content": message})
            session["messages"].append({"role": "assistant", "content": full_text})
            save_session(session)

    def sessions(self) -> list:
        return list_sessions()

    def session_get(self, session_id: str) -> dict | None:
        return load_session(session_id)

    def session_delete(self, session_id: str):
        return delete_session(session_id)

    def session_rename(self, session_id: str, title: str) -> dict | None:
        session = load_session(session_id)
        if session is None:
            return None
        session["title"] = title
        session["updated"] = datetime.now(timezone.utc).isoformat()
        save_session(session)
        return session

    def models(self) -> list:
        return get_free_models() + get_local_models()

    def models_free(self) -> list:
        return get_free_models()

    def models_local(self) -> list:
        return get_local_models()

    def execute(self, tool_name: str, tool_input: str) -> str:
        return execute_tool(tool_name, tool_input, user_id=self.user_id)
