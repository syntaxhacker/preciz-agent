import os
import sys
import json
import tempfile
from unittest.mock import patch, MagicMock, ANY
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


# ── Fixtures ──────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def clean_env():
    old = os.environ.copy()
    for k in list(os.environ):
        if k.startswith("PRECIZ_") or k in ("OPENROUTER_API_KEY", "OPENROUTER_MODEL",
                                             "REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET",
                                             "LLM_BASE_URL", "LLM_API_KEY",
                                             "UPSTOX_API_KEY", "UPSTOX_API_SECRET",
                                             "INDMONEY_ACCESS_TOKEN", "REDIS_URL"):
            del os.environ[k]
    yield
    os.environ.clear()
    os.environ.update(old)


@pytest.fixture
def mock_agent_chat():
    from summarizer.llm_client import StreamChunk, ToolEvent, FinalResponse

    def _make(events):
        def _gen(*args, **kwargs):
            for e in events:
                yield e
        return _gen
    return _make


@pytest.fixture
def temp_data_dir():
    with tempfile.TemporaryDirectory() as td:
        os.environ["PRECIZ_DATA_DIR"] = td
        yield td


@pytest.fixture
def mock_sessions_dir(temp_data_dir):
    import utils
    sd = os.path.join(temp_data_dir, "sessions")
    os.makedirs(sd, exist_ok=True)
    utils.SESSIONS_DIR = sd
    yield sd


# ── Tests: config.py ─────────────────────────────────────────────────────

class TestConfig:
    def test_load_dotenv_cwd(self, temp_data_dir):
        import preciz.config as cfg
        cfg._LOADED = False
        test_key = "PRECIZ_TEST_VAR_FROM_ENV"
        os.environ.pop(test_key, None)
        env_path = os.path.join(temp_data_dir, ".env")
        with open(env_path, "w") as f:
            f.write(f"{test_key}=test-value\n")
        old_cwd = os.getcwd()
        try:
            os.chdir(temp_data_dir)
            cfg.load_dotenv()
            assert os.environ.get(test_key) == "test-value"
        finally:
            os.chdir(old_cwd)
            cfg._LOADED = False
            os.environ.pop(test_key, None)

    def test_get_data_dir_default(self):
        from preciz.config import get_data_dir
        result = get_data_dir()
        assert result.endswith(".preciz")

    def test_get_data_dir_override(self, temp_data_dir):
        from preciz.config import get_data_dir
        os.environ["PRECIZ_DATA_DIR"] = temp_data_dir
        result = get_data_dir()
        assert result == temp_data_dir

    def test_get_settings_defaults(self, temp_data_dir):
        from preciz.config import get_settings
        os.environ["PRECIZ_DATA_DIR"] = temp_data_dir
        s = get_settings()
        assert s.default_model == "openrouter/owl-alpha"
        assert s.session_auto_save is True

    def test_get_settings_from_config_file(self, temp_data_dir):
        from preciz.config import get_settings
        os.environ["PRECIZ_DATA_DIR"] = temp_data_dir
        cfg_dir = os.path.join(temp_data_dir)
        os.makedirs(cfg_dir, exist_ok=True)
        with open(os.path.join(cfg_dir, "config.json"), "w") as f:
            json.dump({"default_model": "custom-model", "user_id": "testuser"}, f)
        s = get_settings()
        assert s.default_model == "custom-model"
        assert s.user_id == "testuser"


# ── Tests: client.py ─────────────────────────────────────────────────────

