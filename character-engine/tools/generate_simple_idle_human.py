"""Generate a single clean simple human PNG for idle animation verification."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "test_output" / "simple_idle_human.png"

SCALE = 3
W = 256
H = 384

COLORS = {
    "head": (35, 39, 48, 255),
    "body": (62, 84, 130, 255),
    "limb": (39, 52, 84, 255),
    "joint": (28, 31, 38, 255),
    "accent": (228, 176, 72, 255),
}


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGBA", (W * SCALE, H * SCALE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    def p(x: float, y: float) -> tuple[int, int]:
        return int(round(x * SCALE)), int(round(y * SCALE))

    def line(points: list[tuple[float, float]], fill, width: int) -> None:
        draw.line([p(x, y) for x, y in points], fill=fill, width=width * SCALE, joint="curve")

    def circle(center: tuple[float, float], radius: int, fill) -> None:
        x, y = p(*center)
        r = radius * SCALE
        draw.ellipse((x - r, y - r, x + r, y + r), fill=fill)

    cx = W / 2
    head = (cx, 66)
    neck = (cx, 105)
    shoulder_l = (cx - 42, 120)
    shoulder_r = (cx + 42, 120)
    hip_l = (cx - 30, 218)
    hip_r = (cx + 30, 218)
    hand_l = (cx - 66, 215)
    hand_r = (cx + 66, 215)
    elbow_l = (cx - 58, 164)
    elbow_r = (cx + 58, 164)
    knee_l = (cx - 24, 292)
    knee_r = (cx + 24, 292)
    foot_l = (cx - 34, 354)
    foot_r = (cx + 34, 354)

    line([hip_l, knee_l, foot_l], COLORS["limb"], 20)
    line([hip_r, knee_r, foot_r], COLORS["limb"], 20)
    line([shoulder_l, elbow_l, hand_l], COLORS["body"], 16)
    line([shoulder_r, elbow_r, hand_r], COLORS["body"], 16)

    draw.polygon(
        [p(*shoulder_l), p(*shoulder_r), p(*hip_r), p(*hip_l)],
        fill=COLORS["body"],
    )
    line([neck, (cx, 172), ((hip_l[0] + hip_r[0]) / 2, hip_l[1])], COLORS["accent"], 4)
    line([(head[0], head[1] + 30), neck], COLORS["head"], 10)
    circle(head, 34, COLORS["head"])

    for foot in (foot_l, foot_r):
        line([(foot[0] - 18, foot[1] + 5), (foot[0] + 24, foot[1] + 5)], COLORS["joint"], 12)
    for point in (shoulder_l, shoulder_r, hip_l, hip_r, knee_l, knee_r):
        circle(point, 7, COLORS["accent"])
    circle(hand_l, 12, COLORS["joint"])
    circle(hand_r, 12, COLORS["joint"])

    image = image.resize((W, H), Image.Resampling.LANCZOS)
    image.save(OUT)
    print(OUT)


if __name__ == "__main__":
    main()
