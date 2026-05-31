"""2.5D outline rig builder and template renderer.

The goal of this module is to move the engine away from point-only animation.
It builds named body-part masks from the silhouette and skeleton, assigns depth
ordering, and renders basic movement templates from those parts.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any, Mapping

import cv2
import numpy as np
from PIL import Image

from engine.detection.body_detector import BodyLandmarks


@dataclass
class Rig25DLayer:
    id: str
    role: str
    depth: int
    image: Image.Image
    pivot: tuple[int, int]
    bbox: tuple[int, int, int, int] | None
    area: int


SIDE_DEPTH_ORDER = {
    "back_arm": 10,
    "back_leg": 20,
    "torso": 30,
    "head": 40,
    "front_leg": 50,
    "front_arm": 60,
    "accessory": 70,
}


MOVEMENT_TEMPLATES: dict[str, dict[str, Any]] = {
    "idle": {
        "fps": 8,
        "loop": True,
        "frames": 8,
        "rule": "planted feet, subtle breathing, head locked to torso",
    },
    "walk": {
        "fps": 12,
        "loop": True,
        "frames": 8,
        "rule": "side-only counter-swing: back arm forward while front arm moves back",
    },
    "run": {
        "fps": 16,
        "loop": True,
        "frames": 8,
        "rule": "stronger faster side walk with deeper arm and leg swing",
    },
    "jump": {
        "fps": 12,
        "loop": False,
        "frames": 10,
        "rule": "whole model arc with takeoff squash and landing settle",
    },
    "hurt": {
        "fps": 12,
        "loop": False,
        "frames": 6,
        "rule": "recoil backward, brief flash, recover",
    },
    "death": {
        "fps": 10,
        "loop": False,
        "frames": 10,
        "rule": "collapse rotation around feet with fade",
    },
}


def build_rig25d_model(
    pose_id: str,
    image: Image.Image,
    landmarks: BodyLandmarks,
) -> dict[str, Any]:
    """Build JSON-serializable 2.5D rig metadata for one pose image."""
    layers = extract_rig25d_layers(image, landmarks, pose_id)
    alpha = np.array(image.convert("RGBA"), dtype=np.uint8)[:, :, 3]
    contact_points = _contact_points(alpha)
    joints = _joint_payload(landmarks, alpha, image.width, image.height)
    return {
        "type": "rig_25d_pose",
        "version": 1,
        "pose_id": pose_id,
        "image_size": {"width": image.width, "height": image.height},
        "full_outline": _outline_payload(alpha, max_points=128),
        "joints": joints,
        "depth_order": [
            {"id": layer.id, "role": layer.role, "depth": layer.depth}
            for layer in sorted(layers, key=lambda item: item.depth)
        ],
        "parts": {
            layer.id: {
                "id": layer.id,
                "role": layer.role,
                "depth": layer.depth,
                "pivot": {"x": int(layer.pivot[0]), "y": int(layer.pivot[1])},
                "bbox": _bbox_payload(layer.bbox),
                "area": int(layer.area),
                "outline": _outline_payload(np.array(layer.image.getchannel("A"), dtype=np.uint8), max_points=96),
                "joint_anchors": _anchors_for_part(layer, joints),
            }
            for layer in layers
        },
        "contact_points": contact_points,
        "movement_templates": MOVEMENT_TEMPLATES,
        "rules": [
            "Use body-part outlines as masks, not rectangular crops.",
            "Render depth from back parts to front parts.",
            "Keep feet/contact points stable for idle and walk.",
            "Use pose-specific side depth for walk/run.",
            "Hand and finger pixels belong to the arm outline up to the transparent alpha boundary.",
        ],
    }


def extract_rig25d_layers(
    image: Image.Image,
    landmarks: BodyLandmarks,
    pose_id: str = "side",
) -> list[Rig25DLayer]:
    """Extract runtime part layers from an image and skeleton landmarks."""
    rgba = image.convert("RGBA")
    arr = np.array(rgba, dtype=np.uint8)
    alpha = arr[:, :, 3]
    if not np.any(alpha > 0):
        return []

    height, width = alpha.shape
    silhouette = (alpha > 0).astype(np.uint8) * 255
    bbox = _bbox(alpha)
    left, top, right, bottom = bbox or (0, 0, width, height)
    body_height = max(1, bottom - top)
    center_x = int((left + right) / 2)

    points = _landmark_points(landmarks, width, height, top, bottom, center_x)

    head_mask = np.zeros_like(alpha)
    head_bottom = max(points["left_shoulder"][1], points["right_shoulder"][1]) + int(body_height * 0.03)
    head_mask[:head_bottom, :] = silhouette[:head_bottom, :]
    head_mask = _largest_component(head_mask)

    torso_mask = _poly_mask(
        alpha,
        [
            points["left_shoulder"],
            points["right_shoulder"],
            points["right_hip"],
            points["left_hip"],
        ],
        pad=max(8, int(body_height * 0.035)),
    )

    # MediaPipe left/right names are anatomical. For a right-facing side pose,
    # left_* usually corresponds to the visible/front arm in this generated test.
    left_arm = _limb_mask(alpha, [points["left_shoulder"], points["left_elbow"], points["left_wrist"]], int(body_height * 0.045))
    right_arm = _limb_mask(alpha, [points["right_shoulder"], points["right_elbow"], points["right_wrist"]], int(body_height * 0.045))
    left_leg = _limb_mask(alpha, [points["left_hip"], points["left_knee"], points["left_ankle"], points["left_foot"]], int(body_height * 0.055))
    right_leg = _limb_mask(alpha, [points["right_hip"], points["right_knee"], points["right_ankle"], points["right_foot"]], int(body_height * 0.055))

    side_like = pose_id == "side" or abs(points["left_wrist"][0] - points["right_wrist"][0]) > width * 0.22
    if side_like:
        front_arm_mask, back_arm_mask = _front_back_pair(left_arm, right_arm)
        front_leg_mask, back_leg_mask = _front_back_pair(left_leg, right_leg)
    else:
        front_arm_mask, back_arm_mask = left_arm, right_arm
        front_leg_mask, back_leg_mask = left_leg, right_leg

    raw_parts = [
        ("back_arm", "back_arm", back_arm_mask, points["right_elbow"], SIDE_DEPTH_ORDER["back_arm"]),
        ("back_leg", "back_leg", back_leg_mask, points["right_hip"], SIDE_DEPTH_ORDER["back_leg"]),
        ("torso", "torso", torso_mask, _midpoint(points["left_shoulder"], points["right_hip"]), SIDE_DEPTH_ORDER["torso"]),
        ("head", "head", head_mask, points["nose"], SIDE_DEPTH_ORDER["head"]),
        ("front_leg", "front_leg", front_leg_mask, points["left_hip"], SIDE_DEPTH_ORDER["front_leg"]),
        ("front_arm", "front_arm", front_arm_mask, points["left_elbow"], SIDE_DEPTH_ORDER["front_arm"]),
    ]
    part_masks = _partition_masks(alpha, raw_parts)

    layers = [
        _layer(id_, role, part_masks[id_], rgba, pivot, depth)
        for id_, role, _mask, pivot, depth in raw_parts
    ]
    accessory_mask = part_masks.get("accessory", np.zeros_like(alpha))
    layers.append(
        _layer("accessory", "accessory", accessory_mask, rgba, points["left_shoulder"], SIDE_DEPTH_ORDER["accessory"])
    )
    return [layer for layer in layers if layer.area > 20]


def render_rig25d_animation(
    image: Image.Image,
    landmarks: BodyLandmarks,
    animation_name: str,
    pose_id: str = "side",
) -> list[Image.Image]:
    """Render basic 2.5D movement-template frames from one pose image."""
    if animation_name not in MOVEMENT_TEMPLATES:
        raise ValueError(f"Unknown 2.5D animation: {animation_name}")
    template = MOVEMENT_TEMPLATES[animation_name]
    frame_count = int(template["frames"])
    layers = extract_rig25d_layers(image, landmarks, pose_id)
    width, height = image.size
    frames: list[Image.Image] = []
    for index in range(frame_count):
        phase = index / max(1, frame_count - 1)
        frames.append(_render_frame(layers, width, height, animation_name, phase))
    return frames


def render_rig25d_debug(image: Image.Image, landmarks: BodyLandmarks, pose_id: str = "side") -> Image.Image:
    """Draw colored 2.5D part overlays for visual verification."""
    base = image.convert("RGBA")
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    colors = {
        "back_arm": (0, 120, 255, 115),
        "front_arm": (255, 0, 180, 115),
        "back_leg": (0, 180, 120, 105),
        "front_leg": (255, 80, 0, 105),
        "torso": (255, 230, 0, 80),
        "head": (160, 0, 255, 95),
        "accessory": (255, 255, 255, 80),
    }
    for layer in extract_rig25d_layers(image, landmarks, pose_id):
        color = colors.get(layer.role, (255, 255, 255, 80))
        mask = np.array(layer.image.getchannel("A"), dtype=np.uint8)
        tint = np.zeros((base.height, base.width, 4), dtype=np.uint8)
        tint[mask > 0] = color
        overlay.alpha_composite(Image.fromarray(tint, "RGBA"))
    base.alpha_composite(overlay)
    return base


def _render_frame(
    layers: list[Rig25DLayer],
    width: int,
    height: int,
    animation_name: str,
    phase: float,
) -> Image.Image:
    if animation_name in {"jump", "hurt", "death"}:
        static = _compose_layers(layers, width, height)
        return _render_global_motion(static, animation_name, phase)

    return _render_layer_motion(layers, width, height, animation_name, phase)


def _compose_layers(layers: list[Rig25DLayer], width: int, height: int) -> Image.Image:
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ordered = sorted(layers, key=lambda item: item.depth)
    for layer in ordered:
        canvas.alpha_composite(layer.image)
    return _remove_tiny(canvas)


def _render_layer_motion(
    layers: list[Rig25DLayer],
    width: int,
    height: int,
    animation_name: str,
    phase: float,
) -> Image.Image:
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ordered = sorted(layers, key=lambda item: item.depth)
    transforms = _template_transforms(animation_name, phase)

    for layer in ordered:
        transform = transforms.get(layer.role, transforms.get("*", {}))
        part = layer.image
        if transform.get("opacity", 1.0) < 1.0:
            part = _opacity(part, float(transform["opacity"]))
        part = _transform_layer(
            part,
            layer.pivot,
            float(transform.get("angle", 0.0)),
            float(transform.get("dx", 0.0)),
            float(transform.get("dy", 0.0)),
        )
        canvas.alpha_composite(part)
    return _remove_tiny(canvas)


def _render_global_motion(image: Image.Image, animation_name: str, phase: float) -> Image.Image:
    bbox = image.getbbox()
    if bbox is None:
        return image
    left, top, right, bottom = bbox
    pivot = (int(left + (right - left) * 0.45), int(bottom))

    if animation_name == "jump":
        arc = -math.sin(phase * math.pi) * 26.0
        settle = 3.0 if phase < 0.12 or phase > 0.88 else 0.0
        return _shift_canvas(image, 0.0, arc + settle)

    if animation_name == "hurt":
        recoil = math.sin(min(1.0, phase * 1.6) * math.pi) * 10.0
        frame = image.rotate(-phase * 4.0, center=pivot, resample=Image.BICUBIC, fillcolor=(0, 0, 0, 0))
        return _shift_canvas(frame, -recoil, 0.0)

    if animation_name == "death":
        # Fall toward the empty back side of a right-facing side pose so the
        # body stays visible inside a fixed sprite canvas.
        angle = 82.0 * phase
        frame = _rotate_fit_canvas(image, angle, pivot, bottom_y=bottom)
        return _opacity(frame, max(0.2, 1.0 - phase * 0.55))

    return image


def _rotate_fit_canvas(image: Image.Image, angle: float, pivot: tuple[int, int], bottom_y: int) -> Image.Image:
    width, height = image.size
    big = Image.new("RGBA", (width * 3, height * 3), (0, 0, 0, 0))
    offset = (width, height)
    big.alpha_composite(image, offset)
    rotated = big.rotate(
        angle,
        center=(pivot[0] + offset[0], pivot[1] + offset[1]),
        resample=Image.BICUBIC,
        fillcolor=(0, 0, 0, 0),
    )
    bbox = rotated.getbbox()
    if bbox is None:
        return Image.new("RGBA", image.size, (0, 0, 0, 0))

    crop = rotated.crop(bbox)
    max_width = max(1, width - 4)
    max_height = max(1, height - 4)
    if crop.width > max_width or crop.height > max_height:
        scale = min(max_width / crop.width, max_height / crop.height)
        crop = crop.resize((max(1, int(crop.width * scale)), max(1, int(crop.height * scale))), Image.LANCZOS)

    canvas = Image.new("RGBA", image.size, (0, 0, 0, 0))
    x = int(round((width - crop.width) / 2))
    y = int(round(min(height - crop.height - 2, max(2, bottom_y - crop.height))))
    canvas.alpha_composite(crop, (x, y))
    return _remove_tiny(canvas)


def _shift_canvas(image: Image.Image, dx: float, dy: float) -> Image.Image:
    canvas = Image.new("RGBA", image.size, (0, 0, 0, 0))
    canvas.alpha_composite(image, (int(round(dx)), int(round(dy))))
    return _remove_tiny(canvas)


def _template_transforms(animation_name: str, phase: float) -> dict[str, dict[str, float]]:
    wave = math.sin(phase * math.tau)
    cycle = (1.0 - math.cos(phase * math.tau)) / 2.0
    if animation_name == "idle":
        breathe = math.sin(phase * math.tau) * 1.2
        return {
            "torso": {"dy": -breathe * 0.4},
            "head": {"dy": -breathe * 0.6},
            "front_arm": {"angle": wave * 1.2},
            "back_arm": {"angle": -wave * 1.2},
        }
    if animation_name in {"walk", "run"}:
        amp = 11.0 if animation_name == "walk" else 18.0
        leg_amp = 7.0 if animation_name == "walk" else 12.0
        bob = -abs(wave) * (1.5 if animation_name == "walk" else 2.5)
        return {
            "*": {"dy": bob},
            "front_arm": {"angle": -amp * cycle, "dx": -amp * 0.35 * cycle, "dy": bob},
            "back_arm": {"angle": amp * cycle, "dx": amp * 0.35 * cycle, "dy": bob},
            "front_leg": {"angle": leg_amp * wave * 0.35, "dy": bob},
            "back_leg": {"angle": -leg_amp * wave * 0.35, "dy": bob},
            "head": {"dy": bob * 0.7},
            "torso": {"dy": bob},
        }
    if animation_name == "jump":
        arc = -math.sin(phase * math.pi) * 26.0
        settle = 3.0 if phase < 0.12 or phase > 0.88 else 0.0
        return {"*": {"dy": arc + settle}}
    if animation_name == "hurt":
        recoil = math.sin(min(1.0, phase * 1.6) * math.pi) * 10.0
        return {"*": {"dx": -recoil, "angle": -phase * 5.0}}
    if animation_name == "death":
        return {"*": {"angle": -80.0 * phase, "dx": -20.0 * phase, "dy": 18.0 * phase, "opacity": max(0.15, 1.0 - phase * 0.65)}}
    return {}


def _layer(id_: str, role: str, mask: np.ndarray, image: Image.Image, pivot: tuple[int, int], depth: int) -> Rig25DLayer:
    mask = _remove_small_components(mask, min_area=20)
    layer = np.array(image.convert("RGBA"), dtype=np.uint8)
    layer[:, :, 3] = mask.astype(np.uint8)
    layer[layer[:, :, 3] == 0, :3] = 0
    bbox = _bbox(mask)
    return Rig25DLayer(
        id=id_,
        role=role,
        depth=depth,
        image=Image.fromarray(layer, "RGBA"),
        pivot=(int(pivot[0]), int(pivot[1])),
        bbox=bbox,
        area=int(np.count_nonzero(mask)),
    )


def _partition_masks(alpha: np.ndarray, raw_parts: list[tuple[str, str, np.ndarray, tuple[int, int], int]]) -> dict[str, np.ndarray]:
    """Assign each visible pixel to one part, preferring front/deeper layers."""
    assigned = np.zeros_like(alpha, dtype=bool)
    result: dict[str, np.ndarray] = {}

    for id_, _role, mask, _pivot, _depth in sorted(raw_parts, key=lambda item: item[4], reverse=True):
        claim = (mask > 0) & ~assigned
        part = np.where(claim, alpha, 0).astype(np.uint8)
        result[id_] = _remove_small_components(part, min_area=20)
        assigned |= result[id_] > 0

    accessory = np.where((alpha > 0) & ~assigned, alpha, 0).astype(np.uint8)
    result["accessory"] = _remove_small_components(accessory, min_area=40)
    return result


def _transform_layer(image: Image.Image, pivot: tuple[int, int], angle: float, dx: float, dy: float) -> Image.Image:
    rotated = image.rotate(angle, center=pivot, resample=Image.BICUBIC, fillcolor=(0, 0, 0, 0))
    canvas = Image.new("RGBA", image.size, (0, 0, 0, 0))
    canvas.alpha_composite(rotated, (int(round(dx)), int(round(dy))))
    return canvas


def _opacity(image: Image.Image, opacity: float) -> Image.Image:
    arr = np.array(image.convert("RGBA"), dtype=np.uint8)
    arr[:, :, 3] = np.clip(arr[:, :, 3].astype(np.float32) * opacity, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def _landmark_points(landmarks: BodyLandmarks, width: int, height: int, top: int, bottom: int, center_x: int) -> dict[str, tuple[int, int]]:
    body_h = max(1, bottom - top)

    def point(name: str, fallback: tuple[int, int]) -> tuple[int, int]:
        value = getattr(landmarks, name, None)
        if value is None:
            return fallback
        return int(value[0]), int(value[1])

    return {
        "nose": point("nose", (center_x, top + int(body_h * 0.09))),
        "left_shoulder": point("left_shoulder", (center_x - int(width * 0.09), top + int(body_h * 0.24))),
        "right_shoulder": point("right_shoulder", (center_x + int(width * 0.09), top + int(body_h * 0.24))),
        "left_elbow": point("left_elbow", (center_x + int(width * 0.10), top + int(body_h * 0.38))),
        "right_elbow": point("right_elbow", (center_x - int(width * 0.10), top + int(body_h * 0.38))),
        "left_wrist": point("left_wrist", (center_x + int(width * 0.16), top + int(body_h * 0.50))),
        "right_wrist": point("right_wrist", (center_x - int(width * 0.16), top + int(body_h * 0.50))),
        "left_hip": point("left_hip", (center_x - int(width * 0.07), top + int(body_h * 0.55))),
        "right_hip": point("right_hip", (center_x + int(width * 0.07), top + int(body_h * 0.55))),
        "left_knee": point("left_knee", (center_x - int(width * 0.05), top + int(body_h * 0.73))),
        "right_knee": point("right_knee", (center_x + int(width * 0.05), top + int(body_h * 0.73))),
        "left_ankle": point("left_ankle", (center_x - int(width * 0.05), top + int(body_h * 0.92))),
        "right_ankle": point("right_ankle", (center_x + int(width * 0.05), top + int(body_h * 0.92))),
        "left_foot": point("left_foot_index", (center_x - int(width * 0.02), bottom)),
        "right_foot": point("right_foot_index", (center_x + int(width * 0.08), bottom)),
    }


def _limb_mask(alpha: np.ndarray, points: list[tuple[int, int]], padding: int) -> np.ndarray:
    mask = np.zeros_like(alpha, dtype=np.uint8)
    pts = np.array(points, dtype=np.int32).reshape((-1, 1, 2))
    cv2.polylines(mask, [pts], isClosed=False, color=255, thickness=max(5, padding * 2), lineType=cv2.LINE_AA)
    for x, y in points:
        cv2.circle(mask, (int(x), int(y)), max(4, padding), 255, -1, lineType=cv2.LINE_AA)
    mask = np.where((mask > 0) & (alpha > 0), alpha, 0).astype(np.uint8)
    return _largest_component(mask)


def _poly_mask(alpha: np.ndarray, points: list[tuple[int, int]], pad: int) -> np.ndarray:
    mask = np.zeros_like(alpha, dtype=np.uint8)
    pts = np.array(points, dtype=np.int32)
    hull = cv2.convexHull(pts)
    cv2.fillConvexPoly(mask, hull, 255)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (pad * 2 + 1, pad * 2 + 1))
    mask = cv2.dilate(mask, kernel, iterations=1)
    return np.where((mask > 0) & (alpha > 0), alpha, 0).astype(np.uint8)


def _front_back_pair(first: np.ndarray, second: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    first_x = _mask_center_x(first)
    second_x = _mask_center_x(second)
    if first_x >= second_x:
        return first, second
    return second, first


def _mask_center_x(mask: np.ndarray) -> float:
    ys, xs = np.where(mask > 0)
    if len(xs) == 0:
        return 0.0
    return float(np.mean(xs))


def _largest_component(mask: np.ndarray) -> np.ndarray:
    mask = np.where(mask > 0, mask, 0).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats((mask > 0).astype("uint8"), 8)
    if count <= 1:
        return mask
    largest = max(range(1, count), key=lambda index: stats[index, cv2.CC_STAT_AREA])
    return np.where(labels == largest, mask, 0).astype(np.uint8)


def _remove_small_components(mask: np.ndarray, min_area: int) -> np.ndarray:
    if mask.max() == 0:
        return mask
    count, labels, stats, _ = cv2.connectedComponentsWithStats((mask > 0).astype("uint8"), 8)
    result = mask.copy()
    for index in range(1, count):
        if int(stats[index, cv2.CC_STAT_AREA]) < min_area:
            result[labels == index] = 0
    return result


def _remove_tiny(image: Image.Image) -> Image.Image:
    arr = np.array(image.convert("RGBA"), dtype=np.uint8)
    alpha = arr[:, :, 3]
    count, labels, stats, _ = cv2.connectedComponentsWithStats((alpha > 0).astype("uint8"), 8)
    for index in range(1, count):
        if int(stats[index, cv2.CC_STAT_AREA]) < 16:
            alpha[labels == index] = 0
    arr[:, :, 3] = alpha
    arr[alpha == 0, :3] = 0
    return Image.fromarray(arr, "RGBA")


def _bbox(mask: np.ndarray) -> tuple[int, int, int, int] | None:
    ys, xs = np.where(mask > 0)
    if len(xs) == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def _bbox_payload(bbox: tuple[int, int, int, int] | None) -> dict[str, int] | None:
    if bbox is None:
        return None
    left, top, right, bottom = bbox
    return {"x": left, "y": top, "width": right - left, "height": bottom - top}


def _outline_payload(mask: np.ndarray, max_points: int) -> dict[str, Any]:
    binary = (mask > 0).astype("uint8") * 255
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        return {"point_count": 0, "sampled": []}
    contour = max(contours, key=cv2.contourArea).reshape(-1, 2)
    if len(contour) <= max_points:
        sampled = contour
    else:
        indices = np.linspace(0, len(contour) - 1, max_points, dtype=np.int32)
        sampled = contour[indices]
    return {
        "point_count": int(len(contour)),
        "sampled": [{"x": int(x), "y": int(y)} for x, y in sampled],
    }


def _joint_payload(
    landmarks: BodyLandmarks,
    alpha: np.ndarray,
    width: int,
    height: int,
) -> dict[str, Any]:
    rows, cols = np.where(alpha > 0)
    visible = np.column_stack((cols, rows)) if len(rows) else np.empty((0, 2), dtype=np.int32)
    joints: dict[str, Any] = {}
    for name, value in vars(landmarks).items():
        if not isinstance(value, tuple) or len(value) < 2:
            continue
        x = int(max(0, min(width - 1, round(value[0]))))
        y = int(max(0, min(height - 1, round(value[1]))))
        anchor = _nearest_point_payload(visible, x, y)
        joints[name] = {
            "x": x,
            "y": y,
            "outline_anchor": anchor,
        }
    return joints


def _nearest_point_payload(points: np.ndarray, x: int, y: int) -> dict[str, int] | None:
    if len(points) == 0:
        return None
    delta = points.astype(np.float32) - np.array([[x, y]], dtype=np.float32)
    index = int(np.argmin(np.sum(delta * delta, axis=1)))
    px, py = points[index]
    return {"x": int(px), "y": int(py)}


def _anchors_for_part(layer: Rig25DLayer, joints: Mapping[str, Any]) -> dict[str, Any]:
    mask = np.array(layer.image.getchannel("A"), dtype=np.uint8)
    rows, cols = np.where(mask > 0)
    points = np.column_stack((cols, rows)) if len(rows) else np.empty((0, 2), dtype=np.int32)
    prefixes = {
        "head": ("nose", "left_eye", "right_eye", "left_ear", "right_ear", "mouth_left", "mouth_right"),
        "torso": ("left_shoulder", "right_shoulder", "left_hip", "right_hip"),
        "front_arm": ("left_shoulder", "left_elbow", "left_wrist"),
        "back_arm": ("right_shoulder", "right_elbow", "right_wrist"),
        "front_leg": ("left_hip", "left_knee", "left_ankle", "left_foot_index"),
        "back_leg": ("right_hip", "right_knee", "right_ankle", "right_foot_index"),
    }
    names = prefixes.get(layer.role, ())
    anchors: dict[str, Any] = {}
    for name in names:
        joint = joints.get(name)
        if not isinstance(joint, Mapping):
            continue
        anchors[name] = _nearest_point_payload(points, int(joint["x"]), int(joint["y"]))
    return anchors


def _contact_points(alpha: np.ndarray) -> dict[str, Any]:
    rows, cols = np.where(alpha > 0)
    if len(rows) == 0:
        return {"ground_y": None, "feet": []}
    ground_y = int(rows.max())
    foot_cols = cols[rows >= ground_y - 4]
    feet = []
    if len(foot_cols):
        feet.append({"x": int(foot_cols.min()), "y": ground_y})
        feet.append({"x": int(foot_cols.max()), "y": ground_y})
    return {"ground_y": ground_y, "feet": feet}


def _midpoint(first: tuple[int, int], second: tuple[int, int]) -> tuple[int, int]:
    return int(round((first[0] + second[0]) / 2)), int(round((first[1] + second[1]) / 2))
