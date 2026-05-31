"""
Character Routes
POST /api/character/process       — upload image, process to animated character
GET  /api/character/{id}/info     — session metadata
GET  /api/character/{id}/preview/{anim}      — single frame PNG
GET  /api/character/{id}/preview/{anim}/gif  — full animation as GIF
GET  /api/character/{id}/skeleton — skeleton overlay PNG
DELETE /api/character/{id}        — delete session
"""

import io
from pathlib import Path
from typing import List

import cv2
import numpy as np
from fastapi import APIRouter, File, Form, Query, UploadFile, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from PIL import Image

from engine.character_pipeline import pipeline
from engine.animation.animation_engine import ANIMATION_LIBRARY, AnimationEngine
from engine.detection.body_detector import body_detector
from api.schemas import (
    CharacterInfoResponse,
    LayerResponse,
    LayerUpdateRequest,
    ProcessResponse,
    SkeletonResponse,
    SkeletonUpdateRequest,
)
from config.settings import settings

router = APIRouter(prefix="/api/character", tags=["character"])

TEST_POSE_ORDER = ["front", "side", "back", "attack", "jump", "hurt", "death"]
GENERATED_TEST_SHEET_PATH = Path(__file__).resolve().parents[2] / "test_output" / "generated_pose_sheet.png"
USER_TEST_SHEET_PATH = Path(r"C:\Users\Suriya Rajendran\Downloads\2.png")
TEST_SHEET_SPLIT_DIR = Path(__file__).resolve().parents[2] / "test_output" / "sheet_1_split_auto"
TEST_PARTS_REFERENCE_PATH = TEST_SHEET_SPLIT_DIR / "parts_reference.png"
TEST_SPLIT_VERSION = "pose-grid-v4"
TEST_SPLIT_MARKER = TEST_SHEET_SPLIT_DIR / ".split_version"
TEST_POSE_PATHS = {
    pose: TEST_SHEET_SPLIT_DIR / f"{pose}.png"
    for pose in TEST_POSE_ORDER
}


def _active_test_sheet_path() -> Path:
    return GENERATED_TEST_SHEET_PATH if GENERATED_TEST_SHEET_PATH.exists() else USER_TEST_SHEET_PATH


def _ensure_test_sheet_split() -> None:
    """Split the local dev character sheet into the seven labeled pose images."""
    test_sheet_path = _active_test_sheet_path()
    if not test_sheet_path.exists():
        return

    expected_paths = list(TEST_POSE_PATHS.values()) + [TEST_PARTS_REFERENCE_PATH]
    marker_matches = TEST_SPLIT_MARKER.exists() and TEST_SPLIT_MARKER.read_text(encoding="utf-8") == TEST_SPLIT_VERSION
    if marker_matches and all(path.exists() and path.stat().st_mtime >= test_sheet_path.stat().st_mtime for path in expected_paths):
        return

    TEST_SHEET_SPLIT_DIR.mkdir(parents=True, exist_ok=True)
    image = Image.open(test_sheet_path).convert("RGBA")
    arr = np.array(image)
    grid_cells = _detect_test_sheet_grid(arr)
    if grid_cells is not None:
        _split_test_sheet_grid(image, arr, grid_cells)
    else:
        _split_test_sheet_components(image, arr)
    TEST_SPLIT_MARKER.write_text(TEST_SPLIT_VERSION, encoding="utf-8")


def _detect_test_sheet_grid(arr: np.ndarray) -> tuple[list[int], list[int]] | None:
    """Detect the fixed 4x2 prompt grid, if present."""
    height, width = arr.shape[:2]
    rgb = arr[:, :, :3].astype(np.int16)
    gray = cv2.cvtColor(arr[:, :, :3], cv2.COLOR_RGB2GRAY)
    spread = rgb.max(axis=2) - rgb.min(axis=2)
    neutral_line = (gray > 100) & (gray < 245) & (spread <= 10)
    col_counts = neutral_line.sum(axis=0)
    row_counts = neutral_line.sum(axis=1)
    xs = _grouped_centers(np.where(col_counts > height * 0.55)[0])
    ys = _grouped_centers(np.where(row_counts > width * 0.55)[0])
    xs = sorted(set([0, width - 1] + [int(x) for x in xs if 8 < x < width - 8]))
    ys = sorted(set([0, height - 1] + [int(y) for y in ys if 8 < y < height - 8]))
    if len(xs) == 5 and len(ys) == 3:
        return xs, ys
    return None


