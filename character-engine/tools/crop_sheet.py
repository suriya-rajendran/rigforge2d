"""
Character Sheet Cropper
Automatically detects and crops the hero-pose section from a 3-zone character sheet.

How it works:
  Scans the image top-to-bottom looking for the large empty green zone.
  The character section starts just after that empty zone ends.

Usage:
    .venv\\Scripts\\python.exe tools\\crop_sheet.py "path\\to\\sheet.png"
    .venv\\Scripts\\python.exe tools\\crop_sheet.py "path\\to\\sheet.png" --run-engine
    .venv\\Scripts\\python.exe tools\\crop_sheet.py "path\\to\\sheet.png" --run-engine --effects aura
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np
from PIL import Image


# ── green background detection ────────────────────────────────────

def is_green_row(row_pixels: np.ndarray, threshold: float = 0.72) -> bool:
    """Returns True if >threshold fraction of the row is green-ish background."""
    r, g, b = row_pixels[:, 0], row_pixels[:, 1], row_pixels[:, 2]
    # green background: g > r and g > b
    green_mask = (g.astype(int) - r.astype(int) > 20) & \
                 (g.astype(int) - b.astype(int) > 20) & \
                 (g > 80)
    return green_mask.mean() > threshold


def find_character_zone(image: Image.Image) -> tuple[int, int] | None:
    """
    Returns (top_y, bottom_y) of the hero-pose character zone.

    Algorithm:
      1. Search for the empty green band only within the MIDDLE portion of the
         image (15% – 70% height). This avoids mistaking a character's green
         hood/cloak — which is the same colour as the background — for the
         empty zone, since those rows appear near the BOTTOM of the image.
      2. Character zone starts right after that empty band ends.
      3. A generous upward padding (60 px) is added so tall hoods are included.
    """
    arr = np.array(image.convert("RGB"))
    h, w = arr.shape[:2]

    row_is_green = np.array([is_green_row(arr[y]) for y in range(h)])

    # ── constrain search to the central vertical band ─────────────
    search_top    = int(h * 0.15)
    search_bottom = int(h * 0.70)
    min_run       = max(25, int(h * 0.03))

    # Collect ALL qualifying green runs in the search band
    all_runs   = []
    run_start  = None

    for y in range(search_top, search_bottom):
        if row_is_green[y]:
            if run_start is None:
                run_start = y
        else:
            if run_start is not None:
                run_len = y - run_start
                if run_len >= min_run:
                    all_runs.append((run_start, y))
                run_start = None

    if run_start is not None:
        run_len = search_bottom - run_start
        if run_len >= min_run:
            all_runs.append((run_start, search_bottom))

    # The empty middle zone is the LAST long green run before the hero pose.
    # (Reference views come first, then empty zone, then hero pose.)
    if all_runs:
        empty_start, empty_end = all_runs[-1]
    else:
        empty_start = empty_end = None

    if empty_start is None:
        # No sheet separator found — caller should use the whole image
        print("  [info] No sheet separator detected — treating as single-character image")
        return None

    # Sanity check: cropped zone must be at least 20% of image height
    padding  = max(60, int(h * 0.06))
    char_top = max(0, empty_end - padding)
    char_bottom = h
    if (char_bottom - char_top) < h * 0.20:
        print("  [warn] Detected zone too small — treating as single-character image")
        return None

    print(f"  Empty zone: y={empty_start}–{empty_end}  ({empty_end - empty_start}px)")
    print(f"  Character zone: y={char_top}–{char_bottom}  (padding={padding}px)")

    return char_top, char_bottom


# ── main ──────────────────────────────────────────────────────────

def crop_and_save(sheet_path: str, run_engine: bool, effects: list) -> Path:
    sheet_path = Path(sheet_path)
    if not sheet_path.exists():
        print(f"[ERROR] File not found: {sheet_path}")
        sys.exit(1)

    print(f"\nLoading sheet: {sheet_path.name}")
    image = Image.open(sheet_path)
    w, h  = image.size
    print(f"  Size: {w} x {h}")

    print("Detecting character zone ...")
    zone = find_character_zone(image)
    if zone is None:
        print("  No sheet separator found — cropping bottom 55% as fallback")
        top_y, bot_y = int(h * 0.45), h
    else:
        top_y, bot_y = zone
    print(f"  Character zone: y={top_y} to y={bot_y}  ({bot_y - top_y}px tall)")

    # Crop
    cropped = image.crop((0, top_y, w, bot_y))

    # Save next to original
    out_path = sheet_path.parent / (sheet_path.stem + "_character.png")
    cropped.save(str(out_path))
    print(f"  Saved crop -> {out_path}")

    # Optionally copy to test assets
    assets_dir = ROOT / "assets" / "test_characters"
    assets_dir.mkdir(parents=True, exist_ok=True)
    asset_path = assets_dir / (sheet_path.stem + "_character.png")
    cropped.save(str(asset_path))
    print(f"  Saved copy -> {asset_path}")

    if run_engine:
        print("\nRunning character engine ...")
        from test_engine import run_test
        run_test(str(asset_path), effects=effects, open_browser=True)

    return out_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Crop character sheet -> hero pose")
    parser.add_argument("sheet",      help="Path to the character sheet PNG")
    parser.add_argument("--run-engine", action="store_true",
                        help="Run the engine on the cropped character")
    parser.add_argument("--effects",  nargs="*", default=[],
                        choices=["aura","fire","ice","electric","dark","holy","ghost","blood","smoke"],
                        help="Effects to apply")
    args = parser.parse_args()

    crop_and_save(args.sheet, args.run_engine, args.effects or [])
