"""Modular 2D rig metadata.

The modular rig is the reusable description that sits above raw landmarks:
poses provide skeletons, skeletons guide part masks, and parts are attached to
a simple humanoid hierarchy for animation templates.
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping

from engine.layers.layer_system import CharacterLayer


BONE_HIERARCHY = {
    "pelvis": None,
    "spine": "pelvis",
    "neck": "spine",
    "head": "neck",
    "left_shoulder": "spine",
    "left_upper_arm": "left_shoulder",
    "left_lower_arm": "left_upper_arm",
    "left_hand": "left_lower_arm",
    "right_shoulder": "spine",
    "right_upper_arm": "right_shoulder",
    "right_lower_arm": "right_upper_arm",
    "right_hand": "right_lower_arm",
    "left_hip": "pelvis",
    "left_thigh": "left_hip",
    "left_shin": "left_thigh",
    "left_foot": "left_shin",
    "right_hip": "pelvis",
    "right_thigh": "right_hip",
    "right_shin": "right_thigh",
    "right_foot": "right_shin",
    "cloth_back": "spine",
    "cloth_front": "spine",
}


PART_PARENT = {
    "cape_back": "cloth_back",
    "cape_front": "cloth_front",
    "hair": "head",
    "torso": "spine",
    "head": "neck",
    "left_upper_arm": "left_shoulder",
    "left_lower_arm": "left_upper_arm",
    "left_hand": "left_lower_arm",
    "right_upper_arm": "right_shoulder",
    "right_lower_arm": "right_upper_arm",
    "right_hand": "right_lower_arm",
    "left_thigh": "left_hip",
    "left_shin": "left_thigh",
    "left_foot": "left_shin",
    "right_thigh": "right_hip",
    "right_shin": "right_thigh",
    "right_foot": "right_shin",
}


PART_KIND = {
    "cape_back": "cloth",
    "cape_front": "cloth",
    "hair": "hair",
    "torso": "torso",
    "head": "head",
    "left_upper_arm": "limb",
    "left_lower_arm": "limb",
    "left_hand": "hand",
    "right_upper_arm": "limb",
    "right_lower_arm": "limb",
    "right_hand": "hand",
    "left_thigh": "limb",
    "left_shin": "limb",
    "left_foot": "foot",
    "right_thigh": "limb",
    "right_shin": "limb",
    "right_foot": "foot",
}


def build_modular_rig(
    pose_id: str,
    skeleton: Mapping[str, Any],
    layers: List[CharacterLayer],
) -> Dict[str, Any]:
    """Build serializable modular-rig metadata for one pose."""
    image_size = dict(skeleton.get("image_size", {}))
    parts = [_part_payload(layer, pose_id) for layer in sorted(layers, key=lambda item: item.order)]
    return {
        "type": "modular_2d_humanoid",
        "version": 1,
        "pose_id": pose_id,
        "image_size": image_size,
        "hierarchy": [
            {"id": bone, "parent": parent}
            for bone, parent in BONE_HIERARCHY.items()
        ],
        "parts": parts,
        "quality": _quality_payload(pose_id, skeleton, parts),
    }


def build_multi_pose_modular_rig(
    poses: Mapping[str, Mapping[str, Any]],
    primary_pose_id: str,
) -> Dict[str, Any]:
    """Combine per-pose modular rigs into one character-level rig document."""
    pose_rigs = {
        pose_id: pose.get("modular_rig", {})
        for pose_id, pose in poses.items()
        if pose.get("modular_rig")
    }
    available_poses = sorted(pose_rigs.keys())
    animation_sources = {
        "idle": _first_available(available_poses, ["front", "back", "side"]),
        "walk": _first_available(available_poses, ["side"]),
        "run": _first_available(available_poses, ["side"]),
        "dash": _first_available(available_poses, ["side"]),
        "attack_1": _first_available(available_poses, ["attack"]),
        "attack_2": _first_available(available_poses, ["attack"]),
        "jump": _first_available(available_poses, ["jump", "side"]),
        "hurt": _first_available(available_poses, ["hurt", "front"]),
        "death": _first_available(available_poses, ["death", "hurt", "front", "side"]),
    }
    missing = {
        name: rule
        for name, rule in {
            "walk": "Upload a side pose for a readable walk/run cycle.",
            "run": "Upload a side pose for a readable walk/run cycle.",
            "attack_1": "Upload an attack pose for attack timing.",
            "jump": "Upload a jump or side pose for jump timing.",
        }.items()
        if animation_sources.get(name) is None
    }
    return {
        "type": "multi_pose_modular_2d_humanoid",
        "version": 1,
        "primary_pose": primary_pose_id,
        "available_poses": available_poses,
        "animation_sources": {
            key: value for key, value in animation_sources.items() if value is not None
        },
        "missing_requirements": missing,
        "poses": pose_rigs,
    }


def _part_payload(layer: CharacterLayer, pose_id: str) -> Dict[str, Any]:
    bbox = layer.image.getbbox()
    return {
        "id": layer.id,
        "name": layer.name,
        "kind": PART_KIND.get(layer.id, "region"),
        "source_pose": pose_id,
        "parent": PART_PARENT.get(layer.id, "spine"),
        "bone": layer.bone,
        "anchor_joint": layer.anchor_joint,
        "pivot": layer.anchor_joint,
        "depth": layer.order,
        "bbox": list(bbox) if bbox else None,
        "visible": layer.visible,
        "locked": layer.locked,
    }


def _quality_payload(
    pose_id: str,
    skeleton: Mapping[str, Any],
    parts: List[Mapping[str, Any]],
) -> Dict[str, Any]:
    joints = skeleton.get("joints", {})
    visible_joints = sum(
        1
        for joint in joints.values()
        if isinstance(joint, Mapping) and joint.get("visible", True) and joint.get("x") is not None
    )
    part_ids = {part.get("id") for part in parts}
    required_parts = {
        "front": {"head", "torso", "left_upper_arm", "right_upper_arm", "left_thigh", "right_thigh"},
        "side": {"head", "torso", "left_upper_arm", "right_upper_arm", "left_thigh", "right_thigh"},
        "attack": {"head", "torso", "right_upper_arm", "right_lower_arm", "right_hand"},
        "jump": {"head", "torso", "left_thigh", "right_thigh"},
    }.get(pose_id, {"head", "torso"})
    missing_parts = sorted(required_parts - part_ids)
    return {
        "visible_joints": visible_joints,
        "part_count": len(parts),
        "missing_parts": missing_parts,
        "status": "ready" if not missing_parts and visible_joints >= 12 else "needs_review",
    }


def _first_available(available: List[str], preferred: List[str]) -> str | None:
    for pose_id in preferred:
        if pose_id in available:
            return pose_id
    return None