def _grouped_centers(values: np.ndarray) -> list[int]:
    values = [int(value) for value in values]
    if not values:
        return []
    groups = []
    start = previous = values[0]
    for value in values[1:]:
        if value <= previous + 1:
            previous = value
            continue
        groups.append((start, previous))
        start = previous = value
    groups.append((start, previous))
    return [(start + end) // 2 for start, end in groups]


def _split_test_sheet_grid(image: Image.Image, arr: np.ndarray, grid_cells: tuple[list[int], list[int]]) -> None:
    """Split a fixed 4x2 rigging sheet by cell coordinates."""
    xs, ys = grid_cells
    pose_cells = {
        "front": (0, 0),
        "side": (1, 0),
        "back": (2, 0),
        "attack": (3, 0),
        "jump": (0, 1),
        "hurt": (1, 1),
        "death": (2, 1),
        "parts_reference": (3, 1),
    }

    for pose, (col, row) in pose_cells.items():
        x0 = xs[col] + 4
        x1 = xs[col + 1] - 4
        y0 = ys[row] + max(48, int((ys[row + 1] - ys[row]) * 0.10))
        y1 = ys[row + 1] - 4
        crop = arr[y0:y1, x0:x1].copy()
        crop = _clean_pose_crop(crop, keep_largest_component=pose != "parts_reference")
        target = TEST_PARTS_REFERENCE_PATH if pose == "parts_reference" else TEST_POSE_PATHS[pose]
        Image.fromarray(crop).save(target)


def _split_test_sheet_components(image: Image.Image, arr: np.ndarray) -> None:
    """Split a horizontal labeled pose sheet by foreground components."""
    rgb = arr[:, :, :3]

    # The prompt sheet uses a white background with black labels near the top.
    # Ignore the label row and isolate each character-sized foreground component.
    mask = (np.any(rgb < 245, axis=2).astype("uint8")) * 255
    label_cutoff = max(90, int(image.height * 0.14))
    mask[:label_cutoff, :] = 0
    kernel = np.ones((5, 5), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)

    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    components = []
    min_area = max(4000, int(image.width * image.height * 0.002))
    min_height = max(120, int(image.height * 0.13))
    for index in range(1, count):
        x, y, w, h, area = [int(value) for value in stats[index]]
        if area < min_area or h < min_height or w < 40:
            continue
        components.append((x, y, w, h, area, index))
    components.sort(key=lambda item: item[0])

    if len(components) < len(TEST_POSE_ORDER):
        raise RuntimeError(f"Could not find seven pose regions in {_active_test_sheet_path()}")

    for pose, (x, y, w, h, _area, index) in zip(TEST_POSE_ORDER, components[: len(TEST_POSE_ORDER)]):
        pad = 8
        x0 = max(0, x - pad)
        y0 = max(0, y - pad)
        x1 = min(image.width, x + w + pad)
        y1 = min(image.height, y + h + pad)
        crop = arr[y0:y1, x0:x1].copy()
        component_mask = labels[y0:y1, x0:x1] == index
        crop[:, :, 3] = np.where(component_mask, crop[:, :, 3], 0).astype("uint8")
        white = np.all(crop[:, :, :3] > 248, axis=2)
        crop[:, :, 3] = np.where(white, 0, crop[:, :, 3]).astype("uint8")

        # The generated sample sheet places Hurt and Death very close together.
        # Drop the tall top-left overlap from the death crop while preserving the fallen body.
        if pose == "death":
            artifact_mask = np.zeros(crop.shape[:2], dtype=bool)
            artifact_mask[: int(crop.shape[0] * 0.58), : int(crop.shape[1] * 0.35)] = True
            crop[artifact_mask, :3] = 255
            crop[artifact_mask, 3] = 0

        crop[crop[:, :, 3] == 0, :3] = 255
        ys, xs = np.where(crop[:, :, 3] > 0)
        if len(xs) > 0:
            bx0 = max(0, int(xs.min()) - 8)
            by0 = max(0, int(ys.min()) - 8)
            bx1 = min(crop.shape[1], int(xs.max()) + 9)
            by1 = min(crop.shape[0], int(ys.max()) + 9)
            crop = crop[by0:by1, bx0:bx1]

        Image.fromarray(crop).save(TEST_POSE_PATHS[pose])


def _clean_pose_crop(crop: np.ndarray, keep_largest_component: bool) -> np.ndarray:
    white = np.all(crop[:, :, :3] > 246, axis=2)
    crop[:, :, 3] = np.where(white, 0, crop[:, :, 3]).astype("uint8")
    near_black = np.all(crop[:, :, :3] < 45, axis=2)
    tall_cols = near_black.sum(axis=0) > crop.shape[0] * 0.55
    crop[:, tall_cols, 3] = 0

    if keep_largest_component:
        alpha = (crop[:, :, 3] > 0).astype("uint8")
        count, labels, stats, _ = cv2.connectedComponentsWithStats(alpha, 8)
        if count > 1:
            largest = max(range(1, count), key=lambda index: stats[index, cv2.CC_STAT_AREA])
            crop[:, :, 3] = np.where(labels == largest, crop[:, :, 3], 0).astype("uint8")

    crop[crop[:, :, 3] == 0, :3] = 255
    ys, xs = np.where(crop[:, :, 3] > 0)
    if len(xs) > 0:
        bx0 = max(0, int(xs.min()) - 10)
        by0 = max(0, int(ys.min()) - 10)
        bx1 = min(crop.shape[1], int(xs.max()) + 11)
        by1 = min(crop.shape[0], int(ys.max()) + 11)
        crop = crop[by0:by1, bx0:bx1]
    return crop


@router.post("/process", response_model=ProcessResponse)
async def process_character(
    file:         UploadFile = File(...),
    sprite_width:  int = Query(200, ge=64,  le=512),
    sprite_height: int = Query(300, ge=64,  le=768),
):
    """
    Upload a character image.
    Returns character_id to use in all subsequent calls.
    """
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(400, "File must be an image (PNG / JPG / WEBP)")

    data = await file.read()
    if len(data) > settings.MAX_IMAGE_SIZE_MB * 1024 * 1024:
        raise HTTPException(413, f"Image exceeds {settings.MAX_IMAGE_SIZE_MB} MB limit")

    try:
        image = Image.open(io.BytesIO(data))
    except Exception:
        raise HTTPException(400, "Cannot decode image — check file format")

    try:
        session = pipeline.process_image(image, sprite_width, sprite_height)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:
        raise HTTPException(500, f"Processing failed: {exc}")

    lm = session.landmarks
    visible = sum(1 for v in vars(lm).values() if isinstance(v, tuple))

    return ProcessResponse(
        character_id=session.character_id,
        animations=list(session.animations.keys()),
        frame_size={"width": sprite_width, "height": sprite_height},
        landmark_count=visible,
        available_poses=list(session.poses.keys()),
        animation_pose_sources=session.animation_pose_sources,
        animation_methods=session.animation_methods,
        outline_model=session.outline_model,
        rig25d_model=session.rig25d_model,
        modular_rig=session.modular_rig,
    )


@router.post("/process-poses", response_model=ProcessResponse)
async def process_character_poses(
    files: List[UploadFile] = File(...),
    poses: List[str] = Form(...),
    sprite_width: int = Query(200, ge=64, le=512),
    sprite_height: int = Query(300, ge=64, le=768),
):
    """Upload multiple labeled pose images and generate pose-matched animations."""
    if len(files) != len(poses):
        raise HTTPException(400, "Each uploaded file must have a matching pose label")
    if not files:
        raise HTTPException(400, "Upload at least one pose image")
    if len(set(poses)) != len(poses):
        raise HTTPException(400, "Each pose can only be uploaded once")

    pose_images = {}
    for file, pose in zip(files, poses):
        if not file.content_type or not file.content_type.startswith("image/"):
            raise HTTPException(400, f"{pose}: file must be an image")

        data = await file.read()
        if len(data) > settings.MAX_IMAGE_SIZE_MB * 1024 * 1024:
            raise HTTPException(413, f"{pose}: image exceeds {settings.MAX_IMAGE_SIZE_MB} MB limit")

        try:
            pose_images[pose] = Image.open(io.BytesIO(data))
        except Exception:
            raise HTTPException(400, f"{pose}: cannot decode image")

    try:
        session = pipeline.process_pose_images(pose_images, sprite_width, sprite_height)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:
        raise HTTPException(500, f"Processing failed: {exc}")

    lm = session.landmarks
    visible = sum(1 for v in vars(lm).values() if isinstance(v, tuple))

    return ProcessResponse(
        character_id=session.character_id,
        animations=list(session.animations.keys()),
        frame_size={"width": sprite_width, "height": sprite_height},
        landmark_count=visible,
        available_poses=list(session.poses.keys()),
        animation_pose_sources=session.animation_pose_sources,
        animation_methods=session.animation_methods,
        outline_model=session.outline_model,
        rig25d_model=session.rig25d_model,
        modular_rig=session.modular_rig,
    )


@router.get("/test-poses")
async def get_test_poses():
    """Dev helper: list hardcoded local pose images for auto-staging in Studio."""
    try:
        _ensure_test_sheet_split()
    except RuntimeError as exc:
        raise HTTPException(400, str(exc))

    return {
        "poses": [
            {
                "pose": pose,
                "filename": path.name,
                "available": path.exists(),
                "size": path.stat().st_size if path.exists() else 0,
            }
            for pose, path in TEST_POSE_PATHS.items()
        ]
    }


@router.get("/test-poses/{pose_id}")
async def get_test_pose_image(pose_id: str):
    """Dev helper: return one hardcoded local pose image."""
    try:
        _ensure_test_sheet_split()
    except RuntimeError as exc:
        raise HTTPException(400, str(exc))

    path = TEST_POSE_PATHS.get(pose_id)
    if path is None:
        raise HTTPException(404, f"Unknown test pose: {pose_id}")
    if not path.exists():
        raise HTTPException(404, f"Missing test pose image: {path}")
    return FileResponse(path, media_type="image/png", filename=path.name)


@router.get("/test-parts/preview")
async def get_test_parts_preview(
    sprite_width: int = Query(200, ge=64, le=512),
    sprite_height: int = Query(300, ge=64, le=768),
):
    """Dev helper: show the auto-jointed puppet built from PARTS_REFERENCE."""
    try:
        _ensure_test_sheet_split()
    except RuntimeError as exc:
        raise HTTPException(400, str(exc))

    if not TEST_PARTS_REFERENCE_PATH.exists():
        raise HTTPException(404, f"Missing parts reference image: {TEST_PARTS_REFERENCE_PATH}")

    try:
        parts_reference = Image.open(TEST_PARTS_REFERENCE_PATH)
        preview = AnimationEngine(sprite_width, sprite_height).render_reference_parts_debug_sheet(parts_reference)
    except Exception as exc:
        raise HTTPException(500, f"Could not render jointed parts preview: {exc}")

    buf = io.BytesIO()
    preview.save(buf, "PNG")
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="image/png",
        headers={"Cache-Control": "no-store"},
    )


