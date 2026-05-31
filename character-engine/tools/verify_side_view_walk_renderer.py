"""Verify the side-view bone walk renderer.

This verifier intentionally uses the multi-pose pipeline with a side pose so it
does not exercise the legacy one-image deformation path.
"""

from __future__ import annotations

from pathlib import Path
import sys

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.character_pipeline import pipeline


def save_sheet_and_gif(out_dir: Path, name: str, frames: list[Image.Image]) -> None:
    if not frames:
        return
    width, height = frames[0].size
    sheet = Image.new("RGBA", (width * len(frames), height), (255, 255, 255, 0))
    for index, frame in enumerate(frames):
        sheet.alpha_composite(frame.convert("RGBA"), (index * width, 0))
    sheet.save(out_dir / f"{name}_sheet.png")
    frames[0].save(
        out_dir / f"{name}.gif",
        save_all=True,
        append_images=frames[1:],
        duration=160,
        loop=0,
        disposal=2,
    )


def main() -> None:
    out_dir = Path("test_output/verify_side_view_walk_renderer")
    out_dir.mkdir(parents=True, exist_ok=True)
    source = Image.open("test_assets/sample_rig_debug_side_man.png")
    session = pipeline.process_pose_images({"side": source}, 200, 300)
    for animation_name in ("walk", "run"):
        save_sheet_and_gif(out_dir, animation_name, session.animations.get(animation_name, []))
    print(f"character_id={session.character_id}")
    print(f"methods={session.animation_methods}")
    print(f"sources={session.animation_pose_sources}")
    print(f"output={out_dir.resolve()}")


if __name__ == "__main__":
    main()
