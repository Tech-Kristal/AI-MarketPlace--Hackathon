
from __future__ import annotations

import json
import logging
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Optional

APP_NAME = "Synthetic Market"
DEFAULT_GEMINI_MODEL = "gemini-2.0-flash"
GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
ENV_API_KEY = "GEMINI_API_KEY"
ENV_HOME = "SYNTHETIC_MARKET_HOME"

log = logging.getLogger(__name__)


def data_dir() -> Path:
    """Return (and create) the directory holding the database and settings."""
    base = os.environ.get(ENV_HOME)
    path = Path(base).expanduser() if base else Path.home() / ".synthetic_market"
    path.mkdir(parents=True, exist_ok=True)
    return path


def database_path() -> Path:
    return data_dir() / "synthetic_market.db"


def settings_path() -> Path:
    return data_dir() / "settings.json"


@dataclass
class Settings:
    gemini_model: str = DEFAULT_GEMINI_MODEL
    gemini_api_key: str = ""
    default_provider: str = "auto"  # auto | gemini | mock
    max_workers: int = 4
    max_retries: int = 2
    request_timeout: float = 60.0

    def __post_init__(self) -> None:
        self.max_workers = _clamp_int(self.max_workers, 1, 16, 4)
        self.max_retries = _clamp_int(self.max_retries, 0, 5, 2)
        try:
            self.request_timeout = min(300.0, max(5.0, float(self.request_timeout)))
        except (TypeError, ValueError):
            self.request_timeout = 60.0
        if self.default_provider not in ("auto", "gemini", "mock"):
            self.default_provider = "auto"
        self.gemini_model = (self.gemini_model or DEFAULT_GEMINI_MODEL).strip()

    def __repr__(self) -> str:  # never reveal the key, even in logs or tracebacks
        key_state = "<set>" if self.gemini_api_key else "<unset>"
        return (
            f"Settings(gemini_model={self.gemini_model!r}, gemini_api_key={key_state}, "
            f"default_provider={self.default_provider!r}, max_workers={self.max_workers}, "
            f"max_retries={self.max_retries}, request_timeout={self.request_timeout})"
        )

    @classmethod
    def load(cls, path: Optional[Path] = None) -> "Settings":
        path = path or settings_path()
        if not path.exists():
            return cls()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            log.warning("Settings file is unreadable; using defaults.")
            return cls()
        if not isinstance(raw, dict):
            return cls()
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in raw.items() if k in known})

    def save(self, path: Optional[Path] = None) -> None:
        path = path or settings_path()
        tmp = path.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(asdict(self), handle, indent=2)
        os.replace(tmp, path)


def _clamp_int(value, low: int, high: int, default: int) -> int:
    try:
        return min(high, max(low, int(value)))
    except (TypeError, ValueError):
        return default


def resolve_api_key(settings: Settings) -> str:
    """Environment variable wins over the saved key."""
    return (os.environ.get(ENV_API_KEY) or settings.gemini_api_key or "").strip()


def api_key_source(settings: Settings) -> str:
    """Describe where the key comes from without revealing it."""
    if os.environ.get(ENV_API_KEY):
        return "environment variable GEMINI_API_KEY"
    if settings.gemini_api_key:
        return "saved in local settings"
    return "not configured"


def mask_key(key: str) -> str:
    if not key:
        return ""
    return "•••• " + key[-4:] if len(key) > 4 else "••••"