@router.post("/process-test-poses", response_model=ProcessResponse)
async def process_test_character_poses(
    sprite_width: int = Query(200, ge=64, le=512),
    sprite_height: int = Query(300, ge=64, le=768),
):
    """Dev helper: process hardcoded local pose images for repeat testing."""
    try:
        _ensure_test_sheet_split()
    except RuntimeError as exc:
        raise HTTPException(400, str(exc))

    pose_images = {}
    missing = []
    for pose, path in TEST_POSE_PATHS.items():
        if not path.exists():
            missing.append(f"{pose}: {path}")
            continue
        try:
            pose_images[pose] = Image.open(path)
        except Exception as exc:
            raise HTTPException(400, f"{pose}: cannot decode {path}: {exc}")

    if TEST_PARTS_REFERENCE_PATH.exists():
        try:
            pose_images["parts_reference"] = Image.open(TEST_PARTS_REFERENCE_PATH)
        except Exception as exc:
            raise HTTPException(400, f"parts_reference: cannot decode {TEST_PARTS_REFERENCE_PATH}: {exc}")

    if missing:
        raise HTTPException(404, "Missing test pose image(s): " + "; ".join(missing))

    try:
        session = pipeline.process_pose_images(pose_images, sprite_width, sprite_height)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:
        raise HTTPException(500, f"Processing failed: {exc}")

    lm = session.landmarks
    visible = sum(1 for v in vars(lm).values() if isinstance(v, tuple))

    return ProcessResponse(
        character_id=session.character_id,
        animations=list(session.animations.keys()),
        frame_size={"width": sprite_width, "height": sprite_height},
        landmark_count=visible,
        available_poses=list(session.poses.keys()),
        animation_pose_sources=session.animation_pose_sources,
        animation_methods=session.animation_methods,
        outline_model=session.outline_model,
        rig25d_model=session.rig25d_model,
        modular_rig=session.modular_rig,
    )


