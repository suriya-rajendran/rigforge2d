"""Pose-source and keyframe rules for modular animation."""

from __future__ import annotations

from typing import Any, Dict, List


ANIMATION_POSE_SOURCES = {
    "idle": ["front", "back", "side"],
    "walk": ["side"],
    "run": ["side"],
    "dash": ["side"],
    "attack_1": ["attack"],
    "attack_2": ["attack"],
    "jump": ["jump", "side"],
    "hurt": ["hurt", "front"],
    "death": ["death", "hurt", "front", "side"],
}


TEMPLATE_NOTES = {
    "idle": "Front pose breathes lightly with planted feet.",
    "walk": "Side pose only: alternating contact, passing, contact, passing frames.",
    "run": "Side pose only: longer stride, stronger lift, shorter contact.",
    "dash": "Side pose only: fast forward lean and short translation.",
    "attack_1": "Attack pose: anticipation, strike, recover.",
    "attack_2": "Attack pose: stronger anticipation, strike, recover.",
    "jump": "Jump or side pose: crouch, lift, hang, land.",
    "hurt": "Hurt or front pose: backward recoil then settle.",
    "death": "Death/hurt/front/side pose: collapse or fall to rest.",
}


def preferred_pose_for_animation(animation_name: str, available_poses: List[str]) -> str | None:
    for pose_id in ANIMATION_POSE_SOURCES.get(animation_name, []):
        if pose_id in available_poses:
            return pose_id
    return None


def template_catalog(available_poses: List[str]) -> Dict[str, Any]:
    return {
        name: {
            "preferred_sources": sources,
            "selected_source": preferred_pose_for_animation(name, available_poses),
            "note": TEMPLATE_NOTES.get(name, ""),
        }
        for name, sources in ANIMATION_POSE_SOURCES.items()
    }
