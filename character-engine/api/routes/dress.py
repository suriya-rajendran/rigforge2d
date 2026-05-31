"""
Dress / Equipment Routes
GET    /api/dress/slots           — list valid slots and anchors
POST   /api/dress/{character_id}  — apply dress item (upload image + form fields)
DELETE /api/dress/{character_id}/{slot} — remove a dress slot
"""

import io

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from PIL import Image

from engine.character_pipeline import pipeline
from engine.dress.dress_system import DressItem
from api.schemas import DressApplyResponse

router = APIRouter(prefix="/api/dress", tags=["dress"])


VALID_SLOTS = [
    "helmet", "hair_accessory", "chest_armor",
    "left_gauntlet", "right_gauntlet", "leg_armor",
    "boots", "cape", "neck", "belt",
]

VALID_ANCHORS = [
    "head", "hair", "chest", "left_hand", "right_hand",
    "legs", "feet", "back", "neck", "waist",
]


@router.get("/slots")
async def get_slots():
    """Returns valid dress slots and skeleton anchor types."""
    return {"slots": VALID_SLOTS, "anchors": VALID_ANCHORS}


@router.post("/{character_id}", response_model=DressApplyResponse)
async def apply_dress(
    character_id: str,
    file:         UploadFile = File(...),
    slot:         str        = Form(...),
    anchor:       str        = Form(...),
    scale:        float      = Form(1.0),
    offset_x:     float      = Form(0.0),
    offset_y:     float      = Form(0.0),
    opacity:      float      = Form(1.0),
    layer_order:  int        = Form(0),
    glow_radius:  int        = Form(0),
):
    """
    Apply a dress/equipment image to the character.
    Regenerates all animation frames with the new layer.
    """
    if slot not in VALID_SLOTS:
        raise HTTPException(400, f"Invalid slot '{slot}'. Valid: {VALID_SLOTS}")
    if anchor not in VALID_ANCHORS:
        raise HTTPException(400, f"Invalid anchor '{anchor}'. Valid: {VALID_ANCHORS}")

    if not pipeline.get_session(character_id):
        raise HTTPException(404, "Character not found")

    data = await file.read()
    try:
        dress_img = Image.open(io.BytesIO(data)).convert("RGBA")
    except Exception:
        raise HTTPException(400, "Invalid image file")

    item = DressItem(
        slot=slot,
        image=dress_img,
        anchor=anchor,
        scale=scale,
        offset_x=offset_x,
        offset_y=offset_y,
        opacity=opacity,
        layer_order=layer_order,
        glow_radius=glow_radius,
    )

    try:
        pipeline.apply_dress(character_id, item)
    except Exception as exc:
        raise HTTPException(500, f"Failed to apply dress: {exc}")

    return DressApplyResponse(
        message=f"Dress item '{slot}' applied",
        character_id=character_id,
        slot=slot,
        anchor=anchor,
    )


@router.delete("/{character_id}/{slot}")
async def remove_dress(character_id: str, slot: str):
    """Removes a dress item from the specified slot."""
    session = pipeline.get_session(character_id)
    if not session:
        raise HTTPException(404, "Character not found")
    if slot not in session.dress_config:
        raise HTTPException(404, f"Slot '{slot}' is not occupied")

    pipeline.remove_dress(character_id, slot)
    return {
        "message":      f"Dress slot '{slot}' cleared",
        "character_id": character_id,
        "remaining_slots": list(session.dress_config.keys()),
    }
