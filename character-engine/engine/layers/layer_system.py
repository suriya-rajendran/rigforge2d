"""Automatic layer metadata and masks for the manual rig renderer.

This is a deterministic Phase 1 layer pass. It does not try to understand
costume semantics yet; it cuts the transparent base sprite into practical
regions around the current skeleton so moving a joint can visibly affect the
rendered character.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Mapping, Optional, Tuple

import cv2
import numpy as np
from PIL import Image


Point = Tuple[int, int]


@dataclass
class CharacterLayer:
    id: str
    name: str
    image: Image.Image
    bone: str
    anchor_joint: str
    order: int
    visible: bool = True
    locked: bool = False
    metadata: Dict[str, object] = field(default_factory=dict)

    def to_metadata(self) -> Dict[str, object]:
        bbox = self.image.getbbox()
        return {
            "id": self.id,
            "name": self.name,
            "bone": self.bone,
            "anchor_joint": self.anchor_joint,
            "order": self.order,
            "visible": self.visible,
            "locked": self.locked,
            "bbox": bbox,
            "kind": "auto_region",
        }


class LayerSystem:
    """Builds rough, reusable layers from a base sprite and skeleton."""

    def build_auto_layers(
        self,
        base_sprite: Image.Image,
        skeleton: Mapping[str, object],
    ) -> List[CharacterLayer]:
        joints = skeleton.get("joints", {}) if skeleton else {}
        width, height = base_sprite.size

        specs = [
            ("cape_back", "Cape Back", "spine", "capeSocket", 0, self._cape_back_polygon(joints, width, height)),
            ("left_thigh", "Left Thigh", "left_upper_leg", "left_hip", 10, self._limb_polygon(joints, "left_hip", "left_knee", width, height, 14)),
            ("right_thigh", "Right Thigh", "right_upper_leg", "right_hip", 11, self._limb_polygon(joints, "right_hip", "right_knee", width, height, 14)),
            ("left_shin", "Left Shin", "left_lower_leg", "left_knee", 12, self._limb_polygon(joints, "left_knee", "left_ankle", width, height, 13)),
            ("right_shin", "Right Shin", "right_lower_leg", "right_knee", 13, self._limb_polygon(joints, "right_knee", "right_ankle", width, height, 13)),
            ("left_foot", "Left Foot", "left_toe", "left_ankle", 14, self._foot_polygon(joints, "left", width, height)),
            ("right_foot", "Right Foot", "right_toe", "right_ankle", 15, self._foot_polygon(joints, "right", width, height)),
            ("torso", "Torso", "spine", "chestSocket", 20, self._torso_polygon(joints, width, height)),
            ("left_upper_arm", "Left Upper Arm", "left_upper_arm", "left_shoulder", 30, self._limb_polygon(joints, "left_shoulder", "left_elbow", width, height, 12)),
            ("right_upper_arm", "Right Upper Arm", "right_upper_arm", "right_shoulder", 31, self._limb_polygon(joints, "right_shoulder", "right_elbow", width, height, 12)),
            ("left_lower_arm", "Left Lower Arm", "left_lower_arm", "left_elbow", 32, self._limb_polygon(joints, "left_elbow", "left_wrist", width, height, 11)),
            ("right_lower_arm", "Right Lower Arm", "right_lower_arm", "right_elbow", 33, self._limb_polygon(joints, "right_elbow", "right_wrist", width, height, 11)),
            ("left_hand", "Left Hand", "left_hand_index", "left_wrist", 34, self._hand_polygon(joints, "left", width, height)),
            ("right_hand", "Right Hand", "right_hand_index", "right_wrist", 35, self._hand_polygon(joints, "right", width, height)),
            ("head", "Head", "neck", "nose", 50, self._head_polygon(base_sprite, joints, width, height)),
            ("hair", "Hair", "head", "nose", 55, self._hair_polygon(base_sprite, joints, width, height)),
            ("cape_front", "Cape Front", "spine", "capeSocket", 60, self._cape_front_polygon(joints, width, height)),
        ]

        raw_masks = [
            (layer_id, name, bone, anchor_joint, order, polygon, self._polygon_mask(base_sprite, polygon))
            for layer_id, name, bone, anchor_joint, order, polygon in specs
        ]
        occupied = np.zeros((height, width), dtype=np.uint8)
        resolved_masks: Dict[str, np.ndarray] = {}
        for layer_id, _, _, _, _, _, raw_mask in sorted(raw_masks, key=lambda item: item[4], reverse=True):
            layer_mask = cv2.bitwise_and(raw_mask, cv2.bitwise_not(occupied))
            if layer_mask.max() > 0:
                resolved_masks[layer_id] = layer_mask
                occupied = cv2.bitwise_or(occupied, raw_mask)

        layers: List[CharacterLayer] = []
        for layer_id, name, bone, anchor_joint, order, polygon, _ in raw_masks:
            layer_mask = resolved_masks.get(layer_id)
            if layer_mask is None:
                continue
            layer_image = self._image_with_alpha(base_sprite, layer_mask)
            if layer_image.getbbox() is None:
                continue
            layers.append(
                CharacterLayer(
                    id=layer_id,
                    name=name,
                    image=layer_image,
                    bone=bone,
                    anchor_joint=anchor_joint,
                    order=order,
                    metadata={"polygon": polygon},
                )
            )

        if not layers:
            layers.append(
                CharacterLayer(
                    id="base",
                    name="Base Character",
                    image=base_sprite.copy(),
                    bone="root",
                    anchor_joint="root",
                    order=0,
                )
            )
        return layers

    def metadata(self, layers: List[CharacterLayer]) -> List[Dict[str, object]]:
        return [layer.to_metadata() for layer in sorted(layers, key=lambda layer: layer.order)]

    def _masked_layer(self, base_sprite: Image.Image, polygon: List[Point]) -> Image.Image:
        return self._image_with_alpha(base_sprite, self._polygon_mask(base_sprite, polygon))

    def _polygon_mask(self, base_sprite: Image.Image, polygon: List[Point]) -> np.ndarray:
        rgba = base_sprite.convert("RGBA")
        width, height = rgba.size
        mask = np.zeros((height, width), dtype=np.uint8)
        pts = np.array(polygon, dtype=np.int32)
        cv2.fillPoly(mask, [pts], 255)

        alpha = np.array(rgba.getchannel("A"))
        return cv2.bitwise_and(mask, alpha)

    def _head_polygon(
        self,
        base_sprite: Image.Image,
        joints: Mapping[str, object],
        width: int,
        height: int,
    ) -> List[Point]:
        nose = self._point(joints, "nose", (width // 2, int(height * 0.18)))
        left_shoulder = self._point(joints, "left_shoulder", (int(width * 0.38), int(height * 0.32)))
        right_shoulder = self._point(joints, "right_shoulder", (int(width * 0.62), int(height * 0.32)))
        shoulder_y = min(left_shoulder[1], right_shoulder[1])
        screen_left_shoulder, screen_right_shoulder = self._screen_pair(left_shoulder, right_shoulder)
        shoulder_width = max(1, screen_right_shoulder[0] - screen_left_shoulder[0])
        alpha_bbox = self._alpha_bbox_above(base_sprite, min(height, shoulder_y + 18))

        if alpha_bbox:
            alpha_left, alpha_top, alpha_right, _ = alpha_bbox
            left = min(alpha_left - 8, nose[0] - max(24, int(shoulder_width * 0.55)))
            right = max(alpha_right + 8, nose[0] + max(24, int(shoulder_width * 0.55)))
            top = alpha_top - 8
        else:
            radius_x = max(26, int(shoulder_width * 0.65))
            left = nose[0] - radius_x
            right = nose[0] + radius_x
            top = nose[1] - radius_x

        bottom = min(height, shoulder_y + 18)
        return [
            (max(0, left), max(0, top)),
            (min(width, right), max(0, top)),
            (min(width, right + 8), bottom),
            (max(0, left - 8), bottom),
        ]

    def _torso_polygon(self, joints: Mapping[str, object], width: int, height: int) -> List[Point]:
        ls = self._point(joints, "left_shoulder", (int(width * 0.35), int(height * 0.32)))
        rs = self._point(joints, "right_shoulder", (int(width * 0.65), int(height * 0.32)))
        lh = self._point(joints, "left_hip", (int(width * 0.42), int(height * 0.62)))
        rh = self._point(joints, "right_hip", (int(width * 0.58), int(height * 0.62)))
        screen_left_shoulder, screen_right_shoulder = self._screen_pair(ls, rs)
        screen_left_hip, screen_right_hip = self._screen_pair(lh, rh)
        return [
            (screen_left_shoulder[0] - 10, screen_left_shoulder[1] - 8),
            (screen_right_shoulder[0] + 10, screen_right_shoulder[1] - 8),
            (screen_right_hip[0] + 14, screen_right_hip[1] + 20),
            (screen_left_hip[0] - 14, screen_left_hip[1] + 20),
        ]

    def _arm_polygon(self, joints: Mapping[str, object], side: str, width: int, height: int) -> List[Point]:
        sign = -1 if side == "left" else 1
        shoulder = self._point(joints, f"{side}_shoulder", (int(width * (0.36 if side == "left" else 0.64)), int(height * 0.34)))
        elbow = self._point(joints, f"{side}_elbow", (shoulder[0] + sign * 20, int(height * 0.48)))
        wrist = self._point(joints, f"{side}_wrist", (shoulder[0] + sign * 24, int(height * 0.62)))
        pad = 16
        return self._tube_polygon([shoulder, elbow, wrist], pad)

    def _limb_polygon(
        self,
        joints: Mapping[str, object],
        start_name: str,
        end_name: str,
        width: int,
        height: int,
        padding: int,
    ) -> List[Point]:
        start = self._point(joints, start_name, (width // 2, height // 2))
        end = self._point(joints, end_name, start)
        return self._tube_polygon([start, end], padding)

    def _hand_polygon(self, joints: Mapping[str, object], side: str, width: int, height: int) -> List[Point]:
        sign = -1 if side == "left" else 1
        wrist = self._point(joints, f"{side}_wrist", (int(width * (0.38 if side == "left" else 0.62)), int(height * 0.62)))
        index = self._point(joints, f"{side}_index", (wrist[0] + sign * 8, wrist[1] + 8))
        thumb = self._point(joints, f"{side}_thumb", (wrist[0] + sign * 6, wrist[1] + 2))
        return self._tube_polygon([wrist, index, thumb], 10)

    def _foot_polygon(self, joints: Mapping[str, object], side: str, width: int, height: int) -> List[Point]:
        sign = -1 if side == "left" else 1
        ankle = self._point(joints, f"{side}_ankle", (int(width * (0.44 if side == "left" else 0.56)), int(height * 0.9)))
        heel = self._point(joints, f"{side}_heel", (ankle[0] - sign * 6, ankle[1] + 6))
        toe = self._point(joints, f"{side}_foot_index", (ankle[0] + sign * 16, ankle[1] + 8))
        return self._tube_polygon([heel, ankle, toe], 12)

    def _hair_polygon(
        self,
        base_sprite: Image.Image,
        joints: Mapping[str, object],
        width: int,
        height: int,
    ) -> List[Point]:
        nose = self._point(joints, "nose", (width // 2, int(height * 0.18)))
        left_ear = self._point(joints, "left_ear", (nose[0] - 18, nose[1] + 6))
        right_ear = self._point(joints, "right_ear", (nose[0] + 18, nose[1] + 6))
        screen_left, screen_right = self._screen_pair(left_ear, right_ear)
        alpha_bbox = self._alpha_bbox_above(base_sprite, max(1, nose[1] + 20))
        top = alpha_bbox[1] - 6 if alpha_bbox else nose[1] - 34
        return [
            (max(0, screen_left[0] - 16), max(0, top)),
            (min(width, screen_right[0] + 16), max(0, top)),
            (min(width, screen_right[0] + 12), min(height, nose[1] + 24)),
            (max(0, screen_left[0] - 12), min(height, nose[1] + 24)),
        ]

    def _lower_body_polygon(
        self,
        base_sprite: Image.Image,
        joints: Mapping[str, object],
        width: int,
        height: int,
    ) -> List[Point]:
        lh = self._point(joints, "left_hip", (int(width * 0.42), int(height * 0.62)))
        rh = self._point(joints, "right_hip", (int(width * 0.58), int(height * 0.62)))
        la = self._point(joints, "left_ankle", (int(width * 0.43), int(height * 0.9)))
        ra = self._point(joints, "right_ankle", (int(width * 0.57), int(height * 0.9)))
        screen_left_hip, screen_right_hip = self._screen_pair(lh, rh)
        screen_left_ankle, screen_right_ankle = self._screen_pair(la, ra)
        top_y = max(0, min(screen_left_hip[1], screen_right_hip[1]) - 8)
        alpha_bbox = self._alpha_bbox_between(base_sprite, top_y, height)

        if alpha_bbox:
            alpha_left, _, alpha_right, alpha_bottom = alpha_bbox
            left = min(alpha_left - 8, screen_left_hip[0] - 18, screen_left_ankle[0] - 28)
            right = max(alpha_right + 8, screen_right_hip[0] + 18, screen_right_ankle[0] + 28)
            bottom = max(alpha_bottom + 8, screen_left_ankle[1] + 24, screen_right_ankle[1] + 24)
        else:
            left = min(screen_left_hip[0] - 18, screen_left_ankle[0] - 28)
            right = max(screen_right_hip[0] + 18, screen_right_ankle[0] + 28)
            bottom = max(screen_left_ankle[1], screen_right_ankle[1]) + 28

        return [
            (max(0, left), top_y),
            (min(width, right), top_y),
            (min(width, right), min(height, bottom)),
            (max(0, left), min(height, bottom)),
        ]

    def _cape_back_polygon(self, joints: Mapping[str, object], width: int, height: int) -> List[Point]:
        ls = self._point(joints, "left_shoulder", (int(width * 0.35), int(height * 0.32)))
        rs = self._point(joints, "right_shoulder", (int(width * 0.65), int(height * 0.32)))
        screen_left, screen_right = self._screen_pair(ls, rs)
        bottom = int(height * 0.92)
        return [
            (screen_left[0] - 22, screen_left[1] - 8),
            (screen_right[0] + 22, screen_right[1] - 8),
            (min(width, screen_right[0] + 48), bottom),
            (max(0, screen_left[0] - 48), bottom),
        ]

    def _cape_front_polygon(self, joints: Mapping[str, object], width: int, height: int) -> List[Point]:
        ls = self._point(joints, "left_shoulder", (int(width * 0.35), int(height * 0.32)))
        rs = self._point(joints, "right_shoulder", (int(width * 0.65), int(height * 0.32)))
        lh = self._point(joints, "left_hip", (int(width * 0.42), int(height * 0.62)))
        rh = self._point(joints, "right_hip", (int(width * 0.58), int(height * 0.62)))
        screen_left_shoulder, screen_right_shoulder = self._screen_pair(ls, rs)
        screen_left_hip, screen_right_hip = self._screen_pair(lh, rh)
        return [
            (screen_left_shoulder[0] - 10, screen_left_shoulder[1] + 4),
            (screen_right_shoulder[0] + 10, screen_right_shoulder[1] + 4),
            (screen_right_hip[0] + 24, min(height, screen_right_hip[1] + 85)),
            (screen_left_hip[0] - 24, min(height, screen_left_hip[1] + 85)),
        ]

    def _image_with_alpha(self, image: Image.Image, alpha: np.ndarray) -> Image.Image:
        layer = np.array(image.convert("RGBA"))
        layer[:, :, 3] = alpha.astype(np.uint8)
        return Image.fromarray(layer, "RGBA")

    def _tube_polygon(self, points: List[Point], padding: int) -> List[Point]:
        left = min(point[0] for point in points) - padding
        right = max(point[0] for point in points) + padding
        top = min(point[1] for point in points) - padding
        bottom = max(point[1] for point in points) + padding
        return [(left, top), (right, top), (right, bottom), (left, bottom)]

    def _point(self, joints: Mapping[str, object], name: str, fallback: Point) -> Point:
        joint = joints.get(name)
        if not isinstance(joint, Mapping):
            return fallback
        x = joint.get("x")
        y = joint.get("y")
        if x is None or y is None:
            return fallback
        return int(round(float(x))), int(round(float(y)))

    def _screen_pair(self, first: Point, second: Point) -> Tuple[Point, Point]:
        """Return points ordered by canvas X, independent of anatomical side."""
        return (first, second) if first[0] <= second[0] else (second, first)

    def _alpha_bbox_above(self, image: Image.Image, bottom_y: int) -> Optional[Tuple[int, int, int, int]]:
        alpha = np.array(image.convert("RGBA").getchannel("A"))
        scan = alpha[: max(1, min(alpha.shape[0], bottom_y)), :]
        rows = np.any(scan > 10, axis=1)
        cols = np.any(scan > 10, axis=0)
        if not rows.any() or not cols.any():
            return None
        top, bottom = np.where(rows)[0][[0, -1]]
        left, right = np.where(cols)[0][[0, -1]]
        return int(left), int(top), int(right), int(bottom)

    def _alpha_bbox_between(
        self,
        image: Image.Image,
        top_y: int,
        bottom_y: int,
    ) -> Optional[Tuple[int, int, int, int]]:
        alpha = np.array(image.convert("RGBA").getchannel("A"))
        top = max(0, min(alpha.shape[0] - 1, top_y))
        bottom = max(top + 1, min(alpha.shape[0], bottom_y))
        scan = alpha[top:bottom, :]
        rows = np.any(scan > 10, axis=1)
        cols = np.any(scan > 10, axis=0)
        if not rows.any() or not cols.any():
            return None
        rel_top, rel_bottom = np.where(rows)[0][[0, -1]]
        left, right = np.where(cols)[0][[0, -1]]
        return int(left), int(top + rel_top), int(right), int(top + rel_bottom)
