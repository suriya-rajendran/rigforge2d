"""
Weapon Routes
GET    /api/weapon/types           — list supported weapon types and glow presets
POST   /api/weapon/{character_id}  — attach weapon image
DELETE /api/weapon/{character_id}  — remove weapon
"""

import io

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from PIL import Image

from engine.character_pipeline import pipeline
from engine.weapons.weapon_attacher import WeaponAttacher, WeaponConfig
from api.schemas import WeaponAttachResponse

router = APIRouter(prefix="/api/weapon", tags=["weapon"])


WEAPON_TYPES = ["sword", "bow", "hammer", "staff", "gun", "magic_weapon", "custom"]

GLOW_PRESETS = {
    "none":   {"enabled": False},
    "gold":   {"enabled": True, "color": [200, 160,  40, 180], "radius": 8},
    "blue":   {"enabled": True, "color": [100, 180, 255, 180], "radius": 8},
    "red":    {"enabled": True, "color": [255,  60,  60, 180], "radius": 8},
    "green":  {"enabled": True, "color": [ 60, 220,  80, 180], "radius": 8},
    "divine": {"enabled": True, "color": [255, 240, 120, 220], "radius": 20},
}


@router.get("/types")
async def get_weapon_types():
    """Returns available weapon categories and glow presets."""
    return {"types": WEAPON_TYPES, "glow_presets": GLOW_PRESETS}


@router.post("/{character_id}", response_model=WeaponAttachResponse)
async def attach_weapon(
    character_id:    str,
    file:            UploadFile = File(...),
    scale:           float      = Form(1.0),
    rotation_offset: float      = Form(0.0),
    offset_x:        float      = Form(0.0),
    offset_y:        float      = Form(0.0),
    glow_enabled:    bool       = Form(False),
    glow_radius:     int        = Form(8),
    flip_x:          bool       = Form(False),
    hand:            str        = Form("right"),
):
    """
    Attach a weapon image to the character's hand anchor.
    Weapon follows hand position through all animation frames.
    """
    if hand not in ("right", "left"):
        raise HTTPException(400, "hand must be 'right' or 'left'")

    if not pipeline.get_session(character_id):
        raise HTTPException(404, "Character not found")

    data = await file.read()
    try:
        weapon_img = Image.open(io.BytesIO(data)).convert("RGBA")
    except Exception:
        raise HTTPException(400, "Invalid image file")

    config = WeaponConfig(
        scale=scale,
        rotation_offset=rotation_offset,
        offset_x=offset_x,
        offset_y=offset_y,
        glow_enabled=glow_enabled,
        glow_radius=glow_radius,
        flip_x=flip_x,
        hand=hand,
    )

    try:
        pipeline.apply_weapon(character_id, weapon_img, config)
    except Exception as exc:
        raise HTTPException(500, f"Failed to attach weapon: {exc}")

    return WeaponAttachResponse(
        message="Weapon attached",
        character_id=character_id,
        hand=hand,
        glow_enabled=glow_enabled,
    )


@router.delete("/{character_id}")
async def remove_weapon(character_id: str):
    """Removes the weapon from the character."""
    session = pipeline.get_session(character_id)
    if not session:
        raise HTTPException(404, "Character not found")
    if session.weapon_config is None:
        raise HTTPException(404, "No weapon attached")

    pipeline.remove_weapon(character_id)
    return {"message": "Weapon removed", "character_id": character_id}
