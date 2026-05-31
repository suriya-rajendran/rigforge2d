"""
Direct Engine Test — no server required.

Creates a synthetic humanoid character on a green background,
runs it through the full pipeline, saves all outputs, and opens
a browser preview page showing every animation as an animated GIF.

Usage:
    .venv\\Scripts\\python.exe test_engine.py
    .venv\\Scripts\\python.exe test_engine.py --image path/to/your_character.png
    .venv\\Scripts\\python.exe test_engine.py --image path/to/char.png --effects aura fire
    .venv\\Scripts\\python.exe test_engine.py --no-preview
"""

import argparse
import io
import json
import math
import os
import sys
import time
import webbrowser
from pathlib import Path

from PIL import Image, ImageDraw

# ── resolve project root ───────────────────────────────────────────
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

TEST_OUT = ROOT / "test_output"
TEST_OUT.mkdir(exist_ok=True)


# ══════════════════════════════════════════════════════════════════
# SYNTHETIC CHARACTER GENERATOR
# Draws a simple humanoid on #00FF00 green background.
# Used when no image is provided.
# ══════════════════════════════════════════════════════════════════

def make_synthetic_character(width: int = 200, height: int = 300) -> Image.Image:
    """
    Draws a simple coloured humanoid figure on a solid green background.
    Good enough to exercise every engine module.
    """
    img  = Image.new("RGBA", (width, height), (0, 255, 0, 255))
    draw = ImageDraw.Draw(img)

    cx   = width  // 2
    # proportions
    head_r  = int(height * 0.10)
    head_cy = int(height * 0.12)
    # torso
    torso_top    = head_cy + head_r + 4
    torso_bottom = int(height * 0.58)
    torso_hw     = int(width  * 0.16)
    # arms
    arm_top  = torso_top + 6
    arm_bot  = torso_top + int(height * 0.28)
    arm_w    = int(width * 0.06)
    arm_off  = torso_hw + arm_w + 4
    # legs
    leg_top  = torso_bottom
    leg_bot  = int(height * 0.95)
    leg_w    = int(width  * 0.08)
    leg_sep  = int(width  * 0.06)

    skin   = (220, 175, 130, 255)
    armor  = ( 60,  80, 140, 255)
    dark   = ( 35,  50, 100, 255)
    hair   = ( 40,  30,  20, 255)

    # head
    draw.ellipse(
        [cx - head_r, head_cy - head_r, cx + head_r, head_cy + head_r],
        fill=skin, outline=dark, width=2
    )
    # hair
    draw.arc(
        [cx - head_r, head_cy - head_r, cx + head_r, head_cy],
        start=200, end=340, fill=hair, width=5
    )
    # eyes
    draw.ellipse([cx - 8, head_cy - 4, cx - 3, head_cy + 1], fill=dark)
    draw.ellipse([cx + 3, head_cy - 4, cx + 8, head_cy + 1], fill=dark)
    # torso
    draw.rectangle(
        [cx - torso_hw, torso_top, cx + torso_hw, torso_bottom],
        fill=armor, outline=dark, width=2
    )
    # belt line
    belt_y = torso_bottom - 14
    draw.rectangle([cx - torso_hw, belt_y, cx + torso_hw, belt_y + 8], fill=dark)
    # left arm
    draw.rectangle(
        [cx - arm_off - arm_w, arm_top, cx - arm_off + arm_w, arm_bot],
        fill=armor, outline=dark, width=1
    )
    # right arm
    draw.rectangle(
        [cx + arm_off - arm_w, arm_top, cx + arm_off + arm_w, arm_bot],
        fill=armor, outline=dark, width=1
    )
    # hands
    draw.ellipse([cx - arm_off - arm_w, arm_bot - 6, cx - arm_off + arm_w, arm_bot + 8], fill=skin)
    draw.ellipse([cx + arm_off - arm_w, arm_bot - 6, cx + arm_off + arm_w, arm_bot + 8], fill=skin)
    # left leg
    draw.rectangle(
        [cx - leg_sep - leg_w, leg_top, cx - leg_sep + leg_w, leg_bot],
        fill=dark, outline=dark, width=1
    )
    # right leg
    draw.rectangle(
        [cx + leg_sep - leg_w, leg_top, cx + leg_sep + leg_w, leg_bot],
        fill=dark, outline=dark, width=1
    )
    # boots
    draw.ellipse([cx - leg_sep - leg_w - 4, leg_bot - 6, cx - leg_sep + leg_w + 8, leg_bot + 10], fill=(30, 20, 10, 255))
    draw.ellipse([cx + leg_sep - leg_w - 8, leg_bot - 6, cx + leg_sep + leg_w + 4, leg_bot + 10], fill=(30, 20, 10, 255))

    return img


# ══════════════════════════════════════════════════════════════════
# HTML PREVIEW PAGE
# ══════════════════════════════════════════════════════════════════

