from __future__ import annotations

import json
import mimetypes
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from google import genai
from google.genai import types

from ai.gemini import classify_gemini_error
from ai.provider import PermanentProviderError
from config.settings import Settings

_CODE_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)

VISION_PROMPT = """Analyze the provided product image(s) and return ONLY a JSON object describing
strictly VISIBLE product characteristics.

CRITICAL RULES:
- Describe ONLY what is clearly visible in the image(s).
- NEVER invent, guess, or estimate price, currency, warranty period, exact material
  composition (unless clearly printed on packaging/label), durability ratings, or hidden specs.
- If a characteristic is not clearly visible, use an empty string "" or empty list [].
- Do NOT claim quality levels that cannot be verified visually.

Return ONLY valid JSON with these exact keys:
{
  "name": "visible product name/type (or empty string)",
  "category": "broad visible product category (or empty string)",
  "brand": "brand ONLY if clearly legible on product/packaging, else empty string",
  "description": "brief objective description of what is visibly shown",
  "visible_features": ["list of clearly visible physical features, e.g. buttons, straps, ports, screen"],
  "visual_notes": "visible colors, form factor, or legible label text"
}"""


@dataclass
class ImageAnalysisResult:
    ok: bool
    fields: dict[str, Any] = field(default_factory=dict)
    field_sources: dict[str, str] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    error: str = ""


def _guess_mime(path: Path) -> str:
    ext = path.suffix.lower()
    mapping = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
    }
    if ext in mapping:
        return mapping[ext]
    mime, _ = mimetypes.guess_type(str(path))
    return mime or "image/jpeg"


def analyze_product_images(
    image_paths: list[str | Path],
    settings: Settings,
    client=None,
) -> ImageAnalysisResult:
    """Use Gemini Vision to identify visible characteristics from product images."""
    if not image_paths:
        return ImageAnalysisResult(ok=False, error="No images provided for analysis.")

    if client is None and not settings.gemini_api_key:
        return ImageAnalysisResult(
            ok=False,
            error=(
                "GEMINI_API_KEY is not configured. Add it to your .env file to analyze "
                "images with Gemini, or fill in the product fields manually."
            ),
        )

    parts: list[Any] = [VISION_PROMPT]
    loaded = 0
    for img_path in image_paths[:6]:
        p = Path(img_path)
        if not p.exists() or not p.is_file():
            continue
        raw = p.read_bytes()
        parts.append(types.Part.from_bytes(data=raw, mime_type=_guess_mime(p)))
        loaded += 1

    if loaded == 0:
        return ImageAnalysisResult(ok=False, error="Could not read any of the selected image files.")

    try:
        active_client = client or genai.Client(
            api_key=settings.gemini_api_key,
            http_options=types.HttpOptions(timeout=settings.request_timeout_s * 1000),
        )
        response = active_client.models.generate_content(
            model=settings.gemini_model,
            contents=parts,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.2,
            ),
        )
    except PermanentProviderError as exc:
        return ImageAnalysisResult(ok=False, error=str(exc))
    except Exception as exc:
        classified = classify_gemini_error(exc, settings.gemini_api_key)
        return ImageAnalysisResult(ok=False, error=str(classified))

    text = (getattr(response, "text", None) or "").strip()
    if not text:
        return ImageAnalysisResult(ok=False, error="Gemini returned an empty response for image analysis.")

    cleaned = _CODE_FENCE.sub("", text).strip()
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        return ImageAnalysisResult(ok=False, error=f"Could not parse Gemini image analysis response: {exc}")

    if not isinstance(data, dict):
        return ImageAnalysisResult(ok=False, error="Unexpected response format from Gemini image analysis.")

    fields: dict[str, Any] = {}
    sources: dict[str, str] = {}

    for key in ("name", "category", "brand", "description"):
        val = str(data.get(key) or "").strip()
        if val:
            fields[key] = val
            sources[key] = "image"

    vis_features = data.get("visible_features")
    if isinstance(vis_features, list):
        clean_feats = {
            f"visible_{i + 1}": str(item).strip()
            for i, item in enumerate(vis_features)
            if str(item).strip()
        }
        if clean_feats:
            fields["features"] = clean_feats
            sources["features"] = "image"

    visual_notes = str(data.get("visual_notes") or "").strip()
    if visual_notes:
        fields["notes"] = f"[Visible in image] {visual_notes}"
        sources["notes"] = "image"

    warnings = [
        "Gemini only reports visible characteristics. Price, warranty, exact material, "
        "and durability must be entered or verified manually before saving."
    ]
    return ImageAnalysisResult(ok=True, fields=fields, field_sources=sources, warnings=warnings)
