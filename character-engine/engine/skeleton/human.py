"""Config-driven human skeleton generation for Phase 1."""

from __future__ import annotations

from typing import Dict, Mapping

from engine.core.models import SIDE_DIRECTIONS, Bone, CharacterConfig, Joint, ManualCorrection, Region, Skeleton, ViewName


SIDE_BONES = {
    "root": ("pelvis", "pelvis"),
    "pelvis": ("pelvis", "spine"),
    "head": ("neck", "head"),
    "spine": ("pelvis", "chest"),
    "frontUpperArm": ("frontShoulder", "frontElbow"),
    "frontLowerArm": ("frontElbow", "frontWrist"),
    "frontHand": ("frontWrist", "frontHand"),
    "backUpperArm": ("backShoulder", "backElbow"),
    "backLowerArm": ("backElbow", "backWrist"),
    "backHand": ("backWrist", "backHand"),
    "frontThigh": ("frontHip", "frontKnee"),
    "frontShin": ("frontKnee", "frontAnkle"),
    "frontFoot": ("frontAnkle", "frontToe"),
    "backThigh": ("backHip", "backKnee"),
    "backShin": ("backKnee", "backAnkle"),
    "backFoot": ("backAnkle", "backToe"),
}

BONE_PARENTS = {
    "root": None,
    "pelvis": "root",
    "head": "spine",
    "spine": "pelvis",
    "frontUpperArm": "spine",
    "frontLowerArm": "frontUpperArm",
    "frontHand": "frontLowerArm",
    "backUpperArm": "spine",
    "backLowerArm": "backUpperArm",
    "backHand": "backLowerArm",
    "frontThigh": "pelvis",
    "frontShin": "frontThigh",
    "frontFoot": "frontShin",
    "backThigh": "pelvis",
    "backShin": "backThigh",
    "backFoot": "backShin",
}


class HumanSkeletonGenerator:
    """Creates a stable human skeleton from configured part regions."""

    def generate(self, config: CharacterConfig, view: ViewName) -> Skeleton:
        regions = config.part_regions[view]
        corrections = config.manual_corrections.get(view, {})
        if view in SIDE_DIRECTIONS:
            joints = self._side_joints(regions, corrections)
            bones = {
                bone_id: Bone(bone_id, BONE_PARENTS[bone_id], start, end)
                for bone_id, (start, end) in SIDE_BONES.items()
            }
        else:
            joints = self._front_joints(regions, corrections)
            bones = {
                "root": Bone("root", None, "pelvis", "pelvis"),
                "pelvis": Bone("pelvis", "root", "pelvis", "spine"),
                "head": Bone("head", "spine", "neck", "head"),
                "spine": Bone("spine", "pelvis", "pelvis", "chest"),
            }
        return Skeleton("human", view, joints, bones)

    def _side_joints(
        self,
        regions: Mapping[str, Region],
        corrections: Mapping[str, ManualCorrection],
    ) -> Dict[str, Joint]:
        head = regions["head"]
        torso = regions["torso"]
        front_arm = regions["frontUpperArm"]
        back_arm = regions["backUpperArm"]
        front_thigh = regions["frontThigh"]
        back_thigh = regions["backThigh"]

        joints = {
            "head": self._joint("head", *head.center, corrections),
            "neck": self._joint("neck", head.center[0], torso.y, corrections),
            "chest": self._joint("chest", *torso.top_center, corrections),
            "spine": self._joint("spine", *torso.center, corrections),
            "pelvis": self._joint("pelvis", *torso.bottom_center, corrections),
            "frontShoulder": self._joint("frontShoulder", *front_arm.top_center, corrections),
            "frontElbow": self._joint("frontElbow", *front_arm.bottom_center, corrections),
            "frontWrist": self._joint("frontWrist", *regions["frontLowerArm"].bottom_center, corrections),
            "frontHand": self._joint("frontHand", *regions["frontHand"].center, corrections),
            "backShoulder": self._joint("backShoulder", *back_arm.top_center, corrections),
            "backElbow": self._joint("backElbow", *back_arm.bottom_center, corrections),
            "backWrist": self._joint("backWrist", *regions["backLowerArm"].bottom_center, corrections),
            "backHand": self._joint("backHand", *regions["backHand"].center, corrections),
            "frontHip": self._joint("frontHip", *front_thigh.top_center, corrections),
            "frontKnee": self._joint("frontKnee", *front_thigh.bottom_center, corrections),
            "frontAnkle": self._joint("frontAnkle", *regions["frontShin"].bottom_center, corrections),
            "frontToe": self._joint("frontToe", *regions["frontFoot"].right_center, corrections),
            "backHip": self._joint("backHip", *back_thigh.top_center, corrections),
            "backKnee": self._joint("backKnee", *back_thigh.bottom_center, corrections),
            "backAnkle": self._joint("backAnkle", *regions["backShin"].bottom_center, corrections),
            "backToe": self._joint("backToe", *regions["backFoot"].right_center, corrections),
        }
        return joints

    def _front_joints(
        self,
        regions: Mapping[str, Region],
        corrections: Mapping[str, ManualCorrection],
    ) -> Dict[str, Joint]:
        head = regions["head"]
        torso = regions["torso"]
        return {
            "head": self._joint("head", *head.center, corrections),
            "neck": self._joint("neck", head.center[0], torso.y, corrections),
            "chest": self._joint("chest", *torso.top_center, corrections),
            "spine": self._joint("spine", *torso.center, corrections),
            "pelvis": self._joint("pelvis", *torso.bottom_center, corrections),
        }

    def _joint(
        self,
        joint_id: str,
        x: float,
        y: float,
        corrections: Mapping[str, ManualCorrection],
    ) -> Joint:
        correction = corrections.get(joint_id, ManualCorrection())
        return Joint(
            joint_id,
            x + correction.x,
            y + correction.y,
            correction.rotation_offset,
            correction.scale_offset,
        )