class TestPrecizClient:
    def test_init_defaults(self, temp_data_dir):
        os.environ["PRECIZ_DATA_DIR"] = temp_data_dir
        from preciz import Preciz
        p = Preciz()
        assert p.model == "openrouter/owl-alpha"
        assert p.session_auto_save is True

    def test_init_custom_model(self, temp_data_dir):
        os.environ["PRECIZ_DATA_DIR"] = temp_data_dir
        from preciz import Preciz
        p = Preciz(model="openrouter/custom-model")
        assert p.model == "openrouter/custom-model"

    @patch("preciz.client.agent_chat")
    def test_ask_returns_final_text(self, mock_ac):
        from preciz import Preciz
        from summarizer.llm_client import FinalResponse
        mock_ac.return_value = iter([FinalResponse("Hello world")])
        p = Preciz(session_auto_save=False)
        result = p.ask("hi")
        assert result == "Hello world"
        mock_ac.assert_called_once()

    @patch("preciz.client.agent_chat")
    def test_ask_stream_yields_events(self, mock_ac):
        from preciz import Preciz
        from summarizer.llm_client import StreamChunk, ToolEvent, FinalResponse
        mock_ac.return_value = iter([
            StreamChunk("Thinking..."),
            FinalResponse("Done"),
        ])
        p = Preciz(session_auto_save=False)
        events = list(p.ask_stream("hi"))
        assert len(events) == 2
        assert isinstance(events[0], StreamChunk)
        assert isinstance(events[1], FinalResponse)
        assert events[0].text == "Thinking..."

    @patch("preciz.client.agent_chat")
    def test_chat_stream_passthrough(self, mock_ac):
        from preciz import Preciz
        from summarizer.llm_client import StreamChunk, FinalResponse
        mock_ac.return_value = iter([StreamChunk("a"), StreamChunk("b"), FinalResponse("c")])
        p = Preciz(session_auto_save=False)
        events = list(p.chat_stream([{"role": "user", "content": "hi"}]))
        assert len(events) == 3

    @patch("preciz.client.agent_chat")
    def test_chat_saves_session(self, mock_ac, mock_sessions_dir):
        from preciz import Preciz
        from summarizer.llm_client import FinalResponse
        from utils import load_session
        mock_ac.return_value = iter([FinalResponse("Saved answer")])
        p = Preciz(session_auto_save=True)
        events = list(p.chat("test query"))
        assert len(events) == 1
        sessions = [f for f in os.listdir(mock_sessions_dir) if f.endswith(".json")]
        assert len(sessions) == 1
        sid = sessions[0].replace(".json", "")
        loaded = load_session(sid)
        assert loaded is not None
        assert loaded["title"].startswith("test query")
        msgs = loaded["messages"]
        assert msgs[0]["role"] == "user"
        assert msgs[0]["content"] == "test query"
        assert msgs[1]["role"] == "assistant"
        assert msgs[1]["content"] == "Saved answer"

    @patch("preciz.client.agent_chat")
    def test_chat_no_save(self, mock_ac, mock_sessions_dir):
        from preciz import Preciz
        from summarizer.llm_client import FinalResponse
        mock_ac.return_value = iter([FinalResponse("ans")])
        p = Preciz(session_auto_save=False)
        list(p.chat("test"))
        assert len(os.listdir(mock_sessions_dir)) == 0

    @patch("preciz.client.agent_chat")
    def test_chat_continues_session(self, mock_ac, mock_sessions_dir):
        from preciz import Preciz
        from summarizer.llm_client import FinalResponse
        from utils import save_session
        save_session({
            "id": "existing-session",
            "title": "Previous",
            "messages": [{"role": "user", "content": "old msg"}, {"role": "assistant", "content": "old reply"}],
        })
        mock_ac.return_value = iter([FinalResponse("new reply")])
        p = Preciz(session_auto_save=True)
        events = list(p.chat("new msg", session_id="existing-session"))
        from utils import load_session
        loaded = load_session("existing-session")
        assert loaded is not None
        assert loaded["title"] == "Previous"
        msgs = loaded["messages"]
        assert len(msgs) == 4

    def test_sessions(self, mock_sessions_dir):
        from preciz import Preciz
        from utils import save_session
        save_session({"id": "s1", "title": "S1", "messages": []})
        save_session({"id": "s2", "title": "S2", "messages": []})
        p = Preciz()
        all_s = p.sessions()
        assert len(all_s) == 2

    def test_session_get(self, mock_sessions_dir):
        from preciz import Preciz
        from utils import save_session
        save_session({"id": "get-test", "title": "GT", "messages": []})
        p = Preciz()
        s = p.session_get("get-test")
        assert s is not None
        assert s["id"] == "get-test"

    def test_session_get_missing(self, mock_sessions_dir):
        from preciz import Preciz
        p = Preciz()
        assert p.session_get("nope") is None

    def test_session_delete(self, mock_sessions_dir):
        from preciz import Preciz
        from utils import save_session
        save_session({"id": "del-me", "title": "DM", "messages": []})
        p = Preciz()
        p.session_delete("del-me")
        assert p.session_get("del-me") is None

    def test_session_rename(self, mock_sessions_dir):
        from preciz import Preciz
        from utils import save_session
        save_session({"id": "rename-test", "title": "Old", "messages": []})
        p = Preciz()
        result = p.session_rename("rename-test", "New Title")
        assert result is not None
        assert result["title"] == "New Title"
        loaded = p.session_get("rename-test")
        assert loaded["title"] == "New Title"

    def test_session_rename_missing(self, mock_sessions_dir):
        from preciz import Preciz
        p = Preciz()
        assert p.session_rename("nope", "New") is None

    @patch("preciz.client.get_free_models")
    @patch("preciz.client.get_local_models")
    def test_models(self, mock_local, mock_free):
        from preciz import Preciz
        mock_free.return_value = [{"id": "free-model", "provider": "openrouter"}]
        mock_local.return_value = [{"id": "local-model", "provider": "local"}]
        p = Preciz()
        models = p.models()
        assert len(models) == 2

    def test_models_free(self):
        from preciz import Preciz
        p = Preciz()
        models = p.models_free()
        assert isinstance(models, list)

    def test_models_local(self):
        from preciz import Preciz
        p = Preciz()
        models = p.models_local()
        assert isinstance(models, list)

    @patch("preciz.client.execute_tool")
    def test_execute(self, mock_exec):
        from preciz import Preciz
        mock_exec.return_value = "tool result"
        p = Preciz()
        result = p.execute("test_tool", "input")
        assert result == "tool result"
        mock_exec.assert_called_once_with("test_tool", "input", user_id=None)


