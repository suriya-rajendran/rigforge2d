"""
Effect Routes
GET    /api/effects/list                     — all available effects
POST   /api/effects/{character_id}           — apply effect
DELETE /api/effects/{character_id}/{name}    — remove effect
DELETE /api/effects/{character_id}           — remove all effects
"""

from fastapi import APIRouter, HTTPException

from engine.character_pipeline import pipeline
from engine.effects.effect_engine import EffectConfig
from api.schemas import EffectRequest, EffectResponse

router = APIRouter(prefix="/api/effects", tags=["effects"])


VALID_EFFECTS = {
    "aura":     "Pulsing glow aura around the character",
    "fire":     "Animated fire flames at character base",
    "ice":      "Frost/ice color overlay with sparkles",
    "electric": "Lightning bolt sparks effect",
    "dark":     "Dark shadow aura with darkened character",
    "holy":     "Divine golden halo with brightened character",
    "ghost":    "Translucent ghost with blue tint",
    "blood":    "Blood drip effect",
    "smoke":    "Smoke cloud at character base",
}


@router.get("/list")
async def list_effects():
    """Returns all available visual effects with descriptions."""
    return {
        "effects": [
            {"name": name, "description": desc}
            for name, desc in VALID_EFFECTS.items()
        ]
    }


@router.post("/{character_id}", response_model=EffectResponse)
async def apply_effect(character_id: str, body: EffectRequest):
    """
    Apply a visual effect to all animation frames.
    Multiple effects can be stacked.
    """
    if body.name not in VALID_EFFECTS:
        raise HTTPException(400, f"Unknown effect '{body.name}'. Valid: {sorted(VALID_EFFECTS)}")

    session = pipeline.get_session(character_id)
    if not session:
        raise HTTPException(404, "Character not found")

    color = tuple(body.color) if body.color else None
    effect = EffectConfig(
        name=body.name,
        intensity=body.intensity,
        color=color,
        speed=body.speed,
    )

    try:
        pipeline.apply_effect(character_id, effect)
    except Exception as exc:
        raise HTTPException(500, f"Failed to apply effect: {exc}")

    return EffectResponse(
        message=f"Effect '{body.name}' applied",
        character_id=character_id,
        active_effects=session.active_effects,
    )


@router.delete("/{character_id}/{effect_name}")
async def remove_effect(character_id: str, effect_name: str):
    """Removes a single named effect."""
    session = pipeline.get_session(character_id)
    if not session:
        raise HTTPException(404, "Character not found")
    if effect_name not in session.active_effects:
        raise HTTPException(404, f"Effect '{effect_name}' is not active")

    pipeline.remove_effect(character_id, effect_name)
    return EffectResponse(
        message=f"Effect '{effect_name}' removed",
        character_id=character_id,
        active_effects=session.active_effects,
    )


@router.delete("/{character_id}")
async def clear_all_effects(character_id: str):
    """Removes every active effect from the character."""
    session = pipeline.get_session(character_id)
    if not session:
        raise HTTPException(404, "Character not found")

    for name in list(session.active_effects):
        pipeline.remove_effect(character_id, name)

    return EffectResponse(
        message="All effects cleared",
        character_id=character_id,
        active_effects=[],
    )
