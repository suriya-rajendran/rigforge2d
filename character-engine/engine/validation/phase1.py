"""Validation-first checks for Phase 1 builds."""

from __future__ import annotations

from typing import Dict

from PIL import Image

from engine.core.models import SIDE_DIRECTIONS, CharacterConfig, EngineError, Region, ViewName


REQUIRED_SIDE_PARTS = {
    "head",
    "torso",
    "frontUpperArm",
    "frontLowerArm",
    "frontHand",
    "backUpperArm",
    "backLowerArm",
    "backHand",
    "frontThigh",
    "frontShin",
    "frontFoot",
    "backThigh",
    "backShin",
    "backFoot",
}

REQUIRED_FRONT_PARTS = {
    "head",
    "torso",
    "leftUpperArm",
    "leftLowerArm",
    "leftHand",
    "rightUpperArm",
    "rightLowerArm",
    "rightHand",
    "leftThigh",
    "leftShin",
    "leftFoot",
    "rightThigh",
    "rightShin",
    "rightFoot",
}


class Phase1Validator:
    """Validates config/image consistency before any export work."""

    def validate(self, config: CharacterConfig, images: Dict[ViewName, Image.Image]) -> None:
        if not images:
            raise EngineError("No usable direction images found")
        self._validate_required_regions(config, images)
        for view, regions in config.part_regions.items():
            if view not in images:
                continue
            self._validate_regions_inside_image(view, regions, images[view])
        self._validate_corrections(config)

    def _validate_required_regions(self, config: CharacterConfig, images: Dict[ViewName, Image.Image]) -> None:
        for direction in images:
            required = REQUIRED_SIDE_PARTS if direction in SIDE_DIRECTIONS else {"head", "torso"}
            missing = required - set(config.part_regions.get(direction, {}))
            if missing:
                raise EngineError(
                    f"Missing {direction} part regions: {', '.join(sorted(missing))}"
                )

    def _validate_regions_inside_image(self, view: str, regions: Dict[str, Region], image: Image.Image) -> None:
        for part_id, region in regions.items():
            if region.x + region.w > image.width or region.y + region.h > image.height:
                raise EngineError(
                    f"Invalid crop region partRegions.{view}.{part_id}: "
                    f"{region.as_dict()} outside image {image.width}x{image.height}"
                )

    def _validate_corrections(self, config: CharacterConfig) -> None:
        valid_targets = set()
        for regions in config.part_regions.values():
            valid_targets.update(regions)
        valid_targets.update(
            {
                "head",
                "neck",
                "chest",
                "spine",
                "pelvis",
                "frontShoulder",
                "frontElbow",
                "frontWrist",
                "backShoulder",
                "backElbow",
                "backWrist",
                "frontHip",
                "frontKnee",
                "frontAnkle",
                "frontToe",
                "backHip",
                "backKnee",
                "backAnkle",
                "backToe",
            }
        )
        for view, corrections in config.manual_corrections.items():
            for target in corrections:
                if target not in valid_targets:
                    raise EngineError(f"manualCorrections.{view}.{target} is not a known part or joint")
