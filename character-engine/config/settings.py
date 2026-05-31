from typing import Any

from pydantic import field_validator
from pydantic_settings import BaseSettings
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent

class Settings(BaseSettings):
    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = True

    @field_validator("DEBUG", mode="before")
    @classmethod
    def parse_debug(cls, value: Any) -> Any:
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"release", "production", "prod", "false", "0", "no", "off"}:
                return False
            if normalized in {"debug", "development", "dev", "true", "1", "yes", "on"}:
                return True
        return value

    # Storage paths
    UPLOAD_DIR: Path = BASE_DIR / "storage" / "uploads"
    OUTPUT_DIR: Path = BASE_DIR / "storage" / "output"
    TEMP_DIR:   Path = BASE_DIR / "storage" / "temp"

    # Image limits
    MAX_IMAGE_SIZE_MB: int = 10
    ALLOWED_EXTENSIONS: list = ["png", "jpg", "jpeg", "webp"]

    # Animation settings
    DEFAULT_SPRITE_WIDTH:  int = 200
    DEFAULT_SPRITE_HEIGHT: int = 300
    DEFAULT_FPS: int = 12

    # Spritesheet layout
    FRAMES_PER_ROW: int = 8

    class Config:
        env_file = ".env"

settings = Settings()

# Make sure storage dirs exist
for d in [settings.UPLOAD_DIR, settings.OUTPUT_DIR, settings.TEMP_DIR]:
    d.mkdir(parents=True, exist_ok=True)
