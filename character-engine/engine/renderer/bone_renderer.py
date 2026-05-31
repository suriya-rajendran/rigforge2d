"""Simple bone-aware renderer for Phase 1 manual rig feedback."""

from __future__ import annotations

import math
from typing import Dict, List, Mapping, Optional, Tuple

from PIL import Image

from engine.layers.layer_system import CharacterLayer


Point = Tuple[int, int]


class BoneRenderer:
    """Renders auto-cut layers using deltas between auto and manual rigs."""

    STABLE_LAYERS = set()

    ANGLE_LIMITS = {
        "torso": 14.0,
        "cape_back": 10.0,
        "cape_front": 10.0,
        "head": 18.0,
        "hair": 18.0,
        "left_upper_arm": 58.0,
        "right_upper_arm": 58.0,
        "left_lower_arm": 70.0,
        "right_lower_arm": 70.0,
        "left_hand": 80.0,
        "right_hand": 80.0,
        "left_thigh": 52.0,
        "right_thigh": 52.0,
        "left_shin": 68.0,
        "right_shin": 68.0,
        "left_foot": 45.0,
        "right_foot": 45.0,
    }

    LAYER_BONES = {
        "head": ("nose", "chestSocket"),
        "hair": ("nose", "chestSocket"),
        "torso": ("chestSocket", "effectSocket"),
        "cape_back": ("capeSocket", "effectSocket"),
        "cape_front": ("capeSocket", "effectSocket"),
        "left_arm": ("left_shoulder", "left_wrist"),
        "right_arm": ("right_shoulder", "right_wrist"),
        "left_upper_arm": ("left_shoulder", "left_elbow"),
        "right_upper_arm": ("right_shoulder", "right_elbow"),
        "left_lower_arm": ("left_elbow", "left_wrist"),
        "right_lower_arm": ("right_elbow", "right_wrist"),
        "left_hand": ("left_elbow", "left_wrist"),
        "right_hand": ("right_elbow", "right_wrist"),
        "legs": ("effectSocket", "left_ankle"),
        "left_thigh": ("left_hip", "left_knee"),
        "right_thigh": ("right_hip", "right_knee"),
        "left_shin": ("left_knee", "left_ankle"),
        "right_shin": ("right_knee", "right_ankle"),
        "left_foot": ("left_ankle", "left_foot_index"),
        "right_foot": ("right_ankle", "right_foot_index"),
    }

    def render(
        self,
        layers: List[CharacterLayer],
        source_skeleton: Mapping[str, object],
        target_skeleton: Mapping[str, object],
        canvas_size: Tuple[int, int],
    ) -> Image.Image:
        canvas = Image.new("RGBA", canvas_size, (0, 0, 0, 0))

        for layer in sorted(layers, key=lambda item: item.order):
            if not layer.visible:
                continue

            transformed = self._transform_layer(
                layer,
                source_skeleton,
                target_skeleton,
            )
            canvas.alpha_composite(transformed)

        return canvas

    def _transform_layer(
        self,
        layer: CharacterLayer,
        source_skeleton: Mapping[str, object],
        target_skeleton: Mapping[str, object],
    ) -> Image.Image:
        source_anchor = self._anchor_point(source_skeleton, layer.anchor_joint)
        target_anchor = self._anchor_point(target_skeleton, layer.anchor_joint)

        if source_anchor is None or target_anchor is None:
            return layer.image.copy()

        source_bone, target_bone = self._bone_points(layer, source_skeleton, target_skeleton)
        angle_delta = 0.0
        if layer.id not in self.STABLE_LAYERS and source_bone and target_bone:
            angle_delta = self._angle(*target_bone) - self._angle(*source_bone)
            angle_limit = self.ANGLE_LIMITS.get(layer.id, 45.0)
            angle_delta = max(-angle_limit, min(angle_limit, angle_delta))

        dx = target_anchor[0] - source_anchor[0]
        dy = target_anchor[1] - source_anchor[1]

        rotated = layer.image.rotate(
            angle_delta,
            center=source_anchor,
            resample=Image.BICUBIC,
            fillcolor=(0, 0, 0, 0),
        )

        moved = Image.new("RGBA", layer.image.size, (0, 0, 0, 0))
        moved.alpha_composite(rotated, (int(round(dx)), int(round(dy))))
        return moved

    def _bone_points(
        self,
        layer: CharacterLayer,
        source_skeleton: Mapping[str, object],
        target_skeleton: Mapping[str, object],
    ) -> Tuple[Optional[Tuple[Point, Point]], Optional[Tuple[Point, Point]]]:
        start_name, end_name = self.LAYER_BONES.get(layer.id, (layer.anchor_joint, layer.anchor_joint))
        source_start = self._anchor_point(source_skeleton, start_name)
        source_end = self._anchor_point(source_skeleton, end_name)
        target_start = self._anchor_point(target_skeleton, start_name)
        target_end = self._anchor_point(target_skeleton, end_name)
        if source_start is None or source_end is None or target_start is None or target_end is None:
            return None, None
        return (source_start, source_end), (target_start, target_end)

    def _anchor_point(self, skeleton: Mapping[str, object], name: str) -> Optional[Point]:
        joints = skeleton.get("joints", {})
        anchors = skeleton.get("anchors", {})

        if isinstance(joints, Mapping) and name in joints:
            return self._point(joints.get(name))
        if isinstance(anchors, Mapping) and name in anchors:
            return self._point(anchors.get(name))
        if name == "root":
            size = skeleton.get("image_size", {})
            if isinstance(size, Mapping):
                return int(size.get("width", 1)) // 2, int(size.get("height", 1)) // 2
        return None

    def _point(self, payload: object) -> Optional[Point]:
        if not isinstance(payload, Mapping):
            return None
        if not payload.get("visible", True):
            return None
        x = payload.get("x")
        y = payload.get("y")
        if x is None or y is None:
            return None
        return int(round(float(x))), int(round(float(y)))

    def _angle(self, start: Point, end: Point) -> float:
        return math.degrees(math.atan2(end[1] - start[1], end[0] - start[0]))
