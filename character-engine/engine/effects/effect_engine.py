"""
Character Effect Engine
Applies per-frame visual effects to animation frames.
Supported: aura, fire, ice, electric, dark, holy, ghost, blood, smoke
"""

from PIL import Image, ImageFilter, ImageDraw
import numpy as np
import math
import random
from dataclasses import dataclass
from typing import Optional, Dict, List


@dataclass
class EffectConfig:
    name:      str
    intensity: float = 1.0
    color:     Optional[tuple] = None
    speed:     float = 1.0


class EffectEngine:
    """Applies visual effects to animation frames."""

    def __init__(self):
        self._effects: Dict[str, EffectConfig] = {}

    def add_effect(self, effect: EffectConfig):
        self._effects[effect.name] = effect

    def remove_effect(self, name: str):
        self._effects.pop(name, None)

    def clear(self):
        self._effects.clear()

    def has_effects(self) -> bool:
        return bool(self._effects)

    def apply_to_frame(
        self,
        frame: Image.Image,
        frame_index: int,
        total_frames: int,
    ) -> Image.Image:
        result = frame.copy()
        for name, cfg in self._effects.items():
            result = self._dispatch(result, name, cfg, frame_index, total_frames)
        return result

    def apply_to_animation(self, frames: List[Image.Image]) -> List[Image.Image]:
        total = len(frames)
        return [self.apply_to_frame(f, i, total) for i, f in enumerate(frames)]

    # ── dispatch ───────────────────────────────────────────────────

    def _dispatch(
        self,
        frame: Image.Image,
        name: str,
        cfg: EffectConfig,
        fi: int,
        total: int,
    ) -> Image.Image:
        handlers = {
            "aura":     self._aura,
            "fire":     self._fire,
            "ice":      self._ice,
            "electric": self._electric,
            "dark":     self._dark,
            "holy":     self._holy,
            "ghost":    self._ghost,
            "blood":    self._blood,
            "smoke":    self._smoke,
        }
        fn = handlers.get(name)
        return fn(frame, cfg, fi) if fn else frame

    # ── helpers ────────────────────────────────────────────────────

    @staticmethod
    def _alpha(frame: Image.Image) -> np.ndarray:
        return np.array(frame.convert("RGBA"))[:, :, 3]

    @staticmethod
    def _overlay(base: Image.Image, layer: Image.Image) -> Image.Image:
        out = Image.new("RGBA", base.size, (0, 0, 0, 0))
        out.paste(layer, (0, 0), layer)
        out.paste(base,  (0, 0), base)
        return out

    # ── AURA ───────────────────────────────────────────────────────

    def _aura(self, frame: Image.Image, cfg: EffectConfig, fi: int) -> Image.Image:
        color  = cfg.color or (160, 100, 255, 150)
        pulse  = 0.7 + 0.3 * math.sin(fi * 0.4)
        radius = max(1, int(10 * cfg.intensity * pulse))
        alpha  = self._alpha(frame)
        arr    = np.zeros((*alpha.shape, 4), dtype=np.uint8)
        mask   = alpha > 30
        a_val  = int(min(255, (color[3] if len(color) > 3 else 150) * pulse * cfg.intensity))
        arr[mask] = [color[0], color[1], color[2], a_val]
        aura = Image.fromarray(arr, "RGBA").filter(ImageFilter.GaussianBlur(radius))
        return self._overlay(frame, aura)

    # ── FIRE ───────────────────────────────────────────────────────

    def _fire(self, frame: Image.Image, cfg: EffectConfig, fi: int) -> Image.Image:
        w, h   = frame.size
        layer  = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw   = ImageDraw.Draw(layer)
        alpha  = self._alpha(frame)
        rows   = np.where(np.any(alpha > 30, axis=1))[0]
        if not len(rows):
            return frame
        base_y = int(rows[-1])
        rng    = random.Random(fi * 7 + 42)
        for _ in range(int(15 * cfg.intensity)):
            xs = np.where(alpha[min(base_y, h - 1)] > 30)[0]
            px = int(rng.choice(xs)) if len(xs) else rng.randint(w // 4, 3 * w // 4)
            fh = rng.randint(10, int(40 * cfg.intensity))
            py = base_y - rng.randint(0, 5)
            for dy in range(fh):
                rt = dy / fh
                av = int(220 * (1 - rt))
                if   rt < 0.3: r, g, b = 255, int(200 * (1 - rt * 2)), 0
                elif rt < 0.6: r, g, b = 255, int(80  * (1 - rt)),     0
                else:          r, g, b = int(180 * (1 - rt)), 0, 0
                draw.point((px + rng.randint(-2, 2), py - dy), fill=(r, g, b, av))
        layer = layer.filter(ImageFilter.GaussianBlur(radius=1))
        return self._overlay(frame, layer)

    # ── ICE ────────────────────────────────────────────────────────

    def _ice(self, frame: Image.Image, cfg: EffectConfig, fi: int) -> Image.Image:
        color = cfg.color or (140, 210, 255)
        arr   = np.array(frame.convert("RGBA"), dtype=np.float32)
        mask  = arr[:, :, 3] > 30
        s     = cfg.intensity * 0.4
        for ch, val in zip([0, 1, 2], color[:3]):
            arr[mask, ch] = np.clip(arr[mask, ch] * (1 - s) + val * s, 0, 255)
        rng = random.Random(fi * 13 + 7)
        h, w = arr.shape[:2]
        for _ in range(int(8 * cfg.intensity)):
            sx, sy = rng.randint(0, w - 1), rng.randint(0, h - 1)
            if arr[sy, sx, 3] > 30:
                arr[sy, sx, :3] = [220, 240, 255]
        return Image.fromarray(arr.astype(np.uint8), "RGBA")

    # ── ELECTRIC ──────────────────────────────────────────────────

    def _electric(self, frame: Image.Image, cfg: EffectConfig, fi: int) -> Image.Image:
        w, h  = frame.size
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw  = ImageDraw.Draw(layer)
        color = cfg.color or (100, 180, 255)
        rng   = random.Random(fi * 17 + 3)
        alpha = self._alpha(frame)
        ys    = np.where(np.any(alpha > 30, axis=1))[0]
        if len(ys) < 2:
            return frame
        for _ in range(int(3 * cfg.intensity)):
            sy = int(rng.choice(ys))
            xs = np.where(alpha[sy] > 30)[0]
            if not len(xs):
                continue
            pts = [(int(rng.choice(xs)), sy)]
            for _ in range(rng.randint(3, 8)):
                nx = max(0, min(w - 1, pts[-1][0] + rng.randint(-15, 15)))
                ny = max(0, min(h - 1, pts[-1][1] + rng.randint(-20, -5)))
                pts.append((nx, ny))
            for i in range(len(pts) - 1):
                draw.line([pts[i], pts[i + 1]], fill=(*color, rng.randint(150, 255)), width=1)
        layer = layer.filter(ImageFilter.GaussianBlur(radius=1))
        return self._overlay(frame, layer)

    # ── DARK ───────────────────────────────────────────────────────

    def _dark(self, frame: Image.Image, cfg: EffectConfig, fi: int) -> Image.Image:
        pulse  = 0.8 + 0.2 * math.sin(fi * 0.5)
        color  = cfg.color or (80, 0, 120)
        a_val  = int(130 * pulse * cfg.intensity)
        radius = max(1, int(12 * cfg.intensity))
        alpha  = self._alpha(frame)
        arr    = np.zeros((*alpha.shape, 4), dtype=np.uint8)
        arr[alpha > 30] = [*color[:3], a_val]
        aura = Image.fromarray(arr, "RGBA").filter(ImageFilter.GaussianBlur(radius))
        # Slightly darken character
        f_arr = np.array(frame.convert("RGBA"), dtype=np.float32)
        f_arr[f_arr[:, :, 3] > 30, :3] *= (1 - cfg.intensity * 0.3)
        darkened = Image.fromarray(f_arr.astype(np.uint8), "RGBA")
        out = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        out.paste(aura,    (0, 0), aura)
        out.paste(darkened,(0, 0), darkened)
        return out

    # ── HOLY ───────────────────────────────────────────────────────

    def _holy(self, frame: Image.Image, cfg: EffectConfig, fi: int) -> Image.Image:
        pulse  = 0.8 + 0.2 * math.sin(fi * 0.3)
        color  = cfg.color or (255, 240, 150)
        a_val  = int(140 * pulse * cfg.intensity)
        radius = max(1, int(14 * cfg.intensity))
        alpha  = self._alpha(frame)
        arr    = np.zeros((*alpha.shape, 4), dtype=np.uint8)
        arr[alpha > 30] = [*color[:3], a_val]
        halo = Image.fromarray(arr, "RGBA").filter(ImageFilter.GaussianBlur(radius))
        f_arr = np.array(frame.convert("RGBA"), dtype=np.float32)
        f_arr[f_arr[:, :, 3] > 30, :3] = np.clip(
            f_arr[f_arr[:, :, 3] > 30, :3] * (1 + cfg.intensity * 0.2), 0, 255
        )
        bright = Image.fromarray(f_arr.astype(np.uint8), "RGBA")
        out = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        out.paste(halo,  (0, 0), halo)
        out.paste(bright,(0, 0), bright)
        return out

    # ── GHOST ──────────────────────────────────────────────────────

    def _ghost(self, frame: Image.Image, cfg: EffectConfig, fi: int) -> Image.Image:
        pulse   = 0.5 + 0.3 * math.sin(fi * 0.4)
        opacity = max(0.15, 1 - cfg.intensity * 0.6) * pulse
        arr     = np.array(frame.convert("RGBA"), dtype=np.float32)
        arr[:, :, 3] *= opacity
        mask = arr[:, :, 3] > 5
        arr[mask, 2] = np.minimum(arr[mask, 2] * 1.3, 255)
        return Image.fromarray(arr.astype(np.uint8), "RGBA")

    # ── BLOOD ──────────────────────────────────────────────────────

    def _blood(self, frame: Image.Image, cfg: EffectConfig, fi: int) -> Image.Image:
        w, h  = frame.size
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw  = ImageDraw.Draw(layer)
        alpha = self._alpha(frame)
        rows  = np.where(np.any(alpha > 30, axis=1))[0]
        if not len(rows):
            return frame
        rng = random.Random(fi * 11 + 5)
        for _ in range(int(6 * cfg.intensity)):
            ry = int(rng.choice(rows))
            xs = np.where(alpha[ry] > 30)[0]
            if not len(xs):
                continue
            px = int(rng.choice(xs))
            dh = rng.randint(5, int(20 * cfg.intensity))
            for dy in range(dh):
                rt  = dy / dh
                av  = int(200 * (1 - rt * 0.5))
                rv  = int(180 * (1 - rt * 0.3))
                draw.point((px + rng.randint(-1, 1), ry + dy), fill=(rv, 0, 0, av))
        out = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        out.paste(frame, (0, 0), frame)
        out.paste(layer, (0, 0), layer)
        return out

    # ── SMOKE ──────────────────────────────────────────────────────

    def _smoke(self, frame: Image.Image, cfg: EffectConfig, fi: int) -> Image.Image:
        w, h  = frame.size
        alpha = self._alpha(frame)
        rows  = np.where(np.any(alpha > 30, axis=1))[0]
        if not len(rows):
            return frame
        base_y = int(rows[-1])
        rng    = random.Random(fi * 19 + 9)
        arr    = np.zeros((h, w, 4), dtype=np.uint8)
        for _ in range(int(20 * cfg.intensity)):
            sx = rng.randint(w // 4, 3 * w // 4)
            sy = base_y + rng.randint(-5, 5)
            r  = rng.randint(8, int(25 * cfg.intensity))
            av = rng.randint(30, 80)
            for dy in range(-r, r):
                for dx in range(-r, r):
                    if dx * dx + dy * dy < r * r:
                        nx, ny = sx + dx, sy - dy
                        if 0 <= nx < w and 0 <= ny < h:
                            arr[ny, nx, 3] = min(255, int(arr[ny, nx, 3]) + av)
                            arr[ny, nx, :3] = [150, 150, 160]
        smoke = Image.fromarray(arr, "RGBA").filter(ImageFilter.GaussianBlur(radius=3))
        return self._overlay(frame, smoke)


effect_engine = EffectEngine()
