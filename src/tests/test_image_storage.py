from pathlib import Path

import pytest

from services.image_storage import (
    delete_stored_image,
    is_allowed_image,
    resolve_image_path,
    save_image_bytes,
    save_uploaded_image,
)


@pytest.mark.parametrize("ext,expected", [
    (".png", True),
    (".jpg", True),
    (".jpeg", True),
    (".webp", True),
    (".gif", False),
    (".exe", False),
])
def test_allowed_extensions(ext, expected):
    assert is_allowed_image(f"photo{ext}") is expected


def test_save_uploaded_image_and_persist(tmp_path):
    src = tmp_path / "source.png"
    src.write_bytes(b"\x89PNG\r\n\x1a\nfake")
    data_dir = tmp_path / "data"

    rel = save_uploaded_image(src, data_dir, "P005")
    assert rel.startswith("product_images/P005/")
    assert rel.endswith(".png")

    resolved = resolve_image_path(rel, data_dir)
    assert resolved.exists()
    assert resolved.read_bytes() == src.read_bytes()

    assert delete_stored_image(rel, data_dir) is True
    assert not resolved.exists()


def test_save_uploaded_image_rejects_bad_format(tmp_path):
    src = tmp_path / "bad.txt"
    src.write_text("not an image", encoding="utf-8")
    with pytest.raises(ValueError, match="Unsupported image format"):
        save_uploaded_image(src, tmp_path / "data", "P001")


def test_save_image_bytes(tmp_path):
    data_dir = tmp_path / "data"
    rel = save_image_bytes(b"WEBPBYTES", ".webp", data_dir, "P009")
    assert resolve_image_path(rel, data_dir).read_bytes() == b"WEBPBYTES"


def test_delete_blocks_outside_root(tmp_path):
    outside = tmp_path / "secret.txt"
    outside.write_text("keep me", encoding="utf-8")
    assert delete_stored_image(str(outside), tmp_path / "data") is False
    assert outside.exists()
