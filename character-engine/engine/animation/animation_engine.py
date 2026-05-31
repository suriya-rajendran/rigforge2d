"""
Animation Engine
Generates animation frames from a static character image
Uses bone transforms to move body parts per frame
Supports: idle, walk, run, jump, dash, attack, hurt, death
"""

from PIL import Image, ImageDraw, ImageFilter
import numpy as np
import cv2
from dataclasses import dataclass, field
from copy import deepcopy
from typing import Any, Mapping, List, Optional
import math

from engine.detection.body_detector import BodyLandmarks
from engine.layers.layer_system import CharacterLayer
from engine.renderer.bone_renderer import BoneRenderer
from engine.rigging.skeleton import update_skeleton_rig


@dataclass
class AnimationConfig:
    """Configuration for a single animation."""
    name:        str
    frame_count: int
    fps:         int  = 12
    loop:        bool = True


@dataclass
class BoneTransform:
    """Transform applied to a body region per frame."""
    region:      str          # body part name
    rotate:      float = 0.0  # rotation in degrees
    translate_x: float = 0.0  # horizontal offset pixels
    translate_y: float = 0.0  # vertical offset pixels
    scale_x:     float = 1.0
    scale_y:     float = 1.0


@dataclass
class AnimationFrame:
    """One frame of animation — list of bone transforms."""
    frame_index: int
    transforms:  List[BoneTransform] = field(default_factory=list)


# ─────────────────────────────────────────────────
# ANIMATION DEFINITIONS
# All animations defined as transform sequences
# ─────────────────────────────────────────────────

ANIMATION_LIBRARY = {

    "idle": {
        "fps": 8,
        "loop": True,
        "frames": [
            # Frame 0 — base position
            {"body_y": 0.0,  "head_y": 0.0},
            # Frame 1 — slight breathe up
            {"body_y": -1.5, "head_y": -1.0},
            # Frame 2 — hold
            {"body_y": -2.0, "head_y": -1.5},
            # Frame 3 — breathe up more
            {"body_y": -1.5, "head_y": -1.0},
            # Frame 4 — return
            {"body_y": 0.0,  "head_y": 0.0},
            # Frame 5 — breathe down slightly
            {"body_y": 1.0,  "head_y": 0.5},
            # Frame 6 — hold
            {"body_y": 1.0,  "head_y": 0.5},
            # Frame 7 — return
            {"body_y": 0.0,  "head_y": 0.0},
        ]
    },

    "walk": {
        "fps": 12,
        "loop": True,
        "frames": [
            # Right half of cycle — body sways right
            {"body_x":  0, "body_y":  0, "lean":  0, "bob":  0},
            {"body_x":  3, "body_y": -2, "lean":  4, "bob": -1},
            {"body_x":  5, "body_y": -3, "lean":  6, "bob": -2},
            {"body_x":  3, "body_y": -1, "lean":  4, "bob": -1},
            # Left half of cycle — body sways left (mirror)
            {"body_x":  0, "body_y":  0, "lean":  0, "bob":  0},
            {"body_x": -3, "body_y": -2, "lean": -4, "bob": -1},
            {"body_x": -5, "body_y": -3, "lean": -6, "bob": -2},
            {"body_x": -3, "body_y": -1, "lean": -4, "bob": -1},
        ]
    },

    "run": {
        "fps": 16,
        "loop": True,
        "frames": [
            # Right half — body sways right, stronger lean forward
            {"body_x":  0, "body_y":  0, "lean": 15, "bob":  0},
            {"body_x":  4, "body_y": -4, "lean": 18, "bob": -3},
            {"body_x":  7, "body_y": -6, "lean": 20, "bob": -5},
            {"body_x":  4, "body_y": -4, "lean": 18, "bob": -3},
            # Left half — body sways left, symmetric lean
            {"body_x":  0, "body_y":  0, "lean": 15, "bob":  0},
            {"body_x": -4, "body_y": -4, "lean": 12, "bob": -3},
            {"body_x": -7, "body_y": -6, "lean": 10, "bob": -5},
            {"body_x": -4, "body_y": -4, "lean": 12, "bob": -3},
        ]
    },

    "jump": {
        "fps": 12,
        "loop": False,
        "frames": [
            {"body_y":  4,  "squash_y": 1.1, "squash_x": 0.9, "lean":  0},
            {"body_y":  0,  "squash_y": 1.0, "squash_x": 1.0, "lean": -5},
            {"body_y": -10, "squash_y": 0.9, "squash_x": 1.1, "lean":-10},
            {"body_y": -18, "squash_y": 0.85,"squash_x": 1.15,"lean":-12},
            {"body_y": -22, "squash_y": 0.85,"squash_x": 1.15,"lean":-12},
            {"body_y": -18, "squash_y": 0.9, "squash_x": 1.1, "lean": -8},
            {"body_y":  -8, "squash_y": 1.0, "squash_x": 1.0, "lean": -4},
            {"body_y":   4, "squash_y": 1.15,"squash_x": 0.88,"lean":  0},
            {"body_y":   2, "squash_y": 1.1, "squash_x": 0.92,"lean":  0},
            {"body_y":   0, "squash_y": 1.0, "squash_x": 1.0, "lean":  0},
        ]
    },

    "dash": {
        "fps": 15,
        "loop": False,
        "frames": [
            {"body_x":  0, "body_y":  0, "lean": 10, "squash_x": 1.0, "squash_y": 1.0},
            {"body_x":  8, "body_y": -2, "lean": 25, "squash_x": 1.3, "squash_y": 0.7},
            {"body_x": 18, "body_y": -3, "lean": 35, "squash_x": 1.5, "squash_y": 0.6},
            {"body_x": 28, "body_y": -2, "lean": 35, "squash_x": 1.5, "squash_y": 0.6},
            {"body_x": 36, "body_y": -1, "lean": 30, "squash_x": 1.3, "squash_y": 0.75},
            {"body_x": 40, "body_y":  0, "lean": 20, "squash_x": 1.1, "squash_y": 0.9},
        ]
    },

    "attack_1": {
        "fps": 15,
        "loop": False,
        "frames": [
            # Wind up
            {"body_x": -3, "body_y":  0, "lean": -5, "arm_rotate": -30},
            {"body_x": -5, "body_y": -1, "lean": -8, "arm_rotate": -60},
            {"body_x": -4, "body_y": -2, "lean":-10, "arm_rotate": -90},
            # Strike
            {"body_x": 10, "body_y":  0, "lean": 20, "arm_rotate":  30},
            {"body_x": 15, "body_y":  0, "lean": 25, "arm_rotate":  60},
            {"body_x": 12, "body_y":  0, "lean": 20, "arm_rotate":  45},
            # Recovery
            {"body_x":  5, "body_y":  0, "lean": 10, "arm_rotate":  20},
            {"body_x":  0, "body_y":  0, "lean":  0, "arm_rotate":   0},
        ]
    },

    "attack_2": {
        "fps": 15,
        "loop": False,
        "frames": [
            {"body_x":  0, "body_y":  0, "lean":  5, "arm_rotate":  0},
            {"body_x":  5, "body_y": -3, "lean": 15, "arm_rotate": 45},
            {"body_x": 12, "body_y": -5, "lean": 25, "arm_rotate": 90},
            {"body_x": 18, "body_y": -3, "lean": 30, "arm_rotate":120},
            {"body_x": 15, "body_y":  0, "lean": 25, "arm_rotate": 90},
            {"body_x":  8, "body_y":  0, "lean": 15, "arm_rotate": 45},
            {"body_x":  0, "body_y":  0, "lean":  0, "arm_rotate":  0},
        ]
    },

    "hurt": {
        "fps": 12,
        "loop": False,
        "frames": [
            {"body_x":  0,  "body_y": 0,  "lean":   0, "flash": False},
            {"body_x": -8,  "body_y": 2,  "lean": -15, "flash": True},
            {"body_x": -12, "body_y": 3,  "lean": -20, "flash": True},
            {"body_x": -10, "body_y": 2,  "lean": -15, "flash": False},
            {"body_x":  -5, "body_y": 1,  "lean":  -8, "flash": False},
            {"body_x":   0, "body_y": 0,  "lean":   0, "flash": False},
        ]
    },

    "death": {
        "fps": 10,
        "loop": False,
        "frames": [
            {"body_x":  0,  "body_y":  0, "lean":  0,  "opacity": 1.0},
            {"body_x": -5,  "body_y":  2, "lean": -10, "opacity": 1.0},
            {"body_x": -12, "body_y":  5, "lean": -25, "opacity": 1.0},
            {"body_x": -20, "body_y": 10, "lean": -45, "opacity": 1.0},
            {"body_x": -25, "body_y": 15, "lean": -65, "opacity": 0.9},
            {"body_x": -28, "body_y": 18, "lean": -80, "opacity": 0.7},
            {"body_x": -30, "body_y": 20, "lean": -90, "opacity": 0.5},
            {"body_x": -30, "body_y": 20, "lean": -90, "opacity": 0.3},
            {"body_x": -30, "body_y": 20, "lean": -90, "opacity": 0.1},
            {"body_x": -30, "body_y": 20, "lean": -90, "opacity": 0.0},
        ]
    },
}


