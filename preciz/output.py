import time
from datetime import datetime
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.markdown import Markdown
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.live import Live
from rich.text import Text

from summarizer.llm_client import StreamChunk, ToolEvent, FinalResponse


_console = Console()


def print_streaming(stream):
    text_parts = []
    tool_count = 0
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        transient=True,
        console=_console,
    ) as progress:
        tool_task = None
        for event in stream:
            if isinstance(event, StreamChunk):
                _console.print(event.text, end="")
                text_parts.append(event.text)
            elif isinstance(event, ToolEvent):
                tool_count += 1
                tool_name = event.tool
                inp_preview = event.input[:60] + "..." if len(event.input) > 60 else event.input
                if tool_task is None:
                    tool_task = progress.add_task(f"[cyan]🔧 {tool_name}: {inp_preview}", total=None)
                else:
                    progress.update(tool_task, description=f"[cyan]🔧 {tool_name}: {inp_preview}")
                time.sleep(0.05)
            elif isinstance(event, FinalResponse):
                if tool_task is not None:
                    progress.remove_task(tool_task)
                    tool_task = None
                remaining = event.text
                if remaining:
                    _console.print(remaining)
                    text_parts.append(remaining)
    full_text = "".join(text_parts)
    _console.print()
    return full_text, tool_count


def format_session(session):
    title = session.get("title", "Untitled")
    sid = session.get("id", "?")
    created = session.get("created", session.get("created_at", ""))
    updated = session.get("updated", session.get("updated_at", ""))
    model = session.get("model", "unknown")
    msg_count = len(session.get("messages", []))
    lines = [
        f"[bold]{title}[/bold]",
        f"  ID: {sid}",
        f"  Created: {_fmt_time(created)}",
        f"  Updated: {_fmt_time(updated)}",
        f"  Model: {model}",
        f"  Messages: {msg_count}",
    ]
    return Panel("\n".join(lines), title="Session")


def format_sessions(sessions):
    table = Table(title="Sessions")
    table.add_column("ID", style="dim")
    table.add_column("Title")
    table.add_column("Model")
    table.add_column("Messages")
    table.add_column("Updated")
    for s in sessions:
        sid = s.get("id", "?")[:8]
        title = s.get("title", "Untitled")
        model = s.get("model", "?")
        updated = _fmt_time(s.get("updated", s.get("updated_at", "")))
        table.add_row(sid, title, model, str(len(s.get("messages", {}))), updated)
    return table


def format_models(models):
    table = Table(title="Available Models")
    table.add_column("ID", style="cyan")
    table.add_column("Provider")
    table.add_column("Context")
    for m in models:
        mid = m.get("id", m.get("model", "?"))
        provider = m.get("provider", m.get("owned_by", m.get("object", "?")))
        context = str(m.get("context", m.get("context_length", "")))
        table.add_row(mid, provider, context)
    return table


def format_routine(routine):
    name = routine.get("name", "Unnamed")
    rid = routine.get("id", "?")
    interval = f"{routine.get('interval_minutes', 60)}m"
    enabled = routine.get("enabled", True)
    status = "✅" if enabled else "❌"
    prompt = routine.get("prompt", "")[:80]
    last_run = routine.get("last_run", "")
    lines = [
        f"[bold]{name}[/bold] {status}",
        f"  ID: {rid}",
        f"  Interval: {interval}",
        f"  Prompt: {prompt}",
        f"  Last run: {_fmt_time(last_run)}",
    ]
    return Panel("\n".join(lines), title="Routine")


def _fmt_time(ts):
    if not ts:
        return ""
    if isinstance(ts, (int, float)):
        try:
            return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")
        except Exception:
            return str(ts)
    if isinstance(ts, str):
        try:
            dt = datetime.fromisoformat(ts)
            return dt.strftime("%Y-%m-%d %H:%M")
        except Exception:
            return ts[:16] if len(ts) > 16 else ts
    return str(ts)
