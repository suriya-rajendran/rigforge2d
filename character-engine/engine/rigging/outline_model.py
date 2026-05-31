"""Outline-aware 2D rig helpers.

This module builds a shape model from the visible alpha silhouette plus the
current landmark skeleton. It is intentionally data-only for now: animation can
gradually move from point-only masks to contour-bounded body parts without
breaking the existing pipeline.
"""

from __future__ import annotations

from typing import Any, Mapping

import cv2
import numpy as np
from PIL import Image, ImageDraw

from engine.detection.body_detector import BodyLandmarks
from engine.rigging.skeleton import HUMAN_BONES, HUMAN_JOINTS


def build_pose_outline_model(
    pose_id: str,
    image: Image.Image,
    landmarks: BodyLandmarks,
    sample_count: int = 96,
) -> dict[str, Any]:
    """Build contour, joint, and bone-outline metadata for one pose sprite."""
    rgba = np.array(image.convert("RGBA"), dtype=np.uint8)
    alpha = rgba[:, :, 3]
    silhouette = (alpha > 0).astype("uint8")
    bbox = _bbox_from_mask(silhouette)
    contour = _largest_contour(silhouette)
    sampled_contour = _sample_contour_points(contour, sample_count)
    contour_points = _points_payload(sampled_contour)

    joints = {}
    for name in HUMAN_JOINTS:
        point = getattr(landmarks, name, None)
        joints[name] = _joint_outline_payload(name, point, sampled_contour)

    bones = {}
    for bone_id, start_name, end_name in HUMAN_BONES:
        start = getattr(landmarks, start_name, None)
        end = getattr(landmarks, end_name, None)
        if start is None or end is None:
            continue
        bone_mask = _bone_region_mask(alpha, start, end)
        bone_contour = _largest_contour(bone_mask)
        bones[bone_id] = {
            "id": bone_id,
            "from": start_name,
            "to": end_name,
            "bbox": _bbox_from_mask(bone_mask),
            "area": int(np.count_nonzero(bone_mask)),
            "outline": _points_payload(_sample_contour_points(bone_contour, 24)),
            "axis": {
                "start": _point_payload(start),
                "end": _point_payload(end),
                "length": _distance(start, end),
            },
        }

    return {
        "type": "pose_outline",
        "version": 1,
        "pose_id": pose_id,
        "image_size": {"width": int(image.width), "height": int(image.height)},
        "bbox": bbox,
        "area": int(np.count_nonzero(silhouette)),
        "contour": contour_points,
        "joints": joints,
        "bones": bones,
    }


def build_multi_pose_outline_model(pose_models: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Combine pose outline models into one model document."""
    primary_pose = "front" if "front" in pose_models else ("side" if "side" in pose_models else next(iter(pose_models), None))
    return {
        "type": "outline_2d_humanoid",
        "version": 1,
        "purpose": "Contour plus joint model for outline-bounded 2D deformation.",
        "primary_pose": primary_pose,
        "poses": dict(pose_models),
        "learned_rules": [
            "Use the alpha contour as the body boundary, not rectangular crops.",
            "Attach joints to nearest outline samples so tiny parts such as fingers are represented by shape, not only points.",
            "Use pose-specific contours for walk side views; do not infer side-walk from a front contour.",
        ],
    }


def render_outline_debug(
    image: Image.Image,
    outline_model: Mapping[str, Any],
) -> Image.Image:
    """Draw a high-contrast contour and sampled outline points for verification."""
    canvas = image.convert("RGBA")
    draw = ImageDraw.Draw(canvas)

    contour = outline_model.get("contour", [])
    if len(contour) > 1:
        points = [(int(p["x"]), int(p["y"])) for p in contour if "x" in p and "y" in p]
        if len(points) > 1:
            draw.line(points + [points[0]], fill=(0, 220, 255, 255), width=1)
            for x, y in points[:: max(1, len(points) // 24)]:
                draw.ellipse((x - 2, y - 2, x + 2, y + 2), fill=(255, 0, 255, 255))

    for joint in outline_model.get("joints", {}).values():
        if not joint.get("visible"):
            continue
        x = int(joint["x"])
        y = int(joint["y"])
        draw.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(0, 255, 0, 255))
        anchor = joint.get("outline_anchor")
        if anchor and anchor.get("x") is not None:
            ax = int(anchor["x"])
            ay = int(anchor["y"])
            draw.line((x, y, ax, ay), fill=(255, 255, 0, 180), width=1)

    return canvas


def _largest_contour(mask: np.ndarray) -> np.ndarray:
    contours, _ = cv2.findContours((mask > 0).astype("uint8"), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        return np.zeros((0, 2), dtype=np.int32)
    contour = max(contours, key=cv2.contourArea).reshape(-1, 2)
    return contour.astype(np.int32)


def _sample_contour_points(contour: np.ndarray, sample_count: int) -> np.ndarray:
    if contour.size == 0:
        return np.zeros((0, 2), dtype=np.int32)
    if len(contour) <= sample_count:
        sampled = contour
    else:
        indices = np.linspace(0, len(contour) - 1, sample_count, dtype=np.int32)
        sampled = contour[indices]
    return sampled.astype(np.int32)


def _points_payload(sampled: np.ndarray) -> list[dict[str, int]]:
    return [{"x": int(x), "y": int(y)} for x, y in sampled]


def _joint_outline_payload(name: str, point: tuple[int, int] | None, contour: np.ndarray) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "id": name,
        "x": int(point[0]) if point else None,
        "y": int(point[1]) if point else None,
        "visible": point is not None,
        "outline_anchor": None,
    }
    if point is not None and contour.size:
        px, py = int(point[0]), int(point[1])
        deltas = contour.astype(np.float32) - np.array([[px, py]], dtype=np.float32)
        distances = np.sum(deltas * deltas, axis=1)
        index = int(np.argmin(distances))
        anchor_x, anchor_y = contour[index]
        payload["outline_anchor"] = {
            "x": int(anchor_x),
            "y": int(anchor_y),
            "index": index,
            "distance": float(distances[index] ** 0.5),
        }
    return payload


def _bone_region_mask(alpha: np.ndarray, start: tuple[int, int], end: tuple[int, int]) -> np.ndarray:
    mask = np.zeros_like(alpha, dtype=np.uint8)
    length = max(1.0, _distance(start, end))
    thickness = max(7, int(round(length * 0.28)))
    cv2.line(mask, (int(start[0]), int(start[1])), (int(end[0]), int(end[1])), 255, thickness)
    cv2.circle(mask, (int(start[0]), int(start[1])), max(4, thickness // 2), 255, -1)
    cv2.circle(mask, (int(end[0]), int(end[1])), max(4, thickness // 2), 255, -1)
    return np.where((mask > 0) & (alpha > 0), 255, 0).astype(np.uint8)


def _bbox_from_mask(mask: np.ndarray) -> dict[str, int] | None:
    ys, xs = np.where(mask > 0)
    if len(xs) == 0:
        return None
    return {
        "x": int(xs.min()),
        "y": int(ys.min()),
        "width": int(xs.max() - xs.min() + 1),
        "height": int(ys.max() - ys.min() + 1),
    }


def _point_payload(point: tuple[int, int]) -> dict[str, int]:
    return {"x": int(point[0]), "y": int(point[1])}


def _distance(first: tuple[int, int], second: tuple[int, int]) -> float:
    dx = float(first[0]) - float(second[0])
    dy = float(first[1]) - float(second[1])
    return (dx * dx + dy * dy) ** 0.5
