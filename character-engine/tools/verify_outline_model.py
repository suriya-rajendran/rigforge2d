"""Generate outline-rig verification overlays for a pose image.

Usage:
    .venv\\Scripts\\python.exe tools\\verify_outline_model.py --image test_output/village_person_side_two_hands.png --pose side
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
from engine.rigging.outline_model import render_outline_debug  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify outline-aware 2D rig model.")
    parser.add_argument("--image", default="test_output/village_person_side_two_hands.png")
    parser.add_argument("--pose", default="side")
    parser.add_argument("--out", default="test_output/verify_outline_model")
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
    model = pose.outline_model

    (out_dir / "outline_model.json").write_text(json.dumps(session.outline_model, indent=2))
    render_outline_debug(pose.rig_image, model).save(out_dir / f"{args.pose}_outline_overlay.png")
    pose.rig_image.save(out_dir / f"{args.pose}_source.png")

    print(f"character_id: {session.character_id}")
    print(f"pose: {args.pose}")
    print(f"contour points: {len(model.get('contour', []))}")
    print(f"bone regions: {len(model.get('bones', {}))}")
    print(out_dir.resolve())


if __name__ == "__main__":
    main()
