from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name, str(default))
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer, got {raw!r}") from exc


@dataclass(frozen=True)
class Settings:
    # repr=False keeps the API key out of logs and debug output.
    gemini_api_key: str | None = field(repr=False)
    gemini_model: str
    batch_size: int
    max_workers: int
    max_retries: int
    request_timeout_s: int
    db_path: Path
    data_dir: Path


def load_settings() -> Settings:
    data_dir = PROJECT_ROOT / "data"
    return Settings(
        gemini_api_key=os.getenv("GEMINI_API_KEY") or None,
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        batch_size=_int_env("BATCH_SIZE", 5),
        max_workers=_int_env("MAX_WORKERS", 3),
        max_retries=_int_env("MAX_RETRIES", 3),
        request_timeout_s=_int_env("REQUEST_TIMEOUT_S", 60),
        db_path=Path(os.getenv("DB_PATH", str(data_dir / "synthetic_market.db"))),
        data_dir=data_dir,
    )
