"""
Dress / Equipment Layer System
Manages dress items layered on the character image.
Each item attaches to a skeleton anchor and is composited before animation.
"""

from PIL import Image, ImageFilter
import numpy as np
from dataclasses import dataclass, field
from typing import Optional, Dict

from engine.detection.body_detector import BodyLandmarks


@dataclass
class DressItem:
    """A single dress / equipment layer."""
    slot:          str            # helmet, chest_armor, leg_armor, boots, cape, ...
    image:         Image.Image   # RGBA source image
    anchor:        str            # head | hair | chest | left_hand | right_hand |
                                  # legs | feet | back | neck | waist
    scale:         float = 1.0
    offset_x:      float = 0.0
    offset_y:      float = 0.0
    opacity:       float = 1.0
    layer_order:   int   = 0      # higher number renders on top
    tint_color:    Optional[tuple] = None   # (R, G, B)
    tint_strength: float = 0.0
    glow_color:    Optional[tuple] = None   # (R, G, B, A)
    glow_radius:   int   = 0


class DressSystem:
    """
    Composes dress items onto the character image at skeleton anchor positions.
    Call compose() before passing the image to AnimationEngine so the dress
    follows the character through every animation frame.
    """

    def __init__(self):
        self._items: Dict[str, DressItem] = {}

    def add_item(self, item: DressItem):
        self._items[item.slot] = item

    def remove_item(self, slot: str):
        self._items.pop(slot, None)

    def clear(self):
        self._items.clear()

    def has_items(self) -> bool:
        return bool(self._items)

    def compose(
        self,
        character_image: Image.Image,
        landmarks: BodyLandmarks,
    ) -> Image.Image:
        """
        Composites all active dress items onto character_image.
        Returns the combined RGBA image ready for AnimationEngine.
        """
        if not self._items:
            return character_image

        canvas = character_image.copy().convert("RGBA")

        for item in sorted(self._items.values(), key=lambda x: x.layer_order):
            anchor_pos = self._anchor_position(item.anchor, landmarks)
            if anchor_pos is None:
                continue

            dress_img = self._prepare(item, landmarks)

            if item.opacity < 1.0:
                arr = np.array(dress_img, dtype=np.float32)
                arr[:, :, 3] *= item.opacity
                dress_img = Image.fromarray(arr.astype(np.uint8), "RGBA")

            px = anchor_pos[0] - dress_img.width  // 2 + int(item.offset_x)
            py = anchor_pos[1] - dress_img.height // 2 + int(item.offset_y)
            canvas.paste(dress_img, (px, py), dress_img)

        return canvas

    # ── private helpers ────────────────────────────────────────────

    def _prepare(self, item: DressItem, landmarks: BodyLandmarks) -> Image.Image:
        img = item.image.convert("RGBA")

        char_h = landmarks.image_height
        target = int(char_h * 0.25 * item.scale)
        w, h   = img.size
        aspect = h / w if w > 0 else 1.0
        img    = img.resize((target, int(target * aspect)), Image.LANCZOS)

        if item.tint_color and item.tint_strength > 0:
            img = self._tint(img, item.tint_color, item.tint_strength)

        if item.glow_color and item.glow_radius > 0:
            img = self._glow(img, item.glow_color, item.glow_radius)

        return img

    def _anchor_position(self, anchor: str, lm: BodyLandmarks) -> Optional[tuple]:
        def mid(a, b):
            if a and b:
                return ((a[0] + b[0]) // 2, (a[1] + b[1]) // 2)
            return a or b

        return {
            "head":       lm.nose or lm.left_eye,
            "hair":       lm.nose,
            "chest":      lm.get_chest_position(),
            "left_hand":  lm.left_wrist  or lm.left_index,
            "right_hand": lm.right_wrist or lm.right_index,
            "legs":       mid(lm.left_knee,  lm.right_knee),
            "feet":       mid(lm.left_ankle, lm.right_ankle),
            "back":       lm.get_chest_position(),
            "neck":       mid(lm.left_shoulder, lm.right_shoulder),
            "waist":      mid(lm.left_hip, lm.right_hip),
        }.get(anchor)

    @staticmethod
    def _tint(img: Image.Image, color: tuple, strength: float) -> Image.Image:
        arr  = np.array(img, dtype=np.float32)
        r, g, b = color[:3]
        mask = arr[:, :, 3] > 10
        for ch, val in zip([0, 1, 2], [r, g, b]):
            arr[mask, ch] = np.clip(arr[mask, ch] * (1 - strength) + val * strength, 0, 255)
        return Image.fromarray(arr.astype(np.uint8), "RGBA")

    @staticmethod
    def _glow(img: Image.Image, color: tuple, radius: int) -> Image.Image:
        w, h  = img.size
        pad   = radius * 2
        layer = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
        alpha = img.split()[3]
        gc    = color[:4] if len(color) >= 4 else (*color, 180)
        colored = Image.new("RGBA", (w, h), gc)
        colored.putalpha(alpha)
        layer.paste(colored, (pad, pad), colored)
        layer = layer.filter(ImageFilter.GaussianBlur(radius=radius))
        result = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        result.paste(layer, (0, 0), layer)
        result.paste(img, (pad, pad), img)
        return result


dress_system = DressSystem()
