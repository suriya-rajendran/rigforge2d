"""Backend-only Phase 1 engine orchestration."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Dict, List

from PIL import Image

from engine.animation.phase1_presets import Phase1Animator
from engine.core.models import SIDE_DIRECTIONS, AnimationResult, BuildResult, CharacterConfig, ManualCorrection, Region, ViewName
from engine.export.phase1_exporter import Phase1Exporter
from engine.image.io import load_rgba
from engine.parts.extractor import PartExtractor
from engine.skeleton.human import HumanSkeletonGenerator
from engine.storage.folder_reader import FolderReader
from engine.validation.phase1 import Phase1Validator


class Phase1Engine:
    """Runs folder input through skeleton, parts, animation, and exports."""

    def __init__(self) -> None:
        self._reader = FolderReader()
        self._validator = Phase1Validator()
        self._skeletons = HumanSkeletonGenerator()
        self._parts = PartExtractor()
        self._animator = Phase1Animator()
        self._exporter = Phase1Exporter()

    def build_character(self, character_dir: Path, output_root: Path) -> BuildResult:
        character_input = self._reader.read_character(character_dir)
        images = {
            direction: load_rgba(path)
            for direction, path in character_input.view_paths.items()
        }
        self._validator.validate(character_input.config, images)
        render_config, render_images = self._scale_for_render(character_input.config, images)

        skeletons = {
            direction: self._skeletons.generate(render_config, direction)
            for direction in character_input.available_directions
        }
        parts = {
            direction: self._parts.extract(render_config, render_images, direction, skeletons[direction])
            for direction in character_input.available_directions
        }
        animations: List[AnimationResult] = []
        for direction in character_input.available_directions:
            animations.append(
                self._animator.idle(
                    parts[direction],
                    skeletons[direction],
                    render_config.output,
                    tuning=render_config.motion_profile.get("idle"),
                )
            )
            if direction in SIDE_DIRECTIONS:
                animations.append(
                    self._animator.walk(
                        parts[direction],
                        skeletons[direction],
                        render_config.output,
                        run=False,
                        style="stable",
                        tuning=render_config.motion_profile.get("walk"),
                    )
                )
                if direction in {"left", "right"}:
                    animations.append(
                        self._animator.walk(
                            parts[direction],
                            skeletons[direction],
                            render_config.output,
                            run=False,
                            style="readable",
                            tuning=render_config.motion_profile.get("walk"),
                        )
                    )
                animations.append(
                    self._animator.walk(
                        parts[direction],
                        skeletons[direction],
                        render_config.output,
                        run=True,
                        tuning=render_config.motion_profile.get("run"),
                    )
                )
                animations.append(self._animator.jump(parts[direction], skeletons[direction], render_config.output))
        return self._exporter.export(
            character_input.character_id,
            output_root,
            skeletons,
            parts,
            animations,
            available_directions=character_input.available_directions,
            skipped_directions=character_input.skipped_directions,
            gif_preview=character_input.config.output.gif_preview,
        )

    def _scale_for_render(
        self,
        config: CharacterConfig,
        images: Dict[ViewName, Image.Image],
    ) -> tuple[CharacterConfig, Dict[ViewName, Image.Image]]:
        output_size = (config.output.frame_width, config.output.frame_height)
        scaled_images: Dict[ViewName, Image.Image] = {}
        scaled_regions: Dict[ViewName, Dict[str, Region]] = {}
        scaled_corrections: Dict[ViewName, Dict[str, ManualCorrection]] = {}
        for direction, image in images.items():
            sx = output_size[0] / image.width
            sy = output_size[1] / image.height
            scaled_images[direction] = image.resize(output_size, Image.Resampling.LANCZOS)
            scaled_regions[direction] = {
                part_id: Region(
                    int(round(region.x * sx)),
                    int(round(region.y * sy)),
                    max(1, int(round(region.w * sx))),
                    max(1, int(round(region.h * sy))),
                )
                for part_id, region in config.part_regions[direction].items()
            }
            scaled_corrections[direction] = {
                target: ManualCorrection(
                    x=correction.x * sx,
                    y=correction.y * sy,
                    rotation_offset=correction.rotation_offset,
                    scale_offset=correction.scale_offset,
                    pivot_x=correction.pivot_x * sx,
                    pivot_y=correction.pivot_y * sy,
                )
                for target, correction in config.manual_corrections.get(direction, {}).items()
            }
        return replace(config, part_regions=scaled_regions, manual_corrections=scaled_corrections), scaled_images
