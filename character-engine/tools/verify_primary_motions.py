"""Generate clean basic-man verification sheets for primary motions."""

from __future__ import annotations

from pathlib import Path
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.character_pipeline import pipeline


OUT_DIR = Path("test_output/verify_primary_motions")


def make_basic_man_side() -> Image.Image:
    image = Image.new("RGBA", (260, 360), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    skin = (172, 112, 78, 255)
    skin_dark = (138, 86, 58, 255)
    shirt = (220, 171, 67, 255)
    shirt_dark = (178, 135, 50, 255)
    pants = (238, 232, 213, 255)
    pants_dark = (204, 197, 177, 255)
    shoe = (82, 56, 35, 255)
    hair = (38, 34, 30, 255)

    # Rear limbs first, then body, then near limbs. This gives the verifier a
    # clean right-facing silhouette with readable depth.
    draw.line((124, 90, 100, 160), fill=shirt_dark, width=13)
    draw.line((100, 160, 91, 218), fill=skin_dark, width=11)
    draw.line((125, 190, 115, 254), fill=pants_dark, width=15)
    draw.line((115, 254, 105, 314), fill=pants_dark, width=13)
    draw.rectangle((95, 310, 124, 324), fill=shoe)

    draw.rounded_rectangle((112, 72, 146, 190), radius=6, fill=shirt, outline=(20, 20, 20, 255), width=2)
    draw.ellipse((118, 26, 154, 66), fill=skin, outline=(20, 20, 20, 255), width=2)
    draw.polygon([(118, 28), (153, 29), (156, 42), (121, 39)], fill=hair)
    draw.polygon([(152, 43), (168, 49), (153, 55)], fill=skin, outline=(20, 20, 20, 255))
    draw.ellipse((147, 42, 151, 47), fill=(25, 25, 25, 255))

    draw.line((138, 90, 166, 158), fill=skin, width=13)
    draw.line((166, 158, 200, 208), fill=skin, width=11)
    draw.rectangle((194, 202, 210, 216), fill=skin)
    draw.line((138, 190, 154, 252), fill=pants, width=15)
    draw.line((154, 252, 166, 314), fill=pants, width=13)
    draw.rectangle((150, 310, 184, 324), fill=shoe)
    return image


def save_sheet(name: str, frames: list[Image.Image]) -> None:
    if not frames:
        return
    width, height = frames[0].size
    sheet = Image.new("RGBA", (width * len(frames), height), (255, 255, 255, 0))
    for index, frame in enumerate(frames):
        sheet.alpha_composite(frame.convert("RGBA"), (index * width, 0))
    sheet.save(OUT_DIR / f"{name}_sheet.png")
    frames[0].save(
        OUT_DIR / f"{name}.gif",
        save_all=True,
        append_images=frames[1:],
        duration=140,
        loop=0,
        disposal=2,
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    source = make_basic_man_side()
    source.save(OUT_DIR / "basic_man_side.png")
    session = pipeline.process_image(source, 200, 300)
    for name in ("idle", "walk", "jump", "attack_1"):
        save_sheet(name, session.animations.get(name, []))
    print(f"character_id={session.character_id}")
    print(f"methods={session.animation_methods}")
    print(f"output={OUT_DIR.resolve()}")


if __name__ == "__main__":
    main()
