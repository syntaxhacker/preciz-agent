import os
import json
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv as _load_dotenv

from .exceptions import ConfigError


@dataclass
class Settings:
    default_model: str = "openrouter/owl-alpha"
    user_id: str | None = None
    session_auto_save: bool = True
    data_dir: str = ""


_CONFIG_PATH = None
_LOADED = False


def load_dotenv():
    global _LOADED
    if _LOADED:
        return
    paths = [
        Path.cwd() / ".env",
        Path("~/.preciz/.env").expanduser(),
    ]
    for p in paths:
        if p.exists():
            _load_dotenv(dotenv_path=str(p), override=False)
    _LOADED = True


def get_data_dir() -> str:
    env_override = os.environ.get("PRECIZ_DATA_DIR")
    if env_override:
        return env_override
    return str(Path("~/.preciz").expanduser())


def _load_config_file() -> dict:
    data_dir = get_data_dir()
    config_path = os.path.join(data_dir, "config.json")
    if not os.path.exists(config_path):
        return {}
    try:
        with open(config_path) as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def get_config() -> dict:
    load_dotenv()
    cfg = _load_config_file()
    merged = {
        "default_model": cfg.get("default_model", os.environ.get("OPENROUTER_MODEL", "openrouter/owl-alpha")),
        "user_id": cfg.get("user_id"),
        "session_auto_save": cfg.get("session_auto_save", True),
        "data_dir": get_data_dir(),
    }
    return merged


def get_settings() -> Settings:
    load_dotenv()
    cfg = _load_config_file()
    data_dir = get_data_dir()
    return Settings(
        default_model=cfg.get("default_model", os.environ.get("OPENROUTER_MODEL", "openrouter/owl-alpha")),
        user_id=cfg.get("user_id"),
        session_auto_save=cfg.get("session_auto_save", True),
        data_dir=data_dir,
    )
