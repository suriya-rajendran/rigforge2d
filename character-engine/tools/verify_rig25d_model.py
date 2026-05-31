"""Verify the 2.5D outline rig and basic movement templates.

Usage:
    .venv\\Scripts\\python.exe tools\\verify_rig25d_model.py --image test_output/village_person_side_two_hands.png --pose side
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.character_pipeline import pipeline  # noqa: E402
from engine.detection.body_detector import body_detector  # noqa: E402
from engine.rigging.rig25d import render_rig25d_animation, render_rig25d_debug  # noqa: E402


ANIMATIONS = ["idle", "walk", "run", "jump", "hurt", "death"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify 2.5D outline rig templates.")
    parser.add_argument("--image", default="test_output/village_person_side_two_hands.png")
    parser.add_argument("--pose", default="side")
    parser.add_argument("--out", default="test_output/verify_rig25d_model")
    args = parser.parse_args()

    image_path = Path(args.image)
    if not image_path.is_absolute():
        image_path = ROOT / image_path
    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    image = Image.open(image_path).convert("RGBA")
    session = pipeline.process_pose_images({args.pose: image}, 200, 300)
    pose = session.poses[args.pose]

    (out_dir / "rig25d_model.json").write_text(json.dumps(session.rig25d_model, indent=2))
    render_rig25d_debug(pose.rig_image, pose.landmarks, args.pose).save(out_dir / f"{args.pose}_parts_overlay.png")
    pose.rig_image.save(out_dir / f"{args.pose}_source.png")

    for animation in ANIMATIONS:
        frames = render_rig25d_animation(pose.rig_image, pose.landmarks, animation, args.pose)
        _save_gif_and_sheet(out_dir, animation, frames)
        skeleton_frames = [body_detector.draw_skeleton(frame, pose.landmarks, simplified=True) for frame in frames]
        _save_gif_and_sheet(out_dir, f"{animation}_skeleton", skeleton_frames)

    model = session.rig25d_model["poses"][args.pose]
    print(f"character_id: {session.character_id}")
    print(f"pose: {args.pose}")
    print(f"parts: {len(model.get('parts', {}))}")
    print(f"templates: {', '.join(model.get('movement_templates', {}).keys())}")
    print(out_dir.resolve())


def _save_gif_and_sheet(out_dir: Path, name: str, frames: list[Image.Image]) -> None:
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
        append_images=[frame.convert("RGBA") for frame in frames[1:]],
        duration=125,
        loop=0,
        disposal=2,
    )


if __name__ == "__main__":
    main()