def build_preview_html(
    character_id: str,
    gif_paths: dict,
    metadata: dict,
    spritesheet_path: Path,
    skeleton_path: Path,
) -> Path:
    """Builds a self-contained HTML preview page for all animations."""

    def b64_img(path: Path, mime: str = "image/gif") -> str:
        import base64
        return "data:" + mime + ";base64," + base64.b64encode(path.read_bytes()).decode()

    anim_cards = ""
    for anim_name, paths in gif_paths.items():
        plain_path = paths["plain"] if isinstance(paths, dict) else paths
        skeleton_path = paths.get("skeleton") if isinstance(paths, dict) else None
        anim_info = metadata.get("animations", {}).get(anim_name, {})
        fps   = anim_info.get("fps", 12)
        fc    = anim_info.get("frame_count", "?")
        loop  = "looping" if anim_info.get("loop", True) else "one-shot"
        anim_cards += f"""
        <div class="card">
          <img src="{b64_img(plain_path)}" alt="{anim_name} plain" />
          <div class="label">{anim_name} plain</div>
          {f'<img src="{b64_img(skeleton_path)}" alt="{anim_name} skeleton" /><div class="label">{anim_name} skeleton</div>' if skeleton_path else ''}
          <div class="meta">{fc} frames · {fps} fps · {loop}</div>
        </div>"""

    sheet_b64 = b64_img(spritesheet_path, "image/png")
    skel_b64  = b64_img(skeleton_path,  "image/png")

    skeleton_json = json.dumps(metadata.get("skeleton", {}), indent=2)
    full_meta_json = json.dumps(metadata, indent=2)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Character Engine - Test Preview - {character_id}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background: #0d0d0f;
    color: #e0e0e0;
    font-family: 'Segoe UI', system-ui, sans-serif;
    padding: 24px;
  }}
  h1 {{ color: #7eb3ff; font-size: 22px; margin-bottom: 4px; }}
  .sub {{ color: #666; font-size: 13px; margin-bottom: 28px; }}
  h2 {{ color: #a0c4ff; font-size: 15px; margin: 28px 0 14px;
        text-transform: uppercase; letter-spacing: 1px; }}
  .grid {{
    display: flex; flex-wrap: wrap; gap: 16px;
  }}
  .card {{
    background: #1a1a22;
    border: 1px solid #2a2a3a;
    border-radius: 10px;
    padding: 14px;
    display: flex; flex-direction: column; align-items: center;
    min-width: 140px;
  }}
  .card img {{
    image-rendering: pixelated;
    width: 120px; height: 180px;
    object-fit: contain;
    background: #111;
    border-radius: 6px;
    margin-bottom: 10px;
  }}
  .label {{ color: #c8d8ff; font-size: 13px; font-weight: 600; }}
  .meta  {{ color: #555; font-size: 11px; margin-top: 3px; }}
  .section {{
    background: #14141c;
    border: 1px solid #22223a;
    border-radius: 12px;
    padding: 20px;
    margin-bottom: 24px;
  }}
  .sheet img {{ max-width: 100%; border-radius: 6px; }}
  .skel-wrap {{ display: flex; gap: 24px; align-items: flex-start; }}
  .skel-wrap img {{
    image-rendering: pixelated;
    width: 160px; border-radius: 6px;
    background: #111;
  }}
  pre {{
    background: #0a0a12;
    border: 1px solid #1e1e30;
    border-radius: 8px;
    padding: 14px;
    font-size: 12px;
    color: #88aadd;
    overflow-x: auto;
    flex: 1;
    max-height: 400px;
    overflow-y: auto;
  }}
  .badge {{
    display: inline-block;
    background: #1e2a4a;
    color: #7eb3ff;
    border-radius: 4px;
    padding: 2px 8px;
    font-size: 11px;
    margin: 2px;
  }}
  .ok {{ color: #4caf76; }}
</style>
</head>
<body>
<h1>Character Engine - Test Preview</h1>
<div class="sub">character_id: <b>{character_id}</b> &nbsp;·&nbsp; generated: {time.strftime('%Y-%m-%d %H:%M:%S')}</div>

<div class="section">
  <h2>Animations</h2>
  <div class="grid">{anim_cards}
  </div>
</div>

<div class="section">
  <h2>Skeleton Detection</h2>
  <div class="skel-wrap">
    <img src="{skel_b64}" alt="skeleton overlay" />
    <pre>{skeleton_json}</pre>
  </div>
</div>

<div class="section sheet">
  <h2>Spritesheet (all animations)</h2>
  <img src="{sheet_b64}" alt="spritesheet" />
</div>

<div class="section">
  <h2>Metadata</h2>
  <pre>{full_meta_json}</pre>
</div>

</body>
</html>"""

    out = TEST_OUT / f"preview_{character_id}.html"
    out.write_text(html, encoding="utf-8")
    return out


# ══════════════════════════════════════════════════════════════════
# MAIN TEST RUNNER
# ══════════════════════════════════════════════════════════════════

def run_test(image_path: str | None, effects: list[str], open_browser: bool):
    print("\n==========================================")
    print("  Character Engine - Direct Test")
    print("==========================================\n")

    # ── Step 1: load or generate image ────────────────────────────
    if image_path:
        print(f"[1/7] Loading image: {image_path}")
        image = Image.open(image_path)
    else:
        print("[1/7] No image provided — generating synthetic character ...")
        image = make_synthetic_character(200, 300)
        synth_path = TEST_OUT / "synthetic_character.png"
        image.save(str(synth_path))
        print(f"      Saved synthetic character -> {synth_path}")

    # ── Step 2: process through pipeline ──────────────────────────
    print("[2/7] Processing image through pipeline ...")
    t0 = time.time()

    from engine.character_pipeline import CharacterPipeline
    pl = CharacterPipeline()
    session = pl.process_image(image, sprite_width=200, sprite_height=300)

    print(f"      character_id : {session.character_id}")
    print(f"      animations   : {list(session.animations.keys())}")
    lm = session.landmarks
    vis = sum(1 for v in vars(lm).values() if isinstance(v, tuple))
    print(f"      landmarks    : {vis} detected")
    print(f"      time         : {time.time() - t0:.2f}s")

    # ── Step 3: apply effects (if any) ────────────────────────────
    if effects:
        print(f"[3/7] Applying effects: {effects}")
        from engine.effects.effect_engine import EffectConfig
        for eff in effects:
            pl.apply_effect(session.character_id, EffectConfig(name=eff, intensity=1.0))
    else:
        print("[3/7] No effects specified (use --effects aura fire etc.)")

    cid = session.character_id

    # ── Step 4: export skeleton overlay ───────────────────────────
    print("[4/7] Saving skeleton overlay ...")
    from engine.detection.body_detector import body_detector
    skel_img  = body_detector.draw_skeleton(session.clean_image, session.landmarks)
    skel_path = TEST_OUT / f"{cid}_skeleton.png"
    skel_img.save(str(skel_path))
    print(f"      -> {skel_path}")

    # ── Step 5: export GIFs for every animation ────────────────────
    print("[5/7] Exporting animated GIF pairs ...")
    from engine.export.export_system import ExportSystem
    exporter  = ExportSystem()
    gif_paths = {}

    for anim_name, frames in session.animations.items():
        result = exporter.export_gif(frames, anim_name, cid, output_dir=TEST_OUT)
        skeleton_frames = [
            body_detector.draw_skeleton(frame, session.landmarks, simplified=True)
            for frame in frames
        ]
        skeleton_result = exporter.export_gif(
            skeleton_frames,
            f"{anim_name}_skeleton",
            cid,
            output_dir=TEST_OUT,
        )
        gif_paths[anim_name] = {
            "plain": result.file_path,
            "skeleton": skeleton_result.file_path,
        }
        fc = len(frames)
        print(
            f"      {anim_name:12s} -> {result.file_path.name}, "
            f"{skeleton_result.file_path.name}  ({fc} frames)"
        )

    # ── Step 6: export spritesheet + metadata ─────────────────────
    print("[6/7] Exporting spritesheet and metadata ...")
    sheet_result = exporter.export_spritesheet(
        session.animations, cid, frames_per_row=9, output_dir=TEST_OUT
    )
    meta_result  = exporter.export_metadata_json(
        cid, session.landmarks, session.animations,
        {"effects": session.active_effects},
        output_dir=TEST_OUT,
    )
    print(f"      spritesheet  -> {sheet_result.file_path.name}")
    print(f"      metadata     -> {meta_result.file_path.name}")

    # ── Step 7: build HTML preview ────────────────────────────────
    print("[7/7] Building HTML preview page ...")
    preview_path = build_preview_html(
        cid, gif_paths, meta_result.metadata,
        sheet_result.file_path, skel_path
    )
    print(f"      -> {preview_path}\n")

    # ── Summary ───────────────────────────────────────────────────
    total = time.time() - t0
    print("==========================================")
    print(f"  DONE in {total:.2f}s")
    print(f"  Outputs -> {TEST_OUT}")
    print("==========================================\n")
    print("Files generated:")
    for f in sorted(TEST_OUT.iterdir()):
        size = f.stat().st_size
        print(f"  {f.name:<45} {size // 1024:>5} KB")

    if open_browser:
        print(f"\nOpening preview in browser ...")
        webbrowser.open(preview_path.as_uri())

    return preview_path


# ══════════════════════════════════════════════════════════════════
# CLI
# ══════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Character Engine - Direct Test")
    parser.add_argument("--image",   type=str, default=None,
                        help="Path to PNG character image (optional — synthetic generated if omitted)")
    parser.add_argument("--effects", type=str, nargs="*", default=[],
                        choices=["aura","fire","ice","electric","dark","holy","ghost","blood","smoke"],
                        help="Effects to apply (e.g. --effects aura fire)")
    parser.add_argument("--no-preview", dest="preview", action="store_false",
                        help="Skip opening browser preview")
    parser.set_defaults(preview=True)
    args = parser.parse_args()

    run_test(
        image_path=args.image,
        effects=args.effects or [],
        open_browser=args.preview,
    )
