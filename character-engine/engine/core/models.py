"""Type-safe models for the backend-only Phase 1 engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Literal, Optional, Tuple

from PIL import Image


DirectionName = Literal[
    "front",
    "back",
    "left",
    "right",
    "front_left",
    "front_right",
    "back_left",
    "back_right",
]
ViewName = DirectionName
AnimationName = Literal["idle", "walk", "walk_stable", "walk_readable", "run", "jump"]
Point = Tuple[float, float]
ALL_DIRECTIONS: Tuple[DirectionName, ...] = (
    "front",
    "back",
    "left",
    "right",
    "front_left",
    "front_right",
    "back_left",
    "back_right",
)
SIDE_DIRECTIONS = {"left", "right", "front_left", "front_right", "back_left", "back_right"}


class EngineError(ValueError):
    """Base validation/runtime error for Phase 1 engine."""


@dataclass(frozen=True)
class Region:
    x: int
    y: int
    w: int
    h: int

    @property
    def center(self) -> Point:
        return self.x + (self.w / 2.0), self.y + (self.h / 2.0)

    @property
    def top_center(self) -> Point:
        return self.x + (self.w / 2.0), float(self.y)

    @property
    def bottom_center(self) -> Point:
        return self.x + (self.w / 2.0), float(self.y + self.h)

    @property
    def right_center(self) -> Point:
        return float(self.x + self.w), self.y + (self.h / 2.0)

    @property
    def left_center(self) -> Point:
        return float(self.x), self.y + (self.h / 2.0)

    def as_dict(self) -> Dict[str, int]:
        return {"x": self.x, "y": self.y, "w": self.w, "h": self.h}


@dataclass(frozen=True)
class OutputConfig:
    frame_width: int = 512
    frame_height: int = 512
    fps: int = 12
    scale: float = 1.0
    gif_preview: bool = True


@dataclass(frozen=True)
class ManualCorrection:
    x: float = 0.0
    y: float = 0.0
    rotation_offset: float = 0.0
    scale_offset: float = 1.0
    pivot_x: float = 0.0
    pivot_y: float = 0.0

    def as_dict(self) -> Dict[str, float]:
        return {
            "x": self.x,
            "y": self.y,
            "rotationOffset": self.rotation_offset,
            "scaleOffset": self.scale_offset,
            "pivotX": self.pivot_x,
            "pivotY": self.pivot_y,
        }


@dataclass(frozen=True)
class MotionTuning:
    stride_scale: float = 1.0
    leg_swing_scale: float = 1.0
    arm_swing_scale: float = 1.0
    pelvis_bob_scale: float = 1.0
    foot_rotation_scale: float = 1.0

    def as_dict(self) -> Dict[str, float]:
        return {
            "strideScale": self.stride_scale,
            "legSwingScale": self.leg_swing_scale,
            "armSwingScale": self.arm_swing_scale,
            "pelvisBobScale": self.pelvis_bob_scale,
            "footRotationScale": self.foot_rotation_scale,
        }


@dataclass(frozen=True)
class CharacterConfig:
    character_id: str
    skeleton_type: Literal["human"]
    view_mode: ViewName
    output: OutputConfig
    part_regions: Dict[ViewName, Dict[str, Region]]
    manual_corrections: Dict[ViewName, Dict[str, ManualCorrection]] = field(default_factory=dict)
    motion_profile: Dict[str, MotionTuning] = field(default_factory=dict)


@dataclass(frozen=True)
class CharacterInput:
    character_id: str
    root: Path
    view_paths: Dict[ViewName, Path]
    available_directions: List[ViewName]
    skipped_directions: List[ViewName]
    config_path: Path
    config: CharacterConfig


@dataclass(frozen=True)
class Joint:
    id: str
    x: float
    y: float
    rotation_offset: float = 0.0
    scale_offset: float = 1.0

    def as_dict(self) -> Dict[str, float | str]:
        return {
            "id": self.id,
            "x": round(self.x, 3),
            "y": round(self.y, 3),
            "rotationOffset": round(self.rotation_offset, 3),
            "scaleOffset": round(self.scale_offset, 4),
        }


@dataclass(frozen=True)
class Bone:
    id: str
    parent: Optional[str]
    start_joint: str
    end_joint: str

    def as_dict(self) -> Dict[str, Optional[str]]:
        return {
            "id": self.id,
            "parent": self.parent,
            "startJoint": self.start_joint,
            "endJoint": self.end_joint,
        }


@dataclass(frozen=True)
class Skeleton:
    skeleton_type: Literal["human"]
    view: ViewName
    joints: Dict[str, Joint]
    bones: Dict[str, Bone]

    def as_dict(self) -> Dict[str, object]:
        return {
            "type": self.skeleton_type,
            "view": self.view,
            "joints": {name: joint.as_dict() for name, joint in self.joints.items()},
            "bones": {name: bone.as_dict() for name, bone in self.bones.items()},
        }


@dataclass(frozen=True)
class Part:
    id: str
    view: ViewName
    image: Image.Image
    region: Region
    bone_id: str
    pivot: Point
    anchor: str
    layer_order: int
    rotation_offset: float = 0.0
    scale_offset: float = 1.0

    def as_metadata(self) -> Dict[str, object]:
        return {
            "id": self.id,
            "view": self.view,
            "region": self.region.as_dict(),
            "boneId": self.bone_id,
            "pivot": {"x": round(self.pivot[0], 3), "y": round(self.pivot[1], 3)},
            "anchor": self.anchor,
            "layerOrder": self.layer_order,
            "rotationOffset": round(self.rotation_offset, 3),
            "scaleOffset": round(self.scale_offset, 4),
        }


@dataclass(frozen=True)
class AnimationResult:
    direction: ViewName
    name: AnimationName
    fps: int
    frames: List[Image.Image]
    metadata: Dict[str, object]


@dataclass(frozen=True)
class BuildResult:
    character_id: str
    output_root: Path
    frame_dirs: Dict[str, Path]
    spritesheets: Dict[str, Path]
    gifs: Dict[str, Path]
    metadata_files: Dict[str, Path]
    zip_path: Path
