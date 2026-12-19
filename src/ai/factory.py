from __future__ import annotations

from ai.gemini import GeminiProvider
from ai.mock_provider import MockProvider
from ai.provider import AIProvider
from config.settings import Settings


def build_provider(mode: str, settings: Settings) -> AIProvider:
    if mode == "mock":
        return MockProvider()
    if mode == "gemini":
        return GeminiProvider(settings.gemini_api_key, settings.gemini_model, settings.request_timeout_s)
    raise ValueError(f"Unknown mode {mode!r}; expected 'mock' or 'gemini'")
