"""
Character Animation Engine — FastAPI entry point
Run:  uvicorn main:app --reload --host 0.0.0.0 --port 8000
Docs: http://localhost:8000/docs
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes.character import router as character_router
from api.routes.dress     import router as dress_router
from api.routes.weapon    import router as weapon_router
from api.routes.effects   import router as effects_router
from api.routes.export    import router as export_router
from api.routes.ai        import router as ai_router
from config.settings import settings

app = FastAPI(
    title="Character Animation Engine",
    description=(
        "2D Character Engine — converts any PNG into a fully animated sprite.\n\n"
        "## Flow\n"
        "1. `POST /api/character/process` — upload image → get `character_id`\n"
        "2. `POST /api/dress/{id}` — add equipment layers\n"
        "3. `POST /api/weapon/{id}` — attach weapon\n"
        "4. `POST /api/effects/{id}` — add visual effects\n"
        "5. `POST /api/export/spritesheet` or `/gif` — download output\n"
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(character_router)
app.include_router(dress_router)
app.include_router(weapon_router)
app.include_router(effects_router)
app.include_router(export_router)
app.include_router(ai_router)


@app.get("/", tags=["root"])
async def root():
    return {
        "service": "Character Animation Engine",
        "status":  "running",
        "version": "1.0.0",
        "docs":    "/docs",
        "endpoints": {
            "process":    "POST /api/character/process",
            "info":       "GET  /api/character/{id}/info",
            "preview":    "GET  /api/character/{id}/preview/{animation}",
            "dress":      "POST /api/dress/{id}",
            "weapon":     "POST /api/weapon/{id}",
            "effects":    "POST /api/effects/{id}",
            "spritesheet":"POST /api/export/spritesheet",
            "gif":        "POST /api/export/gif",
            "frames_zip": "POST /api/export/frames",
            "metadata":   "GET  /api/export/metadata/{id}",
        },
    }


@app.get("/health", tags=["root"])
async def health():
    return {"status": "healthy", "host": settings.HOST, "port": settings.PORT}
