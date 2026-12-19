from __future__ import annotations

import shutil
import uuid
from pathlib import Path

ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


def is_allowed_image(path: str | Path) -> bool:
    return Path(path).suffix.lower() in ALLOWED_EXTENSIONS


def product_image_dir(data_dir: Path, product_id: str) -> Path:
    safe_id = "".join(ch for ch in product_id if ch.isalnum() or ch in ("_", "-"))
    if not safe_id:
        raise ValueError(f"Invalid product_id for image storage: {product_id!r}")
    return Path(data_dir) / "product_images" / safe_id


def save_uploaded_image(src_path: str | Path, data_dir: Path, product_id: str) -> str:
    """Copy a local image file into persistent storage and return its relative path."""
    src = Path(src_path)
    if not src.exists() or not src.is_file():
        raise ValueError(f"Image file not found: {src}")
    ext = src.suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(
            f"Unsupported image format {ext!r}. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
        )
    dest_dir = product_image_dir(data_dir, product_id)
    dest_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex[:12]}{ext}"
    dest = dest_dir / filename
    shutil.copy2(src, dest)
    return str(dest.relative_to(data_dir)).replace("\\", "/")


def save_image_bytes(raw: bytes, ext: str, data_dir: Path, product_id: str) -> str:
    """Persist raw downloaded image bytes and return the path relative to `data_dir`."""
    if not raw:
        raise ValueError("Image bytes are empty")
    normalized = ext.lower() if ext.startswith(".") else f".{ext.lower()}"
    if normalized not in ALLOWED_EXTENSIONS:
        normalized = ".jpg"
    dest_dir = product_image_dir(data_dir, product_id)
    dest_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex[:12]}{normalized}"
    dest = dest_dir / filename
    dest.write_bytes(raw)
    return str(dest.relative_to(data_dir)).replace("\\", "/")


def resolve_image_path(stored_path: str, data_dir: Path) -> Path:
    """Resolve a stored relative (or absolute) image path safely."""
    p = Path(stored_path)
    if p.is_absolute():
        return p
    return (Path(data_dir) / p).resolve()


def delete_stored_image(stored_path: str, data_dir: Path) -> bool:
    """Delete an image file only if it resides inside `data_dir/product_images`."""
    target = resolve_image_path(stored_path, data_dir)
    root = (Path(data_dir) / "product_images").resolve()
    try:
        target.relative_to(root)
    except ValueError:
        return False
    if target.exists() and target.is_file():
        target.unlink()
        return True
    return False
