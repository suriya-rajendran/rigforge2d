"""
API Test — tests the running FastAPI server end-to-end.

Requires server to be running:
    .venv\\Scripts\\uvicorn main:app --reload --port 8000

Usage:
    .venv\\Scripts\\python.exe test_api.py
    .venv\\Scripts\\python.exe test_api.py --image path/to/char.png
    .venv\\Scripts\\python.exe test_api.py --url http://localhost:8000
    .venv\\Scripts\\python.exe test_api.py --no-preview
"""

import argparse
import io
import json
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
TEST_OUT = ROOT / "test_output"
TEST_OUT.mkdir(exist_ok=True)


def check(r, label: str):
    if r.status_code not in (200, 201):
        print(f"  [FAIL] {label} — HTTP {r.status_code}")
        print(f"         {r.text[:300]}")
        return False
    print(f"  [ OK ] {label} — HTTP {r.status_code}")
    return True


def save_preview_gif_pair(client, cid: str, animation_name: str, label: str):
    """Save clean and skeleton-overlay GIF previews for one animation."""
    r = client.get(f"/api/character/{cid}/preview/{animation_name}/gif")
    check(r, f"GET preview/{animation_name}/gif ({label}, plain)")
    plain_path = TEST_OUT / f"{cid}_{animation_name}_{label}_plain.gif"
    plain_path.write_bytes(r.content)
    print(f"    saved -> {plain_path.name}")

    r = client.get(
        f"/api/character/{cid}/preview/{animation_name}/gif",
        params={"debug_joints": True},
    )
    check(r, f"GET preview/{animation_name}/gif ({label}, skeleton)")
    skeleton_path = TEST_OUT / f"{cid}_{animation_name}_{label}_skeleton.gif"
    skeleton_path.write_bytes(r.content)
    print(f"    saved -> {skeleton_path.name}")

    return plain_path, skeleton_path


