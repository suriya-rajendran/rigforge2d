"""Loads normalized animation preset JSON files."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

from engine.core.models import EngineError


PRESET_ROOT = Path(__file__).resolve().parents[1] / "presets"


class AnimationPresetLoader:
    def load(self, skeleton_type: str, name: str) -> Mapping[str, Any]:
        path = PRESET_ROOT / skeleton_type / f"{name}.json"
        if not path.exists():
            raise EngineError(f"Missing animation preset: {path}")
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise EngineError(f"Invalid animation preset {path}: {exc}") from exc
        if not isinstance(payload, dict):
            raise EngineError(f"Animation preset must be an object: {path}")
        return payload
