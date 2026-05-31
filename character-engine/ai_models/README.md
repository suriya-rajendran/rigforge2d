# Pose-Guided AI Animation Worker

This folder is reserved for heavy pose-guided image animation models such as
MusePose or MagicAnimate.

The normal FastAPI backend stays lightweight. Diffusion-based pose animation
should run in a separate worker environment because it needs CUDA, PyTorch, and
large model weights.

## Recommended Path

1. Use a machine with an NVIDIA CUDA GPU.
2. Use Python 3.10 or 3.11 for a separate worker venv.
3. Run:

```powershell
cd "C:\website\image to 2d character\character-engine"
.\tools\install_pose_ai.ps1 -Provider musepose -Python C:\Python311\python.exe
```

4. Download the model weights required by the chosen project.
5. Connect the worker to `POST /api/ai-animation/generate`.

## Why This Is Separate

Your current backend venv uses Python 3.14 and runs on an Intel Iris Xe GPU.
That is fine for FastAPI, OpenCV, MediaPipe, and sprite export, but not for
heavy diffusion pose animation. Keeping the AI worker isolated prevents the
current studio from breaking while we add real pose-guided generation.