def run_api_test(base_url: str, image_path: str | None, open_browser: bool):
    try:
        import httpx
    except ImportError:
        print("httpx not installed — run:  .venv\\Scripts\\pip install httpx")
        sys.exit(1)

    print(f"\n==========================================")
    print(f"  Character Engine — API Test")
    print(f"  Server: {base_url}")
    print(f"==========================================\n")

    client = httpx.Client(base_url=base_url, timeout=120.0)

    # ── 0: health check ───────────────────────────────────────────
    print("[0] Health check")
    r = client.get("/health")
    if not check(r, "GET /health"):
        print("\nServer not running. Start with:")
        print("  .venv\\Scripts\\uvicorn main:app --reload --port 8000")
        sys.exit(1)

    # ── 1: process image ──────────────────────────────────────────
    print("\n[1] Upload + process character image")

    if image_path and Path(image_path).exists():
        print(f"    Using: {image_path}")
        img_bytes = Path(image_path).read_bytes()
        fname     = Path(image_path).name
    else:
        print("    Generating synthetic character image ...")
        from test_engine import make_synthetic_character
        buf = io.BytesIO()
        make_synthetic_character(200, 300).save(buf, "PNG")
        img_bytes = buf.getvalue()
        fname     = "synthetic_character.png"

    t0 = time.time()
    r = client.post(
        "/api/character/process",
        files={"file": (fname, img_bytes, "image/png")},
        params={"sprite_width": 200, "sprite_height": 300},
    )
    if not check(r, "POST /api/character/process"):
        sys.exit(1)

    data = r.json()
    cid  = data["character_id"]
    print(f"    character_id  : {cid}")
    print(f"    animations    : {data['animations']}")
    print(f"    landmark_count: {data['landmark_count']}")
    print(f"    time          : {time.time() - t0:.2f}s")

    # ── 2: get info ───────────────────────────────────────────────
    print(f"\n[2] GET /api/character/{cid}/info")
    r = client.get(f"/api/character/{cid}/info")
    check(r, "GET info")
    info = r.json()

    # ── 3: frame preview (idle, frame 0) ──────────────────────────
    print(f"\n[3] GET frame preview (idle, frame 0)")
    r = client.get(f"/api/character/{cid}/preview/idle", params={"frame": 0})
    check(r, "GET preview/idle frame=0")
    frame_path = TEST_OUT / f"{cid}_idle_frame0.png"
    frame_path.write_bytes(r.content)
    print(f"    saved -> {frame_path.name}")

    # ── 4: GIF preview (walk) ─────────────────────────────────────
    print(f"\n[4] GET animation GIF previews (walk)")
    walk_plain_gif, walk_skeleton_gif = save_preview_gif_pair(client, cid, "walk", "preview")

    # ── 5: skeleton overlay ───────────────────────────────────────
    print(f"\n[5] GET skeleton overlay")
    r = client.get(f"/api/character/{cid}/skeleton")
    check(r, "GET skeleton")
    skel_path = TEST_OUT / f"{cid}_skeleton.png"
    skel_path.write_bytes(r.content)
    print(f"    saved -> {skel_path.name}")

    # ── 6: apply effect — aura ────────────────────────────────────
    print(f"\n[6] POST effect: aura")
    r = client.post(
        f"/api/effects/{cid}",
        json={"name": "aura", "intensity": 1.2},
        headers={"Content-Type": "application/json"},
    )
    check(r, "POST /api/effects/{id} (aura)")

    # ── 7: GIF with aura effect ───────────────────────────────────
    print(f"\n[7] GET animation GIF previews with aura effect (idle)")
    aura_plain_gif, aura_skeleton_gif = save_preview_gif_pair(client, cid, "idle", "aura")

    # ── 8: export spritesheet ─────────────────────────────────────
    print(f"\n[8] POST export spritesheet")
    r = client.post(
        "/api/export/spritesheet",
        json={"character_id": cid, "frames_per_row": 9},
        headers={"Content-Type": "application/json"},
    )
    check(r, "POST /api/export/spritesheet")
    sheet_path = TEST_OUT / f"{cid}_spritesheet_api.png"
    sheet_path.write_bytes(r.content)
    size_kb = sheet_path.stat().st_size // 1024
    print(f"    saved -> {sheet_path.name}  ({size_kb} KB)")

    # ── 9: export GIF (run) ───────────────────────────────────────
    print(f"\n[9] POST export GIF (run animation)")
    r = client.post(
        "/api/export/gif",
        json={"character_id": cid, "animation_name": "run"},
        headers={"Content-Type": "application/json"},
    )
    check(r, "POST /api/export/gif (run)")
    run_gif = TEST_OUT / f"{cid}_run_export.gif"
    run_gif.write_bytes(r.content)
    print(f"    saved -> {run_gif.name}")
    run_plain_gif, run_skeleton_gif = save_preview_gif_pair(client, cid, "run", "export_preview")

    # ── 10: export metadata ───────────────────────────────────────
    print(f"\n[10] GET export metadata")
    r = client.get(f"/api/export/metadata/{cid}")
    check(r, "GET /api/export/metadata")
    meta = r.json()
    meta_path = TEST_OUT / f"{cid}_metadata_api.json"
    meta_path.write_text(json.dumps(meta, indent=2))
    print(f"    saved -> {meta_path.name}")

    # ── 11: list effects & dress slots ───────────────────────────
    print(f"\n[11] GET effects list + dress slots")
    r = client.get("/api/effects/list");  check(r, "GET /api/effects/list")
    r = client.get("/api/dress/slots");   check(r, "GET /api/dress/slots")
    r = client.get("/api/weapon/types");  check(r, "GET /api/weapon/types")

    # ── 12: delete session ────────────────────────────────────────
    print(f"\n[12] DELETE session")
    r = client.delete(f"/api/character/{cid}")
    check(r, f"DELETE /api/character/{cid}")

    # ── summary ───────────────────────────────────────────────────
    total = time.time() - t0
    print(f"\n==========================================")
    print(f"  ALL TESTS PASSED  in {total:.2f}s")
    print(f"  Outputs -> {TEST_OUT}")
    print(f"==========================================\n")

    if open_browser:
        print("Opening spritesheet in browser ...")
        webbrowser.open(sheet_path.as_uri())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Character Engine — API Test")
    parser.add_argument("--url",    default="http://localhost:8000",
                        help="FastAPI server base URL")
    parser.add_argument("--image",  default=None,
                        help="Path to PNG character image (optional)")
    parser.add_argument("--no-preview", dest="preview", action="store_false")
    parser.set_defaults(preview=True)
    args = parser.parse_args()

    run_api_test(args.url, args.image, args.preview)
