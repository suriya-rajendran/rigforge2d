"""Config-driven part extraction for Phase 1."""

from __future__ import annotations

from typing import Dict, Mapping

import numpy as np
from PIL import Image

from engine.core.models import SIDE_DIRECTIONS, CharacterConfig, ManualCorrection, Part, Region, Skeleton, ViewName


SIDE_PART_BONES = {
    "head": ("head", "neck", 40),
    "torso": ("spine", "chest", 30),
    "backUpperArm": ("backUpperArm", "backShoulder", 10),
    "backLowerArm": ("backLowerArm", "backElbow", 11),
    "backHand": ("backHand", "backWrist", 12),
    "backThigh": ("backThigh", "backHip", 20),
    "backShin": ("backShin", "backKnee", 21),
    "backFoot": ("backFoot", "backAnkle", 22),
    "frontThigh": ("frontThigh", "frontHip", 50),
    "frontShin": ("frontShin", "frontKnee", 51),
    "frontFoot": ("frontFoot", "frontAnkle", 52),
    "frontUpperArm": ("frontUpperArm", "frontShoulder", 60),
    "frontLowerArm": ("frontLowerArm", "frontElbow", 61),
    "frontHand": ("frontHand", "frontWrist", 62),
}

FRONT_PART_BONES = {
    "head": ("head", "neck", 40),
    "torso": ("spine", "chest", 30),
}


class PartExtractor:
    """Extracts configured rectangular regions into full-canvas RGBA layers."""

    def extract(
        self,
        config: CharacterConfig,
        images: Dict[ViewName, Image.Image],
        view: ViewName,
        skeleton: Skeleton | None = None,
    ) -> Dict[str, Part]:
        regions = config.part_regions[view]
        corrections = config.manual_corrections.get(view, {})
        mapping = SIDE_PART_BONES if view in SIDE_DIRECTIONS else FRONT_PART_BONES
        parts: Dict[str, Part] = {}
        for part_id, region in regions.items():
            if part_id not in mapping:
                continue
            bone_id, anchor, order = mapping[part_id]
            correction = corrections.get(part_id, ManualCorrection())
            layer = self._full_layer(images[view], region)
            pivot = self._pivot_for_anchor(skeleton, anchor, region, correction)
            parts[part_id] = Part(
                id=part_id,
                view=view,
                image=layer,
                region=region,
                bone_id=bone_id,
                pivot=pivot,
                anchor=anchor,
                layer_order=order,
                rotation_offset=correction.rotation_offset,
                scale_offset=correction.scale_offset,
            )
        return parts

    def _full_layer(self, source: Image.Image, region: Region) -> Image.Image:
        rgba = source.convert("RGBA")
        layer = Image.new("RGBA", rgba.size, (0, 0, 0, 0))
        crop = rgba.crop((region.x, region.y, region.x + region.w, region.y + region.h))
        crop = self._remove_connected_white_background(crop)
        layer.alpha_composite(crop, (region.x, region.y))
        return layer

    def _pivot_for_anchor(
        self,
        skeleton: Skeleton | None,
        anchor: str,
        region: Region,
        correction: ManualCorrection,
    ) -> tuple[float, float]:
        if skeleton is not None and anchor in skeleton.joints:
            joint = skeleton.joints[anchor]
            return joint.x + correction.pivot_x, joint.y + correction.pivot_y
        return region.center[0] + correction.pivot_x, region.center[1] + correction.pivot_y

    def _remove_connected_white_background(self, image: Image.Image) -> Image.Image:
        rgba = np.array(image.convert("RGBA"))
        rgb = rgba[:, :, :3]
        alpha = rgba[:, :, 3]
        near_white = np.all(rgb >= 245, axis=2) & (alpha > 0)
        if not np.any(near_white):
            return Image.fromarray(rgba, "RGBA")

        height, width = near_white.shape
        connected = np.zeros((height, width), dtype=bool)
        stack: list[tuple[int, int]] = []
        for x in range(width):
            if near_white[0, x]:
                stack.append((x, 0))
            if near_white[height - 1, x]:
                stack.append((x, height - 1))
        for y in range(height):
            if near_white[y, 0]:
                stack.append((0, y))
            if near_white[y, width - 1]:
                stack.append((width - 1, y))

        while stack:
            x, y = stack.pop()
            if connected[y, x] or not near_white[y, x]:
                continue
            connected[y, x] = True
            if x > 0:
                stack.append((x - 1, y))
            if x + 1 < width:
                stack.append((x + 1, y))
            if y > 0:
                stack.append((x, y - 1))
            if y + 1 < height:
                stack.append((x, y + 1))

        rgba[connected, 3] = 0
        return Image.fromarray(rgba, "RGBA")