# ── Tests: cli.py ────────────────────────────────────────────────────────

class TestCLI:
    @pytest.fixture
    def runner(self):
        try:
            from typer.testing import CliRunner
            return CliRunner()
        except ImportError:
            pytest.skip("typer.testing not available")

    def test_help(self, runner):
        from preciz.cli import app
        result = runner.invoke(app, ["--help"])
        assert result.exit_code == 0
        assert "Preciz" in result.output

    def test_ask_command(self, runner, temp_data_dir):
        os.environ["PRECIZ_DATA_DIR"] = temp_data_dir
        from preciz.cli import app
        with patch("preciz.client.agent_chat") as mock_ac:
            from summarizer.llm_client import FinalResponse
            mock_ac.return_value = iter([FinalResponse("42")])
            result = runner.invoke(app, ["ask", "what is the meaning of life?"])
            assert result.exit_code == 0
            assert "42" in result.output

    def test_models_command(self, runner, temp_data_dir):
        os.environ["PRECIZ_DATA_DIR"] = temp_data_dir
        from preciz.cli import app
        result = runner.invoke(app, ["models"])
        assert result.exit_code == 0

    @patch("preciz.client.get_free_models")
    def test_models_free_command(self, mock_free, runner, temp_data_dir):
        os.environ["PRECIZ_DATA_DIR"] = temp_data_dir
        mock_free.return_value = [{"id": "test/free", "provider": "openrouter", "context": 1000}]
        from preciz.cli import app
        result = runner.invoke(app, ["models", "--free"])
        assert result.exit_code == 0
        assert "test/free" in result.output

    def test_sessions_list_empty(self, runner, temp_data_dir):
        os.environ["PRECIZ_DATA_DIR"] = temp_data_dir
        from preciz.cli import app
        result = runner.invoke(app, ["sessions"])
        assert result.exit_code == 0

    def test_execute_command(self, runner, temp_data_dir):
        os.environ["PRECIZ_DATA_DIR"] = temp_data_dir
        from preciz.cli import app
        with patch("preciz.client.execute_tool") as mock_exec:
            mock_exec.return_value = "executed!"
            result = runner.invoke(app, ["execute", "bash", "date"])
            assert result.exit_code == 0
            assert "executed!" in result.output


# ── Tests: output.py ─────────────────────────────────────────────────────

class TestOutput:
    def test_format_session_panel(self):
        from preciz.output import format_session
        from rich.panel import Panel
        session = {"id": "abc123", "title": "Test", "messages": [{"role": "user", "content": "hi"}]}
        panel = format_session(session)
        assert isinstance(panel, Panel)

    def test_format_sessions_table(self):
        from preciz.output import format_sessions
        from rich.table import Table
        sessions = [{"id": "s1", "title": "S1", "model": "m1", "messages": []}]
        table = format_sessions(sessions)
        assert isinstance(table, Table)

    def test_format_models_table(self):
        from preciz.output import format_models
        from rich.table import Table
        models = [{"id": "test/model", "provider": "openrouter", "context": 10000}]
        table = format_models(models)
        assert isinstance(table, Table)

    def test_format_routine_panel(self):
        from preciz.output import format_routine
        from rich.panel import Panel
        r = {"name": "Test Routine", "id": "r1", "interval_minutes": 60, "enabled": True, "prompt": "search"}
        panel = format_routine(r)
        assert isinstance(panel, Panel)

    def test_print_streaming(self, capsys):
        from preciz.output import print_streaming
        from summarizer.llm_client import StreamChunk, ToolEvent, FinalResponse

        def stream():
            yield StreamChunk("Hello ")
            yield ToolEvent("search", "query", "results")
            yield StreamChunk("World")
            yield FinalResponse("!")

        text, count = print_streaming(stream())
        assert "Hello" in text
        assert "World" in text
        assert count == 1


# ── Tests: __init__.py exports ───────────────────────────────────────────

class TestExports:
    def test_preciz_importable(self):
        import preciz
        assert hasattr(preciz, "Preciz")
        assert hasattr(preciz, "StreamChunk")
        assert hasattr(preciz, "ToolEvent")
        assert hasattr(preciz, "FinalResponse")

    def test_main_entry(self):
        from preciz.__main__ import main as main_entry
        assert callable(main_entry)


# ── Tests: exceptions.py ─────────────────────────────────────────────────

class TestExceptions:
    def test_exception_hierarchy(self):
        from preciz.exceptions import PrecizError, ConfigError, ToolExecutionError
        assert issubclass(ConfigError, PrecizError)
        assert issubclass(ToolExecutionError, PrecizError)
        assert isinstance(ConfigError(), PrecizError)
        assert isinstance(ToolExecutionError(), PrecizError)
