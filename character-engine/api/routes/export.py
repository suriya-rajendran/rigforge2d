"""
Export Routes
POST /api/export/spritesheet         — PNG spritesheet of all animations
POST /api/export/gif                 — animated GIF for one animation
POST /api/export/frames              — ZIP of all frames as individual PNGs
GET  /api/export/metadata/{char_id} — JSON metadata
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, JSONResponse

from engine.character_pipeline import pipeline
from engine.export.export_system import ExportSystem
from api.schemas import ExportGifRequest, ExportSpritesheetRequest

router  = APIRouter(prefix="/api/export", tags=["export"])
_export = ExportSystem()


@router.post("/spritesheet")
async def export_spritesheet(body: ExportSpritesheetRequest):
    """
    Export all animations as a single PNG spritesheet.
    Each animation occupies consecutive rows.
    """
    session = pipeline.get_session(body.character_id)
    if not session:
        raise HTTPException(404, "Character not found")

    try:
        result = _export.export_spritesheet(
            session.animations,
            body.character_id,
            frames_per_row=body.frames_per_row,
        )
    except Exception as exc:
        raise HTTPException(500, f"Export failed: {exc}")

    return FileResponse(
        str(result.file_path),
        media_type="image/png",
        filename=result.file_path.name,
        headers={
            "X-File-Size":    str(result.file_size_bytes),
            "X-Frame-Width":  str(result.metadata.get("frame_width",  200)),
            "X-Frame-Height": str(result.metadata.get("frame_height", 300)),
        },
    )


@router.post("/gif")
async def export_gif(body: ExportGifRequest):
    """Export a single named animation as an animated GIF file."""
    session = pipeline.get_session(body.character_id)
    if not session:
        raise HTTPException(404, "Character not found")

    frames = session.animations.get(body.animation_name)
    if not frames:
        raise HTTPException(404, f"Animation '{body.animation_name}' not found")

    try:
        result = _export.export_gif(frames, body.animation_name, body.character_id)
    except Exception as exc:
        raise HTTPException(500, f"Export failed: {exc}")

    return FileResponse(
        str(result.file_path),
        media_type="image/gif",
        filename=result.file_path.name,
        headers={"X-File-Size": str(result.file_size_bytes)},
    )


@router.post("/frames")
async def export_frames_zip(character_id: str):
    """Export every animation frame as individual PNGs packed in a ZIP archive."""
    session = pipeline.get_session(character_id)
    if not session:
        raise HTTPException(404, "Character not found")

    try:
        result = _export.export_frames_zip(session.animations, character_id)
    except Exception as exc:
        raise HTTPException(500, f"Export failed: {exc}")

    return FileResponse(
        str(result.file_path),
        media_type="application/zip",
        filename=result.file_path.name,
        headers={"X-File-Size": str(result.file_size_bytes)},
    )


@router.get("/metadata/{character_id}")
async def export_metadata(character_id: str):
    """Returns full character metadata as JSON (skeleton, animations, active layers)."""
    session = pipeline.get_session(character_id)
    if not session:
        raise HTTPException(404, "Character not found")

    try:
        meta = pipeline.export_metadata(character_id)
    except Exception as exc:
        raise HTTPException(500, f"Metadata export failed: {exc}")

    return JSONResponse(content=meta)
