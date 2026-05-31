"""Pydantic request/response schemas for the Character Animation Engine API."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


# ── Character ─────────────────────────────────────────────────────

class ProcessResponse(BaseModel):
    character_id:   str
    animations:     List[str]
    frame_size:     Dict[str, int]
    landmark_count: int
    available_poses: List[str] = Field(default_factory=list)
    animation_pose_sources: Dict[str, str] = Field(default_factory=dict)
    animation_methods: Dict[str, str] = Field(default_factory=dict)
    outline_model: Dict[str, Any] = Field(default_factory=dict)
    rig25d_model: Dict[str, Any] = Field(default_factory=dict)
    modular_rig: Dict[str, Any] = Field(default_factory=dict)
    message:        str = "Character processed successfully"


class CharacterInfoResponse(BaseModel):
    character_id:   str
    image_size:     Dict[str, int]
    animations:     Dict[str, Any]
    skeleton:       Dict[str, Any]
    rig:            Dict[str, Any]
    layers:         List[Dict[str, Any]] = Field(default_factory=list)
    active_effects: List[str]
    dress_slots:    List[str]
    has_weapon:     bool
    available_poses: List[str] = Field(default_factory=list)
    animation_pose_sources: Dict[str, str] = Field(default_factory=dict)
    animation_methods: Dict[str, str] = Field(default_factory=dict)
    outline_model: Dict[str, Any] = Field(default_factory=dict)
    rig25d_model: Dict[str, Any] = Field(default_factory=dict)
    modular_rig: Dict[str, Any] = Field(default_factory=dict)


# ── Dress ─────────────────────────────────────────────────────────

class SkeletonJointUpdate(BaseModel):
    x:       Optional[float] = None
    y:       Optional[float] = None
    visible: bool = True
    locked:  bool = False


class SkeletonUpdateRequest(BaseModel):
    joints:     Dict[str, SkeletonJointUpdate]
    regenerate: bool = True


class SkeletonResponse(BaseModel):
    character_id: str
    revision:     int
    image_size:   Dict[str, int]
    skeleton:     Dict[str, Any]
    layers:       List[Dict[str, Any]] = Field(default_factory=list)
    outline_model: Dict[str, Any] = Field(default_factory=dict)
    rig25d_model: Dict[str, Any] = Field(default_factory=dict)
    modular_rig: Dict[str, Any] = Field(default_factory=dict)


class LayerUpdateRequest(BaseModel):
    name:         Optional[str] = None
    visible:      Optional[bool] = None
    locked:       Optional[bool] = None
    order:        Optional[int] = None
    bone:         Optional[str] = None
    anchor_joint: Optional[str] = None
    regenerate:   bool = True


class LayerResponse(BaseModel):
    character_id: str
    revision:     int
    layers:       List[Dict[str, Any]]


class DressApplyResponse(BaseModel):
    message:      str
    character_id: str
    slot:         str
    anchor:       str


# ── Weapon ────────────────────────────────────────────────────────

class WeaponAttachResponse(BaseModel):
    message:      str
    character_id: str
    hand:         str
    glow_enabled: bool


# ── Effect ────────────────────────────────────────────────────────

class EffectRequest(BaseModel):
    name:      str   = Field(..., description="aura | fire | ice | electric | dark | holy | ghost | blood | smoke")
    intensity: float = Field(1.0, ge=0.0, le=3.0)
    color:     Optional[List[int]] = Field(None, description="[R, G, B] or [R, G, B, A]")
    speed:     float = Field(1.0, ge=0.1, le=5.0)


class EffectResponse(BaseModel):
    message:        str
    character_id:   str
    active_effects: List[str]


# ── Export ────────────────────────────────────────────────────────

class ExportSpritesheetRequest(BaseModel):
    character_id:  str
    frames_per_row: int = Field(8, ge=1, le=32)


class ExportGifRequest(BaseModel):
    character_id:   str
    animation_name: str


class ExportMetadataResponse(BaseModel):
    character_id: str
    metadata:     Dict[str, Any]
