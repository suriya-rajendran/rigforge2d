# Character Animation Engine

Upload any 2D character image → Get animated sprite sheets ready for Godot / Unity

## Phase 1 Features
- Background removal
- Body detection (MediaPipe)
- Auto animation generation (idle, walk, run, jump, attack, dash)
- Weapon attachment
- Sprite sheet export
- Godot-ready JSON metadata

## Stack
- Python 3.11
- FastAPI
- MediaPipe
- OpenCV
- Pillow
- NumPy
- Next.js (frontend)

## Run
```bash
pip install -r requirements.txt
uvicorn api.main:app --reload --port 8000
```
