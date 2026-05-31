"""
Export System
Exports character animations as:
  - PNG spritesheet  (all animations in a grid)
  - Animated GIF     (per animation)
  - ZIP of frames    (individual PNGs)
  - JSON metadata    (skeleton + animation info)
"""

import io
import json
import math
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

from PIL import Image

from engine.animation.animation_engine import ANIMATION_LIBRARY
from config.settings import settings


@dataclass
class ExportResult:
    format:          str
    file_path:       Path
    file_size_bytes: int
    metadata:        dict


class ExportSystem:
    """Exports character animation data to various output formats."""

    # ── Spritesheet ────────────────────────────────────────────────

    def _rgba_frames_to_transparent_gif_frames(
        self,
        frames: List[Image.Image],
        alpha_threshold: int = 10,
    ) -> List[Image.Image]:
        """
        Converts RGBA frames to paletted GIF frames while preserving transparent
        pixels. Without this, transparent pixels become black in GIF output.
        """
        gif_frames: List[Image.Image] = []
        transparent_index = 255

        for frame in frames:
            rgba = frame.convert("RGBA")
            alpha = rgba.getchannel("A")
            paletted = rgba.convert("P", palette=Image.ADAPTIVE, colors=255)
            transparent_mask = alpha.point(
                lambda a: 255 if a <= alpha_threshold else 0,
                mode="1",
            )
            paletted.paste(transparent_index, transparent_mask)
            paletted.info["transparency"] = transparent_index
            gif_frames.append(paletted)

        return gif_frames

    def export_spritesheet(
        self,
        animations:    Dict[str, List[Image.Image]],
        character_id:  str,
        frames_per_row: int = 8,
        output_dir:    Optional[Path] = None,
    ) -> ExportResult:
        """
        Packs all animations into a single PNG spritesheet.
        Each animation occupies one or more rows of frames_per_row columns.
        """
        output_dir = Path(output_dir or settings.OUTPUT_DIR)
        output_dir.mkdir(parents=True, exist_ok=True)

        if not animations:
            raise ValueError("No animations to export")

        first_frames = next(iter(animations.values()))
        if not first_frames:
            raise ValueError("Empty animation frames")

        fw, fh = first_frames[0].size

        # Assign starting row to each animation
        anim_row_map: Dict[str, int] = {}
        total_rows = 0
        for name, frames in animations.items():
            anim_row_map[name] = total_rows
            total_rows += math.ceil(len(frames) / frames_per_row)

        sheet = Image.new("RGBA", (fw * frames_per_row, fh * total_rows), (0, 0, 0, 0))

        for anim_name, frames in animations.items():
            start = anim_row_map[anim_name]
            for i, frame in enumerate(frames):
                row = start + (i // frames_per_row)
                col = i % frames_per_row
                sheet.paste(frame, (col * fw, row * fh), frame)

        out = output_dir / f"{character_id}_spritesheet.png"
        sheet.save(str(out), "PNG")

        return ExportResult(
            format="spritesheet_png",
            file_path=out,
            file_size_bytes=out.stat().st_size,
            metadata={
                "frame_width":   fw,
                "frame_height":  fh,
                "frames_per_row": frames_per_row,
                "total_rows":    total_rows,
                "sheet_width":   fw * frames_per_row,
                "sheet_height":  fh * total_rows,
                "animations": {
                    name: {
                        "start_row":   anim_row_map[name],
                        "frame_count": len(frames),
                        "fps":  ANIMATION_LIBRARY.get(name, {}).get("fps", 12),
                        "loop": ANIMATION_LIBRARY.get(name, {}).get("loop", True),
                    }
                    for name, frames in animations.items()
                },
            },
        )

    # ── Animated GIF ───────────────────────────────────────────────

    def export_gif(
        self,
        frames:         List[Image.Image],
        animation_name: str,
        character_id:   str,
        output_dir:     Optional[Path] = None,
    ) -> ExportResult:
        """Exports a single animation as an animated GIF."""
        output_dir = Path(output_dir or settings.OUTPUT_DIR)
        output_dir.mkdir(parents=True, exist_ok=True)

        if not frames:
            raise ValueError("No frames to export")

        anim = ANIMATION_LIBRARY.get(animation_name, {})
        fps         = anim.get("fps", 12)
        loop_flag   = anim.get("loop", True)
        duration_ms = int(1000 / fps)

        gif_frames = self._rgba_frames_to_transparent_gif_frames(frames)

        out = output_dir / f"{character_id}_{animation_name}.gif"
        gif_frames[0].save(
            str(out),
            format="GIF",
            save_all=True,
            append_images=gif_frames[1:],
            duration=duration_ms,
            loop=0 if loop_flag else 1,
            disposal=2,
            transparency=255,
        )

        return ExportResult(
            format="gif",
            file_path=out,
            file_size_bytes=out.stat().st_size,
            metadata={
                "animation":   animation_name,
                "frame_count": len(frames),
                "fps":         fps,
                "loop":        loop_flag,
                "duration_ms": duration_ms * len(frames),
            },
        )

    # ── Frame ZIP ─────────────────────────────────────────────────

    def export_frames_zip(
        self,
        animations:   Dict[str, List[Image.Image]],
        character_id: str,
        output_dir:   Optional[Path] = None,
    ) -> ExportResult:
        """Exports every frame as an individual PNG inside a ZIP archive."""
        output_dir = Path(output_dir or settings.OUTPUT_DIR)
        output_dir.mkdir(parents=True, exist_ok=True)

        out = output_dir / f"{character_id}_frames.zip"
        total = 0

        with zipfile.ZipFile(str(out), "w", zipfile.ZIP_DEFLATED) as zf:
            for anim_name, frames in animations.items():
                for i, frame in enumerate(frames):
                    buf = io.BytesIO()
                    frame.save(buf, "PNG")
                    zf.writestr(f"{anim_name}/frame_{i:04d}.png", buf.getvalue())
                    total += 1

        return ExportResult(
            format="frames_zip",
            file_path=out,
            file_size_bytes=out.stat().st_size,
            metadata={"total_frames": total, "animations": list(animations.keys())},
        )

    # ── JSON Metadata ─────────────────────────────────────────────

    def export_metadata_json(
        self,
        character_id:     str,
        landmarks,
        animations:       Dict[str, List[Image.Image]],
        character_config: dict,
        output_dir:       Optional[Path] = None,
    ) -> ExportResult:
        """Exports full character metadata as JSON."""
        output_dir = Path(output_dir or settings.OUTPUT_DIR)
        output_dir.mkdir(parents=True, exist_ok=True)

        first = next(iter(animations.values()), [])
        frame_size = first[0].size if first else (200, 300)

        if hasattr(landmarks, "to_dict"):
            skeleton_data = landmarks.to_dict()
        else:
            skeleton_data = landmarks or {}

        meta = {
            "character_id": character_id,
            "frame_size":   {"width": frame_size[0], "height": frame_size[1]},
            "skeleton":     skeleton_data,
            "animations": {
                name: {
                    "frame_count": len(frames),
                    "fps":  ANIMATION_LIBRARY.get(name, {}).get("fps", 12),
                    "loop": ANIMATION_LIBRARY.get(name, {}).get("loop", True),
                    "duration_ms": (
                        len(frames)
                        * int(1000 / ANIMATION_LIBRARY.get(name, {}).get("fps", 12))
                    ),
                }
                for name, frames in animations.items()
            },
            "config": character_config,
        }

        out = output_dir / f"{character_id}_metadata.json"
        with open(str(out), "w") as f:
            json.dump(meta, f, indent=2)

        return ExportResult(
            format="metadata_json",
            file_path=out,
            file_size_bytes=out.stat().st_size,
            metadata=meta,
        )


export_system = ExportSystem()
