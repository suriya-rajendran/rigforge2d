"""
Character Pipeline
Full orchestration: image → background removal → detection → animation
→ dress → weapon → effects → export.
Maintains in-memory sessions keyed by character_id.
"""

import uuid
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

from PIL import Image

from engine.detection.background_remover import BackgroundRemover
from engine.detection.body_detector import BodyDetector, BodyLandmarks
from engine.detection.character_validator import character_validator
from engine.animation.animation_engine import ANIMATION_LIBRARY, AnimationEngine
from engine.animation.modular_animator import ModularAnimator
from engine.animation.pose_templates import preferred_pose_for_animation
from engine.dress.dress_system import DressSystem, DressItem
from engine.weapons.weapon_attacher import WeaponAttacher, WeaponConfig
from engine.effects.effect_engine import EffectEngine, EffectConfig
from engine.export.export_system import ExportSystem
from engine.layers.layer_system import CharacterLayer, LayerSystem
from engine.renderer.bone_renderer import BoneRenderer
from engine.rigging.skeleton import (
    HUMAN_JOINTS,
    build_skeleton_rig,
    reset_skeleton_sources,
    scale_landmarks_to_canvas,
    skeleton_to_landmarks,
    update_skeleton_rig,
)
from engine.rigging.modular_rig import build_modular_rig, build_multi_pose_modular_rig
from engine.rigging.part_segmenter import PartSegmenter
from engine.rigging.outline_model import build_multi_pose_outline_model, build_pose_outline_model
from engine.rigging.rig25d import build_rig25d_model
from config.settings import settings
from tools.crop_sheet import find_character_zone


POSE_ANIMATION_SOURCES = {
    "idle": ["front", "back", "side"],
    "walk": ["side"],
    "run": ["side"],
    "dash": ["side"],
    "attack_1": ["attack"],
    "attack_2": ["attack"],
    "jump": ["jump"],
    "hurt": ["hurt"],
    "death": ["death"],
}

VALID_POSES = {
    "front",
    "side",
    "back",
    "attack",
    "jump",
    "hurt",
    "death",
}

SPECIAL_POSES = {"parts_reference"}
PUPPET_ANIMATIONS = {"walk", "run"}


@dataclass
class ProcessedPose:
    pose_id: str
    original_image: Image.Image
    clean_image: Image.Image
    landmarks: BodyLandmarks
    skeleton: Dict[str, Any]
    layers: List[CharacterLayer]
    rig_image: Image.Image
    outline_model: Dict[str, Any] = field(default_factory=dict)
    rig25d_model: Dict[str, Any] = field(default_factory=dict)
    modular_rig: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CharacterSession:
    """State for one active character."""
    character_id:  str
    original_image: Image.Image
    clean_image:   Image.Image
    landmarks:     BodyLandmarks
    auto_skeleton: Dict[str, Any]              = field(default_factory=dict)
    skeleton:      Dict[str, Any]              = field(default_factory=dict)
    skeleton_revision: int                     = 1
    layers:        List[CharacterLayer]        = field(default_factory=list)
    animations:    Dict[str, List[Image.Image]] = field(default_factory=dict)
    animation_methods: Dict[str, str]            = field(default_factory=dict)
    dress_config:  Dict[str, dict]              = field(default_factory=dict)
    weapon_config: Optional[dict]               = None
    active_effects: List[str]                   = field(default_factory=list)
    poses:        Dict[str, ProcessedPose]       = field(default_factory=dict)
    animation_pose_sources: Dict[str, str]       = field(default_factory=dict)
    outline_model: Dict[str, Any]                 = field(default_factory=dict)
    rig25d_model: Dict[str, Any]                  = field(default_factory=dict)
    modular_rig: Dict[str, Any]                   = field(default_factory=dict)
    sprite_width:  int = 200
    sprite_height: int = 300


