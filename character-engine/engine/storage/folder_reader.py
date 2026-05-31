"""Folder input reader for Phase 1 local builds."""

from __future__ import annotations

from pathlib import Path

from engine.config.loader import ConfigLoader
from engine.core.models import ALL_DIRECTIONS, CharacterInput, EngineError


class FolderReader:
    """Reads `/input/<character_id>/views/{direction}.png` and `config.json`."""

    def __init__(self, config_loader: ConfigLoader | None = None) -> None:
        self._config_loader = config_loader or ConfigLoader()

    def read_character(self, character_dir: Path) -> CharacterInput:
        root = character_dir.resolve()
        if not root.exists() or not root.is_dir():
            raise EngineError(f"Character input folder does not exist: {root}")

        views_dir = root / "views"
        config_path = root / "config.json"
        if not views_dir.exists() or not views_dir.is_dir():
            raise EngineError(f"Missing views folder: {views_dir}")

        config = self._config_loader.load(config_path)
        if config.character_id != root.name:
            raise EngineError(
                f"config characterId '{config.character_id}' must match folder name '{root.name}'"
            )
        view_paths = {
            direction: views_dir / f"{direction}.png"
            for direction in ALL_DIRECTIONS
            if (views_dir / f"{direction}.png").exists()
        }
        if not view_paths:
            raise EngineError(f"No usable direction images found in: {views_dir}")
        available = [direction for direction in ALL_DIRECTIONS if direction in view_paths]
        skipped = [direction for direction in ALL_DIRECTIONS if direction not in view_paths]
        return CharacterInput(
            character_id=config.character_id,
            root=root,
            view_paths=view_paths,
            available_directions=available,
            skipped_directions=skipped,
            config_path=config_path,
            config=config,
        )