@router.get("/{character_id}/info", response_model=CharacterInfoResponse)
async def get_character_info(character_id: str):
    """Returns session metadata: skeleton, animation list, active layers."""
    session = pipeline.get_session(character_id)
    if not session:
        raise HTTPException(404, f"Character not found: {character_id}")

    anim_info = {
        name: {
            "frame_count": len(frames),
            "fps":  ANIMATION_LIBRARY.get(name, {}).get("fps", 12),
            "loop": ANIMATION_LIBRARY.get(name, {}).get("loop", True),
            "method": session.animation_methods.get(name, "base_keyframes"),
        }
        for name, frames in session.animations.items()
    }

    return CharacterInfoResponse(
        character_id=character_id,
        image_size={"width": session.sprite_width, "height": session.sprite_height},
        animations=anim_info,
        skeleton=session.landmarks.to_dict()["landmarks"],
        rig=session.skeleton,
        layers=pipeline.get_skeleton(character_id).get("layers", []),
        active_effects=session.active_effects,
        dress_slots=list(session.dress_config.keys()),
        has_weapon=session.weapon_config is not None,
        available_poses=list(session.poses.keys()),
        animation_pose_sources=session.animation_pose_sources,
        animation_methods=session.animation_methods,
        modular_rig=session.modular_rig,
    )


