import sys
import os
from typing import Optional

import typer
from rich.console import Console

from .config import load_dotenv
from .client import Preciz
from .output import print_streaming, format_session, format_sessions, format_models, format_routine



load_dotenv()

app = typer.Typer(
    name="preciz",
    help="Preciz — Investment Research Agent CLI",
    add_completion=False,
)
_err_console = Console(stderr=True)


@app.callback()
def _main():
    pass


@app.command()
def chat(
    message: str = typer.Argument(..., help="Message to send"),
    session: str = typer.Option(None, "--session", "-s", help="Session ID to continue"),
    model: str = typer.Option(None, "--model", "-m", help="Model to use"),
    no_save: bool = typer.Option(False, "--no-save", help="Disable session auto-save"),
):
    client = Preciz(model=model, session_auto_save=not no_save)
    try:
        stream = client.chat(message, session_id=session)
        print_streaming(stream)
    except Exception as e:
        _err_console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)


@app.command()
def ask(
    message: str = typer.Argument(..., help="Question to ask"),
    model: str = typer.Option(None, "--model", "-m", help="Model to use"),
    stream: bool = typer.Option(False, "--stream", help="Stream output in real-time"),
):
    client = Preciz(model=model, session_auto_save=False)
    try:
        if stream:
            gen = client.ask_stream(message)
            print_streaming(gen)
        else:
            result = client.ask(message)
            Console().print(result)
    except Exception as e:
        _err_console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)


@app.command()
def sessions(
    get: str = typer.Option(None, "--get", "-g", help="Get session details"),
    delete: str = typer.Option(None, "--delete", "-d", help="Delete a session"),
    rename: str = typer.Option(None, "--rename", "-r", help="New title for session"),
):
    client = Preciz()
    console = Console()
    if get:
        session = client.session_get(get)
        if session is None:
            _err_console.print(f"[red]Session not found:[/red] {get}")
            raise typer.Exit(1)
        console.print(format_session(session))
    elif delete:
        client.session_delete(delete)
        console.print(f"[green]Deleted session:[/green] {delete}")
    elif rename:
        sid = typer.prompt("Session ID")
        session = client.session_rename(sid, rename)
        if session is None:
            _err_console.print(f"[red]Session not found:[/red] {sid}")
            raise typer.Exit(1)
        console.print(f"[green]Renamed session to:[/green] {rename}")
    else:
        all_sessions = client.sessions()
        if not all_sessions:
            console.print("[yellow]No sessions found.[/yellow]")
        else:
            console.print(format_sessions(all_sessions))


@app.command()
def models(
    free: bool = typer.Option(False, "--free", "-f", help="List free models only"),
    local: bool = typer.Option(False, "--local", "-l", help="List local models only"),
):
    client = Preciz()
    console = Console()
    if local:
        console.print(format_models(client.models_local()))
    elif free:
        console.print(format_models(client.models_free()))
    else:
        console.print(format_models(client.models()))


@app.command()
def execute(
    tool: str = typer.Argument(..., help="Tool name"),
    input_text: str = typer.Argument(..., help="Tool input"),
):
    client = Preciz()
    console = Console()
    try:
        result = client.execute(tool, input_text)
        console.print(result)
    except Exception as e:
        _err_console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)


def main():
    app()


if __name__ == "__main__":
    main()
