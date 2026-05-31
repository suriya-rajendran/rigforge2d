"""Create a config-driven Phase 1 sample input folder."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw


def make_front() -> Image.Image:
    img = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((220, 45, 292, 117), fill=(210, 150, 105, 255))
    draw.rectangle((205, 125, 307, 285), fill=(230, 180, 70, 255))
    return img


def make_side() -> Image.Image:
    img = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    skin = (210, 150, 105, 255)
    skin_dark = (170, 115, 80, 255)
    shirt = (230, 180, 70, 255)
    pants = (235, 230, 210, 255)
    pants_dark = (205, 200, 180, 255)
    shoe = (85, 55, 30, 255)
    draw.line((225, 160, 190, 245), fill=skin_dark, width=22)
    draw.line((190, 245, 180, 320), fill=skin_dark, width=18)
    draw.line((232, 295, 215, 380), fill=pants_dark, width=28)
    draw.line((215, 380, 205, 455), fill=pants_dark, width=22)
    draw.rectangle((190, 445, 240, 470), fill=shoe)
    draw.rectangle((215, 120, 285, 300), fill=shirt)
    draw.ellipse((225, 45, 300, 120), fill=skin)
    draw.polygon([(295, 82), (330, 92), (295, 103)], fill=skin)
    draw.line((275, 160, 315, 245), fill=skin, width=22)
    draw.line((315, 245, 355, 325), fill=skin, width=18)
    draw.line((265, 295, 290, 380), fill=pants, width=28)
    draw.line((290, 380, 315, 455), fill=pants, width=22)
    draw.rectangle((300, 445, 365, 470), fill=shoe)
    return img


def config() -> dict:
    return {
        "characterId": "character_001",
        "skeletonType": "human",
        "viewMode": "left",
        "output": {"frameWidth": 512, "frameHeight": 512, "fps": 12, "scale": 1, "gifPreview": True},
        "partRegions": {
            "front": {
                "head": {"x": 220, "y": 45, "w": 72, "h": 72},
                "torso": {"x": 205, "y": 125, "w": 102, "h": 160},
            },
            "left": {
                "head": {"x": 225, "y": 45, "w": 105, "h": 75},
                "torso": {"x": 215, "y": 120, "w": 70, "h": 180},
                "frontUpperArm": {"x": 265, "y": 150, "w": 60, "h": 105},
                "frontLowerArm": {"x": 305, "y": 235, "w": 60, "h": 100},
                "frontHand": {"x": 345, "y": 305, "w": 35, "h": 35},
                "backUpperArm": {"x": 180, "y": 150, "w": 60, "h": 105},
                "backLowerArm": {"x": 165, "y": 235, "w": 45, "h": 95},
                "backHand": {"x": 165, "y": 305, "w": 35, "h": 35},
                "frontThigh": {"x": 255, "y": 285, "w": 55, "h": 105},
                "frontShin": {"x": 280, "y": 370, "w": 50, "h": 95},
                "frontFoot": {"x": 300, "y": 440, "w": 65, "h": 35},
                "backThigh": {"x": 200, "y": 285, "w": 55, "h": 105},
                "backShin": {"x": 190, "y": 370, "w": 50, "h": 95},
                "backFoot": {"x": 190, "y": 440, "w": 55, "h": 35},
            },
        },
        "manualCorrections": {
            "left": {
                "head": {"x": 0, "y": -4, "rotationOffset": 0, "scaleOffset": 1, "pivotX": 0, "pivotY": 0}
            }
        },
    }


def main() -> None:
    out = Path("input/character_001")
    views = out / "views"
    views.mkdir(parents=True, exist_ok=True)
    make_front().save(views / "front.png")
    make_side().save(views / "left.png")
    (out / "config.json").write_text(json.dumps(config(), indent=2), encoding="utf-8")
    print(out.resolve())


if __name__ == "__main__":
    main()