@router.get("/{character_id}/preview/{animation_name}")
async def preview_frame(
    character_id:   str,
    animation_name: str,
    frame: int = Query(0, ge=0),
    debug_joints: bool = Query(False),
):
    """Returns a single animation frame as PNG."""
    session = pipeline.get_session(character_id)
    if not session:
        raise HTTPException(404, "Character not found")

    frames = session.animations.get(animation_name)
    if not frames:
        raise HTTPException(404, f"Animation '{animation_name}' not found")

    frame_index = frame % len(frames)
    img = frames[frame_index]
    if debug_joints:
        img = body_detector.draw_skeleton(img, session.landmarks, simplified=True)

    buf = io.BytesIO()
    img.save(buf, "PNG")
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="image/png",
        headers={
            "Cache-Control": "private, max-age=60",
            "X-Frame-Index": str(frame_index),
            "X-Frame-Count": str(len(frames)),
        },
    )


@router.get("/{character_id}/preview/{animation_name}/gif")
async def preview_animation_gif(
    character_id:   str,
    animation_name: str,
    debug_joints: bool = Query(False),
):
    """Returns the full animation as an animated GIF (inline preview)."""
    session = pipeline.get_session(character_id)
    if not session:
        raise HTTPException(404, "Character not found")

    frames = session.animations.get(animation_name)
    if not frames:
        raise HTTPException(404, f"Animation '{animation_name}' not found")

    anim       = ANIMATION_LIBRARY.get(animation_name, {})
    fps        = anim.get("fps", 12)
    loop_flag  = anim.get("loop", True)
    dur_ms     = int(1000 / fps)

    source_frames = frames
    if debug_joints:
        source_frames = [
            body_detector.draw_skeleton(frame, session.landmarks, simplified=True)
            for frame in frames
        ]

    gif_frames = pipeline._exporter._rgba_frames_to_transparent_gif_frames(source_frames)

    buf = io.BytesIO()
    gif_frames[0].save(
        buf,
        format="GIF",
        save_all=True,
        append_images=gif_frames[1:],
        duration=dur_ms,
        loop=0 if loop_flag else 1,
        disposal=2,
        transparency=255,
    )
    buf.seek(0)
    return StreamingResponse(buf, media_type="image/gif")


