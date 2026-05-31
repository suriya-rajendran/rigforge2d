"""GIF preview builder for Phase 1 exports."""

from __future__ import annotations

from pathlib import Path
from typing import List

from PIL import Image


class GifBuilder:
    def build(self, frames: List[Image.Image], output_path: Path, fps: int) -> Path:
        if not frames:
            raise ValueError("Cannot build GIF without frames")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        duration = int(round(1000 / max(1, fps)))
        rgba_frames = [frame.convert("RGBA") for frame in frames]
        rgba_frames[0].save(
            output_path,
            save_all=True,
            append_images=rgba_frames[1:],
            duration=duration,
            loop=0,
            disposal=2,
        )
        return output_path
