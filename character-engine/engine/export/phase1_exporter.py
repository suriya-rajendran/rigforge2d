"""Shared PNG/spritesheet/GIF/ZIP export pipeline for Phase 1."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Dict, Iterable, Mapping
from zipfile import ZIP_DEFLATED, ZipFile

from engine.core.models import AnimationResult, BuildResult, Part, Skeleton, ViewName
from engine.gif.builder import GifBuilder
from engine.metadata.writer import MetadataWriter
from engine.spritesheet.builder import SpriteSheetBuilder


class Phase1Exporter:
    def __init__(self) -> None:
        self._spritesheets = SpriteSheetBuilder()
        self._gifs = GifBuilder()
        self._metadata = MetadataWriter()

    def export(
        self,
        character_id: str,
        output_root: Path,
        skeletons: Mapping[str, Skeleton],
        parts: Mapping[str, Mapping[str, Part]],
        animations: Iterable[AnimationResult],
        *,
        available_directions: Iterable[ViewName],
        skipped_directions: Iterable[ViewName],
        gif_preview: bool,
    ) -> BuildResult:
        character_root = output_root / character_id
        if character_root.exists():
            self._clear_generated_output(character_root)
            self._clear_animation_debug(character_root / "debug")
        frame_dirs: Dict[str, Path] = {}
        spritesheets: Dict[str, Path] = {}
        gifs: Dict[str, Path] = {}
        metadata_files: Dict[str, Path] = {}
        animations_payload: Dict[str, Dict[str, object]] = {}
        generated_animations: Dict[str, list[str]] = {}
        walk_debug: Dict[str, Dict[str, object]] = {}

        for animation in animations:
            direction_root = character_root / "directions" / animation.direction
            key = f"{animation.direction}/{animation.name}"
            frame_dir = direction_root / "frames" / animation.name
            frame_dir.mkdir(parents=True, exist_ok=True)
            for index, frame in enumerate(animation.frames):
                frame.save(frame_dir / f"{animation.name}_{index + 1:03d}.png")
            frame_dirs[key] = frame_dir

            sheet_path = direction_root / "spritesheets" / f"{animation.name}_spritesheet.png"
            spritesheets[key] = self._spritesheets.build(animation.frames, sheet_path)

            if gif_preview:
                gif_path = direction_root / "gif" / f"{animation.name}_preview.gif"
                gifs[key] = self._gifs.build(animation.frames, gif_path, animation.fps)
                overlay_frames = animation.metadata.get("skeletonOverlayFrames")
                if overlay_frames:
                    overlay_path = character_root / "debug" / f"{animation.direction}_{animation.name}_skeleton_overlay.gif"
                    self._gifs.build(overlay_frames, overlay_path, animation.fps)
                    if animation.name in {"walk", "walk_stable"} and animation.direction in {"left", "right"}:
                        self._gifs.build(overlay_frames, character_root / "debug" / "skeleton_overlay.gif", animation.fps)
                        self._gifs.build(overlay_frames, character_root / "debug" / "skeleton_overlay_walk.gif", animation.fps)
            debug_payload = animation.metadata.get("debug")
            if animation.name in {"walk", "walk_stable"} and isinstance(debug_payload, dict):
                walk_debug[animation.direction] = debug_payload

            generated_animations.setdefault(animation.direction, []).append(animation.name)
            public_metadata = {
                key_name: value
                for key_name, value in animation.metadata.items()
                if key_name != "skeletonOverlayFrames"
            }
            animations_payload.setdefault(animation.direction, {})[animation.name] = {
                "fps": animation.fps,
                "frameCount": len(animation.frames),
                "framesPath": str(frame_dir.relative_to(direction_root)),
                "spritesheet": str(sheet_path.relative_to(direction_root)),
                "gif": str(gifs[key].relative_to(direction_root)) if key in gifs else None,
                "metadata": public_metadata,
            }
            self._metadata.write(direction_root / "metadata" / f"{animation.name}.json", animations_payload[animation.direction][animation.name])

        metadata_root = character_root / "metadata"
        available = list(available_directions)
        skipped = list(skipped_directions)
        metadata_files["character"] = self._metadata.write(
            metadata_root / "character.json",
            {
                "characterId": character_id,
                "availableDirections": available,
                "skippedDirections": skipped,
                "generatedAnimations": generated_animations,
            },
        )
        metadata_files["available_directions"] = self._metadata.write(
            metadata_root / "available_directions.json",
            {"availableDirections": available},
        )
        metadata_files["skipped_directions"] = self._metadata.write(
            metadata_root / "skipped_directions.json",
            {"skippedDirections": skipped},
        )
        for direction, skeleton in skeletons.items():
            self._metadata.write(character_root / "directions" / direction / "metadata" / "skeleton.json", skeleton.as_dict())
        for direction, view_parts in parts.items():
            self._metadata.write(
                character_root / "directions" / direction / "metadata" / "parts.json",
                {part_id: part.as_metadata() for part_id, part in view_parts.items()},
            )
        if walk_debug:
            self._metadata.write(
                character_root / "debug" / "bone_transforms_walk.json",
                {direction: payload["boneTransforms"] for direction, payload in walk_debug.items()},
            )
            self._metadata.write(
                character_root / "debug" / "pivot_debug.json",
                {direction: payload["pivotDebug"] for direction, payload in walk_debug.items()},
            )
            self._metadata.write(
                character_root / "debug" / "animation_quality_report.json",
                {direction: payload["qualityReport"] for direction, payload in walk_debug.items()},
            )
        else:
            fallback_debug = self._debug_from_animation_payload(animations_payload)
            if fallback_debug:
                self._metadata.write(
                    character_root / "debug" / "bone_transforms_walk.json",
                    {direction: payload["boneTransforms"] for direction, payload in fallback_debug.items()},
                )
                self._metadata.write(
                    character_root / "debug" / "pivot_debug.json",
                    {direction: payload["pivotDebug"] for direction, payload in fallback_debug.items()},
                )
                self._metadata.write(
                    character_root / "debug" / "animation_quality_report.json",
                    {direction: payload["qualityReport"] for direction, payload in fallback_debug.items()},
                )
        zip_path = character_root / f"{character_id}_export.zip"
        self._zip(character_root, zip_path)
        return BuildResult(character_id, character_root, frame_dirs, spritesheets, gifs, metadata_files, zip_path)

    def _clear_generated_output(self, character_root: Path) -> None:
        for child in character_root.iterdir():
            if child.name == "debug":
                continue
            if child.is_dir():
                shutil.rmtree(child)
            else:
                child.unlink()

    def _clear_animation_debug(self, debug_root: Path) -> None:
        if not debug_root.exists():
            return
        for pattern in (
            "*skeleton_overlay*.gif",
            "bone_transforms_walk.json",
            "pivot_debug.json",
            "animation_quality_report.json",
            "walk_stable_contact_sheet.png",
            "walk_readable_contact_sheet.png",
        ):
            for path in debug_root.glob(pattern):
                if path.is_file():
                    path.unlink()

    def _debug_from_animation_payload(
        self,
        animations_payload: Mapping[str, Dict[str, object]],
    ) -> Dict[str, Dict[str, object]]:
        debug: Dict[str, Dict[str, object]] = {}
        for direction, direction_payload in animations_payload.items():
            stable_payload = direction_payload.get("walk_stable")
            if not isinstance(stable_payload, dict):
                continue
            metadata = stable_payload.get("metadata")
            if not isinstance(metadata, dict):
                continue
            payload = metadata.get("debug")
            if isinstance(payload, dict):
                debug[direction] = payload
        return debug

    def _zip(self, root: Path, zip_path: Path) -> None:
        if zip_path.exists():
            zip_path.unlink()
        with ZipFile(zip_path, "w", ZIP_DEFLATED) as archive:
            for path in root.rglob("*"):
                if path == zip_path or not path.is_file():
                    continue
                archive.write(path, path.relative_to(root))
