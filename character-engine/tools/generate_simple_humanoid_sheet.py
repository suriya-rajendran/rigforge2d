"""Generate a clean faceless humanoid pose sheet for deterministic engine tests."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, Tuple

from PIL import Image, ImageDraw


Point = Tuple[float, float]


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "test_output" / "generated_pose_sheet.png"

SCALE = 3
CELL_W = 384
CELL_H = 512
COLS = 4
ROWS = 2
SHEET_W = CELL_W * COLS
SHEET_H = CELL_H * ROWS


COLORS = {
    "skin": (40, 44, 52, 255),
    "body": (62, 84, 130, 255),
    "body_dark": (39, 52, 84, 255),
    "joint": (28, 31, 38, 255),
    "accent": (228, 176, 72, 255),
    "grid": (172, 172, 172, 255),
}


POSES = [
    "front",
    "side",
    "back",
    "attack",
    "jump",
    "hurt",
    "death",
]


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    sheet = Image.new("RGBA", (SHEET_W * SCALE, SHEET_H * SCALE), (255, 255, 255, 255))
    draw = ImageDraw.Draw(sheet)

    for col in range(COLS + 1):
        x = col * CELL_W * SCALE
        draw.line((x, 0, x, SHEET_H * SCALE), fill=COLORS["grid"], width=2 * SCALE)
    for row in range(ROWS + 1):
        y = row * CELL_H * SCALE
        draw.line((0, y, SHEET_W * SCALE, y), fill=COLORS["grid"], width=2 * SCALE)

    for index, pose in enumerate(POSES):
        col = index % COLS
        row = index // COLS
        ox = col * CELL_W
        oy = row * CELL_H
        draw_pose(draw, pose, ox, oy)

    sheet = sheet.resize((SHEET_W, SHEET_H), Image.Resampling.LANCZOS)
    sheet.save(OUT)
    print(OUT)


def s(point: Point) -> Point:
    return point[0] * SCALE, point[1] * SCALE


def line(draw: ImageDraw.ImageDraw, points: Iterable[Point], fill, width: int) -> None:
    draw.line([s(point) for point in points], fill=fill, width=width * SCALE, joint="curve")


def circle(draw: ImageDraw.ImageDraw, center: Point, radius: int, fill) -> None:
    x, y = s(center)
    r = radius * SCALE
    draw.ellipse((x - r, y - r, x + r, y + r), fill=fill)


def poly(draw: ImageDraw.ImageDraw, points: Iterable[Point], fill) -> None:
    draw.polygon([s(point) for point in points], fill=fill)


def draw_pose(draw: ImageDraw.ImageDraw, pose: str, ox: int, oy: int) -> None:
    if pose == "death":
        joints = {
            "head": (ox + 118, oy + 346),
            "neck": (ox + 152, oy + 344),
            "chest": (ox + 196, oy + 350),
            "pelvis": (ox + 252, oy + 364),
            "l_shoulder": (ox + 166, oy + 330),
            "r_shoulder": (ox + 220, oy + 336),
            "l_elbow": (ox + 150, oy + 292),
            "r_elbow": (ox + 238, oy + 302),
            "l_hand": (ox + 136, oy + 254),
            "r_hand": (ox + 258, oy + 270),
            "l_hip": (ox + 236, oy + 350),
            "r_hip": (ox + 266, oy + 378),
            "l_knee": (ox + 306, oy + 340),
            "r_knee": (ox + 318, oy + 396),
            "l_foot": (ox + 354, oy + 324),
            "r_foot": (ox + 360, oy + 418),
        }
    elif pose == "side":
        joints = {
            "head": (ox + 190, oy + 116),
            "neck": (ox + 190, oy + 154),
            "chest": (ox + 190, oy + 204),
            "pelvis": (ox + 190, oy + 286),
            "l_shoulder": (ox + 184, oy + 170),
            "r_shoulder": (ox + 202, oy + 172),
            "l_elbow": (ox + 174, oy + 232),
            "r_elbow": (ox + 210, oy + 232),
            "l_hand": (ox + 174, oy + 292),
            "r_hand": (ox + 210, oy + 292),
            "l_hip": (ox + 184, oy + 288),
            "r_hip": (ox + 202, oy + 288),
            "l_knee": (ox + 172, oy + 370),
            "r_knee": (ox + 212, oy + 370),
            "l_foot": (ox + 162, oy + 452),
            "r_foot": (ox + 230, oy + 452),
        }
    elif pose == "attack":
        joints = {
            "head": (ox + 192, oy + 126),
            "neck": (ox + 192, oy + 164),
            "chest": (ox + 194, oy + 214),
            "pelvis": (ox + 186, oy + 296),
            "l_shoulder": (ox + 160, oy + 178),
            "r_shoulder": (ox + 222, oy + 180),
            "l_elbow": (ox + 132, oy + 240),
            "r_elbow": (ox + 284, oy + 196),
            "l_hand": (ox + 118, oy + 304),
            "r_hand": (ox + 344, oy + 204),
            "l_hip": (ox + 166, oy + 298),
            "r_hip": (ox + 208, oy + 300),
            "l_knee": (ox + 120, oy + 376),
            "r_knee": (ox + 260, oy + 360),
            "l_foot": (ox + 84, oy + 446),
            "r_foot": (ox + 324, oy + 430),
        }
    elif pose == "jump":
        joints = {
            "head": (ox + 192, oy + 104),
            "neck": (ox + 192, oy + 142),
            "chest": (ox + 194, oy + 190),
            "pelvis": (ox + 190, oy + 270),
            "l_shoulder": (ox + 160, oy + 154),
            "r_shoulder": (ox + 224, oy + 154),
            "l_elbow": (ox + 126, oy + 112),
            "r_elbow": (ox + 258, oy + 112),
            "l_hand": (ox + 108, oy + 70),
            "r_hand": (ox + 278, oy + 70),
            "l_hip": (ox + 170, oy + 270),
            "r_hip": (ox + 210, oy + 270),
            "l_knee": (ox + 140, oy + 332),
            "r_knee": (ox + 244, oy + 332),
            "l_foot": (ox + 104, oy + 392),
            "r_foot": (ox + 280, oy + 392),
        }
    elif pose == "hurt":
        joints = {
            "head": (ox + 208, oy + 116),
            "neck": (ox + 198, oy + 154),
            "chest": (ox + 188, oy + 204),
            "pelvis": (ox + 174, oy + 286),
            "l_shoulder": (ox + 166, oy + 174),
            "r_shoulder": (ox + 226, oy + 184),
            "l_elbow": (ox + 132, oy + 226),
            "r_elbow": (ox + 252, oy + 244),
            "l_hand": (ox + 116, oy + 286),
            "r_hand": (ox + 276, oy + 304),
            "l_hip": (ox + 154, oy + 286),
            "r_hip": (ox + 194, oy + 292),
            "l_knee": (ox + 126, oy + 374),
            "r_knee": (ox + 228, oy + 370),
            "l_foot": (ox + 100, oy + 452),
            "r_foot": (ox + 254, oy + 446),
        }
    else:
        x_shift = 0
        joints = {
            "head": (ox + 192 + x_shift, oy + 112),
            "neck": (ox + 192 + x_shift, oy + 152),
            "chest": (ox + 192 + x_shift, oy + 204),
            "pelvis": (ox + 192 + x_shift, oy + 286),
            "l_shoulder": (ox + 160 + x_shift, oy + 170),
            "r_shoulder": (ox + 224 + x_shift, oy + 170),
            "l_elbow": (ox + 132 + x_shift, oy + 236),
            "r_elbow": (ox + 252 + x_shift, oy + 236),
            "l_hand": (ox + 126 + x_shift, oy + 304),
            "r_hand": (ox + 258 + x_shift, oy + 304),
            "l_hip": (ox + 166 + x_shift, oy + 288),
            "r_hip": (ox + 218 + x_shift, oy + 288),
            "l_knee": (ox + 154 + x_shift, oy + 370),
            "r_knee": (ox + 230 + x_shift, oy + 370),
            "l_foot": (ox + 142 + x_shift, oy + 452),
            "r_foot": (ox + 242 + x_shift, oy + 452),
        }

    draw_humanoid(draw, joints, back=pose == "back")


def draw_humanoid(draw: ImageDraw.ImageDraw, j: dict[str, Point], back: bool = False) -> None:
    line(draw, [j["l_hip"], j["l_knee"], j["l_foot"]], COLORS["body_dark"], 26)
    line(draw, [j["r_hip"], j["r_knee"], j["r_foot"]], COLORS["body_dark"], 26)
    line(draw, [j["l_shoulder"], j["l_elbow"], j["l_hand"]], COLORS["body"], 22)
    line(draw, [j["r_shoulder"], j["r_elbow"], j["r_hand"]], COLORS["body"], 22)
    line(draw, [j["head"], j["neck"]], COLORS["skin"], 18)

    poly(
        draw,
        [
            j["l_shoulder"],
            j["r_shoulder"],
            (j["r_hip"][0] + 10, j["r_hip"][1] + 6),
            (j["l_hip"][0] - 10, j["l_hip"][1] + 6),
        ],
        COLORS["body"] if not back else COLORS["body_dark"],
    )
    line(draw, [j["neck"], j["chest"], j["pelvis"]], COLORS["accent"], 4)

    circle(draw, j["head"], 34, COLORS["skin"])
    circle(draw, j["l_hand"], 12, COLORS["joint"])
    circle(draw, j["r_hand"], 12, COLORS["joint"])
    line(draw, [(j["l_foot"][0] - 18, j["l_foot"][1] + 5), (j["l_foot"][0] + 24, j["l_foot"][1] + 5)], COLORS["joint"], 14)
    line(draw, [(j["r_foot"][0] - 18, j["r_foot"][1] + 5), (j["r_foot"][0] + 24, j["r_foot"][1] + 5)], COLORS["joint"], 14)

    for name in ("l_shoulder", "r_shoulder", "l_hip", "r_hip", "l_knee", "r_knee"):
        circle(draw, j[name], 7, COLORS["accent"])


if __name__ == "__main__":
    main()