class AnimationEngine:
    """
    Generates animation frames from static character image.
    Applies bone transforms per frame using affine transforms.
    """

    def __init__(self, sprite_width: int = 200, sprite_height: int = 300):
        self.sprite_width  = sprite_width
        self.sprite_height = sprite_height

    def generate_animation(
        self,
        character_image: Image.Image,
        landmarks: BodyLandmarks,
        animation_name: str,
        parts_reference: Optional[Image.Image] = None,
        source_pose_id: Optional[str] = None,
    ) -> List[Image.Image]:
        """
        Generates all frames for a given animation.

        Args:
            character_image: Clean PNG with transparent background
            landmarks:       Detected body landmarks
            animation_name:  Name from ANIMATION_LIBRARY

        Returns:
            List of PIL Images — one per frame
        """
        if animation_name not in ANIMATION_LIBRARY:
            raise ValueError(f"Unknown animation: {animation_name}")

        anim_data = ANIMATION_LIBRARY[animation_name]
        character = self._resize_to_sprite(character_image)

        if animation_name == "idle":
            simple_idle = self._generate_simple_humanoid_idle_cycle(character, landmarks)
            if simple_idle:
                return simple_idle
        if animation_name == "walk":
            side_arm_study = self._generate_side_walk_arm_study_cycle(character, landmarks)
            if side_arm_study:
                return side_arm_study
            simple_walk = self._generate_simple_humanoid_walk_cycle(character, landmarks)
            if simple_walk:
                return simple_walk
            return self._generate_side_walk_cycle(character, landmarks, run=False)
        if animation_name == "run":
            return self._generate_side_walk_cycle(character, landmarks, run=True)
        if animation_name == "jump":
            return self.generate_connected_jump_animation(character, landmarks)
        if animation_name in {"attack_1", "attack_2"}:
            return self.generate_connected_attack_animation(character, landmarks, heavy=animation_name == "attack_2")
        if animation_name in {"dash", "hurt", "death"}:
            return self._generate_pose_timing_animation(character, animation_name)

        frames    = []

        for i, frame_data in enumerate(anim_data["frames"]):
            frame = self._generate_frame(character, landmarks, frame_data, i)
            frames.append(frame)

        return frames

    def _generate_pose_timing_animation(
        self,
        character: Image.Image,
        animation_name: str,
    ) -> List[Image.Image]:
        """Animate an already uploaded action pose without distorting the pose artwork."""
        anim_data = ANIMATION_LIBRARY[animation_name]
        frames: List[Image.Image] = []
        for frame_data in anim_data["frames"]:
            tx = float(frame_data.get("body_x", 0.0))
            ty = float(frame_data.get("body_y", 0.0))
            if animation_name == "dash":
                tx *= 0.75
                ty *= 0.35
            elif animation_name in {"attack_1", "attack_2"}:
                tx *= 0.45
                ty *= 0.35
            elif animation_name == "jump":
                tx *= 0.25
                ty *= 0.75
            elif animation_name == "hurt":
                tx *= 0.45
                ty *= 0.5
            elif animation_name == "death":
                tx *= 0.15
                ty *= 0.15

            tx, ty = self._safe_translation_for_canvas(character, tx, ty)
            frame = self._translate_layer_full(character, tx, ty)
            opacity = float(frame_data.get("opacity", 1.0))
            if opacity < 1.0:
                frame = self._apply_frame_opacity(frame, opacity)
            if frame_data.get("flash", False):
                frame = Image.fromarray(self._apply_flash(np.array(frame.convert("RGBA"), dtype=np.float32)).astype(np.uint8), "RGBA")
            frames.append(frame)
        return frames

    def _safe_translation_for_canvas(
        self,
        image: Image.Image,
        dx: float,
        dy: float,
        margin: int = 2,
    ) -> tuple[float, float]:
        bbox = image.convert("RGBA").getbbox()
        if bbox is None:
            return dx, dy

        left, top, right, bottom = bbox
        if left + dx < margin:
            dx = margin - left
        if right + dx > self.sprite_width - margin:
            dx = self.sprite_width - margin - right
        if top + dy < margin:
            dy = margin - top
        if bottom + dy > self.sprite_height - margin:
            dy = self.sprite_height - margin - bottom
        return dx, dy

    def generate_all_animations(
        self,
        character_image: Image.Image,
        landmarks: BodyLandmarks
    ) -> dict:
        """
        Generates ALL animations for a character.
        Returns dict of animation_name -> List[frames]
        """
        results = {}
        for anim_name in ANIMATION_LIBRARY.keys():
            try:
                frames = self.generate_animation(character_image, landmarks, anim_name)
                results[anim_name] = frames
            except Exception as e:
                print(f"Warning: Failed to generate {anim_name}: {e}")
        return results

    def generate_connected_walk_animation(
        self,
        character_image: Image.Image,
        landmarks: BodyLandmarks,
        run: bool = False,
    ) -> List[Image.Image]:
        """Generate connected walk/run frames from the full sprite and skeleton."""
        character = self._resize_to_sprite(character_image)
        frame_count = 8
        return [
            self._deform_side_walk_frame(
                character,
                landmarks,
                (frame_index / frame_count) * math.tau,
                stride=24.0 if run else 16.0,
                upper_sway=11.0 if run else 8.0,
                bob_amount=4.0 if run else 2.6,
                lean_amount=13.0 if run else 8.0,
                foot_lift=13.0 if run else 9.0,
            )
            for frame_index in range(frame_count)
        ]

    def generate_connected_jump_animation(
        self,
        character_image: Image.Image,
        landmarks: BodyLandmarks,
    ) -> List[Image.Image]:
        """Generate jump as one connected body: crouch, lift, hang, land."""
        character = self._resize_to_sprite(character_image)
        frames: List[Image.Image] = []
        frame_payloads = ANIMATION_LIBRARY["jump"]["frames"]
        for index, frame_data in enumerate(frame_payloads):
            t = index / max(1, len(frame_payloads) - 1)
            lift = float(frame_data.get("body_y", 0.0))
            crouch = 1.0 if index in {0, len(frame_payloads) - 2} else 0.0
            tuck = math.sin(min(1.0, max(0.0, t)) * math.pi)
            frames.append(
                self._deform_jump_frame(
                    character,
                    landmarks,
                    lift=lift,
                    crouch=crouch,
                    tuck=tuck,
                )
            )
        return frames

    def generate_connected_attack_animation(
        self,
        character_image: Image.Image,
        landmarks: BodyLandmarks,
        heavy: bool = False,
    ) -> List[Image.Image]:
        """Generate attack as connected anticipation, strike, recover."""
        character = self._resize_to_sprite(character_image)
        frames = []
        payloads = ANIMATION_LIBRARY["attack_2" if heavy else "attack_1"]["frames"]
        for index, frame_data in enumerate(payloads):
            progress = index / max(1, len(payloads) - 1)
            strike = 1.0 if 0.35 <= progress <= 0.70 else 0.0
            if progress < 0.35:
                windup = progress / 0.35
                strike_power = -windup
            elif progress <= 0.70:
                strike_power = 1.0
            else:
                strike_power = max(0.0, 1.0 - ((progress - 0.70) / 0.30))
            frames.append(
                self._deform_attack_frame(
                    character,
                    landmarks,
                    body_x=float(frame_data.get("body_x", 0.0)) * (0.35 if not heavy else 0.45),
                    body_y=float(frame_data.get("body_y", 0.0)) * 0.25,
                    strike_power=strike_power,
                    heavy=heavy,
                )
            )
        return frames

    def generate_rig_animation(
        self,
        layers: List[CharacterLayer],
        source_skeleton: Mapping[str, Any],
        shared_skeleton: Mapping[str, Any],
        animation_name: str,
    ) -> List[Image.Image]:
        """Render frames by moving skeleton joints and recomposing body-part layers."""
        if animation_name not in ANIMATION_LIBRARY:
            raise ValueError(f"Unknown animation: {animation_name}")

        renderer = BoneRenderer()
        frames: List[Image.Image] = []
        anim_data = ANIMATION_LIBRARY[animation_name]
        frame_payloads = anim_data["frames"]

        for index, frame_data in enumerate(frame_payloads):
            phase = (index / max(1, len(frame_payloads))) * math.tau
            target = self._target_rig_for_frame(shared_skeleton, animation_name, frame_data, phase)
            frame = renderer.render(layers, source_skeleton, target, (self.sprite_width, self.sprite_height))
            if float(frame_data.get("opacity", 1.0)) < 1.0:
                frame = self._apply_frame_opacity(frame, float(frame_data["opacity"]))
            if frame_data.get("flash", False):
                frame = Image.fromarray(self._apply_flash(np.array(frame.convert("RGBA"), dtype=np.float32)).astype(np.uint8), "RGBA")
            frames.append(frame)

        return frames

    def _target_rig_for_frame(
        self,
        base_skeleton: Mapping[str, Any],
        animation_name: str,
        frame_data: Mapping[str, Any],
        phase: float,
    ) -> Mapping[str, Any]:
        rig = deepcopy(dict(base_skeleton))
        joints = rig.get("joints", {})
        if not isinstance(joints, dict):
            return rig

        tx = float(frame_data.get("body_x", 0.0))
        ty = float(frame_data.get("body_y", frame_data.get("bob", 0.0)))
        self._translate_joints(joints, tx, ty)

        lean = float(frame_data.get("lean", 0.0))
        if lean:
            self._rotate_joints(joints, self._joint_point(joints, "left_hip", self._canvas_center()), lean, list(joints.keys()))

        if animation_name in ("walk", "run"):
            amp = 30.0 if animation_name == "walk" else 42.0
            arm_amp = 28.0 if animation_name == "walk" else 38.0
            lift = 8.0 if animation_name == "walk" else 13.0
            swing = math.sin(phase)
            counter = math.sin(phase + math.pi)
            left_lift = max(0.0, swing)
            right_lift = max(0.0, counter)
            knee_bend = 58.0 if animation_name == "walk" else 78.0
            stride = 14.0 if animation_name == "walk" else 22.0
            shoulder_sway = 6.0 * counter if animation_name == "walk" else 9.0 * counter
            hip_sway = 5.0 * swing if animation_name == "walk" else 8.0 * swing
            torso_bob = -abs(math.sin(phase * 2.0)) * (3.0 if animation_name == "walk" else 5.0)
            upper_lean = (7.0 if animation_name == "walk" else 11.0) * counter
            self._translate_named(
                joints,
                [
                    "nose", "left_eye", "right_eye", "left_ear", "right_ear",
                    "left_shoulder", "right_shoulder",
                ],
                shoulder_sway,
                torso_bob,
            )
            self._translate_named(
                joints,
                ["left_hip", "right_hip"],
                hip_sway,
                torso_bob * 0.45,
            )
            hip_center = self._midpoint(
                self._joint_point(joints, "left_hip", self._canvas_center()),
                self._joint_point(joints, "right_hip", self._canvas_center()),
            )
            self._rotate_joints(
                joints,
                hip_center,
                upper_lean,
                [
                    "nose", "left_eye", "right_eye", "left_ear", "right_ear",
                    "left_shoulder", "right_shoulder",
                    "left_elbow", "right_elbow",
                    "left_wrist", "right_wrist",
                    "left_index", "right_index", "left_pinky", "right_pinky",
                    "left_thumb", "right_thumb",
                ],
            )
            self._rotate_limb(joints, "left_hip", ["left_knee", "left_ankle", "left_heel", "left_foot_index"], amp * swing)
            self._rotate_limb(joints, "right_hip", ["right_knee", "right_ankle", "right_heel", "right_foot_index"], amp * counter)
            self._translate_named(joints, ["left_knee"], stride * 0.42 * swing, -left_lift * 4.0)
            self._translate_named(joints, ["right_knee"], stride * 0.42 * counter, -right_lift * 4.0)
            self._rotate_limb(joints, "left_knee", ["left_ankle", "left_heel", "left_foot_index"], -knee_bend * left_lift)
            self._rotate_limb(joints, "right_knee", ["right_ankle", "right_heel", "right_foot_index"], -knee_bend * right_lift)
            self._rotate_limb(joints, "left_ankle", ["left_heel", "left_foot_index"], 18.0 * left_lift)
            self._rotate_limb(joints, "right_ankle", ["right_heel", "right_foot_index"], 18.0 * right_lift)
            self._translate_named(joints, ["left_ankle", "left_heel", "left_foot_index"], stride * swing, 0)
            self._translate_named(joints, ["right_ankle", "right_heel", "right_foot_index"], stride * counter, 0)
            self._rotate_limb(joints, "left_shoulder", ["left_elbow", "left_wrist", "left_index", "left_pinky", "left_thumb"], arm_amp * counter)
            self._rotate_limb(joints, "right_shoulder", ["right_elbow", "right_wrist", "right_index", "right_pinky", "right_thumb"], arm_amp * swing)
            self._rotate_limb(joints, "left_elbow", ["left_wrist", "left_index", "left_pinky", "left_thumb"], -arm_amp * 0.85 * max(0.0, counter))
            self._rotate_limb(joints, "right_elbow", ["right_wrist", "right_index", "right_pinky", "right_thumb"], -arm_amp * 0.85 * max(0.0, swing))
            self._translate_named(joints, ["left_ankle", "left_heel", "left_foot_index"], 0, -lift * left_lift)
            self._translate_named(joints, ["right_ankle", "right_heel", "right_foot_index"], 0, -lift * right_lift)
        elif animation_name in ("attack_1", "attack_2"):
            arm_rotate = float(frame_data.get("arm_rotate", 0.0))
            self._rotate_limb(joints, "right_shoulder", ["right_elbow", "right_wrist", "right_index", "right_pinky", "right_thumb"], arm_rotate)
            self._rotate_limb(joints, "right_elbow", ["right_wrist", "right_index", "right_pinky", "right_thumb"], arm_rotate * 0.35)
        elif animation_name == "jump":
            tuck = min(22.0, abs(float(frame_data.get("body_y", 0.0))) * 1.2)
            self._rotate_limb(joints, "left_hip", ["left_knee", "left_ankle", "left_heel", "left_foot_index"], -tuck)
            self._rotate_limb(joints, "right_hip", ["right_knee", "right_ankle", "right_heel", "right_foot_index"], tuck)
            self._rotate_limb(joints, "left_shoulder", ["left_elbow", "left_wrist", "left_index", "left_pinky", "left_thumb"], -tuck * 0.5)
            self._rotate_limb(joints, "right_shoulder", ["right_elbow", "right_wrist", "right_index", "right_pinky", "right_thumb"], tuck * 0.5)
        elif animation_name == "death":
            self._rotate_joints(joints, self._joint_point(joints, "left_hip", self._canvas_center()), float(frame_data.get("lean", 0.0)), list(joints.keys()))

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
        return update_skeleton_rig(rig, updates)

    def _translate_joints(self, joints: dict, dx: float, dy: float) -> None:
        for payload in joints.values():
            if not isinstance(payload, dict) or payload.get("x") is None or payload.get("y") is None:
                continue
            payload["x"] = int(round(float(payload["x"]) + dx))
            payload["y"] = int(round(float(payload["y"]) + dy))

    def _translate_named(self, joints: dict, names: List[str], dx: float, dy: float) -> None:
        for name in names:
            payload = joints.get(name)
            if not isinstance(payload, dict) or payload.get("x") is None or payload.get("y") is None:
                continue
            payload["x"] = int(round(float(payload["x"]) + dx))
            payload["y"] = int(round(float(payload["y"]) + dy))

    def _rotate_limb(self, joints: dict, pivot_name: str, child_names: List[str], angle: float) -> None:
        pivot = self._joint_point(joints, pivot_name, None)
        if pivot is None:
            return
        self._rotate_joints(joints, pivot, angle, child_names)

    def _rotate_joints(self, joints: dict, pivot: tuple[int, int], angle: float, names: List[str]) -> None:
        if not angle:
            return
        rad = math.radians(angle)
        cos_a = math.cos(rad)
        sin_a = math.sin(rad)
        px, py = pivot
        for name in names:
            payload = joints.get(name)
            if not isinstance(payload, dict) or payload.get("x") is None or payload.get("y") is None:
                continue
            x = float(payload["x"]) - px
            y = float(payload["y"]) - py
            payload["x"] = int(round(px + (x * cos_a) - (y * sin_a)))
            payload["y"] = int(round(py + (x * sin_a) + (y * cos_a)))

    def _joint_point(
        self,
        joints: Mapping[str, Any],
        name: str,
        fallback: Optional[tuple[int, int]],
    ) -> Optional[tuple[int, int]]:
        payload = joints.get(name)
        if not isinstance(payload, Mapping) or payload.get("x") is None or payload.get("y") is None:
            return fallback
        return int(round(float(payload["x"]))), int(round(float(payload["y"])))

    def _midpoint(self, first: tuple[int, int], second: tuple[int, int]) -> tuple[int, int]:
        return (
            int(round((first[0] + second[0]) / 2)),
            int(round((first[1] + second[1]) / 2)),
        )

    def _canvas_center(self) -> tuple[int, int]:
        return self.sprite_width // 2, self.sprite_height // 2

    def _apply_frame_opacity(self, frame: Image.Image, opacity: float) -> Image.Image:
        rgba = np.array(frame.convert("RGBA"), dtype=np.float32)
        rgba[:, :, 3] *= max(0.0, min(1.0, opacity))
        return Image.fromarray(rgba.astype(np.uint8), "RGBA")

    def _generate_frame(
        self,
        character: Image.Image,
        landmarks: BodyLandmarks,
        frame_data: dict,
        frame_index: int
    ) -> Image.Image:
        """Generates a single animation frame."""

        # Create output canvas
        canvas = Image.new("RGBA", (self.sprite_width, self.sprite_height), (0, 0, 0, 0))

        # Get character numpy array
        char_np = np.array(character.convert("RGBA"), dtype=np.float32)
        h, w = char_np.shape[:2]

        # ── Body translation ──────────────────────────────
        tx = float(frame_data.get("body_x", 0))
        ty = float(frame_data.get("body_y", 0))

        # ── Lean (rotation around hip center) ────────────
        lean = float(frame_data.get("lean", 0))

        # ── Squash and stretch ────────────────────────────
        sx = float(frame_data.get("squash_x", 1.0))
        sy = float(frame_data.get("squash_y", 1.0))

        # ── Opacity ───────────────────────────────────────
        opacity = float(frame_data.get("opacity", 1.0))

        # ── Flash (hurt effect) ───────────────────────────
        flash = frame_data.get("flash", False)

        # Build affine transform
        center_x = w // 2
        center_y = int(h * 0.6)  # rotate around hip area

        M = self._build_transform(
            center_x, center_y,
            lean, tx, ty, sx, sy
        )

        # Apply transform
        transformed = cv2.warpAffine(
            char_np,
            M,
            (self.sprite_width, self.sprite_height),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(0, 0, 0, 0)
        )

        # Apply opacity
        if opacity < 1.0:
            transformed[:, :, 3] *= opacity

        # Apply hurt flash
        if flash:
            transformed = self._apply_flash(transformed)

        # Convert back to PIL
        frame = Image.fromarray(transformed.astype(np.uint8), "RGBA")
        canvas.paste(frame, (0, 0), frame)

        return canvas

    def _build_transform(
        self,
        cx: float, cy: float,
        angle: float,
        tx: float, ty: float,
        sx: float, sy: float
    ) -> np.ndarray:
        """Builds 2x3 affine transform matrix."""
        rad = math.radians(angle)
        cos_a = math.cos(rad)
        sin_a = math.sin(rad)

        # Combined: scale + rotate around center + translate
        M = np.float32([
            [sx * cos_a, -sy * sin_a, cx * (1 - sx * cos_a) + cy * sy * sin_a + tx],
            [sx * sin_a,  sy * cos_a, cy * (1 - sy * cos_a) - cx * sx * sin_a + ty],
        ])
        return M

    def _generate_reference_parts_walk_cycle(
        self,
        parts_reference: Image.Image,
        run: bool = False,
    ) -> List[Image.Image]:
        """Render an old-cartoon style walk from separated parts, if available."""
        parts = self._extract_reference_parts(parts_reference)
        required = {"head", "torso", "leg_a", "leg_b"}
        if not required.issubset(parts):
            return []

        frame_count = 8
        frames: List[Image.Image] = []
        for frame_index in range(frame_count):
            phase = (frame_index / frame_count) * math.tau
            frames.append(self._render_reference_parts_walk_frame(parts, phase, run=run))
        return frames

    def render_reference_parts_debug_sheet(self, parts_reference: Image.Image) -> Image.Image:
        """Return a contact sheet showing the auto-jointed parts renderer."""
        parts = self._extract_reference_parts(parts_reference)
        frames = self._generate_reference_parts_walk_cycle(parts_reference, run=False)
        if not frames:
            return Image.new("RGBA", (self.sprite_width, self.sprite_height), (0, 0, 0, 0))

        sample_indexes = [0, 1, 2, 4, 6, 7]
        sheet = Image.new(
            "RGBA",
            (self.sprite_width * len(sample_indexes), self.sprite_height),
            (255, 255, 255, 255),
        )
        for column, frame_index in enumerate(sample_indexes):
            frame = frames[frame_index].convert("RGBA")
            if column == 0:
                frame = self._draw_reference_joint_overlay(frame)
            sheet.alpha_composite(frame, (column * self.sprite_width, 0))

        return sheet

    def _draw_reference_joint_overlay(self, frame: Image.Image) -> Image.Image:
        preview = frame.copy()
        draw = ImageDraw.Draw(preview)
        joints = {
            "neck": (self.sprite_width // 2, int(self.sprite_height * 0.27)),
            "shoulder": (self.sprite_width // 2, int(self.sprite_height * 0.35)),
            "left_arm": (self.sprite_width // 2 - 28, int(self.sprite_height * 0.35) + 8),
            "right_arm": (self.sprite_width // 2 + 28, int(self.sprite_height * 0.35) + 8),
            "hip": (self.sprite_width // 2, int(self.sprite_height * 0.57)),
            "left_leg": (self.sprite_width // 2 - 12, int(self.sprite_height * 0.57) + 2),
            "right_leg": (self.sprite_width // 2 + 8, int(self.sprite_height * 0.57)),
        }
        lines = [
            ("neck", "shoulder"),
            ("shoulder", "left_arm"),
            ("shoulder", "right_arm"),
            ("shoulder", "hip"),
            ("hip", "left_leg"),
            ("hip", "right_leg"),
        ]
        for start, end in lines:
            draw.line([joints[start], joints[end]], fill=(37, 99, 235, 220), width=2)
        for point in joints.values():
            x, y = point
            draw.ellipse((x - 4, y - 4, x + 4, y + 4), fill=(124, 58, 237, 235), outline=(255, 255, 255, 255), width=2)
        return preview

    def _extract_reference_parts(self, parts_reference: Image.Image) -> dict[str, Image.Image]:
        rgba = np.array(parts_reference.convert("RGBA"), dtype=np.uint8)
        white = np.all(rgba[:, :, :3] > 246, axis=2)
        rgba[:, :, 3] = np.where(white, 0, rgba[:, :, 3]).astype(np.uint8)
        alpha = (rgba[:, :, 3] > 10).astype(np.uint8)
        count, labels, stats, _ = cv2.connectedComponentsWithStats(alpha, 8)

        components: list[dict[str, Any]] = []
        for index in range(1, count):
            x, y, w, h, area = [int(value) for value in stats[index]]
            if area < 500 or w < 12 or h < 12:
                continue
            component = np.zeros_like(rgba)
            component_mask = labels == index
            component[component_mask] = rgba[component_mask]
            crop = component[y : y + h, x : x + w].copy()
            crop[crop[:, :, 3] == 0, :3] = 0
            components.append({
                "bbox": (x, y, w, h),
                "area": area,
                "image": Image.fromarray(crop, "RGBA"),
            })

        if not components:
            return {}

        parts: dict[str, Image.Image] = {}
        components_by_area = sorted(components, key=lambda item: int(item["area"]), reverse=True)

        # Cape/back cloth is usually the largest tall cloth piece in the parts cell.
        cape_candidates = [
            item for item in components
            if item["bbox"][2] > 80 and item["bbox"][3] > 150
        ]
        if cape_candidates:
            cape = max(cape_candidates, key=lambda item: int(item["area"]))
            parts["cape"] = cape["image"]

        head_candidates = [
            item for item in components
            if item["bbox"][1] < 90 and 34 <= item["bbox"][2] <= 90 and 34 <= item["bbox"][3] <= 90
        ]
        if head_candidates:
            head = min(head_candidates, key=lambda item: item["bbox"][0])
            parts["head"] = head["image"]

        torso_candidates = [
            item for item in components
            if 50 <= item["bbox"][1] <= 120 and item["bbox"][3] >= 70 and 45 <= item["bbox"][2] <= 120
        ]
        if torso_candidates:
            torso = min(torso_candidates, key=lambda item: item["bbox"][0])
            parts["torso"] = torso["image"]

        arm_candidates = [
            item for item in components
            if 70 <= item["bbox"][1] <= 170 and item["bbox"][3] >= 45 and item["bbox"][2] <= 55
        ]
        arm_candidates = sorted(arm_candidates, key=lambda item: item["bbox"][0])
        if arm_candidates:
            parts["arm_a"] = arm_candidates[0]["image"]
        if len(arm_candidates) > 1:
            parts["arm_b"] = arm_candidates[-1]["image"]

        leg_candidates = [
            item for item in components
            if item["bbox"][1] > 210 and item["bbox"][3] >= 95 and item["bbox"][2] <= 80
        ]
        leg_candidates = sorted(leg_candidates, key=lambda item: int(item["area"]), reverse=True)
        if leg_candidates:
            parts["leg_a"] = leg_candidates[0]["image"]
        if len(leg_candidates) > 1:
            parts["leg_b"] = leg_candidates[1]["image"]

        belt_candidates = [
            item for item in components
            if 155 <= item["bbox"][1] <= 220 and item["bbox"][2] >= 50 and item["bbox"][3] <= 70
        ]
        if belt_candidates:
            parts["belt"] = max(belt_candidates, key=lambda item: int(item["area"]))["image"]

        return parts

    def _render_reference_parts_walk_frame(
        self,
        parts: dict[str, Image.Image],
        phase: float,
        run: bool = False,
    ) -> Image.Image:
        canvas = Image.new("RGBA", (self.sprite_width, self.sprite_height), (0, 0, 0, 0))
        wave = math.sin(phase)
        counter = math.sin(phase + math.pi)
        bob = -abs(math.sin(phase * 2.0)) * (1.8 if run else 1.0)

        hip = (self.sprite_width // 2, int(self.sprite_height * 0.57 + bob))
        shoulder = (self.sprite_width // 2, int(self.sprite_height * 0.35 + bob))
        neck = (self.sprite_width // 2, int(self.sprite_height * 0.27 + bob))

        if "cape" in parts:
            cape = self._fit_part(parts["cape"], target_height=176)
            self._paste_part(canvas, cape, (self.sprite_width // 2 - cape.width // 2 + 10, int(self.sprite_height * 0.25 + bob)))

        leg_a = self._fit_part(parts["leg_a"], target_height=118)
        leg_b = self._fit_part(parts["leg_b"], target_height=112)
        leg_angle = 13.0 if run else 8.0
        stride = 9.0 if run else 5.0
        lift = 5.0 if run else 3.0
        self._place_part_layer(
            canvas,
            leg_b,
            pivot_local=(leg_b.width // 2, 4),
            pivot_canvas=(hip[0] - 12, hip[1] + 2),
            angle=-leg_angle * wave,
            dx=-stride * wave * 0.25,
            dy=-lift * max(0.0, wave),
        )
        self._place_part_layer(
            canvas,
            leg_a,
            pivot_local=(leg_a.width // 2, 4),
            pivot_canvas=(hip[0] + 8, hip[1]),
            angle=leg_angle * wave,
            dx=stride * wave * 0.45,
            dy=-lift * max(0.0, counter),
        )

        torso = self._fit_part(parts["torso"], target_height=82)
        self._paste_part(canvas, torso, (self.sprite_width // 2 - torso.width // 2, shoulder[1] - 6))

        if "belt" in parts:
            belt = self._fit_part(parts["belt"], target_width=58)
            self._paste_part(canvas, belt, (self.sprite_width // 2 - belt.width // 2, hip[1] - 16))

        arm_angle = 8.0 if run else 5.0
        if "arm_b" in parts:
            arm_b = self._fit_part(parts["arm_b"], target_height=76)
            self._place_part_layer(
                canvas,
                arm_b,
                pivot_local=(arm_b.width // 2, 4),
                pivot_canvas=(shoulder[0] - 28, shoulder[1] + 8),
                angle=arm_angle * wave,
                dx=0,
                dy=0,
            )
        if "arm_a" in parts:
            arm_a = self._fit_part(parts["arm_a"], target_height=76)
            self._place_part_layer(
                canvas,
                arm_a,
                pivot_local=(arm_a.width // 2, 4),
                pivot_canvas=(shoulder[0] + 28, shoulder[1] + 8),
                angle=arm_angle * counter,
                dx=0,
                dy=0,
            )

        head = self._fit_part(parts["head"], target_height=44)
        self._paste_part(canvas, head, (neck[0] - head.width // 2, neck[1] - head.height + 8))
        return canvas

    def _fit_part(
        self,
        part: Image.Image,
        target_height: Optional[int] = None,
        target_width: Optional[int] = None,
    ) -> Image.Image:
        rgba = part.convert("RGBA")
        bbox = rgba.getbbox()
        if bbox:
            rgba = rgba.crop(bbox)
        width, height = rgba.size
        if width <= 0 or height <= 0:
            return rgba
        if target_height is not None:
            scale = target_height / height
        elif target_width is not None:
            scale = target_width / width
        else:
            scale = 1.0
        new_size = (max(1, int(round(width * scale))), max(1, int(round(height * scale))))
        return rgba.resize(new_size, Image.LANCZOS)

    def _paste_part(self, canvas: Image.Image, part: Image.Image, position: tuple[int, int]) -> None:
        canvas.alpha_composite(part, (int(round(position[0])), int(round(position[1]))))

    def _place_part_layer(
        self,
        canvas: Image.Image,
        part: Image.Image,
        pivot_local: tuple[int, int],
        pivot_canvas: tuple[int, int],
        angle: float,
        dx: float = 0.0,
        dy: float = 0.0,
    ) -> None:
        layer = Image.new("RGBA", (self.sprite_width, self.sprite_height), (0, 0, 0, 0))
        paste_x = int(round(pivot_canvas[0] - pivot_local[0] + dx))
        paste_y = int(round(pivot_canvas[1] - pivot_local[1] + dy))
        self._composite_with_offset(layer, part, paste_x, paste_y)
        rotated = layer.rotate(
            angle,
            center=pivot_canvas,
            resample=Image.BICUBIC,
            fillcolor=(0, 0, 0, 0),
        )
        canvas.alpha_composite(rotated)

    def _generate_side_walk_cycle(
        self,
        character: Image.Image,
        landmarks: BodyLandmarks,
        run: bool = False,
    ) -> List[Image.Image]:
        """Generates a side-view walk/run from inferred cutout parts."""
        frame_count = 8
        try:
            body_layer, leg_layers, arm_layers = self._build_puppet_layers(character, landmarks, erase_mode="legs")
            return [
                self._compose_side_puppet_walk_frame(
                    body_layer,
                    leg_layers,
                    arm_layers,
                    (frame_index / frame_count) * math.tau,
                    leg_swing=9.0 if run else 6.8,
                    knee_swing=5.5 if run else 3.4,
                    arm_swing=5.0 if run else 10.0,
                    stride=3.8 if run else 3.2,
                    bob_amount=1.4 if run else 0.9,
                )
                for frame_index in range(frame_count)
            ]
        except Exception:
            controls = self._build_pose_warp_controls(character, landmarks)
            if not controls:
                return [character.copy() for _ in range(frame_count)]
            return [
                self._warp_side_walk_frame(
                    character,
                    controls,
                    (frame_index / frame_count) * math.tau,
                    stride=7.0 if run else 4.5,
                    lift=3.0 if run else 1.8,
                    arm_swing=4.0 if run else 2.5,
                    bob_amount=2.5 if run else 1.2,
                )
                for frame_index in range(frame_count)
            ]

    def _generate_side_walk_arm_study_cycle(
        self,
        character: Image.Image,
        landmarks: BodyLandmarks,
    ) -> List[Image.Image]:
        """Walk teaching stage 1: side source, arms only."""
        try:
            body_layer, arm_layers = self._build_side_arm_layers(character, landmarks)
        except Exception:
            return []

        if len(arm_layers) < 2:
            return []

        frame_count = 8
        return [
            self._compose_side_walk_arm_study_frame(
                body_layer,
                arm_layers,
                (frame_index / max(1, frame_count - 1)) * math.tau,
            )
            for frame_index in range(frame_count)
        ]

    def _build_side_arm_layers(
        self,
        character: Image.Image,
        landmarks: BodyLandmarks,
    ) -> tuple[Image.Image, list[dict]]:
        rgba = character.convert("RGBA")
        alpha = np.array(rgba.getchannel("A"))
        bbox = rgba.getbbox()
        if bbox is None:
            raise ValueError("empty character")

        left, top, right, bottom = bbox
        visible_width = max(1, right - left)
        visible_height = max(1, bottom - top)
        center_x = int(round((left + right) / 2))
        y0 = max(0, int(top + visible_height * 0.23))
        y1 = min(alpha.shape[0], int(top + visible_height * 0.61))

        torso_half = max(9, int(visible_width * 0.18))
        back_mask = np.zeros_like(alpha)
        front_mask = np.zeros_like(alpha)
        back_mask[y0:y1, : max(0, center_x - torso_half)] = alpha[y0:y1, : max(0, center_x - torso_half)]
        front_mask[y0:y1, min(alpha.shape[1], center_x + torso_half) :] = alpha[
            y0:y1,
            min(alpha.shape[1], center_x + torso_half) :,
        ]

        back_mask = self._largest_limb_component(back_mask)
        front_mask = self._largest_limb_component(front_mask)
        if int(np.count_nonzero(back_mask)) < 90 or int(np.count_nonzero(front_mask)) < 90:
            return rgba.copy(), []

        back_points = [
            self._landmark_point(landmarks, "right_elbow", (center_x - torso_half * 2, int(top + visible_height * 0.42))),
            self._landmark_point(landmarks, "right_wrist", (center_x - torso_half * 3, int(top + visible_height * 0.56))),
        ]
        front_points = [
            self._landmark_point(landmarks, "left_elbow", (center_x + torso_half * 2, int(top + visible_height * 0.42))),
            self._landmark_point(landmarks, "left_wrist", (center_x + torso_half * 3, int(top + visible_height * 0.56))),
        ]
        back_pivot = back_points[0]
        front_pivot = front_points[0]
        back_motion_mask = self._skeleton_hand_motion_mask(rgba, back_mask, back_points, back_pivot)
        front_motion_mask = self._skeleton_hand_motion_mask(rgba, front_mask, front_points, front_pivot)
        if int(np.count_nonzero(back_motion_mask)) < 70 or int(np.count_nonzero(front_motion_mask)) < 70:
            return rgba.copy(), []

        static_hand_erase = np.maximum(back_motion_mask, front_motion_mask)
        body_layer = self._image_with_erased_alpha(rgba, static_hand_erase)

        return body_layer, [
            {
                "image": self._image_with_alpha(rgba, back_motion_mask),
                "pivot": self._upper_mask_pivot(back_motion_mask, back_pivot),
                "role": "back",
            },
            {
                "image": self._image_with_alpha(rgba, front_motion_mask),
                "pivot": self._upper_mask_pivot(front_motion_mask, front_pivot),
                "role": "front",
            },
        ]

    def _lower_arm_motion_mask(self, arm_mask: np.ndarray, pivot: tuple[int, int]) -> np.ndarray:
        ys, _xs = np.where(arm_mask > 10)
        if len(ys) == 0:
            return np.zeros_like(arm_mask)
        top = int(ys.min())
        bottom = int(ys.max())
        arm_height = max(1, bottom - top)
        cutoff = max(int(pivot[1] + arm_height * 0.22), int(top + arm_height * 0.38))
        motion = np.zeros_like(arm_mask)
        motion[cutoff : bottom + 1, :] = arm_mask[cutoff : bottom + 1, :]
        return self._largest_limb_component(motion)

    def _skin_hand_motion_mask(
        self,
        image: Image.Image,
        arm_mask: np.ndarray,
        pivot: tuple[int, int],
    ) -> np.ndarray:
        lower_arm = self._lower_arm_motion_mask(arm_mask, pivot)
        if int(np.count_nonzero(lower_arm)) == 0:
            return lower_arm

        rgba = np.array(image.convert("RGBA"), dtype=np.uint8)
        alpha = rgba[:, :, 3]
        rgb = rgba[:, :, :3]
        skin_like = (
            (alpha > 18)
            & (rgb[:, :, 0] > 95)
            & (rgb[:, :, 1] > 52)
            & (rgb[:, :, 2] > 32)
            & (rgb[:, :, 0] > rgb[:, :, 1] + 10)
            & (rgb[:, :, 0] > rgb[:, :, 2] + 28)
            & (rgb[:, :, 1] > rgb[:, :, 2] - 8)
        )
        hand = np.where((lower_arm > 10) & skin_like, alpha, 0).astype(np.uint8)
        hand = self._largest_limb_component(hand)
        if int(np.count_nonzero(hand)) < 45:
            return lower_arm
        return hand

    def _skeleton_hand_motion_mask(
        self,
        image: Image.Image,
        arm_mask: np.ndarray,
        points: list[tuple[int, int]],
        fallback_pivot: tuple[int, int],
    ) -> np.ndarray:
        corridor_mask = self._skeleton_corridor_motion_mask(image, arm_mask, points)
        if int(np.count_nonzero(corridor_mask)) >= 45:
            return corridor_mask

        rgba = np.array(image.convert("RGBA"), dtype=np.uint8)
        alpha = rgba[:, :, 3]
        rgb = rgba[:, :, :3]
        skin_like = (
            (alpha > 18)
            & (arm_mask > 10)
            & (rgb[:, :, 0] > 95)
            & (rgb[:, :, 1] > 52)
            & (rgb[:, :, 2] > 32)
            & (rgb[:, :, 0] > rgb[:, :, 1] + 10)
            & (rgb[:, :, 0] > rgb[:, :, 2] + 28)
            & (rgb[:, :, 1] > rgb[:, :, 2] - 8)
        )
        candidate = np.where(skin_like, alpha, 0).astype(np.uint8)
        count, labels, stats, centroids = cv2.connectedComponentsWithStats((candidate > 0).astype("uint8"), 8)
        if count <= 1:
            return self._skin_hand_motion_mask(image, arm_mask, fallback_pivot)

        seeds = [(int(x), int(y)) for x, y in points]
        chosen = set()
        for seed_x, seed_y in seeds:
            seed_x = max(0, min(candidate.shape[1] - 1, seed_x))
            seed_y = max(0, min(candidate.shape[0] - 1, seed_y))
            label = int(labels[seed_y, seed_x])
            if label > 0:
                chosen.add(label)

        if not chosen:
            def component_score(index: int) -> float:
                cx, cy = centroids[index]
                return min((cx - sx) ** 2 + (cy - sy) ** 2 for sx, sy in seeds)

            chosen.add(min(range(1, count), key=component_score))

        mask = np.zeros_like(candidate)
        for index in chosen:
            area = int(stats[index, cv2.CC_STAT_AREA])
            if area >= 20:
                mask[labels == index] = candidate[labels == index]

        mask = self._largest_limb_component(mask)
        if int(np.count_nonzero(mask)) < 35:
            return self._skin_hand_motion_mask(image, arm_mask, fallback_pivot)
        return mask

    def _skeleton_corridor_motion_mask(
        self,
        image: Image.Image,
        arm_mask: np.ndarray,
        points: list[tuple[int, int]],
    ) -> np.ndarray:
        rgba = np.array(image.convert("RGBA"), dtype=np.uint8)
        alpha = rgba[:, :, 3]
        seeds = [(int(x), int(y)) for x, y in points if x is not None and y is not None]
        if len(seeds) < 2:
            return np.zeros_like(alpha)

        corridor = np.zeros_like(alpha)
        base_size = max(1, min(self.sprite_width, self.sprite_height))
        line_thickness = max(11, int(round(base_size * 0.115)))
        wrist_radius = max(12, int(round(base_size * 0.13)))
        for start, end in zip(seeds, seeds[1:]):
            cv2.line(corridor, start, end, 255, line_thickness)
        cv2.circle(corridor, seeds[-1], wrist_radius, 255, -1)

        candidate = np.where((arm_mask > 0) & (corridor > 0) & (alpha > 0), alpha, 0).astype(np.uint8)
        count, labels, stats, centroids = cv2.connectedComponentsWithStats((candidate > 0).astype("uint8"), 8)
        if count <= 1:
            return np.zeros_like(alpha)

        wrist_x, wrist_y = seeds[-1]
        wrist_x = max(0, min(labels.shape[1] - 1, wrist_x))
        wrist_y = max(0, min(labels.shape[0] - 1, wrist_y))
        label = int(labels[wrist_y, wrist_x])
        if label <= 0:
            label = min(
                range(1, count),
                key=lambda index: (centroids[index][0] - wrist_x) ** 2 + (centroids[index][1] - wrist_y) ** 2,
            )

        mask = np.where(labels == label, candidate, 0).astype(np.uint8)
        if int(np.count_nonzero(mask)) < 45:
            return np.zeros_like(alpha)

        finger_mask = self._visible_hand_finger_mask(image, seeds)
        if int(np.count_nonzero(finger_mask)) >= 45:
            return np.where(finger_mask > 0, alpha, 0).astype(np.uint8)

        lower_zone = self._lower_arm_alpha_zone(alpha, arm_mask, seeds)
        mask = self._grow_mask_through_visible_alpha(mask, lower_zone)
        return np.where(mask > 0, alpha, 0).astype(np.uint8)

    def _visible_hand_finger_mask(
        self,
        image: Image.Image,
        points: list[tuple[int, int]],
    ) -> np.ndarray:
        rgba = np.array(image.convert("RGBA"), dtype=np.uint8)
        alpha = rgba[:, :, 3]
        rgb = rgba[:, :, :3]
        elbow_x, elbow_y = points[-2]
        wrist_x, wrist_y = points[-1]
        base_size = max(1, min(self.sprite_width, self.sprite_height))
        pad = max(18, int(round(base_size * 0.11)))

        min_x = max(0, min(elbow_x, wrist_x) - pad)
        max_x = min(alpha.shape[1], max(elbow_x, wrist_x) + pad + 1)
        min_y = max(0, min(elbow_y, wrist_y) - pad)
        max_y = min(alpha.shape[0], max(elbow_y, wrist_y) + pad + 1)

        r = rgb[:, :, 0].astype(np.int16)
        g = rgb[:, :, 1].astype(np.int16)
        b = rgb[:, :, 2].astype(np.int16)
        skin_like = (
            (alpha > 0)
            & (r > 85)
            & (g > 45)
            & (b > 22)
            & (r > g + 14)
            & (g > b + 14)
            & (g < b + 78)
            & (b > g - 75)
        )

        window = np.zeros_like(alpha, dtype=bool)
        window[min_y:max_y, min_x:max_x] = True
        core = np.where(window & skin_like, 255, 0).astype(np.uint8)
        if int(np.count_nonzero(core)) < 12:
            return np.zeros_like(alpha)

        outline_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        outline = cv2.dilate((core > 0).astype("uint8"), outline_kernel, iterations=1) > 0
        mask = np.where((core > 0) | (outline & window & (alpha > 0)), 255, 0).astype(np.uint8)

        count, labels, stats, centroids = cv2.connectedComponentsWithStats((mask > 0).astype("uint8"), 8)
        if count <= 1:
            return mask

        wrist_x = max(0, min(mask.shape[1] - 1, int(wrist_x)))
        wrist_y = max(0, min(mask.shape[0] - 1, int(wrist_y)))
        label = int(labels[wrist_y, wrist_x])
        if label <= 0:
            label = min(
                range(1, count),
                key=lambda index: (centroids[index][0] - wrist_x) ** 2 + (centroids[index][1] - wrist_y) ** 2,
            )
        yellow_cloth = (
            (r > 210)
            & (g > 135)
            & (b < 130)
            & ((g - b) > 58)
        )
        filtered = np.where((labels == label) & ~yellow_cloth, mask, 0).astype(np.uint8)
        filtered_count, filtered_labels, filtered_stats, filtered_centroids = cv2.connectedComponentsWithStats(
            (filtered > 0).astype("uint8"),
            8,
        )
        if filtered_count <= 1:
            return filtered
        label = int(filtered_labels[wrist_y, wrist_x])
        if label <= 0:
            label = min(
                range(1, filtered_count),
                key=lambda index: (filtered_centroids[index][0] - wrist_x) ** 2
                + (filtered_centroids[index][1] - wrist_y) ** 2,
            )
        return np.where(filtered_labels == label, filtered, 0).astype(np.uint8)

    def _lower_arm_alpha_zone(
        self,
        alpha: np.ndarray,
        arm_mask: np.ndarray,
        points: list[tuple[int, int]],
    ) -> np.ndarray:
        elbow_x, elbow_y = points[-2]
        wrist_x, wrist_y = points[-1]
        base_size = max(1, min(self.sprite_width, self.sprite_height))
        pad = max(14, int(round(base_size * 0.09)))
        min_x = max(0, min(elbow_x, wrist_x) - pad)
        max_x = min(alpha.shape[1], max(elbow_x, wrist_x) + pad + 1)
        min_y = max(0, min(elbow_y, wrist_y) - pad)
        max_y = min(alpha.shape[0], max(elbow_y, wrist_y) + pad + 1)

        zone = np.zeros_like(alpha, dtype=np.uint8)
        zone[min_y:max_y, min_x:max_x] = np.where(
            (arm_mask[min_y:max_y, min_x:max_x] > 0)
            & (alpha[min_y:max_y, min_x:max_x] > 0),
            255,
            0,
        ).astype(np.uint8)
        return zone

    def _grow_mask_through_visible_alpha(self, seed_mask: np.ndarray, visible_zone: np.ndarray) -> np.ndarray:
        if seed_mask.max() == 0 or visible_zone.max() == 0:
            return seed_mask

        allowed = (visible_zone > 0).astype("uint8")
        grown = ((seed_mask > 0) & (visible_zone > 0)).astype("uint8")
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        previous_count = -1
        while True:
            current_count = int(np.count_nonzero(grown))
            if current_count == previous_count:
                break
            previous_count = current_count
            grown = cv2.dilate(grown, kernel, iterations=1)
            grown = cv2.bitwise_and(grown, allowed)
        return (grown * 255).astype(np.uint8)

    def _side_static_hand_erase_mask(self, image: Image.Image, arm_mask: np.ndarray) -> np.ndarray:
        rgba = np.array(image.convert("RGBA"), dtype=np.uint8)
        alpha = rgba[:, :, 3]
        rgb = rgba[:, :, :3]
        skin_like = (
            (alpha > 18)
            & (rgb[:, :, 0] > 95)
            & (rgb[:, :, 1] > 55)
            & (rgb[:, :, 2] > 35)
            & (rgb[:, :, 0] > rgb[:, :, 1] + 12)
            & (rgb[:, :, 1] > rgb[:, :, 2] - 5)
            & (rgb[:, :, 0] > rgb[:, :, 2] + 32)
        )
        erase = np.where((arm_mask > 10) & skin_like, alpha, 0).astype(np.uint8)
        erase = self._expand_mask(erase, radius=1)
        return np.where(arm_mask > 0, erase, 0).astype(np.uint8)

    def _image_with_erased_alpha(self, image: Image.Image, erase_mask: np.ndarray) -> Image.Image:
        layer = np.array(image.convert("RGBA"), dtype=np.uint8)
        erase = erase_mask > 0
        layer[erase, 3] = 0
        layer[layer[:, :, 3] == 0, :3] = 0
        return Image.fromarray(layer, "RGBA")

    def _largest_limb_component(self, mask: np.ndarray) -> np.ndarray:
        mask = np.where(mask > 18, mask, 0).astype(np.uint8)
        close_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, close_kernel, iterations=1)
        count, labels, stats, _ = cv2.connectedComponentsWithStats((mask > 0).astype("uint8"), 8)
        if count <= 1:
            return mask
        largest = max(range(1, count), key=lambda index: stats[index, cv2.CC_STAT_AREA])
        return np.where(labels == largest, mask, 0).astype(np.uint8)

    def _upper_mask_pivot(self, mask: np.ndarray, fallback: tuple[int, int]) -> tuple[int, int]:
        ys, xs = np.where(mask > 10)
        if len(xs) == 0:
            return fallback
        upper_limit = int(ys.min() + max(3, (ys.max() - ys.min()) * 0.16))
        upper_xs = xs[ys <= upper_limit]
        upper_ys = ys[ys <= upper_limit]
        if len(upper_xs) == 0:
            return fallback
        return int(round(float(np.median(upper_xs)))), int(round(float(np.median(upper_ys))))

    def _compose_side_walk_arm_study_frame(
        self,
        body_layer: Image.Image,
        arm_layers: list[dict],
        phase: float,
    ) -> Image.Image:
        swing = (1.0 - math.cos(phase)) / 2.0
        canvas = Image.new("RGBA", (self.sprite_width, self.sprite_height), (0, 0, 0, 0))

        staged: list[tuple[bool, Image.Image]] = []
        for arm in arm_layers:
            if arm.get("role") == "front":
                dx = -12.0 * swing
                angle = -10.0 * swing
                is_front = swing < 0.45
            else:
                dx = 12.0 * swing
                angle = 10.0 * swing
                is_front = swing >= 0.45
            dy = -1.0 * swing
            layer = self._transform_layer_full(arm["image"], angle, arm["pivot"], dx, dy)
            if not is_front:
                layer = self._apply_frame_opacity(layer, 0.92)
            staged.append((is_front, layer))

        for is_front, layer in staged:
            if not is_front:
                canvas.alpha_composite(layer)
        canvas.alpha_composite(body_layer)
        for is_front, layer in staged:
            if is_front:
                canvas.alpha_composite(layer)
        return self._remove_tiny_alpha_components(canvas)

    def _generate_simple_humanoid_walk_cycle(
        self,
        character: Image.Image,
        landmarks: BodyLandmarks,
    ) -> List[Image.Image]:
        if not self._looks_like_simple_humanoid(character, landmarks):
            return []

        style = self._simple_humanoid_style(character)
        bbox = character.convert("RGBA").getbbox()
        if bbox is None:
            return []

        left, top, right, bottom = bbox
        center_x = int(round((left + right) / 2))
        shoulder_y = self._average_y(
            [
                self._landmark_point(landmarks, "left_shoulder", (center_x, int(top + (bottom - top) * 0.26))),
                self._landmark_point(landmarks, "right_shoulder", (center_x, int(top + (bottom - top) * 0.26))),
            ],
            int(top + (bottom - top) * 0.26),
        )
        hip_y = self._average_y(
            [
                self._landmark_point(landmarks, "left_hip", (center_x, int(top + (bottom - top) * 0.54))),
                self._landmark_point(landmarks, "right_hip", (center_x, int(top + (bottom - top) * 0.54))),
            ],
            int(top + (bottom - top) * 0.54),
        )

        head_radius = max(18, min(30, int((right - left) * 0.27)))
        head_center = (center_x, top + head_radius)
        neck = (center_x, shoulder_y - 9)
        torso_half_top = max(12, int((right - left) * 0.15))
        torso_half_bottom = max(13, int((right - left) * 0.17))
        foot_y = bottom - max(4, int((bottom - top) * 0.015))

        frames: List[Image.Image] = []
        phases = [0.08, 0.20, 0.33, 0.45, 0.58, 0.70, 0.83, 0.95]
        for phase in phases:
            frames.append(
                self._render_simple_humanoid_walk_frame(
                    style,
                    head_center,
                    head_radius,
                    neck,
                    shoulder_y,
                    hip_y,
                    foot_y,
                    center_x,
                    torso_half_top,
                    torso_half_bottom,
                    phase,
                )
            )
        return frames

    def _generate_simple_humanoid_idle_cycle(
        self,
        character: Image.Image,
        landmarks: BodyLandmarks,
    ) -> List[Image.Image]:
        if not self._looks_like_simple_humanoid(character, landmarks):
            return []

        bbox = character.convert("RGBA").getbbox()
        if bbox is None:
            return []

        left, top, right, bottom = bbox
        center_x = int(round((left + right) / 2))
        hip_y = self._average_y(
            [
                self._landmark_point(landmarks, "left_hip", (center_x, int(top + (bottom - top) * 0.54))),
                self._landmark_point(landmarks, "right_hip", (center_x, int(top + (bottom - top) * 0.54))),
            ],
            int(top + (bottom - top) * 0.54),
        )

        frames: List[Image.Image] = []
        for index in range(8):
            phase = (index / 8.0) * math.tau
            frames.append(self._render_dynamic_humanoid_idle_frame(character, hip_y, phase))
        return frames

    def _render_dynamic_humanoid_idle_frame(
        self,
        character: Image.Image,
        hip_y: int,
        phase: float,
    ) -> Image.Image:
        """Subtle pixel-preserving idle without cutting through low hands."""
        rgba = character.convert("RGBA")
        width, height = rgba.size
        bbox = rgba.getbbox()
        if bbox is None:
            return rgba

        # Keep the source pixels intact. Earlier hip-split breathing could cut
        # wrists/hands that hang near the hip line on front-view village poses.
        lift = -1.2 * max(0.0, math.sin(phase))
        frame = self._translate_layer_full(rgba, 0, lift)

        # Repaint only the bottom contact strip from the original pose so feet
        # read as planted while the rest of the body has a tiny breathing bob.
        left, _top, right, bottom = bbox
        contact_top = max(0, bottom - max(8, int(height * 0.035)))
        foot_strip_alpha = np.zeros((height, width), dtype=np.uint8)
        original_alpha = np.array(rgba, dtype=np.uint8)[:, :, 3]
        foot_strip_alpha[contact_top:bottom, left:right] = original_alpha[contact_top:bottom, left:right]
        frame.alpha_composite(self._image_with_alpha(rgba, foot_strip_alpha))
        return self._remove_tiny_alpha_components(frame)

    def _render_simple_humanoid_idle_frame(
        self,
        style: dict[str, tuple[int, int, int, int]],
        center_x: int,
        top: int,
        shoulder_y: int,
        hip_y: int,
        foot_y: int,
        head_radius: int,
        phase: float,
    ) -> Image.Image:
        scale = 3
        canvas = Image.new("RGBA", (self.sprite_width * scale, self.sprite_height * scale), (0, 0, 0, 0))
        draw = ImageDraw.Draw(canvas)

        def p(point: tuple[float, float]) -> tuple[int, int]:
            return int(round(point[0] * scale)), int(round(point[1] * scale))

        def line(points: list[tuple[float, float]], fill, width: int) -> None:
            draw.line([p(point) for point in points], fill=fill, width=width * scale, joint="curve")

        def circle(center: tuple[float, float], radius: int, fill) -> None:
            x, y = p(center)
            r = radius * scale
            draw.ellipse((x - r, y - r, x + r, y + r), fill=fill)

        breathe = math.sin(phase)
        lift = -1.8 * max(0.0, breathe)
        torso_expand = 1.2 * max(0.0, breathe)
        arm_sway = math.sin(phase + math.pi * 0.35) * 1.4

        neck = (center_x, shoulder_y - 10 + lift)
        head_center = (neck[0], neck[1] - head_radius + 2)
        shoulder_half = 23 + torso_expand
        hip_half = 17 + torso_expand * 0.4
        shoulder_left = (center_x - shoulder_half, shoulder_y + lift)
        shoulder_right = (center_x + shoulder_half, shoulder_y + lift)
        hip_left = (center_x - hip_half, hip_y + lift)
        hip_right = (center_x + hip_half, hip_y + lift)
        hip_center = (center_x, hip_y + lift)

        left_hand = (center_x - 42 + arm_sway, hip_y + 9 + lift)
        right_hand = (center_x + 42 + arm_sway, hip_y + 9 + lift)
        left_elbow = (center_x - 36 + arm_sway * 0.4, (shoulder_y + hip_y) / 2 + 6 + lift)
        right_elbow = (center_x + 36 + arm_sway * 0.4, (shoulder_y + hip_y) / 2 + 6 + lift)

        left_foot = (center_x - 29, foot_y)
        right_foot = (center_x + 29, foot_y)
        left_knee = (center_x - 20, (hip_y + foot_y) / 2 + 5)
        right_knee = (center_x + 20, (hip_y + foot_y) / 2 + 5)

        line([hip_left, left_knee, left_foot], style["limb"], 17)
        line([hip_right, right_knee, right_foot], style["limb"], 17)
        line([shoulder_left, left_elbow, left_hand], style["body"], 13)
        line([shoulder_right, right_elbow, right_hand], style["body"], 13)

        draw.polygon(
            [p(shoulder_left), p(shoulder_right), p(hip_right), p(hip_left)],
            fill=style["body"],
        )
        line([neck, hip_center], style["accent"], 3)
        line([(head_center[0], head_center[1] + head_radius - 2), neck], style["head"], 8)
        circle(head_center, head_radius, style["head"])

        for foot in (left_foot, right_foot):
            line([(foot[0] - 13, foot[1] + 4), (foot[0] + 18, foot[1] + 4)], style["joint"], 8)
        for point in (shoulder_left, shoulder_right, hip_left, hip_right, left_knee, right_knee):
            circle(point, 5, style["accent"])
        circle(left_hand, 8, style["joint"])
        circle(right_hand, 8, style["joint"])

        frame = canvas.resize((self.sprite_width, self.sprite_height), Image.Resampling.LANCZOS)
        return self._remove_tiny_alpha_components(frame)

    def _looks_like_simple_humanoid(
        self,
        character: Image.Image,
        landmarks: Optional[BodyLandmarks] = None,
    ) -> bool:
        rgba = np.array(character.convert("RGBA"), dtype=np.uint8)
        alpha = rgba[:, :, 3]
        mask = alpha > 30
        pixel_count = int(np.count_nonzero(mask))
        if pixel_count < 2500:
            return False

        ys, xs = np.where(mask)
        width = int(xs.max() - xs.min() + 1)
        height = int(ys.max() - ys.min() + 1)
        if width <= 0 or height <= 0:
            return False

        aspect = height / max(1, width)
        fill_ratio = pixel_count / max(1, width * height)
        if not (1.65 <= aspect <= 6.0 and 0.12 <= fill_ratio <= 0.72):
            return False

        rgb = rgba[:, :, :3][mask]
        palette_bins = len(np.unique((rgb // 24), axis=0))
        if palette_bins > 180:
            return False

        if landmarks is None:
            return True

        required = ("left_shoulder", "right_shoulder", "left_hip", "right_hip")
        if not all(getattr(landmarks, name, None) is not None for name in required):
            return False

        shoulder_y = self._average_y(
            [
                self._landmark_point(landmarks, "left_shoulder", (0, int(ys.min() + height * 0.28))),
                self._landmark_point(landmarks, "right_shoulder", (0, int(ys.min() + height * 0.28))),
            ],
            int(ys.min() + height * 0.28),
        )
        hip_y = self._average_y(
            [
                self._landmark_point(landmarks, "left_hip", (0, int(ys.min() + height * 0.56))),
                self._landmark_point(landmarks, "right_hip", (0, int(ys.min() + height * 0.56))),
            ],
            int(ys.min() + height * 0.56),
        )
        return ys.min() < shoulder_y < hip_y < ys.max()

    def _simple_humanoid_style(self, character: Image.Image) -> dict[str, tuple[int, int, int, int]]:
        rgba = np.array(character.convert("RGBA"), dtype=np.uint8)
        alpha = rgba[:, :, 3]
        yy, _xx = np.indices(alpha.shape)
        mask = alpha > 30
        if not np.any(mask):
            return {
                "head": (35, 39, 48, 255),
                "body": (62, 84, 130, 255),
                "limb": (39, 52, 84, 255),
                "joint": (28, 31, 38, 255),
                "accent": (228, 176, 72, 255),
            }

        top = int(np.where(np.any(mask, axis=1))[0][0])
        bottom = int(np.where(np.any(mask, axis=1))[0][-1])
        height = max(1, bottom - top)
        rgb = rgba[:, :, :3]

        def median_color(region: np.ndarray, fallback: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
            if np.count_nonzero(region) < 12:
                return fallback
            values = rgb[region]
            color = np.median(values, axis=0).astype(np.uint8)
            return int(color[0]), int(color[1]), int(color[2]), 255

        head_region = mask & (yy < top + int(height * 0.22))
        skin_region = (
            mask
            & (yy >= top + int(height * 0.08))
            & (yy < top + int(height * 0.36))
            & (rgb[:, :, 0] > 120)
            & (rgb[:, :, 1] > 70)
            & (rgb[:, :, 1] < 170)
            & (rgb[:, :, 2] < 135)
            & (rgb[:, :, 0] > rgb[:, :, 1] + 22)
        )
        torso_region = mask & (yy >= top + int(height * 0.25)) & (yy < top + int(height * 0.58))
        leg_region = mask & (yy >= top + int(height * 0.58))
        upper_region = mask & (yy < top + int(height * 0.25))
        dark_region = upper_region & (rgb[:, :, 0] < 70) & (rgb[:, :, 1] < 75) & (rgb[:, :, 2] < 85)
        warm_cloth_region = (
            mask
            & (yy >= top + int(height * 0.20))
            & (yy < top + int(height * 0.62))
            & (rgb[:, :, 0] > 145)
            & (rgb[:, :, 1] < 145)
            & (rgb[:, :, 2] > 65)
            & (rgb[:, :, 0] > rgb[:, :, 1] + 45)
            & (rgb[:, :, 0] > rgb[:, :, 2] + 20)
        )
        accent_target = np.array([228, 176, 72], dtype=np.int32)
        accent_region = mask & (np.sqrt(((rgb.astype(np.int32) - accent_target) ** 2).sum(axis=2)) < 70)
        joint_region = mask & (rgb[:, :, 0] < 55) & (rgb[:, :, 1] < 60) & (rgb[:, :, 2] < 70)

        head = median_color(head_region, (35, 39, 48, 255))
        skin = median_color(skin_region, head)
        body = median_color(torso_region, (62, 84, 130, 255))
        limb = median_color(leg_region, (39, 52, 84, 255))
        joint = median_color(joint_region, (28, 31, 38, 255))
        accent = median_color(accent_region, (228, 176, 72, 255))
        return {
            "head": skin,
            "skin": skin,
            "body": body,
            "shirt": body,
            "limb": limb,
            "pants": limb,
            "joint": joint,
            "sandal": joint,
            "accent": accent,
            "hair": median_color(dark_region, joint),
            "cloth": median_color(warm_cloth_region, accent),
        }

    def _render_simple_humanoid_walk_frame(
        self,
        style: dict[str, tuple[int, int, int, int]],
        head_center: tuple[int, int],
        head_radius: int,
        neck: tuple[int, int],
        shoulder_y: int,
        hip_y: int,
        foot_y: int,
        center_x: int,
        torso_half_top: int,
        torso_half_bottom: int,
        phase: float,
    ) -> Image.Image:
        scale = 3
        canvas = Image.new("RGBA", (self.sprite_width * scale, self.sprite_height * scale), (0, 0, 0, 0))
        draw = ImageDraw.Draw(canvas)

        def p(point: tuple[float, float]) -> tuple[int, int]:
            return int(round(point[0] * scale)), int(round(point[1] * scale))

        def line(points: list[tuple[float, float]], fill, width: int) -> None:
            draw.line([p(point) for point in points], fill=fill, width=width * scale, joint="curve")

        def circle(center: tuple[float, float], radius: int, fill) -> None:
            x, y = p(center)
            r = radius * scale
            draw.ellipse((x - r, y - r, x + r, y + r), fill=fill)

        cycle = phase * math.tau
        body_bob = -abs(math.sin(cycle * 2.0)) * 3.0
        body_sway = math.sin(cycle) * 1.5
        forward_lean = 13.0
        shoulder = (center_x + forward_lean + body_sway, shoulder_y + body_bob)
        hip_center = (center_x - 2.0 + body_sway * 0.35, hip_y + body_bob)
        shoulder_left = (shoulder[0] - torso_half_top, shoulder[1])
        shoulder_right = (shoulder[0] + torso_half_top, shoulder[1])
        hip_left = (hip_center[0] - torso_half_bottom, hip_center[1])
        hip_right = (hip_center[0] + torso_half_bottom, hip_center[1])

        knee_drop = (foot_y - hip_y) * 0.48

        def leg_points(depth: float, angle: float) -> tuple[tuple[float, float], tuple[float, float], tuple[float, float]]:
            stride = 31.0
            swing = math.sin(angle)
            lift_phase = max(0.0, -math.cos(angle))
            foot_dx = swing * stride
            foot_lift = -lift_phase * 17.0
            hip = (hip_center[0] + depth, hip_center[1])
            foot = (hip_center[0] + foot_dx, foot_y + foot_lift)
            knee = (
                (hip[0] + foot[0]) / 2.0 - swing * 10.0,
                hip[1] + knee_drop - lift_phase * 8.0,
            )
            return hip, knee, foot

        back_leg = leg_points(-1.5, cycle + math.pi)
        front_leg = leg_points(1.5, cycle)

        rear_arm_swing = -math.sin(cycle) * 0.55
        front_arm_swing = -math.sin(cycle + math.pi) * 0.75
        hand_y = hip_y + 4 + body_bob
        rear_hand = (shoulder[0] + rear_arm_swing * 24, hand_y + 2)
        front_hand = (shoulder[0] + front_arm_swing * 30, hand_y)
        skin = style.get("skin", style["head"])
        shirt = style.get("shirt", style["body"])
        pants = style.get("pants", style["limb"])
        sandal = style.get("sandal", style["joint"])
        hair = style.get("hair", style["joint"])
        cloth = style.get("cloth", style["accent"])

        line([shoulder, ((shoulder[0] + rear_hand[0]) / 2, (shoulder[1] + rear_hand[1]) / 2 + 7), rear_hand], skin, 9)
        line([shoulder, ((shoulder[0] + front_hand[0]) / 2, (shoulder[1] + front_hand[1]) / 2 + 8), front_hand], skin, 12)

        line(list(back_leg), pants, 15)
        line(list(front_leg), pants, 17)

        torso_top = (shoulder[0], shoulder[1])
        draw.polygon(
            [
                p((shoulder[0] - 10, shoulder[1] - 3)),
                p((shoulder[0] + 12, shoulder[1] - 2)),
                p((hip_center[0] + 10, hip_center[1] + 3)),
                p((hip_center[0] - 9, hip_center[1] + 3)),
            ],
            fill=shirt,
        )
        cloth_x = shoulder[0] - 7
        draw.polygon(
            [
                p((cloth_x - 3, shoulder[1] + 2)),
                p((cloth_x + 3, shoulder[1] + 3)),
                p((cloth_x + 1, hip_center[1] + 2)),
                p((cloth_x - 5, hip_center[1] + 2)),
            ],
            fill=cloth,
        )
        neck_point = (shoulder[0], neck[1] + body_bob)
        head_pose = (neck_point[0], neck_point[1] - head_radius + 2)
        line([neck_point, (hip_center[0] + 4, hip_center[1])], style["accent"], 3)
        line([(head_pose[0], head_pose[1] + head_radius - 2), neck_point], skin, 8)
        circle(head_pose, head_radius, skin)
        draw.ellipse(
            (
                int((head_pose[0] + head_radius * 0.58) * scale),
                int((head_pose[1] - head_radius * 0.05) * scale),
                int((head_pose[0] + head_radius * 1.02) * scale),
                int((head_pose[1] + head_radius * 0.20) * scale),
            ),
            fill=skin,
        )
        draw.pieslice(
            (
                int((head_pose[0] - head_radius) * scale),
                int((head_pose[1] - head_radius) * scale),
                int((head_pose[0] + head_radius) * scale),
                int((head_pose[1] + head_radius) * scale),
            ),
            190,
            350,
            fill=hair,
        )
        line(
            [
                (head_pose[0] - head_radius * 0.72, head_pose[1] - head_radius * 0.12),
                (head_pose[0] + head_radius * 0.72, head_pose[1] - head_radius * 0.12),
            ],
            cloth,
            4,
        )
        circle((head_pose[0] + head_radius * 0.42, head_pose[1] - head_radius * 0.08), 2, hair)
        line(
            [
                (head_pose[0] + head_radius * 0.45, head_pose[1] + head_radius * 0.22),
                (head_pose[0] + head_radius * 0.82, head_pose[1] + head_radius * 0.20),
            ],
            hair,
            3,
        )

        for hip, knee, foot in (back_leg, front_leg):
            line([(foot[0] - 11, foot[1] + 4), (foot[0] + 17, foot[1] + 4)], sandal, 8)
            circle(knee, 5, style["accent"])
        circle((torso_top[0] + 7, torso_top[1]), 5, style["accent"])
        circle((hip_center[0] + 6, hip_center[1]), 5, style["accent"])
        circle(rear_hand, 6, skin)
        circle(front_hand, 8, skin)

        frame = canvas.resize((self.sprite_width, self.sprite_height), Image.Resampling.LANCZOS)
        return self._remove_tiny_alpha_components(frame)

    def _build_pose_warp_controls(
        self,
        character: Image.Image,
        landmarks: BodyLandmarks,
    ) -> list[dict]:
        names = [
            "nose",
            "left_shoulder", "right_shoulder",
            "left_elbow", "right_elbow",
            "left_wrist", "right_wrist",
            "left_hip", "right_hip",
            "left_knee", "right_knee",
            "left_ankle", "right_ankle",
            "left_heel", "right_heel",
            "left_foot_index", "right_foot_index",
        ]
        points: list[dict] = []
        for name in names:
            point = getattr(landmarks, name, None)
            if point is not None:
                points.append({"name": name, "point": (float(point[0]), float(point[1]))})

        bbox = character.convert("RGBA").getbbox()
        if bbox:
            left, top, right, bottom = bbox
            anchors = [
                ("canvas_tl", (0.0, 0.0)),
                ("canvas_tr", (float(self.sprite_width - 1), 0.0)),
                ("canvas_bl", (0.0, float(self.sprite_height - 1))),
                ("canvas_br", (float(self.sprite_width - 1), float(self.sprite_height - 1))),
                ("bbox_top", ((left + right) / 2.0, float(top))),
                ("bbox_bottom", ((left + right) / 2.0, float(bottom))),
                ("bbox_left", (float(left), (top + bottom) / 2.0)),
                ("bbox_right", (float(right), (top + bottom) / 2.0)),
            ]
            points.extend({"name": name, "point": point} for name, point in anchors)

        return points

    def _warp_side_walk_frame(
        self,
        character: Image.Image,
        controls: list[dict],
        phase: float,
        stride: float,
        lift: float,
        arm_swing: float,
        bob_amount: float,
    ) -> Image.Image:
        if not hasattr(cv2, "createThinPlateSplineShapeTransformer"):
            return self._translate_layer_full(character, 0, -abs(math.sin(phase * 2.0)) * bob_amount)

        source_points = []
        target_points = []
        wave = math.sin(phase)
        counter = math.sin(phase + math.pi)
        bob = -abs(math.sin(phase * 2.0)) * bob_amount

        for control in controls:
            name = control["name"]
            x, y = control["point"]
            dx = 0.0
            dy = bob
            if name.startswith("canvas_"):
                dy = 0.0
            elif name in {"left_knee", "left_ankle", "left_heel", "left_foot_index"}:
                t = 0.45 if name == "left_knee" else 0.75 if name == "left_ankle" else 0.55
                dx += stride * wave * t
                dy += -lift * max(0.0, wave) * t
            elif name in {"right_knee", "right_ankle", "right_heel", "right_foot_index"}:
                t = 0.45 if name == "right_knee" else 0.75 if name == "right_ankle" else 0.55
                dx += stride * counter * t
                dy += -lift * max(0.0, counter) * t
            elif name in {"left_elbow", "left_wrist"}:
                dx += arm_swing * counter
            elif name in {"right_elbow", "right_wrist"}:
                dx += arm_swing * wave
            elif name in {"left_hip", "right_hip", "left_shoulder", "right_shoulder", "nose"}:
                dx += wave * 0.8

            source_points.append((x, y))
            target_points.append((x + dx, y + dy))

        if len(source_points) < 5:
            return character.copy()

        src = np.array([source_points], dtype=np.float32)
        dst = np.array([target_points], dtype=np.float32)
        matches = [cv2.DMatch(i, i, 0) for i in range(len(source_points))]
        transformer = cv2.createThinPlateSplineShapeTransformer()
        transformer.estimateTransformation(dst, src, matches)
        warped = transformer.warpImage(
            np.array(character.convert("RGBA"), dtype=np.uint8),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(0, 0, 0, 0),
        )
        return Image.fromarray(warped, "RGBA")

    def _compose_side_puppet_walk_frame(
        self,
        body_layer: Image.Image,
        leg_layers: list[dict],
        arm_layers: list[dict],
        phase: float,
        leg_swing: float,
        knee_swing: float,
        arm_swing: float,
        stride: float,
        bob_amount: float,
    ) -> Image.Image:
        canvas = Image.new("RGBA", (self.sprite_width, self.sprite_height), (0, 0, 0, 0))
        wave = math.sin(phase)
        counter = math.sin(phase + math.pi)
        bob = -abs(math.sin(phase * 2.0)) * bob_amount

        self._alpha_composite_full(canvas, self._translate_layer_full(body_layer, 0, bob))

        if len(leg_layers) >= 2:
            self._alpha_composite_full(
                canvas,
                self._transform_layer_full(
                    leg_layers[1]["image"],
                    -leg_swing * wave,
                    leg_layers[1]["pivot"],
                    -stride * wave * 0.30,
                    bob + max(0.0, wave) * -2.0,
                ),
            )
            self._alpha_composite_full(
                canvas,
                self._transform_layer_full(
                    leg_layers[0]["image"],
                    leg_swing * wave + knee_swing * max(0.0, counter),
                    leg_layers[0]["pivot"],
                    stride * wave,
                    bob + max(0.0, counter) * -3.0,
                ),
            )

        for index, arm in enumerate(arm_layers):
            arm_wave = counter if index == 0 else wave
            self._alpha_composite_full(
                canvas,
                self._transform_layer_full(
                    arm["image"],
                    arm_swing * arm_wave,
                    arm["pivot"],
                    -stride * arm_wave * 0.25,
                    bob * 0.7,
                ),
            )

        if len(leg_layers) == 1:
            self._alpha_composite_full(
                canvas,
                self._transform_layer_full(leg_layers[0]["image"], leg_swing * wave, leg_layers[0]["pivot"], stride * wave, bob),
            )

        return self._remove_tiny_alpha_components(canvas)

    def _generate_puppet_jump_cycle(
        self,
        character: Image.Image,
        landmarks: BodyLandmarks,
    ) -> List[Image.Image]:
        """Generate jump frames by moving cut body parts instead of warping the whole pose."""
        frame_payloads = ANIMATION_LIBRARY["jump"]["frames"]
        try:
            body_layer, leg_layers, arm_layers = self._build_puppet_layers(character, landmarks)
        except Exception:
            return []

        frame_count = len(frame_payloads)
        frames: List[Image.Image] = []
        for index, frame_data in enumerate(frame_payloads):
            t = index / max(1, frame_count - 1)
            lift = float(frame_data.get("body_y", 0.0))
            squash_y = float(frame_data.get("squash_y", 1.0))
            stretch = (1.0 - squash_y) * 7.0
            tuck = math.sin(min(1.0, t) * math.pi)
            recovery = 1.0 - min(1.0, abs(t - 0.5) * 2.0)

            canvas = Image.new("RGBA", (self.sprite_width, self.sprite_height), (0, 0, 0, 0))
            body_dx = 0.0
            body_dy = lift - stretch
            self._alpha_composite_full(canvas, self._translate_layer_full(body_layer, body_dx, body_dy))

            for leg_index, leg in enumerate(leg_layers):
                direction = -1.0 if leg_index == 0 else 1.0
                leg_angle = direction * (12.0 + 10.0 * recovery) * tuck
                leg_dx = direction * 2.0 * tuck
                leg_dy = body_dy + 2.0 * tuck
                self._alpha_composite_full(
                    canvas,
                    self._transform_layer_full(
                        leg["image"],
                        leg_angle,
                        leg["pivot"],
                        leg_dx,
                        leg_dy,
                    ),
                )

            for arm_index, arm in enumerate(arm_layers):
                direction = 1.0 if arm_index == 0 else -1.0
                arm_angle = direction * (10.0 + 8.0 * recovery) * tuck
                self._alpha_composite_full(
                    canvas,
                    self._transform_layer_full(
                        arm["image"],
                        arm_angle,
                        arm["pivot"],
                        direction * 1.5 * tuck,
                        body_dy * 0.85,
                    ),
                )

            frames.append(canvas)

        return frames

    def _deform_side_walk_frame(
        self,
        character: Image.Image,
        landmarks: BodyLandmarks,
        phase: float,
        stride: float,
        upper_sway: float,
        bob_amount: float,
        lean_amount: float,
        foot_lift: float,
    ) -> Image.Image:
        rgba = np.array(character.convert("RGBA"), dtype=np.uint8)
        height, width = rgba.shape[:2]
        yy, xx = np.indices((height, width), dtype=np.float32)

        hip_y = self._average_y(
            [
                self._landmark_point(landmarks, "left_hip", (width // 2, int(height * 0.58))),
                self._landmark_point(landmarks, "right_hip", (width // 2, int(height * 0.58))),
            ],
            int(height * 0.58),
        )
        shoulder_y = self._average_y(
            [
                self._landmark_point(landmarks, "left_shoulder", (width // 2, int(height * 0.34))),
                self._landmark_point(landmarks, "right_shoulder", (width // 2, int(height * 0.34))),
            ],
            int(height * 0.34),
        )
        ankle_y = self._average_y(
            [
                self._landmark_point(landmarks, "left_ankle", (width // 2, int(height * 0.90))),
                self._landmark_point(landmarks, "right_ankle", (width // 2, int(height * 0.90))),
            ],
            int(height * 0.90),
        )
        center_x = self._foreground_center_x(rgba)
        lower_t = np.clip((yy - hip_y) / max(1.0, ankle_y - hip_y), 0.0, 1.0)
        upper_t = np.clip((hip_y - yy) / max(1.0, hip_y - shoulder_y), 0.0, 1.0)
        side_t = np.tanh((xx - center_x) / max(10.0, width * 0.12))

        # Opposite horizontal pushes across the visible leg columns make a side
        # pose read as walking, while dense remapping keeps pixels connected.
        phase_sin = math.sin(phase)
        phase_cos = math.cos(phase)
        lower_swing = phase_sin * stride * lower_t
        foot_push = phase_sin * stride * 0.32 * np.power(lower_t, 2.0)
        upper_counter = -math.sin(phase) * upper_sway * upper_t
        body_bob = -abs(math.sin(phase * 2.0)) * bob_amount
        lean = math.sin(phase) * lean_amount * (yy - hip_y) / max(1.0, height)
        swing_foot_lift = -np.maximum(0.0, phase_sin * side_t) * foot_lift * np.power(lower_t, 1.7)

        displacement_x = (lower_swing * side_t) + foot_push + upper_counter + lean
        displacement_y = body_bob * (0.35 + 0.65 * np.clip((yy - shoulder_y) / max(1.0, ankle_y - shoulder_y), 0.0, 1.0))
        displacement_y = displacement_y + swing_foot_lift

        # Local joint fields give the connected warp real elbow/knee flex. The
        # full-sprite warp remains underneath, so cloth and body pixels do not
        # split into floating cutouts.
        joint_radius = max(14.0, min(width, height) * 0.095)
        limb_radius = max(10.0, min(width, height) * 0.065)
        left_wave = phase_sin
        right_wave = -phase_sin
        for side, wave in (("left", left_wave), ("right", right_wave)):
            hip = self._landmark_point(landmarks, f"{side}_hip", (int(center_x), hip_y))
            knee = self._landmark_point(landmarks, f"{side}_knee", (hip[0], int((hip_y + ankle_y) * 0.62)))
            ankle = self._landmark_point(landmarks, f"{side}_ankle", (knee[0], ankle_y))
            lift = max(0.0, wave)
            plant = max(0.0, -wave)
            knee_forward = stride * 0.42 * wave
            foot_forward = stride * 0.78 * wave
            knee_lift = -foot_lift * 0.42 * lift
            foot_up = -foot_lift * lift
            foot_down = min(2.0, foot_lift * 0.12) * plant
            knee_field = self._joint_influence(xx, yy, knee, joint_radius)
            ankle_field = self._joint_influence(xx, yy, ankle, joint_radius * 1.08)
            shin_field = self._segment_influence(xx, yy, knee, ankle, limb_radius)
            displacement_x += (knee_field * knee_forward) + (ankle_field * foot_forward) + (shin_field * foot_forward * 0.35)
            displacement_y += (knee_field * knee_lift) + (ankle_field * (foot_up + foot_down)) + (shin_field * foot_up * 0.35)

        arm_stride = upper_sway * 1.65
        for side, wave in (("left", -phase_sin), ("right", phase_sin)):
            shoulder = self._landmark_point(landmarks, f"{side}_shoulder", (int(center_x), shoulder_y))
            elbow = self._landmark_point(landmarks, f"{side}_elbow", (shoulder[0], shoulder[1] + 44))
            wrist = self._landmark_point(landmarks, f"{side}_wrist", (elbow[0], elbow[1] + 42))
            bend = max(0.0, wave)
            elbow_field = self._joint_influence(xx, yy, elbow, joint_radius * 0.92)
            wrist_field = self._joint_influence(xx, yy, wrist, joint_radius)
            forearm_field = self._segment_influence(xx, yy, elbow, wrist, limb_radius)
            displacement_x += elbow_field * arm_stride * 0.45 * wave
            displacement_x += (wrist_field + forearm_field * 0.35) * arm_stride * 0.95 * wave
            displacement_y += (wrist_field + forearm_field * 0.25) * (2.0 * phase_cos + 5.0 * bend)

        map_x = (xx - displacement_x).astype(np.float32)
        map_y = (yy - displacement_y).astype(np.float32)
        warped = cv2.remap(
            rgba,
            map_x,
            map_y,
            interpolation=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(0, 0, 0, 0),
        )
        return Image.fromarray(warped, "RGBA")

    def _deform_jump_frame(
        self,
        character: Image.Image,
        landmarks: BodyLandmarks,
        lift: float,
        crouch: float,
        tuck: float,
    ) -> Image.Image:
        rgba = np.array(character.convert("RGBA"), dtype=np.uint8)
        height, width = rgba.shape[:2]
        yy, xx = np.indices((height, width), dtype=np.float32)
        hip_y = self._average_y(
            [
                self._landmark_point(landmarks, "left_hip", (width // 2, int(height * 0.58))),
                self._landmark_point(landmarks, "right_hip", (width // 2, int(height * 0.58))),
            ],
            int(height * 0.58),
        )
        shoulder_y = self._average_y(
            [
                self._landmark_point(landmarks, "left_shoulder", (width // 2, int(height * 0.34))),
                self._landmark_point(landmarks, "right_shoulder", (width // 2, int(height * 0.34))),
            ],
            int(height * 0.34),
        )
        ankle_y = self._average_y(
            [
                self._landmark_point(landmarks, "left_ankle", (width // 2, int(height * 0.90))),
                self._landmark_point(landmarks, "right_ankle", (width // 2, int(height * 0.90))),
            ],
            int(height * 0.90),
        )
        center_x = self._foreground_center_x(rgba)
        lower_t = np.clip((yy - hip_y) / max(1.0, ankle_y - hip_y), 0.0, 1.0)
        upper_t = np.clip((hip_y - yy) / max(1.0, hip_y - shoulder_y), 0.0, 1.0)
        side_t = np.tanh((xx - center_x) / max(10.0, width * 0.12))

        crouch_drop = crouch * 7.0 * (1.0 - lower_t * 0.25)
        leg_tuck = tuck * 8.0 * lower_t
        arm_raise = tuck * 4.0 * upper_t
        displacement_x = side_t * leg_tuck * lower_t
        displacement_y = lift + crouch_drop - arm_raise - (tuck * 2.5 * lower_t)

        joint_radius = max(14.0, min(width, height) * 0.095)
        limb_radius = max(10.0, min(width, height) * 0.065)
        for side, direction in (("left", -1.0), ("right", 1.0)):
            hip = self._landmark_point(landmarks, f"{side}_hip", (int(center_x), hip_y))
            knee = self._landmark_point(landmarks, f"{side}_knee", (hip[0], int((hip_y + ankle_y) * 0.62)))
            ankle = self._landmark_point(landmarks, f"{side}_ankle", (knee[0], ankle_y))
            knee_field = self._joint_influence(xx, yy, knee, joint_radius)
            ankle_field = self._joint_influence(xx, yy, ankle, joint_radius)
            shin_field = self._segment_influence(xx, yy, knee, ankle, limb_radius)
            displacement_x += (knee_field * direction * tuck * 4.0) + (ankle_field * direction * tuck * 7.0)
            displacement_y += (knee_field * -tuck * 5.0) + ((ankle_field + shin_field * 0.3) * -tuck * 3.0)

        for side, direction in (("left", -1.0), ("right", 1.0)):
            shoulder = self._landmark_point(landmarks, f"{side}_shoulder", (int(center_x), shoulder_y))
            elbow = self._landmark_point(landmarks, f"{side}_elbow", (shoulder[0], shoulder[1] + 44))
            wrist = self._landmark_point(landmarks, f"{side}_wrist", (elbow[0], elbow[1] + 42))
            arm_field = self._segment_influence(xx, yy, shoulder, wrist, limb_radius * 1.15)
            wrist_field = self._joint_influence(xx, yy, wrist, joint_radius)
            displacement_x += (arm_field + wrist_field) * direction * tuck * 3.0
            displacement_y += (arm_field + wrist_field) * -tuck * 4.0

        map_x = (xx - displacement_x).astype(np.float32)
        map_y = (yy - displacement_y).astype(np.float32)
        warped = cv2.remap(
            rgba,
            map_x,
            map_y,
            interpolation=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(0, 0, 0, 0),
        )
        return Image.fromarray(warped, "RGBA")

    def _deform_attack_frame(
        self,
        character: Image.Image,
        landmarks: BodyLandmarks,
        body_x: float,
        body_y: float,
        strike_power: float,
        heavy: bool,
    ) -> Image.Image:
        rgba = np.array(character.convert("RGBA"), dtype=np.uint8)
        height, width = rgba.shape[:2]
        yy, xx = np.indices((height, width), dtype=np.float32)
        hip_y = self._average_y(
            [
                self._landmark_point(landmarks, "left_hip", (width // 2, int(height * 0.58))),
                self._landmark_point(landmarks, "right_hip", (width // 2, int(height * 0.58))),
            ],
            int(height * 0.58),
        )
        shoulder_y = self._average_y(
            [
                self._landmark_point(landmarks, "left_shoulder", (width // 2, int(height * 0.34))),
                self._landmark_point(landmarks, "right_shoulder", (width // 2, int(height * 0.34))),
            ],
            int(height * 0.34),
        )
        center_x = self._foreground_center_x(rgba)
        upper_t = np.clip((hip_y - yy) / max(1.0, hip_y - shoulder_y), 0.0, 1.0)
        side_t = np.tanh((xx - center_x) / max(10.0, width * 0.12))
        forward = 4.0 if heavy else 2.5
        recoil = 2.2 if heavy else 1.4
        lean = strike_power * (yy - hip_y) / max(1.0, height) * (10.0 if heavy else 7.0)

        displacement_x = body_x + (strike_power * forward * upper_t * np.maximum(0.0, side_t))
        displacement_x += (-strike_power * recoil * upper_t * np.maximum(0.0, -side_t))
        displacement_x += lean
        displacement_y = body_y - abs(strike_power) * 1.5 * upper_t

        nose = self._landmark_point(landmarks, "nose", (int(center_x + 12), int(shoulder_y - 35)))
        forward_sign = 1.0 if nose[0] >= center_x else -1.0
        candidates = []
        for side in ("left", "right"):
            shoulder = self._landmark_point(landmarks, f"{side}_shoulder", (int(center_x), shoulder_y))
            elbow = self._landmark_point(landmarks, f"{side}_elbow", (shoulder[0], shoulder[1] + 42))
            wrist = self._landmark_point(landmarks, f"{side}_wrist", (elbow[0], elbow[1] + 42))
            candidates.append((forward_sign * wrist[0], shoulder, elbow, wrist))
        _score, shoulder, elbow, wrist = max(candidates, key=lambda item: item[0])
        joint_radius = max(12.0, min(width, height) * 0.078)
        limb_radius = max(7.0, min(width, height) * 0.048)
        upper_arm_field = self._segment_influence(xx, yy, shoulder, elbow, limb_radius)
        forearm_field = self._segment_influence(xx, yy, elbow, wrist, limb_radius)
        elbow_field = self._joint_influence(xx, yy, elbow, joint_radius)
        wrist_field = self._joint_influence(xx, yy, wrist, joint_radius * 1.15)
        side_gate = np.clip((forward_sign * (xx - shoulder[0]) + 8.0) / 34.0, 0.0, 1.0)
        vertical_gate = np.clip((yy - (shoulder[1] - 28.0)) / 24.0, 0.0, 1.0)
        vertical_gate *= np.clip(((wrist[1] + 34.0) - yy) / 34.0, 0.0, 1.0)
        arm_gate = side_gate * vertical_gate
        upper_arm_field *= arm_gate
        forearm_field *= arm_gate
        elbow_field *= arm_gate
        wrist_field *= arm_gate
        arm_drive = strike_power * (26.0 if heavy else 20.0)
        windup_lift = max(0.0, -strike_power) * 5.0
        displacement_x += forward_sign * arm_drive * (upper_arm_field * 0.32 + forearm_field * 0.72 + elbow_field * 0.52 + wrist_field)
        displacement_y += -windup_lift * (forearm_field + wrist_field)

        map_x = (xx - displacement_x).astype(np.float32)
        map_y = (yy - displacement_y).astype(np.float32)
        warped = cv2.remap(
            rgba,
            map_x,
            map_y,
            interpolation=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(0, 0, 0, 0),
        )
        return Image.fromarray(warped, "RGBA")

    def _joint_influence(
        self,
        xx: np.ndarray,
        yy: np.ndarray,
        point: tuple[int, int],
        radius: float,
    ) -> np.ndarray:
        px, py = point
        distance_sq = ((xx - float(px)) ** 2) + ((yy - float(py)) ** 2)
        return np.exp(-distance_sq / max(1.0, 2.0 * radius * radius)).astype(np.float32)

    def _segment_influence(
        self,
        xx: np.ndarray,
        yy: np.ndarray,
        start: tuple[int, int],
        end: tuple[int, int],
        radius: float,
    ) -> np.ndarray:
        sx, sy = float(start[0]), float(start[1])
        ex, ey = float(end[0]), float(end[1])
        vx = ex - sx
        vy = ey - sy
        length_sq = max(1.0, vx * vx + vy * vy)
        t = np.clip(((xx - sx) * vx + (yy - sy) * vy) / length_sq, 0.0, 1.0)
        closest_x = sx + t * vx
        closest_y = sy + t * vy
        distance_sq = ((xx - closest_x) ** 2) + ((yy - closest_y) ** 2)
        return np.exp(-distance_sq / max(1.0, 2.0 * radius * radius)).astype(np.float32)

    def _average_y(self, points: list[tuple[int, int]], fallback: int) -> int:
        valid = [point[1] for point in points if point is not None]
        if not valid:
            return fallback
        return int(round(sum(valid) / len(valid)))

    def _foreground_center_x(self, rgba: np.ndarray) -> float:
        alpha = rgba[:, :, 3]
        ys, xs = np.where(alpha > 10)
        if len(xs) == 0:
            return rgba.shape[1] / 2
        return float(np.median(xs))

    def _build_puppet_layers(
        self,
        character: Image.Image,
        landmarks: BodyLandmarks,
        erase_mode: str = "feet",
    ) -> tuple[Image.Image, list[dict], list[dict]]:
        rgba = character.convert("RGBA")
        width, height = rgba.size
        alpha = np.array(rgba.getchannel("A"))

        left_hip = self._landmark_point(landmarks, "left_hip", (int(width * 0.46), int(height * 0.58)))
        right_hip = self._landmark_point(landmarks, "right_hip", (int(width * 0.54), int(height * 0.58)))
        left_knee = self._landmark_point(landmarks, "left_knee", (int(width * 0.45), int(height * 0.74)))
        right_knee = self._landmark_point(landmarks, "right_knee", (int(width * 0.55), int(height * 0.74)))
        left_ankle = self._landmark_point(landmarks, "left_ankle", (int(width * 0.44), int(height * 0.90)))
        right_ankle = self._landmark_point(landmarks, "right_ankle", (int(width * 0.56), int(height * 0.90)))
        left_foot = self._landmark_point(
            landmarks,
            "left_foot_index",
            self._landmark_point(landmarks, "left_heel", (left_ankle[0] - 10, left_ankle[1] + 8)),
        )
        right_foot = self._landmark_point(
            landmarks,
            "right_foot_index",
            self._landmark_point(landmarks, "right_heel", (right_ankle[0] + 10, right_ankle[1] + 8)),
        )

        left_shoulder = self._landmark_point(landmarks, "left_shoulder", (int(width * 0.45), int(height * 0.34)))
        right_shoulder = self._landmark_point(landmarks, "right_shoulder", (int(width * 0.55), int(height * 0.34)))
        left_elbow = self._landmark_point(landmarks, "left_elbow", (int(width * 0.43), int(height * 0.48)))
        right_elbow = self._landmark_point(landmarks, "right_elbow", (int(width * 0.57), int(height * 0.48)))
        left_wrist = self._landmark_point(landmarks, "left_wrist", (int(width * 0.42), int(height * 0.62)))
        right_wrist = self._landmark_point(landmarks, "right_wrist", (int(width * 0.58), int(height * 0.62)))

        leg_pad = max(10, int(width * 0.065))
        arm_pad = max(8, int(width * 0.05))
        left_leg_raw = self._leg_mask(alpha, [left_hip, left_knee, left_ankle, left_foot], leg_pad)
        right_leg_raw = self._leg_mask(alpha, [right_hip, right_knee, right_ankle, right_foot], leg_pad)
        left_arm_raw = self._tube_mask(alpha, [left_shoulder, left_elbow, left_wrist], arm_pad)
        right_arm_raw = self._tube_mask(alpha, [right_shoulder, right_elbow, right_wrist], arm_pad)
        left_leg_mask, right_leg_mask = self._split_overlapping_limb_masks(
            alpha,
            left_leg_raw,
            right_leg_raw,
            [left_hip, left_knee, left_ankle, left_foot],
            [right_hip, right_knee, right_ankle, right_foot],
            leg_pad,
        )
        row_left_leg, row_right_leg = self._split_lower_body_by_rows(alpha, min(left_hip[1], right_hip[1]) - leg_pad // 2)
        if self._should_use_row_split_legs(left_leg_mask, right_leg_mask, row_left_leg, row_right_leg):
            left_leg_mask, right_leg_mask = row_left_leg, row_right_leg
            left_hip = self._mask_pivot(left_leg_mask, min(left_hip[1], right_hip[1]), left_hip)
            right_hip = self._mask_pivot(right_leg_mask, min(left_hip[1], right_hip[1]), right_hip)
        left_arm_mask, right_arm_mask = self._split_overlapping_limb_masks(
            alpha,
            left_arm_raw,
            right_arm_raw,
            [left_shoulder, left_elbow, left_wrist],
            [right_shoulder, right_elbow, right_wrist],
            arm_pad,
        )

        leg_erase = np.maximum(left_leg_mask, right_leg_mask)
        if erase_mode == "legs":
            hip_y = int(round((left_hip[1] + right_hip[1]) / 2))
            leg_erase[: max(0, hip_y + 4), :] = 0
        else:
            ankle_y = int(round((left_ankle[1] + right_ankle[1]) / 2))
            leg_erase[: max(0, ankle_y - leg_pad), :] = 0
        body_erase = self._expand_mask(leg_erase, radius=2)
        body_layer = self._inpaint_erased_layer(rgba, body_erase)
        leg_layers = [
            {"image": self._image_with_alpha(rgba, left_leg_mask), "pivot": left_hip},
            {"image": self._image_with_alpha(rgba, right_leg_mask), "pivot": right_hip},
        ]
        arm_layers = [
            {"image": self._image_with_alpha(rgba, left_arm_mask), "pivot": left_shoulder},
            {"image": self._image_with_alpha(rgba, right_arm_mask), "pivot": right_shoulder},
        ]
        return body_layer, leg_layers, arm_layers

    def _split_lower_body_by_rows(self, alpha: np.ndarray, hip_y: int) -> tuple[np.ndarray, np.ndarray]:
        """Split all lower-body pixels into left/right masks without dropping pixels."""
        height, width = alpha.shape[:2]
        start_y = max(0, min(height - 1, int(hip_y)))
        left = np.zeros_like(alpha)
        right = np.zeros_like(alpha)
        for y in range(start_y, height):
            cols = np.where(alpha[y] > 10)[0]
            if len(cols) == 0:
                continue
            threshold = (int(cols[0]) + int(cols[-1])) / 2.0
            left_cols = cols[cols <= threshold]
            right_cols = cols[cols > threshold]
            if len(left_cols) == 0 or len(right_cols) == 0:
                median_index = len(cols) // 2
                left_cols = cols[:median_index]
                right_cols = cols[median_index:]
            left[y, left_cols] = alpha[y, left_cols]
            right[y, right_cols] = alpha[y, right_cols]
        return left, right

    def _should_use_row_split_legs(
        self,
        left_mask: np.ndarray,
        right_mask: np.ndarray,
        row_left: np.ndarray,
        row_right: np.ndarray,
    ) -> bool:
        row_area = int(np.count_nonzero(row_left) + np.count_nonzero(row_right))
        if row_area == 0:
            return False

        left_area = int(np.count_nonzero(left_mask))
        right_area = int(np.count_nonzero(right_mask))
        if left_area + right_area < row_area * 0.80:
            return True
        if min(left_area, right_area) < row_area * 0.22:
            return True

        overlap_area = int(np.count_nonzero(cv2.bitwise_and(left_mask, right_mask)))
        smaller_area = max(1, min(left_area, right_area))
        return overlap_area / smaller_area > 0.35

    def _mask_pivot(self, mask: np.ndarray, preferred_y: int, fallback: tuple[int, int]) -> tuple[int, int]:
        height, _width = mask.shape[:2]
        preferred_y = max(0, min(height - 1, int(preferred_y)))
        search_top = max(0, preferred_y - 8)
        search_bottom = min(height, preferred_y + 18)
        ys, xs = np.where(mask[search_top:search_bottom] > 10)
        if len(xs) == 0:
            ys, xs = np.where(mask > 10)
        if len(xs) == 0:
            return fallback
        return int(round(float(np.median(xs)))), preferred_y

    def _inpaint_erased_layer(self, image: Image.Image, erase_mask: np.ndarray) -> Image.Image:
        rgba = np.array(image.convert("RGBA"), dtype=np.uint8)
        alpha = rgba[:, :, 3]
        mask = cv2.bitwise_and((erase_mask > 0).astype(np.uint8) * 255, (alpha > 0).astype(np.uint8) * 255)
        if mask.max() == 0:
            return image.copy()

        result = rgba.copy()
        result[mask > 0, 3] = 0
        result[result[:, :, 3] < 36, 3] = 0
        result[result[:, :, 3] == 0, :3] = 0
        return Image.fromarray(result, "RGBA")

    def _split_overlapping_limb_masks(
        self,
        alpha: np.ndarray,
        first_mask: np.ndarray,
        second_mask: np.ndarray,
        first_points: list[tuple[int, int]],
        second_points: list[tuple[int, int]],
        padding: int,
    ) -> tuple[np.ndarray, np.ndarray]:
        overlap = cv2.bitwise_and(first_mask, second_mask)
        if overlap.max() == 0:
            return first_mask, second_mask

        first_core = self._tube_core(alpha, first_points, padding)
        second_core = self._tube_core(alpha, second_points, padding)
        first_dist = cv2.distanceTransform(255 - first_core, cv2.DIST_L2, 3)
        second_dist = cv2.distanceTransform(255 - second_core, cv2.DIST_L2, 3)

        first = first_mask.copy()
        second = second_mask.copy()
        choose_first = (overlap > 0) & (first_dist <= second_dist)
        choose_second = (overlap > 0) & ~choose_first
        first[choose_second] = 0
        second[choose_first] = 0
        return cv2.bitwise_and(first, alpha), cv2.bitwise_and(second, alpha)

    def _tube_core(self, alpha: np.ndarray, points: list[tuple[int, int]], padding: int) -> np.ndarray:
        height, width = alpha.shape[:2]
        mask = np.zeros((height, width), dtype=np.uint8)
        pts = np.array(points, dtype=np.int32).reshape((-1, 1, 2))
        cv2.polylines(mask, [pts], isClosed=False, color=255, thickness=max(3, padding // 2), lineType=cv2.LINE_AA)
        for x, y in points:
            cv2.circle(mask, (int(x), int(y)), max(2, padding // 3), 255, -1, lineType=cv2.LINE_AA)
        return mask

    def _tube_mask(self, alpha: np.ndarray, points: list[tuple[int, int]], padding: int) -> np.ndarray:
        height, width = alpha.shape[:2]
        mask = np.zeros((height, width), dtype=np.uint8)
        pts = np.array(points, dtype=np.int32).reshape((-1, 1, 2))
        cv2.polylines(mask, [pts], isClosed=False, color=255, thickness=padding * 2, lineType=cv2.LINE_AA)
        for x, y in points:
            cv2.circle(mask, (int(x), int(y)), padding, 255, -1, lineType=cv2.LINE_AA)
        return cv2.bitwise_and(mask, alpha)

    def _expand_mask(self, mask: np.ndarray, radius: int) -> np.ndarray:
        if radius <= 0 or mask.max() == 0:
            return mask
        size = (radius * 2) + 1
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))
        return cv2.dilate(mask, kernel, iterations=1)

    def _leg_mask(self, alpha: np.ndarray, points: list[tuple[int, int]], padding: int) -> np.ndarray:
        """Build a leg mask that includes boots/feet so no static shoe fragments remain."""
        mask = self._tube_mask(alpha, points, padding)
        height, width = alpha.shape[:2]
        ankle = points[-2]
        foot = points[-1]

        foot_left = max(0, min(ankle[0], foot[0]) - padding * 2)
        foot_right = min(width, max(ankle[0], foot[0]) + padding * 3)
        foot_top = max(0, min(ankle[1], foot[1]) - padding)
        foot_bottom = min(height, max(ankle[1], foot[1]) + padding * 2)

        foot_zone = np.zeros_like(alpha)
        foot_zone[foot_top:foot_bottom, foot_left:foot_right] = alpha[foot_top:foot_bottom, foot_left:foot_right]

        close_size = max(5, padding)
        if close_size % 2 == 0:
            close_size += 1
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (close_size, close_size))
        foot_zone = cv2.morphologyEx(foot_zone, cv2.MORPH_CLOSE, kernel, iterations=1)

        return np.maximum(mask, foot_zone)

    def _image_with_alpha(self, image: Image.Image, alpha: np.ndarray) -> Image.Image:
        layer = np.array(image.convert("RGBA"), dtype=np.uint8)
        layer[:, :, 3] = alpha.astype(np.uint8)
        layer = self._bleed_visible_rgb_into_transparent_pixels(layer)
        return Image.fromarray(layer, "RGBA")

    def _rotate_layer(self, image: Image.Image, angle: float, pivot: tuple[int, int]) -> Image.Image:
        prepared = Image.fromarray(
            self._bleed_visible_rgb_into_transparent_pixels(np.array(image.convert("RGBA"), dtype=np.uint8)),
            "RGBA",
        )
        return prepared.rotate(
            angle,
            center=pivot,
            resample=Image.BICUBIC,
            fillcolor=(0, 0, 0, 0),
        )

    def _bleed_visible_rgb_into_transparent_pixels(self, layer: np.ndarray) -> np.ndarray:
        alpha = layer[:, :, 3]
        visible = alpha > 0
        if not np.any(visible):
            return layer

        bleed_zone = cv2.dilate(visible.astype("uint8"), np.ones((3, 3), dtype=np.uint8), iterations=4) > 0
        transparent_edge = (alpha == 0) & bleed_zone
        if not np.any(transparent_edge):
            return layer

        for channel in range(3):
            channel_data = np.where(visible, layer[:, :, channel], 0).astype(np.uint8)
            dilated = cv2.dilate(channel_data, np.ones((3, 3), dtype=np.uint8), iterations=4)
            channel_data[transparent_edge] = dilated[transparent_edge]
            layer[:, :, channel] = channel_data
        layer[~bleed_zone & (alpha == 0), :3] = 0
        return layer

    def _translate_layer_full(self, image: Image.Image, dx: float, dy: float) -> Image.Image:
        canvas = Image.new("RGBA", image.size, (0, 0, 0, 0))
        canvas.alpha_composite(image, (int(round(dx)), int(round(dy))))
        return canvas

    def _transform_layer_full(
        self,
        image: Image.Image,
        angle: float,
        pivot: tuple[int, int],
        dx: float,
        dy: float,
    ) -> Image.Image:
        rotated = self._rotate_layer(image, angle, pivot)
        return self._translate_layer_full(rotated, dx, dy)

    def _alpha_composite_full(self, canvas: Image.Image, layer: Image.Image) -> None:
        canvas.alpha_composite(layer)

    def _remove_tiny_alpha_components(self, image: Image.Image) -> Image.Image:
        rgba = np.array(image.convert("RGBA"), dtype=np.uint8)
        alpha = rgba[:, :, 3]
        alpha[alpha < 24] = 0
        mask = (alpha > 0).astype(np.uint8)
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
        if count > 2:
            largest = max(range(1, count), key=lambda index: stats[index, cv2.CC_STAT_AREA])
            lx, ly, lw, lh, largest_area = [int(value) for value in stats[largest]]
            expand_x = max(8, int(lw * 0.16))
            expand_y = max(8, int(lh * 0.16))
            keep_left = max(0, lx - expand_x)
            keep_top = max(0, ly - expand_y)
            keep_right = min(mask.shape[1], lx + lw + expand_x)
            keep_bottom = min(mask.shape[0], ly + lh + expand_y)
            min_keep_area = max(120, int(largest_area * 0.012))
        else:
            largest = -1
            keep_left = keep_top = keep_right = keep_bottom = 0
            min_keep_area = 120

        for index in range(1, count):
            x, y, w, h, area = [int(value) for value in stats[index]]
            cx = x + w / 2
            cy = y + h / 2
            near_largest = (
                keep_left <= cx <= keep_right
                and keep_top <= cy <= keep_bottom
            )
            tiny_detached = area < 18
            if index != largest and (tiny_detached or (area < min_keep_area and not near_largest)):
                alpha[labels == index] = 0
        rgba[:, :, 3] = alpha
        rgba[alpha == 0, :3] = 0
        return Image.fromarray(rgba, "RGBA")

    def _composite_with_offset(self, canvas: Image.Image, layer: Image.Image, x: int, y: int) -> None:
        canvas_w, canvas_h = canvas.size
        layer_w, layer_h = layer.size
        left = max(0, x)
        top = max(0, y)
        right = min(canvas_w, x + layer_w)
        bottom = min(canvas_h, y + layer_h)
        if right <= left or bottom <= top:
            return

        crop_left = left - x
        crop_top = top - y
        crop_right = crop_left + (right - left)
        crop_bottom = crop_top + (bottom - top)
        cropped = layer.crop((crop_left, crop_top, crop_right, crop_bottom))
        canvas.alpha_composite(cropped, (left, top))

    def _landmark_point(
        self,
        landmarks: BodyLandmarks,
        name: str,
        fallback: tuple[int, int],
    ) -> tuple[int, int]:
        point = getattr(landmarks, name, None)
        if point is None:
            return fallback
        return int(point[0]), int(point[1])

    def _resize_to_sprite(self, image: Image.Image) -> Image.Image:
        """Fit visible character pixels into the sprite canvas without foot clipping."""
        rgba = image.convert("RGBA")
        bbox = rgba.getbbox()
        if bbox is None:
            return Image.new("RGBA", (self.sprite_width, self.sprite_height), (0, 0, 0, 0))

        img_full_w, img_full_h = rgba.size
        pad_x = max(1, int((bbox[2] - bbox[0]) * 0.025))
        pad_y = max(1, int((bbox[3] - bbox[1]) * 0.025))
        padded_bbox = (
            max(0, bbox[0] - pad_x),
            max(0, bbox[1] - pad_y),
            min(img_full_w, bbox[2] + pad_x),
            min(img_full_h, bbox[3] + pad_y),
        )
        character = rgba.crop(padded_bbox)
        img_w, img_h = character.size
        target_w = self.sprite_width
        target_h = self.sprite_height

        if img_w == target_w and img_h == target_h:
            return character.copy()

        side_margin = max(3, int(target_w * 0.04))
        top_margin = max(3, int(target_h * 0.03))
        bottom_margin = max(7, int(target_h * 0.04), int(img_h * 0.025))
        available_w = max(1, target_w - (side_margin * 2))
        available_h = max(1, target_h - top_margin - bottom_margin)

        scale = min(available_w / img_w, available_h / img_h)
        new_w = int(img_w * scale)
        new_h = int(img_h * scale)

        resized = character.resize((new_w, new_h), Image.LANCZOS)

        canvas = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
        paste_x = (target_w - new_w) // 2
        paste_y = max(top_margin, target_h - bottom_margin - new_h)
        canvas.paste(resized, (paste_x, paste_y), resized)

        return canvas

    def _apply_flash(self, img_np: np.ndarray) -> np.ndarray:
        """Applies white flash effect for hurt animation."""
        result = img_np.copy()
        alpha = result[:, :, 3]
        mask = alpha > 10

        result[mask, 0] = np.minimum(result[mask, 0] * 0.3 + 180, 255)
        result[mask, 1] = np.minimum(result[mask, 1] * 0.3 + 180, 255)
        result[mask, 2] = np.minimum(result[mask, 2] * 0.3 + 220, 255)

        return result

    def get_animation_info(self) -> dict:
        """Returns metadata about all available animations."""
        return {
            name: {
                "frame_count": len(data["frames"]),
                "fps": data["fps"],
                "loop": data["loop"]
            }
            for name, data in ANIMATION_LIBRARY.items()
        }


# Module-level instance
animation_engine = AnimationEngine()
