"""Runtime checks for heavy pose-guided image animation backends.

The main engine must stay lightweight and bootable on normal laptops. Heavy
diffusion pose animation models are installed into a separate worker/runtime.
"""

from __future__ import annotations

import importlib.util
import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List, Optional


AI_MODELS_DIR = Path(__file__).resolve().parents[2] / "ai_models"


@dataclass
class GpuInfo:
    available: bool
    vendor: str
    name: Optional[str] = None
    cuda_version: Optional[str] = None
    reason: Optional[str] = None


@dataclass
class AiRuntimeStatus:
    enabled: bool
    ready: bool
    recommended_backend: str
    python_version: str
    platform: str
    gpu: GpuInfo
    installed_packages: Dict[str, bool]
    installed_models: Dict[str, bool]
    blockers: List[str]
    next_steps: List[str]

    def to_dict(self) -> dict:
        data = asdict(self)
        return data


def _run_command(args: List[str]) -> Optional[str]:
    try:
        result = subprocess.run(
            args,
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except Exception:
        return None
    if result.returncode != 0:
        return None
    return (result.stdout or result.stderr).strip()


def detect_gpu() -> GpuInfo:
    if shutil.which("nvidia-smi"):
        output = _run_command(
            [
                "nvidia-smi",
                "--query-gpu=name,driver_version,cuda_version",
                "--format=csv,noheader",
            ]
        )
        if output:
            first = output.splitlines()[0]
            parts = [part.strip() for part in first.split(",")]
            return GpuInfo(
                available=True,
                vendor="NVIDIA",
                name=parts[0] if parts else "NVIDIA GPU",
                cuda_version=parts[2] if len(parts) > 2 else None,
            )
        return GpuInfo(available=True, vendor="NVIDIA", name="NVIDIA GPU")

    return GpuInfo(
        available=False,
        vendor="none",
        reason="No NVIDIA CUDA GPU detected. Heavy pose-guided diffusion animation needs CUDA or a cloud GPU worker.",
    )


def _has_module(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def get_ai_runtime_status() -> AiRuntimeStatus:
    gpu = detect_gpu()
    installed_packages = {
        "torch": _has_module("torch"),
        "diffusers": _has_module("diffusers"),
        "transformers": _has_module("transformers"),
        "accelerate": _has_module("accelerate"),
        "mmcv": _has_module("mmcv"),
        "mmpose": _has_module("mmpose"),
    }
    installed_models = {
        "magic_animate": (AI_MODELS_DIR / "magic-animate").exists(),
        "musepose": (AI_MODELS_DIR / "MusePose").exists(),
    }

    blockers: List[str] = []
    if not gpu.available:
        blockers.append("Local CUDA GPU is not available.")
    if sys.version_info >= (3, 13):
        blockers.append(
            "Current Python is too new for most pose-guided diffusion stacks. Use a separate Python 3.10 or 3.11 worker."
        )
    if not any(installed_models.values()):
        blockers.append("No external pose-guided animation model is installed in character-engine/ai_models.")
    if not installed_packages["torch"]:
        blockers.append("PyTorch is not installed in this backend environment.")

    ready = gpu.available and not blockers
    next_steps = []
    if not gpu.available:
        next_steps.append("Run the AI worker on a CUDA machine or cloud GPU, then call it from this backend.")
    if sys.version_info >= (3, 13):
        next_steps.append("Create a separate .venv-ai with Python 3.10 or 3.11.")
    next_steps.append("Use tools/install_pose_ai.ps1 on the GPU machine to install MusePose or MagicAnimate.")

    return AiRuntimeStatus(
        enabled=True,
        ready=ready,
        recommended_backend="musepose",
        python_version=platform.python_version(),
        platform=platform.platform(),
        gpu=gpu,
        installed_packages=installed_packages,
        installed_models=installed_models,
        blockers=blockers,
        next_steps=next_steps,
    )

