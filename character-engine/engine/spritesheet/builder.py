"""Sprite sheet builder for Phase 1 exports."""

from __future__ import annotations

from pathlib import Path
from typing import List

from PIL import Image


class SpriteSheetBuilder:
    def build(self, frames: List[Image.Image], output_path: Path) -> Path:
        if not frames:
            raise ValueError("Cannot build spritesheet without frames")
        width, height = frames[0].size
        sheet = Image.new("RGBA", (width * len(frames), height), (0, 0, 0, 0))
        for index, frame in enumerate(frames):
            sheet.alpha_composite(frame.convert("RGBA"), (index * width, 0))
        output_path.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(output_path)
        return output_path
