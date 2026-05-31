"""Animation generator for modular 2D rigs."""

from __future__ import annotations

from typing import Any, List, Mapping

from PIL import Image

from engine.animation.animation_engine import AnimationEngine
from engine.animation.side_view_walk import SideViewWalkRenderer
from engine.detection.body_detector import BodyLandmarks
from engine.layers.layer_system import CharacterLayer


class ModularAnimator:
    """Uses pose templates and segmented parts to generate animation frames."""

    PART_ANIMATIONS = {"walk", "run"}

    def __init__(self, sprite_width: int, sprite_height: int) -> None:
        self._engine = AnimationEngine(sprite_width, sprite_height)
        self._side_walk = SideViewWalkRenderer(sprite_width, sprite_height)
        self.sprite_width = sprite_width
        self.sprite_height = sprite_height

    def generate_animation(
        self,
        base_sprite: Image.Image,
        landmarks: BodyLandmarks,
        layers: List[CharacterLayer],
        source_skeleton: Mapping[str, Any],
        shared_skeleton: Mapping[str, Any],
        animation_name: str,
    ) -> tuple[List[Image.Image], str]:
        if animation_name in self.PART_ANIMATIONS:
            frames = self._side_walk.generate(
                layers,
                source_skeleton,
                run=animation_name == "run",
            )
            return frames, "side_view_bone_renderer"

        frames = self._engine.generate_animation(base_sprite, landmarks, animation_name)
        return frames, "modular_pose_template"
