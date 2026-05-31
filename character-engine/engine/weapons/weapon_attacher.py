"""
Weapon Attachment Module
Attaches a weapon image to the character's hand position
Weapon follows hand through all animation frames
Supports glow effects, scale, rotation offset
"""

from PIL import Image, ImageFilter, ImageEnhance
import numpy as np
import cv2
import math
from dataclasses import dataclass
from typing import Optional, List

from engine.detection.body_detector import BodyLandmarks


@dataclass
class WeaponConfig:
    """Configuration for weapon attachment."""
    scale:          float = 1.0    # weapon size relative to character
    rotation_offset: float = 0.0  # degrees — adjust angle of weapon
    offset_x:       float = 0.0   # pixel offset from hand position
    offset_y:       float = 0.0   # pixel offset from hand position
    glow_enabled:   bool  = False  # add glow effect
    glow_color:     tuple = (200, 160, 40, 180)  # RGBA gold glow
    glow_radius:    int   = 8      # glow blur radius
    flip_x:         bool  = False  # mirror weapon horizontally
    hand:           str   = "right"  # "right" or "left"


class WeaponAttacher:
    """
    Attaches weapon images to character animation frames.
    Weapon is positioned at hand landmark and transforms with it.
    """

    def __init__(self):
        self.weapon_image:  Optional[Image.Image] = None
        self.weapon_config: Optional[WeaponConfig] = None

    def load_weapon(
        self,
        weapon_image: Image.Image,
        config: Optional[WeaponConfig] = None
    ):
        """
        Loads weapon image and configuration.
        Call this once before attaching to frames.
        """
        self.weapon_config = config or WeaponConfig()

        # Remove background from weapon if needed
        weapon = weapon_image.convert("RGBA")

        # Apply flip if configured
        if self.weapon_config.flip_x:
            weapon = weapon.transpose(Image.FLIP_LEFT_RIGHT)

        self.weapon_image = weapon

    def attach_to_frame(
        self,
        character_frame: Image.Image,
        landmarks: BodyLandmarks,
        frame_index: int,
        animation_name: str
    ) -> Image.Image:
        """
        Attaches weapon to a single animation frame.
        Positions weapon at hand location.
        """
        if self.weapon_image is None:
            return character_frame

        config = self.weapon_config
        frame  = character_frame.copy()

        # Get hand position
        hand_pos = self._get_hand_position(landmarks, config.hand)
        if hand_pos is None:
            return frame

        # Get weapon rotation for this animation frame
        weapon_angle = self._get_weapon_angle(animation_name, frame_index)
        weapon_angle += config.rotation_offset

        # Calculate weapon size based on character height
        char_h = character_frame.height
        weapon_size = int(char_h * 0.6 * config.scale)

        # Resize weapon
        w_w, w_h = self.weapon_image.size
        aspect   = w_h / w_w if w_w > 0 else 1.0
        new_w    = weapon_size
        new_h    = int(weapon_size * aspect)
        weapon   = self.weapon_image.resize((new_w, new_h), Image.LANCZOS)

        # Apply glow effect if enabled
        if config.glow_enabled:
            weapon = self._apply_glow(weapon, config.glow_color, config.glow_radius)

        # Rotate weapon
        if weapon_angle != 0:
            weapon = weapon.rotate(-weapon_angle, expand=True, resample=Image.BICUBIC)

        # Calculate paste position
        paste_x = hand_pos[0] - weapon.width  // 2 + int(config.offset_x)
        paste_y = hand_pos[1] - weapon.height // 3 + int(config.offset_y)

        # Paste weapon onto frame
        frame.paste(weapon, (paste_x, paste_y), weapon)

        return frame

    def attach_to_animation(
        self,
        frames: List[Image.Image],
        landmarks: BodyLandmarks,
        animation_name: str
    ) -> List[Image.Image]:
        """
        Attaches weapon to all frames of an animation.
        Returns list of frames with weapon attached.
        """
        if self.weapon_image is None:
            return frames

        return [
            self.attach_to_frame(frame, landmarks, i, animation_name)
            for i, frame in enumerate(frames)
        ]

    def _get_hand_position(self, landmarks: BodyLandmarks, hand: str) -> Optional[tuple]:
        """Gets the hand position based on which hand is configured."""
        if hand == "right":
            return (
                landmarks.right_wrist
                or landmarks.right_index
                or landmarks.right_pinky
            )
        else:
            return (
                landmarks.left_wrist
                or landmarks.left_index
                or landmarks.left_pinky
            )

    def _get_weapon_angle(self, animation_name: str, frame_index: int) -> float:
        """
        Returns weapon rotation angle for a given animation frame.
        Weapon rotates with arm movement.
        """
        # Animation-specific weapon rotations
        weapon_rotations = {
            "idle":     [0, 2, 3, 2, 0, -1, -1, 0],
            "walk":     [10, 15, 10, 5, 0, -5, -10, -5],
            "run":      [20, 30, 25, 15, 5, -5, -15, -10],
            "jump":     [0, -15, -30, -40, -40, -30, -15, 0, 5, 0],
            "dash":     [0, 30, 45, 45, 35, 20],
            "attack_1": [-30, -60, -90, 30, 60, 45, 20, 0],
            "attack_2": [0, 45, 90, 120, 90, 45, 0],
            "hurt":     [0, 20, 25, 20, 10, 0],
            "death":    [0, -15, -30, -50, -65, -75, -85, -90, -90, -90],
        }

        rotations = weapon_rotations.get(animation_name, [0])
        idx = frame_index % len(rotations)
        return float(rotations[idx])

    def _apply_glow(
        self,
        weapon: Image.Image,
        glow_color: tuple,
        radius: int
    ) -> Image.Image:
        """
        Adds glow effect to weapon.
        Creates a colored blur layer behind the weapon.
        """
        w, h = weapon.size
        glow_size = (w + radius * 4, h + radius * 4)

        # Create glow layer
        glow_layer = Image.new("RGBA", glow_size, (0, 0, 0, 0))

        # Get weapon alpha as mask
        weapon_alpha = weapon.split()[3] if weapon.mode == "RGBA" else None

        if weapon_alpha:
            # Create colored version using glow color
            glow_colored = Image.new("RGBA", (w, h), glow_color)
            glow_colored.putalpha(weapon_alpha)

            # Paste centered on glow layer
            offset_x = radius * 2
            offset_y = radius * 2
            glow_layer.paste(glow_colored, (offset_x, offset_y), glow_colored)

            # Blur the glow
            glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=radius))

        # Create output canvas
        result_size = glow_size
        result = Image.new("RGBA", result_size, (0, 0, 0, 0))

        # Paste glow first then weapon on top
        result.paste(glow_layer, (0, 0), glow_layer)

        weapon_offset_x = radius * 2
        weapon_offset_y = radius * 2
        result.paste(weapon, (weapon_offset_x, weapon_offset_y), weapon)

        return result

    def create_vel_glow_effect(self, weapon: Image.Image, stage: int) -> Image.Image:
        """
        Creates Vel weapon specific glow based on upgrade stage.
        Stage 1 = no glow, Stage 7 = maximum divine glow
        """
        glow_configs = {
            1: None,
            2: {"color": (200, 160, 40, 100), "radius": 4},
            3: {"color": (210, 170, 50, 140), "radius": 6},
            4: {"color": (100, 180, 255, 160), "radius": 8},
            5: {"color": (220, 180, 40, 180),  "radius": 10},
            6: {"color": (240, 200, 60, 200),  "radius": 14},
            7: {"color": (255, 240, 120, 220), "radius": 20},
        }

        config = glow_configs.get(stage)
        if config is None:
            return weapon

        return self._apply_glow(weapon, config["color"], config["radius"])


# Module-level instance
weapon_attacher = WeaponAttacher()
