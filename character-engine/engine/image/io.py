"""Image loading helpers for Phase 1."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, UnidentifiedImageError

from engine.core.models import EngineError


def load_rgba(path: Path) -> Image.Image:
    try:
        image = Image.open(path)
        image.load()
    except (OSError, UnidentifiedImageError) as exc:
        raise EngineError(f"Invalid image file: {path}") from exc
    if image.width < 8 or image.height < 8:
        raise EngineError(f"Image is too small: {path}")
    return image.convert("RGBA")
