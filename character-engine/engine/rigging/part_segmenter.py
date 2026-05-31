"""Part segmentation facade for modular 2D rigs."""

from __future__ import annotations

from typing import Any, List, Mapping

from PIL import Image

from engine.layers.layer_system import CharacterLayer, LayerSystem


class PartSegmenter:
    """Segments a sprite into practical modular body parts using a skeleton."""

    def __init__(self) -> None:
        self._layers = LayerSystem()

    def segment(
        self,
        base_sprite: Image.Image,
        skeleton: Mapping[str, Any],
    ) -> List[CharacterLayer]:
        return self._layers.build_auto_layers(base_sprite, skeleton)
