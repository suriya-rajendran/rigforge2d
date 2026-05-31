"""AI animation integration endpoints."""

from fastapi import APIRouter, HTTPException

from engine.ai_animation.runtime import get_ai_runtime_status


router = APIRouter(prefix="/api/ai-animation", tags=["ai-animation"])


@router.get("/status")
async def ai_animation_status():
    """Returns whether a heavy pose-guided animation runtime is available."""
    return get_ai_runtime_status().to_dict()


@router.post("/generate")
async def generate_ai_animation():
    """Placeholder for a CUDA/cloud pose-guided animation worker."""
    status = get_ai_runtime_status()
    if not status.ready:
        raise HTTPException(
            status_code=503,
            detail={
                "message": "AI pose-guided animation worker is not ready on this machine.",
                "blockers": status.blockers,
                "next_steps": status.next_steps,
            },
        )
    raise HTTPException(
        status_code=501,
        detail="AI worker adapter is ready to be connected to MusePose/MagicAnimate inference.",
    )

