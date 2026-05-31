# Phase 1 Backend Engine

This is the production-oriented backend-only path.

It does not use the frontend, API server, database, auth, marketplace, or AI.

## Input

```text
input/
  character_001/
    views/
      front.png
      back.png
      left.png
      right.png
      front_left.png
      front_right.png
      back_left.png
      back_right.png
    config.json
```

Phase 1 supports partial input. The generated sample uses:

```text
input/character_001/views/front.png
input/character_001/views/left.png
```

## Output

```text
output/
  character_001/
    directions/
      front/
        frames/
        spritesheets/
        gif/
        metadata/
      left/
        frames/
        spritesheets/
        gif/
        metadata/
    metadata/
      character.json
      available_directions.json
      skipped_directions.json
    character_001_export.zip
```

## Create Sample Input

```powershell
cd "C:\website\image to 2d character\character-engine"
.\.venv\Scripts\python.exe tools\create_phase1_sample.py
```

## Generate Config From Images

```powershell
.\.venv\Scripts\python.exe generate_config.py --input input\character_001 --output input\character_001\config.json --debug
```

Use `--force` to overwrite an existing config:

```powershell
.\.venv\Scripts\python.exe generate_config.py --input input\character_001 --output input\character_001\config.json --debug --force
```

Debug previews are written to:

```text
output/character_001/debug/
```

## Run Build

```powershell
.\.venv\Scripts\python.exe run_phase1.py --input input\character_001 --output output
```

If `config.json` is missing, `run_phase1.py` automatically generates an approximate config first.

## Run Tests

```powershell
.\.venv\Scripts\python.exe test_phase1_engine.py
```

## Current Phase 1 Scope

Built:

- Folder reader
- Image validator
- Config validator
- 8-direction internal model
- Partial direction input
- Direction availability/skipped metadata
- Human skeleton metadata
- Limited config-based corrections
- Config-based part extraction
- Pivot metadata
- Anchor/bone metadata
- Idle animation
- Walk animation
- Run animation
- PNG sequence export
- Sprite sheet export
- GIF preview export
- Metadata JSON export
- ZIP export

Not built in Phase 1:

- Frontend
- Upload API
- Database
- Auth
- Marketplace
- AI extraction
- Unlimited skeleton editing
- Animal or creature skeletons

## Rule

Walk and run use provided side-like directions:

- left
- right
- front_left
- front_right
- back_left
- back_right

Front/back currently generate idle only.

The engine does not create side-view walk by cutting or warping the front pose.
