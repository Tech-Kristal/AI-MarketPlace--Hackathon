import json
from types import SimpleNamespace

from config.settings import Settings
from services.image_analyzer import analyze_product_images


def _settings(api_key: str | None, tmp_path):
    return Settings(
        gemini_api_key=api_key,
        gemini_model="gemini-2.5-flash",
        batch_size=5,
        max_workers=1,
        max_retries=1,
        request_timeout_s=10,
        db_path=tmp_path / "test.db",
        data_dir=tmp_path,
    )


class _FakeModels:
    def __init__(self, text: str) -> None:
        self._text = text

    def generate_content(self, **_kwargs):
        return SimpleNamespace(text=self._text)


class _FakeClient:
    def __init__(self, text: str) -> None:
        self.models = _FakeModels(text)


def test_missing_api_key_returns_clear_error(tmp_path):
    img = tmp_path / "a.png"
    img.write_bytes(b"png")
    res = analyze_product_images([img], _settings(None, tmp_path))
    assert res.ok is False
    assert "GEMINI_API_KEY" in res.error


def test_fake_client_returns_image_sourced_fields(tmp_path):
    img = tmp_path / "cup.jpg"
    img.write_bytes(b"jpgdata")
    payload = json.dumps({
        "name": "Ceramic Mug",
        "category": "Kitchenware",
        "brand": "",
        "description": "Blue mug with handle",
        "visible_features": ["curved handle", "matte exterior"],
        "visual_notes": "Solid navy color",
    })
    res = analyze_product_images([img], _settings("secret", tmp_path), client=_FakeClient(payload))
    assert res.ok is True
    assert res.fields["name"] == "Ceramic Mug"
    assert res.field_sources["name"] == "image"
    assert "price" not in res.fields
    assert "warranty" not in res.fields
    assert "brand" not in res.fields
    assert res.warnings