class CharacterPipeline:
    """
    Manages character processing sessions.
    Each uploaded image gets a short character_id.
    Subsequent dress / weapon / effect calls update the same session.
    """

    def __init__(self):
        self._sessions: Dict[str, CharacterSession] = {}
        self._bg       = BackgroundRemover()
        self._detector = BodyDetector()
        self._exporter = ExportSystem()
        self._layers   = LayerSystem()
        self._parts    = PartSegmenter()
        self._renderer = BoneRenderer()

    # ── session lifecycle ──────────────────────────────────────────

    def process_image(
        self,
        image:         Image.Image,
        sprite_width:  int = 200,
        sprite_height: int = 300,
    ) -> CharacterSession:
        """
        Full pipeline from raw image to animated character.
        Returns CharacterSession with all animations pre-generated.
        """
        cid = str(uuid.uuid4())[:8]

        # Auto-detect character sheets: if the image has a green separator band
        # between animation frames and the hero pose, crop to just the hero pose
        # BEFORE background removal (detection uses the original green background).
        zone = find_character_zone(image)
        if zone is not None:
            top_y, bot_y = zone
            print(f"  [pipeline] Sheet detected — cropping to hero zone y={top_y}:{bot_y}")
            image = image.crop((0, top_y, image.width, bot_y))

        clean = self._bg.remove(image)
        clean = self._bg.clean_edges(clean)
        clean = self._bg.remove_detached_foreground(clean)
        clean = self._bg.autocrop(clean)
        character_validator.validate_single_character(clean)

        detected_landmarks = self._detect_or_repair_landmarks(clean, "front")
        landmarks = self._scale_landmarks_to_sprite(
            detected_landmarks,
            clean,
            sprite_width,
            sprite_height,
        )
        skeleton = build_skeleton_rig(landmarks, source="auto")

        base_sprite = self._resize_clean_to_sprite(clean, sprite_width, sprite_height)
        layers = self._parts.segment(base_sprite, skeleton)
        modular_rig = build_modular_rig("front", skeleton, layers)
        outline_model = build_multi_pose_outline_model(
            {"front": build_pose_outline_model("front", base_sprite, landmarks)}
        )
        rig25d_model = {
            "type": "rig_25d_humanoid",
            "version": 1,
            "primary_pose": "front",
            "poses": {"front": build_rig25d_model("front", base_sprite, landmarks)},
        }
        rig_image = self._renderer.render(
            layers,
            skeleton,
            skeleton,
            (sprite_width, sprite_height),
        )

        engine     = AnimationEngine(sprite_width, sprite_height)
        animations = engine.generate_all_animations(base_sprite, landmarks)
        animation_methods = {
            name: self._animation_method(name)
            for name in animations
        }
        for animation_name in ("walk", "run"):
            try:
                animations[animation_name] = engine.generate_connected_walk_animation(
                    base_sprite,
                    landmarks,
                    run=animation_name == "run",
                )
                animation_methods[animation_name] = "connected_skeleton_deform"
            except Exception as exc:
                print(f"Warning: Failed to generate connected {animation_name}: {exc}")

        session = CharacterSession(
            character_id=cid,
            original_image=image,
            clean_image=clean,
            landmarks=landmarks,
            auto_skeleton=deepcopy(skeleton),
            skeleton=skeleton,
            layers=layers,
            animations=animations,
            animation_methods=animation_methods,
            outline_model=outline_model,
            rig25d_model=rig25d_model,
            modular_rig=modular_rig,
            sprite_width=sprite_width,
            sprite_height=sprite_height,
        )
        self._sessions[cid] = session
        return session

    def process_pose_images(
        self,
        pose_images: Mapping[str, Image.Image],
        sprite_width: int = 200,
        sprite_height: int = 300,
    ) -> CharacterSession:
        """Build a character session from one or more labeled source poses."""
        if not pose_images:
            raise ValueError("At least one pose image is required")

        invalid = [pose for pose in pose_images if pose not in VALID_POSES and pose not in SPECIAL_POSES]
        if invalid:
            raise ValueError(f"Unsupported pose type: {', '.join(invalid)}")

        cid = str(uuid.uuid4())[:8]
        animation_pose_images = {
            pose_id: image
            for pose_id, image in pose_images.items()
            if pose_id in VALID_POSES
        }
        if not animation_pose_images:
            raise ValueError("At least one animation pose image is required")

        poses = {
            pose_id: self._process_pose_image(pose_id, image, sprite_width, sprite_height)
            for pose_id, image in animation_pose_images.items()
        }
        primary_pose_id = self._primary_pose_id(poses)
        primary = poses[primary_pose_id]
        shared_skeleton = self._build_shared_skeleton(poses, primary_pose_id)
        outline_model = build_multi_pose_outline_model(
            {
                pose_id: pose.outline_model
                for pose_id, pose in poses.items()
                if pose.outline_model
            }
        )
        rig25d_model = {
            "type": "rig_25d_humanoid",
            "version": 1,
            "primary_pose": primary_pose_id,
            "poses": {
                pose_id: pose.rig25d_model
                for pose_id, pose in poses.items()
                if pose.rig25d_model
            },
        }
        modular_rig = build_multi_pose_modular_rig(
            {
                pose_id: {
                    "modular_rig": pose.modular_rig,
                }
                for pose_id, pose in poses.items()
            },
            primary_pose_id,
        )

        engine = AnimationEngine(sprite_width, sprite_height)
        modular_animator = ModularAnimator(sprite_width, sprite_height)
        animations: Dict[str, List[Image.Image]] = {}
        animation_methods: Dict[str, str] = {}
        animation_pose_sources: Dict[str, str] = {}
        for animation_name in ANIMATION_LIBRARY.keys():
            source_pose_id = self._pose_for_animation(animation_name, poses)
            if source_pose_id is None:
                continue
            source_pose = poses[source_pose_id]
            frames, method = modular_animator.generate_animation(
                source_pose.rig_image,
                source_pose.landmarks,
                source_pose.layers,
                source_pose.skeleton,
                shared_skeleton,
                animation_name,
            )
            animations[animation_name] = frames
            animation_methods[animation_name] = method
            animation_pose_sources[animation_name] = source_pose_id

        session = CharacterSession(
            character_id=cid,
            original_image=primary.original_image,
            clean_image=primary.clean_image,
            landmarks=primary.landmarks,
            auto_skeleton=deepcopy(primary.skeleton),
            skeleton=deepcopy(primary.skeleton),
            layers=deepcopy(primary.layers),
            animations=animations,
            animation_methods=animation_methods,
            poses=poses,
            animation_pose_sources=animation_pose_sources,
            outline_model=outline_model,
            rig25d_model=rig25d_model,
            modular_rig=modular_rig,
            sprite_width=sprite_width,
            sprite_height=sprite_height,
        )
        self._sessions[cid] = session
        return session

    def _process_pose_image(
        self,
        pose_id: str,
        image: Image.Image,
        sprite_width: int,
        sprite_height: int,
    ) -> ProcessedPose:
        zone = find_character_zone(image)
        if zone is not None:
            top_y, bot_y = zone
            print(f"  [pipeline] Sheet detected for {pose_id} - cropping to hero zone y={top_y}:{bot_y}")
            image = image.crop((0, top_y, image.width, bot_y))

        clean = self._bg.remove(image)
        clean = self._bg.clean_edges(clean)
        clean = self._bg.remove_detached_foreground(clean)
        clean = self._bg.autocrop(clean)
        character_validator.validate_single_character(clean)

        detected_landmarks = self._detect_or_repair_landmarks(clean, pose_id)
        landmarks = self._scale_landmarks_to_sprite(
            detected_landmarks,
            clean,
            sprite_width,
            sprite_height,
        )
        skeleton = build_skeleton_rig(landmarks, source="auto")

        base_sprite = self._resize_clean_to_sprite(clean, sprite_width, sprite_height)
        layers = self._parts.segment(base_sprite, skeleton)
        outline_model = build_pose_outline_model(pose_id, base_sprite, landmarks)
        rig25d_model = build_rig25d_model(pose_id, base_sprite, landmarks)
        modular_rig = build_modular_rig(pose_id, skeleton, layers)

        return ProcessedPose(
            pose_id=pose_id,
            original_image=image,
            clean_image=clean,
            landmarks=landmarks,
            skeleton=skeleton,
            layers=layers,
            rig_image=base_sprite,
            outline_model=outline_model,
            rig25d_model=rig25d_model,
            modular_rig=modular_rig,
        )

    def _detect_or_repair_landmarks(
        self,
        image: Image.Image,
        pose_id: str,
    ) -> BodyLandmarks:
        detected = self._detector.detect_or_estimate(image)
        estimate = self._detector._correct_t_pose_arms(
            image,
            self._detector._estimate_landmarks(image),
        )
        if self._should_use_silhouette_landmarks(detected, estimate, pose_id):
            return estimate
        return detected

    def _should_use_silhouette_landmarks(
        self,
        detected: BodyLandmarks,
        estimate: BodyLandmarks,
        pose_id: str,
    ) -> bool:
        front_like_poses = {
            "front",
            "back",
            "attack",
            "jump",
            "hurt",
            "death",
        }
        if pose_id not in front_like_poses:
            return False

        width = max(1, detected.image_width)
        detected_shoulder_width = self._point_distance_x(detected.left_shoulder, detected.right_shoulder)
        estimated_shoulder_width = self._point_distance_x(estimate.left_shoulder, estimate.right_shoulder)
        detected_hip_width = self._point_distance_x(detected.left_hip, detected.right_hip)
        estimated_hip_width = self._point_distance_x(estimate.left_hip, estimate.right_hip)
        detected_wrist_width = self._point_distance_x(detected.left_wrist, detected.right_wrist)
        estimated_wrist_width = self._point_distance_x(estimate.left_wrist, estimate.right_wrist)

        shoulders_collapsed = (
            estimated_shoulder_width > 0
            and detected_shoulder_width < max(width * 0.14, estimated_shoulder_width * 0.45)
        )
        hips_collapsed = (
            estimated_hip_width > 0
            and detected_hip_width < max(width * 0.08, estimated_hip_width * 0.45)
        )
        nose_drifted = self._point_distance(detected.nose, estimate.nose) > width * 0.18
        shoulders_crossed = (
            detected.left_shoulder is not None
            and detected.right_shoulder is not None
            and detected.left_shoulder[0] > detected.right_shoulder[0]
        )
        wrists_collapsed = (
            estimated_wrist_width > width * 0.35
            and detected_wrist_width < estimated_wrist_width * 0.55
        )

        return shoulders_collapsed or hips_collapsed or nose_drifted or shoulders_crossed or wrists_collapsed

    def _point_distance_x(self, first: Optional[tuple], second: Optional[tuple]) -> float:
        if first is None or second is None:
            return 0.0
        return abs(float(first[0]) - float(second[0]))

    def _point_distance(self, first: Optional[tuple], second: Optional[tuple]) -> float:
        if first is None or second is None:
            return 0.0
        dx = float(first[0]) - float(second[0])
        dy = float(first[1]) - float(second[1])
        return (dx * dx + dy * dy) ** 0.5

    def _primary_pose_id(self, poses: Mapping[str, ProcessedPose]) -> str:
        for pose_id in ("front", "side", "back"):
            if pose_id in poses:
                return pose_id
        return next(iter(poses.keys()))

    def _build_shared_skeleton(
        self,
        poses: Mapping[str, ProcessedPose],
        primary_pose_id: str,
    ) -> Dict[str, Any]:
        """Build one canonical rig from all uploaded pose skeletons."""
        shared = deepcopy(poses[primary_pose_id].skeleton)
        shared_joints = shared.get("joints", {})

        for joint_name in HUMAN_JOINTS:
            samples = []
            for pose in poses.values():
                joint = pose.skeleton.get("joints", {}).get(joint_name)
                if not isinstance(joint, Mapping) or not joint.get("visible", True):
                    continue
                if joint.get("x") is None or joint.get("y") is None:
                    continue
                samples.append((float(joint["x"]), float(joint["y"])))

            if not samples:
                continue

            target = dict(shared_joints.get(joint_name, {}))
            target["x"] = int(round(sum(point[0] for point in samples) / len(samples)))
            target["y"] = int(round(sum(point[1] for point in samples) / len(samples)))
            target["visible"] = True
            target["source"] = "shared"
            shared_joints[joint_name] = target

        shared["source"] = "shared"
        return update_skeleton_rig(shared, shared_joints)

    def _pose_for_animation(
        self,
        animation_name: str,
        poses: Mapping[str, ProcessedPose],
    ) -> Optional[str]:
        return preferred_pose_for_animation(animation_name, list(poses.keys()))

    def _animation_method(self, animation_name: str) -> str:
        if animation_name in PUPPET_ANIMATIONS:
            return "keyframe_puppet"
        if animation_name in {"walk", "run"}:
            return "connected_skeleton_deform"
        if animation_name == "jump":
            return "connected_jump_deform"
        if animation_name in {"attack_1", "attack_2"}:
            return "connected_attack_deform"
        if animation_name in {"dash", "hurt", "death"}:
            return "pose_keyframes"
        return "base_keyframes"

    def get_session(self, character_id: str) -> Optional[CharacterSession]:
        return self._sessions.get(character_id)

    def delete_session(self, character_id: str):
        self._sessions.pop(character_id, None)

    def get_base_sprite(self, character_id: str) -> Optional[Image.Image]:
        """Returns the transparent base character on the exported sprite canvas."""
        session = self.get_session(character_id)
        if not session:
            return None
        return self._base_sprite_image(session)

    # ── skeleton / rig ──────────────────────────────────────────────────────

    def get_skeleton(self, character_id: str) -> Dict[str, Any]:
        session = self._require_session(character_id)
        return {
            "character_id": character_id,
            "revision": session.skeleton_revision,
            "image_size": {
                "width": session.sprite_width,
                "height": session.sprite_height,
            },
            "skeleton": session.skeleton,
            "layers": self._layers.metadata(session.layers),
            "outline_model": session.outline_model,
            "rig25d_model": session.rig25d_model,
            "modular_rig": session.modular_rig,
        }

    def render_rig_image(self, character_id: str) -> Image.Image:
        """Returns the current manual rig render as a transparent PNG."""
        session = self._require_session(character_id)
        return self._render_session_rig(session)

    def get_layers(self, character_id: str) -> Dict[str, Any]:
        session = self._require_session(character_id)
        return {
            "character_id": character_id,
            "revision": session.skeleton_revision,
            "layers": self._layers.metadata(session.layers),
        }

    def update_layer(
        self,
        character_id: str,
        layer_id: str,
        updates: Mapping[str, Any],
        regenerate: bool = True,
    ) -> Dict[str, Any]:
        session = self._require_session(character_id)
        layer = next((item for item in session.layers if item.id == layer_id), None)
        if layer is None:
            raise ValueError(f"Layer not found: {layer_id}")

        if "visible" in updates and updates["visible"] is not None:
            layer.visible = bool(updates["visible"])
        if "locked" in updates and updates["locked"] is not None:
            layer.locked = bool(updates["locked"])
        if "order" in updates and updates["order"] is not None:
            layer.order = int(updates["order"])
        if "bone" in updates and updates["bone"]:
            layer.bone = str(updates["bone"])
        if "anchor_joint" in updates and updates["anchor_joint"]:
            layer.anchor_joint = str(updates["anchor_joint"])
        if "name" in updates and updates["name"]:
            layer.name = str(updates["name"])

        session.layers.sort(key=lambda item: item.order)
        session.skeleton_revision += 1

        if regenerate:
            self._regenerate_base_animations(session)

        return self.get_layers(character_id)

    def update_skeleton(
        self,
        character_id: str,
        updates: Mapping[str, Mapping[str, Any]],
        regenerate: bool = True,
    ) -> Dict[str, Any]:
        session = self._require_session(character_id)
        session.skeleton = update_skeleton_rig(session.skeleton, updates)
        session.landmarks = skeleton_to_landmarks(session.skeleton, session.landmarks)
        session.skeleton_revision += 1

        if regenerate:
            self._regenerate_base_animations(session)

        return self.get_skeleton(character_id)

    def reset_skeleton(self, character_id: str, regenerate: bool = True) -> Dict[str, Any]:
        session = self._require_session(character_id)
        session.skeleton = reset_skeleton_sources(session.auto_skeleton, source="auto")
        session.landmarks = skeleton_to_landmarks(session.skeleton, session.landmarks)
        session.skeleton_revision += 1

        if regenerate:
            self._regenerate_base_animations(session)

        return self.get_skeleton(character_id)

    # ── dress ──────────────────────────────────────────────────────

    def apply_dress(self, character_id: str, item: DressItem) -> Dict[str, List[Image.Image]]:
        """
        Composites a dress item onto the character and regenerates all animations.
        Dress items accumulate — each call adds/replaces the item in its slot.
        """
        session = self._require_session(character_id)

        # Build a fresh DressSystem with all accumulated items + this new one
        # We store previously applied dress images in session.dress_config so we
        # can replay them when the character is regenerated.
        session.dress_config[item.slot] = {
            "slot":       item.slot,
            "anchor":     item.anchor,
            "scale":      item.scale,
            "offset_x":   item.offset_x,
            "offset_y":   item.offset_y,
            "opacity":    item.opacity,
            "layer_order": item.layer_order,
        }

        # Compose dress onto clean image and regenerate
        ds = DressSystem()
        ds.add_item(item)
        composed = ds.compose(session.clean_image, session.landmarks)

        engine = AnimationEngine(session.sprite_width, session.sprite_height)
        session.animations = engine.generate_all_animations(composed, session.landmarks)
        session.animation_methods = {
            name: self._animation_method(name)
            for name in session.animations
        }
        return session.animations

    def remove_dress(self, character_id: str, slot: str):
        session = self._require_session(character_id)
        session.dress_config.pop(slot, None)

    # ── weapon ─────────────────────────────────────────────────────

    def apply_weapon(
        self,
        character_id: str,
        weapon_image: Image.Image,
        config:       WeaponConfig,
    ) -> Dict[str, List[Image.Image]]:
        """Attaches weapon to all animation frames."""
        session = self._require_session(character_id)

        attacher = WeaponAttacher()
        attacher.load_weapon(weapon_image, config)

        session.weapon_config = {
            "scale":        config.scale,
            "glow_enabled": config.glow_enabled,
            "hand":         config.hand,
        }

        updated: Dict[str, List[Image.Image]] = {}
        for anim_name, frames in session.animations.items():
            updated[anim_name] = attacher.attach_to_animation(
                frames, session.landmarks, anim_name
            )
        session.animations = updated
        return updated

    def remove_weapon(self, character_id: str):
        session = self._require_session(character_id)
        session.weapon_config = None

    # ── effects ────────────────────────────────────────────────────

    def apply_effect(
        self,
        character_id: str,
        effect:       EffectConfig,
    ) -> Dict[str, List[Image.Image]]:
        """Applies a visual effect to all animation frames."""
        session = self._require_session(character_id)

        if effect.name not in session.active_effects:
            session.active_effects.append(effect.name)

        eng = EffectEngine()
        eng.add_effect(effect)

        updated: Dict[str, List[Image.Image]] = {}
        for anim_name, frames in session.animations.items():
            updated[anim_name] = eng.apply_to_animation(frames)
        session.animations = updated
        return updated

    def remove_effect(self, character_id: str, effect_name: str):
        session = self._require_session(character_id)
        if effect_name in session.active_effects:
            session.active_effects.remove(effect_name)

    # ── previews ───────────────────────────────────────────────────

    def get_frame_preview(
        self,
        character_id:   str,
        animation_name: str,
        frame_index:    int = 0,
    ) -> Optional[Image.Image]:
        session = self.get_session(character_id)
        if not session:
            return None
        frames = session.animations.get(animation_name, [])
        if not frames:
            return None
        return frames[frame_index % len(frames)]

    # ── exports ────────────────────────────────────────────────────

    def export_spritesheet(
        self,
        character_id:   str,
        frames_per_row: int = 8,
    ) -> Path:
        session = self._require_session(character_id)
        result  = self._exporter.export_spritesheet(
            session.animations, character_id, frames_per_row
        )
        return result.file_path

    def export_gif(self, character_id: str, animation_name: str) -> Path:
        session = self._require_session(character_id)
        frames  = session.animations.get(animation_name)
        if not frames:
            raise ValueError(f"Animation not found: {animation_name}")
        result = self._exporter.export_gif(frames, animation_name, character_id)
        return result.file_path

    def export_frames_zip(self, character_id: str) -> Path:
        session = self._require_session(character_id)
        result  = self._exporter.export_frames_zip(session.animations, character_id)
        return result.file_path

    def export_metadata(self, character_id: str) -> dict:
        session = self._require_session(character_id)
        result  = self._exporter.export_metadata_json(
            character_id,
            session.skeleton,
            session.animations,
            {
                "dress":   session.dress_config,
                "weapon":  session.weapon_config,
                "effects": session.active_effects,
                "layers":  self._layers.metadata(session.layers),
                "available_poses": list(session.poses.keys()),
                "animation_pose_sources": session.animation_pose_sources,
                "animation_methods": session.animation_methods,
                "outline_model": session.outline_model,
                "rig25d_model": session.rig25d_model,
                "modular_rig": session.modular_rig,
            },
        )
        return result.metadata

    # ── internal ───────────────────────────────────────────────────

    def _require_session(self, character_id: str) -> CharacterSession:
        session = self._sessions.get(character_id)
        if not session:
            raise ValueError(f"Character session not found: {character_id}")
        return session

    def _base_sprite_image(self, session: CharacterSession) -> Image.Image:
        return self._resize_clean_to_sprite(
            session.clean_image,
            session.sprite_width,
            session.sprite_height,
        )

    def _regenerate_base_animations(self, session: CharacterSession):
        engine = AnimationEngine(session.sprite_width, session.sprite_height)
        # Manual skeleton edits should update motion landmarks, not rebuild the
        # visible sprite from rough auto-cut layers. The layer renderer is useful
        # for debug feedback, but it can tear detailed clothing after joint edits.
        rig_image = self._base_sprite_image(session)
        session.animations = engine.generate_all_animations(
            rig_image,
            session.landmarks,
        )
        session.animation_methods = {
            name: self._animation_method(name)
            for name in session.animations
        }
        if session.layers and session.auto_skeleton and session.skeleton:
            for animation_name in ("walk", "run"):
                try:
                    session.animations[animation_name] = engine.generate_connected_walk_animation(
                        rig_image,
                        session.landmarks,
                        run=animation_name == "run",
                    )
                    session.animation_methods[animation_name] = "connected_skeleton_manual"
                except Exception as exc:
                    print(f"Warning: Failed to regenerate connected {animation_name}: {exc}")

    def _render_session_rig(self, session: CharacterSession) -> Image.Image:
        if not session.layers:
            session.layers = self._layers.build_auto_layers(
                self._base_sprite_image(session),
                session.auto_skeleton or session.skeleton,
            )
        return self._renderer.render(
            session.layers,
            session.auto_skeleton or session.skeleton,
            session.skeleton,
            (session.sprite_width, session.sprite_height),
        )

    def _resize_clean_to_sprite(
        self,
        image: Image.Image,
        sprite_width: int,
        sprite_height: int,
    ) -> Image.Image:
        engine = AnimationEngine(sprite_width, sprite_height)
        return engine._resize_to_sprite(image)

    def _scale_landmarks_to_sprite(
        self,
        landmarks: BodyLandmarks,
        image: Image.Image,
        sprite_width: int,
        sprite_height: int,
    ) -> BodyLandmarks:
        """Map landmarks through the same crop, scale, and paste used for sprites."""
        rgba = image.convert("RGBA")
        bbox = rgba.getbbox()
        if bbox is None:
            return scale_landmarks_to_canvas(landmarks, sprite_width, sprite_height)

        img_full_w, img_full_h = rgba.size
        pad_x = max(1, int((bbox[2] - bbox[0]) * 0.025))
        pad_y = max(1, int((bbox[3] - bbox[1]) * 0.025))
        padded_bbox = (
            max(0, bbox[0] - pad_x),
            max(0, bbox[1] - pad_y),
            min(img_full_w, bbox[2] + pad_x),
            min(img_full_h, bbox[3] + pad_y),
        )

        cropped_w = max(1, padded_bbox[2] - padded_bbox[0])
        cropped_h = max(1, padded_bbox[3] - padded_bbox[1])
        side_margin = max(3, int(sprite_width * 0.04))
        top_margin = max(3, int(sprite_height * 0.03))
        bottom_margin = max(7, int(sprite_height * 0.04), int(cropped_h * 0.025))
        available_w = max(1, sprite_width - (side_margin * 2))
        available_h = max(1, sprite_height - top_margin - bottom_margin)
        scale = min(available_w / cropped_w, available_h / cropped_h)
        scaled_w = int(cropped_w * scale)
        scaled_h = int(cropped_h * scale)
        paste_x = (sprite_width - scaled_w) // 2
        paste_y = max(top_margin, sprite_height - bottom_margin - scaled_h)

        result = BodyLandmarks(image_width=sprite_width, image_height=sprite_height)
        for name in HUMAN_JOINTS:
            point = getattr(landmarks, name, None)
            if point is None:
                continue
            x, y = point
            mapped_x = int(round(((x - padded_bbox[0]) * scale) + paste_x))
            mapped_y = int(round(((y - padded_bbox[1]) * scale) + paste_y))
            mapped_x = max(0, min(sprite_width, mapped_x))
            mapped_y = max(0, min(sprite_height, mapped_y))
            setattr(result, name, (mapped_x, mapped_y))
        return result


pipeline = CharacterPipeline()
