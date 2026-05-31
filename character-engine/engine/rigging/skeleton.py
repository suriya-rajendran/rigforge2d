"""Metadata-driven human skeleton helpers.

The current animation stack still consumes ``BodyLandmarks`` for compatibility,
but the studio edits a richer rig document made from joints, bones, and anchors.
This module is the bridge between both shapes.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict, Mapping, Optional

from engine.detection.body_detector import BodyLandmarks


HUMAN_JOINTS = [
    "nose",
    "left_eye",
    "right_eye",
    "left_ear",
    "right_ear",
    "left_shoulder",
    "right_shoulder",
    "left_elbow",
    "right_elbow",
    "left_wrist",
    "right_wrist",
    "left_pinky",
    "right_pinky",
    "left_index",
    "right_index",
    "left_thumb",
    "right_thumb",
    "left_hip",
    "right_hip",
    "left_knee",
    "right_knee",
    "left_ankle",
    "right_ankle",
    "left_heel",
    "right_heel",
    "left_foot_index",
    "right_foot_index",
]

HUMAN_BONES = [
    ("head", "nose", "left_eye"),
    ("head_right", "nose", "right_eye"),
    ("left_face", "left_eye", "left_ear"),
    ("right_face", "right_eye", "right_ear"),
    ("shoulders", "left_shoulder", "right_shoulder"),
    ("left_upper_arm", "left_shoulder", "left_elbow"),
    ("left_lower_arm", "left_elbow", "left_wrist"),
    ("left_hand_index", "left_wrist", "left_index"),
    ("left_hand_pinky", "left_wrist", "left_pinky"),
    ("left_hand_thumb", "left_wrist", "left_thumb"),
    ("right_upper_arm", "right_shoulder", "right_elbow"),
    ("right_lower_arm", "right_elbow", "right_wrist"),
    ("right_hand_index", "right_wrist", "right_index"),
    ("right_hand_pinky", "right_wrist", "right_pinky"),
    ("right_hand_thumb", "right_wrist", "right_thumb"),
    ("left_torso", "left_shoulder", "left_hip"),
    ("right_torso", "right_shoulder", "right_hip"),
    ("hips", "left_hip", "right_hip"),
    ("left_upper_leg", "left_hip", "left_knee"),
    ("left_lower_leg", "left_knee", "left_ankle"),
    ("left_heel", "left_ankle", "left_heel"),
    ("left_toe", "left_ankle", "left_foot_index"),
    ("right_upper_leg", "right_hip", "right_knee"),
    ("right_lower_leg", "right_knee", "right_ankle"),
    ("right_heel", "right_ankle", "right_heel"),
    ("right_toe", "right_ankle", "right_foot_index"),
    ("left_neck", "nose", "left_shoulder"),
    ("right_neck", "nose", "right_shoulder"),
]

HUMAN_ANCHORS = [
    "headSocket",
    "chestSocket",
    "backSocket",
    "leftHandSocket",
    "rightHandSocket",
    "weaponSocket",
    "shieldSocket",
    "capeSocket",
    "effectSocket",
]


def scale_landmarks_to_canvas(
    landmarks: BodyLandmarks,
    target_width: int,
    target_height: int,
    fit_ratio: float = 0.9,
) -> BodyLandmarks:
    """Scale landmarks from the detected image into the sprite frame canvas."""
    source_width = max(1, landmarks.image_width)
    source_height = max(1, landmarks.image_height)
    scale = min(target_width / source_width, target_height / source_height) * fit_ratio
    scaled_width = int(source_width * scale)
    scaled_height = int(source_height * scale)
    offset_x = (target_width - scaled_width) // 2
    offset_y = (target_height - scaled_height) // 2

    result = BodyLandmarks(image_width=target_width, image_height=target_height)
    for name in HUMAN_JOINTS:
        point = getattr(landmarks, name, None)
        if point is None:
            continue
        x, y = point
        setattr(
            result,
            name,
            (
                int(round((x * scale) + offset_x)),
                int(round((y * scale) + offset_y)),
            ),
        )
    return result


def build_skeleton_rig(landmarks: BodyLandmarks, source: str = "auto") -> Dict[str, Any]:
    """Build an editable rig document from landmark coordinates."""
    joints = {}
    for name in HUMAN_JOINTS:
        point = getattr(landmarks, name, None)
        joints[name] = _joint_payload(name, point, source)

    rig = {
        "type": "human",
        "version": 1,
        "source": source,
        "image_size": {
            "width": landmarks.image_width,
            "height": landmarks.image_height,
        },
        "joints": joints,
        "bones": [
            {"id": bone_id, "from": start, "to": end}
            for bone_id, start, end in HUMAN_BONES
        ],
        "anchors": _build_anchors(joints),
    }
    return rig


def update_skeleton_rig(
    rig: Mapping[str, Any],
    updates: Mapping[str, Mapping[str, Any]],
) -> Dict[str, Any]:
    """Apply manual joint updates to a rig document."""
    next_rig = deepcopy(dict(rig))
    image_size = next_rig.get("image_size", {})
    width = int(image_size.get("width", 1))
    height = int(image_size.get("height", 1))
    joints = next_rig.setdefault("joints", {})

    for name, payload in updates.items():
        if name not in HUMAN_JOINTS:
            continue

        current = dict(joints.get(name) or _joint_payload(name, None, "manual"))
        x = payload.get("x", current.get("x"))
        y = payload.get("y", current.get("y"))
        if x is not None and y is not None:
            current["x"] = _clamp_int(x, 0, width)
            current["y"] = _clamp_int(y, 0, height)
            current["visible"] = bool(payload.get("visible", current.get("visible", True)))
        else:
            current["x"] = None
            current["y"] = None
            current["visible"] = False

        current["locked"] = bool(payload.get("locked", current.get("locked", False)))
        current["source"] = "manual"
        joints[name] = current

    next_rig["source"] = "manual"
    next_rig["anchors"] = _build_anchors(joints)
    return next_rig


def reset_skeleton_sources(rig: Mapping[str, Any], source: str = "auto") -> Dict[str, Any]:
    """Return a copied rig with every joint source reset."""
    next_rig = deepcopy(dict(rig))
    next_rig["source"] = source
    for joint in next_rig.get("joints", {}).values():
        joint["source"] = source
    next_rig["anchors"] = _build_anchors(next_rig.get("joints", {}))
    return next_rig


def skeleton_to_landmarks(
    rig: Mapping[str, Any],
    fallback: Optional[BodyLandmarks] = None,
) -> BodyLandmarks:
    """Convert editable rig metadata back into BodyLandmarks."""
    image_size = rig.get("image_size", {})
    width = int(image_size.get("width") or (fallback.image_width if fallback else 1))
    height = int(image_size.get("height") or (fallback.image_height if fallback else 1))
    landmarks = BodyLandmarks(image_width=width, image_height=height)
    joints = rig.get("joints", {})

    for name in HUMAN_JOINTS:
        joint = joints.get(name)
        point = _point_from_joint(joint)
        if point is None and fallback is not None:
            point = getattr(fallback, name, None)
        setattr(landmarks, name, point)

    return landmarks


def _joint_payload(name: str, point: Optional[tuple], source: str) -> Dict[str, Any]:
    return {
        "id": name,
        "label": _label(name),
        "x": int(point[0]) if point else None,
        "y": int(point[1]) if point else None,
        "visible": point is not None,
        "locked": False,
        "source": source,
    }


def _build_anchors(joints: Mapping[str, Mapping[str, Any]]) -> Dict[str, Dict[str, Any]]:
    chest = _midpoint(joints.get("left_shoulder"), joints.get("right_shoulder"))
    hips = _midpoint(joints.get("left_hip"), joints.get("right_hip"))
    right_hand = _first_point(joints.get("right_wrist"), joints.get("right_index"))
    left_hand = _first_point(joints.get("left_wrist"), joints.get("left_index"))

    anchors = {
        "headSocket": _anchor("headSocket", _first_point(joints.get("nose"))),
        "chestSocket": _anchor("chestSocket", chest),
        "backSocket": _anchor("backSocket", _offset(chest, 0, 12)),
        "leftHandSocket": _anchor("leftHandSocket", left_hand),
        "rightHandSocket": _anchor("rightHandSocket", right_hand),
        "weaponSocket": _anchor("weaponSocket", right_hand),
        "shieldSocket": _anchor("shieldSocket", left_hand),
        "capeSocket": _anchor("capeSocket", _offset(chest, 0, 8)),
        "effectSocket": _anchor("effectSocket", hips or chest),
    }
    return anchors


def _anchor(name: str, point: Optional[tuple]) -> Dict[str, Any]:
    return {
        "id": name,
        "label": _label(name),
        "x": int(point[0]) if point else None,
        "y": int(point[1]) if point else None,
        "rotation": 0,
        "scale": 1,
        "visible": point is not None,
    }


def _point_from_joint(joint: Optional[Mapping[str, Any]]) -> Optional[tuple]:
    if not joint or not joint.get("visible", True):
        return None
    x = joint.get("x")
    y = joint.get("y")
    if x is None or y is None:
        return None
    return int(round(float(x))), int(round(float(y)))


def _first_point(*joints: Optional[Mapping[str, Any]]) -> Optional[tuple]:
    for joint in joints:
        point = _point_from_joint(joint)
        if point is not None:
            return point
    return None


def _midpoint(
    first: Optional[Mapping[str, Any]],
    second: Optional[Mapping[str, Any]],
) -> Optional[tuple]:
    p1 = _point_from_joint(first)
    p2 = _point_from_joint(second)
    if p1 is None or p2 is None:
        return None
    return (int(round((p1[0] + p2[0]) / 2)), int(round((p1[1] + p2[1]) / 2)))


def _offset(point: Optional[tuple], x: int, y: int) -> Optional[tuple]:
    if point is None:
        return None
    return point[0] + x, point[1] + y


def _clamp_int(value: Any, minimum: int, maximum: int) -> int:
    return max(minimum, min(maximum, int(round(float(value)))))


def _label(value: str) -> str:
    text = value.replace("_", " ")
    chars = []
    for char in text:
        if char.isupper():
            chars.append(f" {char.lower()}")
        else:
            chars.append(char)
    return " ".join("".join(chars).split()).title()
