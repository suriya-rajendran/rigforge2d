"""Side-view walk/run renderer.

This module is the first production-facing walk path for the front + side MVP:
it renders walk/run from a real side pose, using cutout layers, bone transforms,
phase offsets, and explicit side-view depth. It does not attempt to convert a
front pose into a side pose.
"""

from __future__ import annotations

import math
from copy import deepcopy
from dataclasses import replace
from typing import Any, Dict, List, Mapping, Optional, Tuple

from PIL import Image

from engine.layers.layer_system import CharacterLayer
from engine.renderer.bone_renderer import BoneRenderer
from engine.rigging.skeleton import update_skeleton_rig


Point = Tuple[int, int]


class SideViewWalkRenderer:
    """Render side-view walk/run from side-pose layers and skeleton."""

    SIDE_LAYER_ORDER = {
        "back": {
            "upper_arm": 10,
            "lower_arm": 11,
            "hand": 12,
            "thigh": 20,
            "shin": 21,
            "foot": 22,
        },
        "body": {
            "cape_back": 5,
            "torso": 40,
            "head": 43,
            "hair": 44,
            "cape_front": 46,
        },
        "front": {
            "thigh": 55,
            "shin": 56,
            "foot": 57,
            "upper_arm": 70,
            "lower_arm": 71,
            "hand": 72,
        },
    }

    def __init__(self, sprite_width: int, sprite_height: int) -> None:
        self.sprite_width = sprite_width
        self.sprite_height = sprite_height
        self._renderer = BoneRenderer()

    def generate(
        self,
        layers: List[CharacterLayer],
        side_skeleton: Mapping[str, Any],
        *,
        run: bool = False,
    ) -> List[Image.Image]:
        if not layers or not side_skeleton:
            return []

        roles = self._side_roles(side_skeleton)
        ordered_layers = self._side_ordered_layers(layers, roles)
        frame_count = 8
        return [
            self._renderer.render(
                ordered_layers,
                side_skeleton,
                self._target_skeleton(side_skeleton, roles, frame_index / frame_count, run=run),
                (self.sprite_width, self.sprite_height),
            )
            for frame_index in range(frame_count)
        ]

    def _target_skeleton(
        self,
        source_skeleton: Mapping[str, Any],
        roles: Mapping[str, str],
        t: float,
        *,
        run: bool,
    ) -> Dict[str, Any]:
        target = deepcopy(dict(source_skeleton))
        joints = target.get("joints", {})
        if not isinstance(joints, dict):
            return target

        phase = t * math.tau
        stride = 18.0 if not run else 27.0
        foot_lift = 10.0 if not run else 15.0
        arm_swing = 14.0 if not run else 21.0
        bob = -abs(math.sin(phase * 2.0)) * (2.0 if not run else 3.5)
        facing = self._facing_sign(source_skeleton)

        self._translate_named(
            joints,
            [
                "nose",
                "left_eye",
                "right_eye",
                "left_ear",
                "right_ear",
                "left_shoulder",
                "right_shoulder",
                "left_hip",
                "right_hip",
            ],
            0.0,
            bob,
        )

        self._pose_leg(joints, roles["front_leg"], phase, facing, stride, foot_lift, front=True)
        self._pose_leg(joints, roles["back_leg"], phase + math.pi, facing, stride, foot_lift, front=False)
        self._pose_arm(joints, roles["front_arm"], phase + math.pi, facing, arm_swing, front=True)
        self._pose_arm(joints, roles["back_arm"], phase, facing, arm_swing, front=False)

        updates = {
            name: {
                "x": payload.get("x"),
                "y": payload.get("y"),
                "visible": payload.get("visible", True),
                "locked": payload.get("locked", False),
            }
            for name, payload in joints.items()
            if isinstance(payload, dict)
        }
        return update_skeleton_rig(target, updates)

    def _pose_leg(
        self,
        joints: Dict[str, Any],
        side: str,
        phase: float,
        facing: float,
        stride: float,
        foot_lift: float,
        *,
        front: bool,
    ) -> None:
        hip_name = f"{side}_hip"
        knee_name = f"{side}_knee"
        ankle_name = f"{side}_ankle"
        heel_name = f"{side}_heel"
        toe_name = f"{side}_foot_index"
        hip = self._point(joints, hip_name)
        knee = self._point(joints, knee_name)
        ankle = self._point(joints, ankle_name)
        toe = self._point(joints, toe_name)
        if hip is None or knee is None or ankle is None:
            return

        wave = math.sin(phase)
        lift = max(0.0, -math.cos(phase))
        depth_offset = -1.5 if front else 1.5
        foot_x = ankle[0] + facing * stride * wave
        foot_y = ankle[1] - foot_lift * lift
        knee_x = ((hip[0] + foot_x) / 2.0) + facing * stride * 0.18 * wave
        knee_y = ((hip[1] + foot_y) / 2.0) - (foot_lift * 0.7 * lift) + depth_offset

        self._set_point(joints, knee_name, knee_x, knee_y)
        self._set_point(joints, ankle_name, foot_x, foot_y)
        if toe is not None:
            toe_dx = toe[0] - ankle[0]
            toe_dy = toe[1] - ankle[1]
            self._set_point(joints, toe_name, foot_x + toe_dx, foot_y + toe_dy + (2.0 * lift))
        heel = self._point(joints, heel_name)
        if heel is not None:
            heel_dx = heel[0] - ankle[0]
            heel_dy = heel[1] - ankle[1]
            self._set_point(joints, heel_name, foot_x + heel_dx, foot_y + heel_dy)

    def _pose_arm(
        self,
        joints: Dict[str, Any],
        side: str,
        phase: float,
        facing: float,
        swing: float,
        *,
        front: bool,
    ) -> None:
        shoulder_name = f"{side}_shoulder"
        elbow_name = f"{side}_elbow"
        wrist_name = f"{side}_wrist"
        shoulder = self._point(joints, shoulder_name)
        elbow = self._point(joints, elbow_name)
        wrist = self._point(joints, wrist_name)
        if shoulder is None or elbow is None or wrist is None:
            return

        wave = math.sin(phase)
        bend = max(0.0, math.cos(phase))
        wrist_x = wrist[0] + facing * swing * wave
        wrist_y = wrist[1] + 5.0 * bend
        elbow_x = ((shoulder[0] + wrist_x) / 2.0) + facing * swing * 0.18 * wave
        elbow_y = ((shoulder[1] + wrist_y) / 2.0) + (8.0 if front else 5.0) * bend

        self._set_point(joints, elbow_name, elbow_x, elbow_y)
        self._set_point(joints, wrist_name, wrist_x, wrist_y)
        for suffix in ("index", "pinky", "thumb"):
            name = f"{side}_{suffix}"
            point = self._point(joints, name)
            if point is None:
                continue
            self._set_point(joints, name, wrist_x + (point[0] - wrist[0]), wrist_y + (point[1] - wrist[1]))

    def _side_ordered_layers(
        self,
        layers: List[CharacterLayer],
        roles: Mapping[str, str],
    ) -> List[CharacterLayer]:
        result: List[CharacterLayer] = []
        for layer in layers:
            if self._should_skip_unstable_layer(layer):
                continue
            order = self._side_order(layer.id, roles, layer.order)
            result.append(replace(layer, order=order))
        return result

    def _should_skip_unstable_layer(self, layer: CharacterLayer) -> bool:
        """Skip tiny end-effectors from rough masks.

        The MVP side renderer is correct only if part masks are good. Current
        auto masks can create floating hand/foot islands, so this first renderer
        uses upper/lower limb segments and leaves hands/feet for the dedicated
        side part extractor.
        """
        if layer.id.endswith("_hand") or layer.id.endswith("_foot"):
            return True
        return False

    def _side_order(self, layer_id: str, roles: Mapping[str, str], fallback: int) -> int:
        if layer_id in self.SIDE_LAYER_ORDER["body"]:
            return self.SIDE_LAYER_ORDER["body"][layer_id]

        for role in ("back", "front"):
            arm_side = roles.get(f"{role}_arm")
            leg_side = roles.get(f"{role}_leg")
            if arm_side and layer_id.startswith(f"{arm_side}_upper_arm"):
                return self.SIDE_LAYER_ORDER[role]["upper_arm"]
            if arm_side and layer_id.startswith(f"{arm_side}_lower_arm"):
                return self.SIDE_LAYER_ORDER[role]["lower_arm"]
            if arm_side and layer_id.startswith(f"{arm_side}_hand"):
                return self.SIDE_LAYER_ORDER[role]["hand"]
            if leg_side and layer_id.startswith(f"{leg_side}_thigh"):
                return self.SIDE_LAYER_ORDER[role]["thigh"]
            if leg_side and layer_id.startswith(f"{leg_side}_shin"):
                return self.SIDE_LAYER_ORDER[role]["shin"]
            if leg_side and layer_id.startswith(f"{leg_side}_foot"):
                return self.SIDE_LAYER_ORDER[role]["foot"]
        return fallback

    def _side_roles(self, skeleton: Mapping[str, Any]) -> Dict[str, str]:
        facing = self._facing_sign(skeleton)
        front_arm = self._front_side_by_joint(skeleton, "wrist", facing)
        front_leg = self._front_side_by_joint(skeleton, "ankle", facing)
        back_arm = "right" if front_arm == "left" else "left"
        back_leg = "right" if front_leg == "left" else "left"
        return {
            "front_arm": front_arm,
            "back_arm": back_arm,
            "front_leg": front_leg,
            "back_leg": back_leg,
        }

    def _front_side_by_joint(self, skeleton: Mapping[str, Any], suffix: str, facing: float) -> str:
        left = self._skeleton_point(skeleton, f"left_{suffix}")
        right = self._skeleton_point(skeleton, f"right_{suffix}")
        if left is None and right is None:
            return "right" if facing > 0 else "left"
        if left is None:
            return "right"
        if right is None:
            return "left"
        return "left" if facing * left[0] >= facing * right[0] else "right"

    def _facing_sign(self, skeleton: Mapping[str, Any]) -> float:
        nose = self._skeleton_point(skeleton, "nose")
        left_ear = self._skeleton_point(skeleton, "left_ear")
        right_ear = self._skeleton_point(skeleton, "right_ear")
        center_x = self.sprite_width / 2.0
        if nose is not None and left_ear is not None and right_ear is not None:
            ear_center = (left_ear[0] + right_ear[0]) / 2.0
            return 1.0 if nose[0] >= ear_center else -1.0
        if nose is not None:
            return 1.0 if nose[0] >= center_x else -1.0
        return 1.0

    def _translate_named(self, joints: Dict[str, Any], names: List[str], dx: float, dy: float) -> None:
        for name in names:
            point = self._point(joints, name)
            if point is None:
                continue
            self._set_point(joints, name, point[0] + dx, point[1] + dy)

    def _skeleton_point(self, skeleton: Mapping[str, Any], name: str) -> Optional[Point]:
        joints = skeleton.get("joints", {})
        if not isinstance(joints, Mapping):
            return None
        return self._point(joints, name)

    def _point(self, joints: Mapping[str, Any], name: str) -> Optional[Point]:
        payload = joints.get(name)
        if not isinstance(payload, Mapping) or not payload.get("visible", True):
            return None
        x = payload.get("x")
        y = payload.get("y")
        if x is None or y is None:
            return None
        return int(round(float(x))), int(round(float(y)))

    def _set_point(self, joints: Dict[str, Any], name: str, x: float, y: float) -> None:
        payload = joints.get(name)
        if not isinstance(payload, dict):
            return
        payload["x"] = int(round(x))
        payload["y"] = int(round(y))
        payload["visible"] = True
