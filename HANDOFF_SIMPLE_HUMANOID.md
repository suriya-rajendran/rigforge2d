# CharacterForge Simple Humanoid Handoff

Date: 2026-05-27

Goal: make the engine work reliably with a simple faceless humanoid first. After that, move back to complex fantasy characters.

## What Happened So Far

- The complex fantasy character is too hard for the current engine because armor, cape, hair, boots, and separated pixels confuse splitting, skeleton detection, and puppet movement.
- We decided to use a simple faceless humanoid as the engine test character first.
- Old generated test assets were cleaned from `character-engine/test_output` to keep the next pass focused. The cleanup removed old GIFs, preview HTML files, screenshots, debug folders, and intermediate verification folders.
- A second cleanup removed project-side Python `__pycache__` folders and the malformed `character-engine/{engine` folder. Root dev logs were cleared because the running backend/frontend processes still hold those files.
- The old root `test/` folder with three `mixboard-image` PNGs was removed. The current test source is now only the generated simple humanoid sheet.
- A deterministic test sheet generator was added:
  - `character-engine/tools/generate_simple_humanoid_sheet.py`
- It writes the active dev test sheet here:
  - `character-engine/test_output/generated_pose_sheet.png`
- The previous fantasy test sheet was backed up here:
  - `character-engine/test_output/generated_pose_sheet_fantasy_backup.png`
- Backend test pose auto-split now prefers `generated_pose_sheet.png`.
- Backend split cache version was bumped:
  - `character-engine/api/routes/character.py`
  - `TEST_SPLIT_VERSION = "pose-grid-v4"`
- The simple humanoid split output is here:
  - `character-engine/test_output/sheet_1_split_auto/front.png`
  - `character-engine/test_output/sheet_1_split_auto/side.png`
  - `character-engine/test_output/sheet_1_split_auto/back.png`
  - `character-engine/test_output/sheet_1_split_auto/attack.png`
  - `character-engine/test_output/sheet_1_split_auto/jump.png`
  - `character-engine/test_output/sheet_1_split_auto/hurt.png`
  - `character-engine/test_output/sheet_1_split_auto/death.png`
- The only files intentionally left in `character-engine/test_output` are:
  - `generated_pose_sheet.png`
  - `generated_pose_sheet_fantasy_backup.png`
  - `sheet_1_split_auto/`
  - `5093c280_metadata.json` because it was open in the IDE
- Not removed:
  - Python virtual environments: `character-engine/.venv` and `character-engine/venv`
  - Frontend dependencies: `characterforge-web/node_modules`
  - Next.js cache: `characterforge-web/.next`, because the frontend dev server was running on port `3001`
  - Root dev log files may still exist while the running backend/frontend processes keep writing to them
- First issue found and fixed:
  - The head was being removed because it was a separate alpha island.
  - The generator now connects the head to the neck, so the cropper keeps the full humanoid.

## Current Important Engine State

- Walk and run are routed to the side-pose puppet system:
  - `character-engine/engine/character_pipeline.py`
  - `PUPPET_ANIMATIONS = {"walk", "run"}`
- Dash, attack, jump, hurt, and death currently use pose-keyframe timing instead of true puppet deformation.
- The UI can display the animation method through `animation_methods`.
- The `parts_reference.png` slot is currently blank for the simple humanoid sheet. That is okay for now because the active walk/run path uses the side pose, not `parts_reference`.

## What To Do Next

1. Regenerate the simple humanoid sheet if needed:

```powershell
cd "C:\website\image to 2d character\character-engine"
.\.venv\Scripts\python.exe tools\generate_simple_humanoid_sheet.py
```

2. Force split and confirm all seven poses are full-body:

```powershell
cd "C:\website\image to 2d character\character-engine"
@'
from api.routes.character import _ensure_test_sheet_split, TEST_POSE_PATHS
from PIL import Image
_ensure_test_sheet_split()
for pose, path in TEST_POSE_PATHS.items():
    im = Image.open(path).convert("RGBA")
    print(pose, im.size, im.getbbox(), path)
'@ | .\.venv\Scripts\python.exe -
```

3. Process the simple humanoid poses in backend and generate verification sheets:

```powershell
cd "C:\website\image to 2d character\character-engine"
@'
from pathlib import Path
from PIL import Image
from api.routes.character import _ensure_test_sheet_split, TEST_POSE_PATHS
from engine.character_pipeline import pipeline

_ensure_test_sheet_split()
pose_images = {
    pose: Image.open(path)
    for pose, path in TEST_POSE_PATHS.items()
    if path.exists()
}

session = pipeline.process_pose_images(pose_images, 200, 300)
out_dir = Path("test_output") / "verify_simple_humanoid"
out_dir.mkdir(parents=True, exist_ok=True)

for anim in ["idle", "walk", "run", "jump", "attack_1", "hurt", "death"]:
    frames = session.animations.get(anim, [])
    if not frames:
        continue
    sheet = Image.new("RGBA", (200 * len(frames), 300), (255, 255, 255, 255))
    for i, frame in enumerate(frames):
        sheet.alpha_composite(frame.convert("RGBA"), (i * 200, 0))
    sheet.save(out_dir / f"{anim}_sheet.png")

print(session.animation_methods)
print(out_dir.resolve())
'@ | .\.venv\Scripts\python.exe -
```

4. Inspect these images:

- `character-engine/test_output/verify_simple_humanoid/idle_sheet.png`
- `character-engine/test_output/verify_simple_humanoid/walk_sheet.png`
- `character-engine/test_output/verify_simple_humanoid/run_sheet.png`
- `character-engine/test_output/verify_simple_humanoid/jump_sheet.png`

5. Fix only the simple humanoid output first:

- No missing head.
- No missing feet.
- Walk must show alternating legs, not whole-body shaking.
- Run should be a faster/stronger version of walk.
- Jump should keep the body complete while moving up/down.

6. After simple humanoid is acceptable, return to the fantasy character and apply the same engine rules with more robust layer splitting.

## Local Test URLs

Frontend:

```text
http://localhost:3001/studio
```

Backend:

```text
http://localhost:8000
```

If servers are not running:

```powershell
cd "C:\website\image to 2d character\character-engine"
.\.venv\Scripts\python.exe -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

```powershell
cd "C:\website\image to 2d character\characterforge-web"
npx next dev -p 3001
```