@router.get("/{character_id}/skeleton")
async def get_skeleton_overlay(character_id: str):
    """Returns the clean character image with skeleton drawn on top."""
    session = pipeline.get_session(character_id)
    if not session:
        raise HTTPException(404, "Character not found")

    base = pipeline.get_base_sprite(character_id)
    overlay = body_detector.draw_skeleton(base, session.landmarks)

    buf = io.BytesIO()
    overlay.save(buf, "PNG")
    buf.seek(0)
    return StreamingResponse(buf, media_type="image/png")


@router.get("/{character_id}/skeleton/data", response_model=SkeletonResponse)
async def get_skeleton_data(character_id: str):
    """Returns editable skeleton metadata: joints, bones, and anchors."""
    if not pipeline.get_session(character_id):
        raise HTTPException(404, "Character not found")
    return pipeline.get_skeleton(character_id)


@router.get("/{character_id}/rig/preview")
async def get_rig_preview(character_id: str):
    """Returns the current layer-rendered rig image as transparent PNG."""
    if not pipeline.get_session(character_id):
        raise HTTPException(404, "Character not found")

    image = pipeline.render_rig_image(character_id)

    buf = io.BytesIO()
    image.save(buf, "PNG")
    buf.seek(0)
    return StreamingResponse(buf, media_type="image/png")


@router.get("/{character_id}/base/preview")
async def get_base_preview(character_id: str):
    """Returns the cleaned and cropped base character sprite as transparent PNG."""
    if not pipeline.get_session(character_id):
        raise HTTPException(404, "Character not found")

    image = pipeline.get_base_sprite(character_id)
    if image is None:
        raise HTTPException(404, "Character preview not found")

    buf = io.BytesIO()
    image.save(buf, "PNG")
    buf.seek(0)
    return StreamingResponse(buf, media_type="image/png")


@router.get("/{character_id}/layers", response_model=LayerResponse)
async def get_layers(character_id: str):
    """Returns editable character layer metadata."""
    if not pipeline.get_session(character_id):
        raise HTTPException(404, "Character not found")
    return pipeline.get_layers(character_id)


@router.put("/{character_id}/layers/{layer_id}", response_model=LayerResponse)
async def update_layer(character_id: str, layer_id: str, body: LayerUpdateRequest):
    """Updates one layer setting and optionally regenerates previews."""
    if not pipeline.get_session(character_id):
        raise HTTPException(404, "Character not found")

    try:
        return pipeline.update_layer(
            character_id,
            layer_id,
            body.model_dump(exclude={"regenerate"}, exclude_none=True),
            regenerate=body.regenerate,
        )
    except ValueError as exc:
        raise HTTPException(404, str(exc))


@router.put("/{character_id}/skeleton", response_model=SkeletonResponse)
async def update_skeleton(character_id: str, body: SkeletonUpdateRequest):
    """Saves manual skeleton joint edits and updates engine landmarks."""
    if not pipeline.get_session(character_id):
        raise HTTPException(404, "Character not found")

    updates = {
        name: payload.model_dump()
        for name, payload in body.joints.items()
    }
    return pipeline.update_skeleton(
        character_id,
        updates,
        regenerate=body.regenerate,
    )


@router.post("/{character_id}/skeleton/reset", response_model=SkeletonResponse)
async def reset_skeleton(character_id: str):
    """Restores the auto-generated skeleton for this session."""
    if not pipeline.get_session(character_id):
        raise HTTPException(404, "Character not found")
    return pipeline.reset_skeleton(character_id)


@router.delete("/{character_id}")
async def delete_character(character_id: str):
    """Removes the character session and frees memory."""
    if not pipeline.get_session(character_id):
        raise HTTPException(404, "Character not found")
    pipeline.delete_session(character_id)
    return {"message": f"Character {character_id} deleted"}
