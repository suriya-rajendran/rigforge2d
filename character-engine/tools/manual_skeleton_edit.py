r"""Manual skeleton edit helper for local visual verification.

Usage:
    .venv\Scripts\python.exe tools\manual_skeleton_edit.py --image test_output/village_person_generated.png
    .venv\Scripts\python.exe tools\manual_skeleton_edit.py --image test_output/village_person_generated.png --edits test_output/manual_skeleton_edit/manual_edits.json

The script writes:
  - current_skeleton.json: all current joints
  - manual_edits_template.json: editable key joints
  - idle_plain.gif / idle_skeleton.gif
  - idle_plain_sheet.png / idle_skeleton_sheet.png
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.character_pipeline import pipeline
from engine.detection.body_detector import body_detector


KEY_JOINTS = [
    "nose",
    "left_shoulder",
    "right_shoulder",
    "left_elbow",
    "right_elbow",
    "left_wrist",
    "right_wrist",
    "left_hip",
    "right_hip",
    "left_knee",
    "right_knee",
    "left_ankle",
    "right_ankle",
    "left_heel",
    "right_heel",
    "left_foot_index",
    "right_foot_index",
]


def _joint_payload(point: tuple[int, int] | None) -> dict[str, Any]:
    if point is None:
        return {"x": None, "y": None, "visible": False, "locked": False}
    return {"x": point[0], "y": point[1], "visible": True, "locked": False}


def _save_gif_and_sheet(out_dir: Path, name: str, frames: list[Image.Image]) -> None:
    sheet = Image.new("RGBA", (200 * len(frames), 300), (255, 255, 255, 255))
    gif_frames = []
    for index, frame in enumerate(frames):
        rgba = frame.convert("RGBA")
        sheet.alpha_composite(rgba, (index * 200, 0))
        bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        bg.alpha_composite(rgba)
        gif_frames.append(bg.convert("P", palette=Image.Palette.ADAPTIVE))

    sheet.save(out_dir / f"{name}_sheet.png")
    gif_frames[0].save(
        out_dir / f"{name}.gif",
        save_all=True,
        append_images=gif_frames[1:],
        duration=120,
        loop=0,
        disposal=2,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Apply manual skeleton edits and preview idle.")
    parser.add_argument("--image", default="test_output/village_person_generated.png")
    parser.add_argument("--edits", default=None, help="JSON file containing {joints:{name:{x,y}}} or {name:{x,y}}")
    parser.add_argument("--out", default="test_output/manual_skeleton_edit")
    args = parser.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    image = Image.open(args.image)
    session = pipeline.process_image(image, 200, 300)

    if args.edits:
        payload = json.loads(Path(args.edits).read_text())
        updates = payload.get("joints", payload)
        pipeline.update_skeleton(session.character_id, updates, regenerate=True)
        session = pipeline.get_session(session.character_id)
        if session is None:
            raise RuntimeError("Session disappeared after manual skeleton update")

    skeleton = pipeline.get_skeleton(session.character_id)
    (out_dir / "current_skeleton.json").write_text(json.dumps(skeleton, indent=2))

    template = {
        "joints": {
            name: _joint_payload(getattr(session.landmarks, name, None))
            for name in KEY_JOINTS
        },
        "regenerate": True,
    }
    template_path = out_dir / "manual_edits_template.json"
    if not template_path.exists() or not args.edits:
        template_path.write_text(json.dumps(template, indent=2))

    idle_frames = [frame.convert("RGBA") for frame in session.animations["idle"]]
    skeleton_frames = [
        body_detector.draw_skeleton(frame, session.landmarks, simplified=True)
        for frame in idle_frames
    ]
    _save_gif_and_sheet(out_dir, "idle_plain", idle_frames)
    _save_gif_and_sheet(out_dir, "idle_skeleton", skeleton_frames)

    print(f"character_id: {session.character_id}")
    print(f"wrote: {out_dir.resolve()}")
    print(f"edit template: {template_path.resolve()}")


if __name__ == "__main__":
    main()
