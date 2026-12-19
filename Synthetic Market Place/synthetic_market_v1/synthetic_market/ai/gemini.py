from __future__ import annotations

from google import genai
from google.genai import types

from ai.prompts import build_batch_prompt
from ai.provider import (
    AIProvider,
    PermanentProviderError,
    ProviderError,
    RateLimitError,
    TransientProviderError,
)
from models.customer import Customer
from models.product import Product


def classify_gemini_error(exc: Exception, api_key: str | None = None) -> ProviderError:
    """Map an SDK exception to our retry-aware error types, redacting the API key."""
    message = str(exc)
    if api_key:
        message = message.replace(api_key, "***")
    code = getattr(exc, "code", None)
    lowered = message.lower()

    if code == 429 or "resource_exhausted" in lowered:
        return RateLimitError(f"Rate limit reached: {message}")
    if code in (400, 401, 403, 404) or "api key" in lowered:
        return PermanentProviderError(f"Gemini rejected the request: {message}")
    return TransientProviderError(f"Gemini request failed: {message}")


class GeminiProvider(AIProvider):
    name = "gemini"

    def __init__(self, api_key: str | None, model: str, timeout_s: int = 60, client=None) -> None:
        if not api_key:
            raise PermanentProviderError(
                "GEMINI_API_KEY is not set. Add it to .env, or run in mock mode."
            )
        self._api_key = api_key
        self.model = model
        # The SDK expects the HTTP timeout in milliseconds.
        self._client = client or genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=timeout_s * 1000),
        )

    def evaluate_batch(self, product: Product, customers: list[Customer]) -> str:
        prompt = build_batch_prompt(product, customers)
        try:
            response = self._client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.7,
                ),
            )
        except Exception as exc:  # SDK raises several exception types; classify them all
            raise classify_gemini_error(exc, self._api_key) from None

        text = response.text
        if not text:
            raise TransientProviderError("Gemini returned an empty response")
        return text
