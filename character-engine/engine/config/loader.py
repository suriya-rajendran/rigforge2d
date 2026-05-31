"""Config loading and validation for folder-based Phase 1 builds."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from engine.core.models import ALL_DIRECTIONS, CharacterConfig, EngineError, ManualCorrection, MotionTuning, OutputConfig, Region, ViewName


ALLOWED_CORRECTION_KEYS = {"x", "y", "rotationOffset", "scaleOffset", "pivotX", "pivotY"}


class ConfigLoader:
    """Reads and validates config.json into typed engine models."""

    def load(self, path: Path) -> CharacterConfig:
        if not path.exists():
            raise EngineError(f"Missing config.json: {path}")
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise EngineError(f"Invalid config.json: {exc}") from exc
        if not isinstance(payload, dict):
            raise EngineError("config.json must contain a JSON object")
        return self._parse(payload)

    def _parse(self, payload: Dict[str, Any]) -> CharacterConfig:
        character_id = self._required_str(payload, "characterId")
        skeleton_type = self._required_str(payload, "skeletonType")
        if skeleton_type != "human":
            raise EngineError("Phase 1 supports only skeletonType='human'")
        view_mode = self._required_str(payload, "viewMode")
        if view_mode not in ALL_DIRECTIONS:
            raise EngineError(f"viewMode must be one of: {', '.join(ALL_DIRECTIONS)}")

        output = self._parse_output(payload.get("output", {}))
        part_regions = self._parse_part_regions(payload.get("partRegions"))
        manual = self._parse_manual_corrections(payload.get("manualCorrections", {}))
        motion_profile = self._parse_motion_profile(payload.get("motionProfile", {}))
        return CharacterConfig(
            character_id=character_id,
            skeleton_type="human",
            view_mode=view_mode,  # type: ignore[arg-type]
            output=output,
            part_regions=part_regions,
            manual_corrections=manual,
            motion_profile=motion_profile,
        )

    def _parse_output(self, payload: Any) -> OutputConfig:
        if payload is None:
            payload = {}
        if not isinstance(payload, dict):
            raise EngineError("output must be an object")
        frame_width = self._int(payload, "frameWidth", 512, minimum=64, maximum=4096)
        frame_height = self._int(payload, "frameHeight", 512, minimum=64, maximum=4096)
        fps = self._int(payload, "fps", 12, minimum=1, maximum=60)
        scale = self._float(payload, "scale", 1.0, minimum=0.05, maximum=8.0)
        gif_preview = bool(payload.get("gifPreview", True))
        return OutputConfig(frame_width, frame_height, fps, scale, gif_preview)

    def _parse_part_regions(self, payload: Any) -> Dict[ViewName, Dict[str, Region]]:
        if not isinstance(payload, dict):
            raise EngineError("partRegions must be an object")
        result: Dict[ViewName, Dict[str, Region]] = {}
        for view in ALL_DIRECTIONS:
            view_payload = payload.get(view, {})
            if view_payload is None:
                view_payload = {}
            if not isinstance(view_payload, dict):
                raise EngineError(f"partRegions.{view} must be an object")
            result[view] = {
                part_id: self._parse_region(f"partRegions.{view}.{part_id}", region_payload)
                for part_id, region_payload in view_payload.items()
            }
        return result

    def _parse_region(self, label: str, payload: Any) -> Region:
        if not isinstance(payload, dict):
            raise EngineError(f"{label} must be an object")
        x = self._int(payload, "x", None, minimum=0)
        y = self._int(payload, "y", None, minimum=0)
        w = self._int(payload, "w", None, minimum=1)
        h = self._int(payload, "h", None, minimum=1)
        return Region(x, y, w, h)

    def _parse_manual_corrections(self, payload: Any) -> Dict[ViewName, Dict[str, ManualCorrection]]:
        if payload is None:
            payload = {}
        if not isinstance(payload, dict):
            raise EngineError("manualCorrections must be an object")
        result: Dict[ViewName, Dict[str, ManualCorrection]] = {view: {} for view in ALL_DIRECTIONS}
        for view in ALL_DIRECTIONS:
            view_payload = payload.get(view, {})
            if view_payload is None:
                continue
            if not isinstance(view_payload, dict):
                raise EngineError(f"manualCorrections.{view} must be an object")
            for target, correction_payload in view_payload.items():
                result[view][target] = self._parse_correction(f"manualCorrections.{view}.{target}", correction_payload)
        return result

    def _parse_motion_profile(self, payload: Any) -> Dict[str, MotionTuning]:
        if payload is None:
            return {}
        if not isinstance(payload, dict):
            raise EngineError("motionProfile must be an object")
        result: Dict[str, MotionTuning] = {}
        for animation_name, tuning_payload in payload.items():
            if not isinstance(animation_name, str):
                raise EngineError("motionProfile animation keys must be strings")
            if not isinstance(tuning_payload, dict):
                raise EngineError(f"motionProfile.{animation_name} must be an object")
            result[animation_name] = MotionTuning(
                stride_scale=self._float(tuning_payload, "strideScale", 1.0, minimum=0.1, maximum=3.0),
                leg_swing_scale=self._float(tuning_payload, "legSwingScale", 1.0, minimum=0.1, maximum=3.0),
                arm_swing_scale=self._float(tuning_payload, "armSwingScale", 1.0, minimum=0.1, maximum=3.0),
                pelvis_bob_scale=self._float(tuning_payload, "pelvisBobScale", 1.0, minimum=0.0, maximum=3.0),
                foot_rotation_scale=self._float(tuning_payload, "footRotationScale", 1.0, minimum=0.0, maximum=3.0),
            )
        return result

    def _parse_correction(self, label: str, payload: Any) -> ManualCorrection:
        if not isinstance(payload, dict):
            raise EngineError(f"{label} must be an object")
        unknown = set(payload) - ALLOWED_CORRECTION_KEYS
        if unknown:
            raise EngineError(f"{label} has unsupported fields: {', '.join(sorted(unknown))}")
        return ManualCorrection(
            x=self._float(payload, "x", 0.0, minimum=-512, maximum=512),
            y=self._float(payload, "y", 0.0, minimum=-512, maximum=512),
            rotation_offset=self._float(payload, "rotationOffset", 0.0, minimum=-180, maximum=180),
            scale_offset=self._float(payload, "scaleOffset", 1.0, minimum=0.1, maximum=5.0),
            pivot_x=self._float(payload, "pivotX", 0.0, minimum=-512, maximum=512),
            pivot_y=self._float(payload, "pivotY", 0.0, minimum=-512, maximum=512),
        )

    def _required_str(self, payload: Dict[str, Any], key: str) -> str:
        value = payload.get(key)
        if not isinstance(value, str) or not value.strip():
            raise EngineError(f"{key} is required")
        return value.strip()

    def _int(
        self,
        payload: Dict[str, Any],
        key: str,
        default: int | None,
        *,
        minimum: int,
        maximum: int | None = None,
    ) -> int:
        value = payload.get(key, default)
        if not isinstance(value, int) or isinstance(value, bool):
            raise EngineError(f"{key} must be an integer")
        if value < minimum:
            raise EngineError(f"{key} must be >= {minimum}")
        if maximum is not None and value > maximum:
            raise EngineError(f"{key} must be <= {maximum}")
        return value

    def _float(
        self,
        payload: Dict[str, Any],
        key: str,
        default: float,
        *,
        minimum: float,
        maximum: float,
    ) -> float:
        value = payload.get(key, default)
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise EngineError(f"{key} must be a number")
        number = float(value)
        if number < minimum or number > maximum:
            raise EngineError(f"{key} must be between {minimum} and {maximum}")
        return number
