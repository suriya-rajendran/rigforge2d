"""Validation helpers for uploaded character images."""

from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image


@dataclass
class ForegroundComponent:
    x: int
    y: int
    width: int
    height: int
    area: int


class CharacterImageValidator:
    """Rejects images that are not suitable as one riggable character."""

    def detect_major_foreground_components(
        self,
        image: Image.Image,
    ) -> list[ForegroundComponent]:
        rgba = np.array(image.convert("RGBA"))
        alpha = rgba[:, :, 3]
        mask = (alpha > 24).astype(np.uint8) * 255

        if mask.max() == 0:
            return []

        h, w = mask.shape[:2]
        min_dim = max(1, min(w, h))

        # Close small gaps inside one character, like separated arms, hair, boots,
        # or antialiased edge breaks, before counting separate foreground objects.
        close_size = max(5, int(min_dim * 0.018))
        if close_size % 2 == 0:
            close_size += 1
        close_kernel = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE,
            (close_size, close_size),
        )
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, close_kernel, iterations=1)

        dilate_size = max(3, int(min_dim * 0.006))
        if dilate_size % 2 == 0:
            dilate_size += 1
        dilate_kernel = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE,
            (dilate_size, dilate_size),
        )
        mask = cv2.dilate(mask, dilate_kernel, iterations=1)

        num_labels, _labels, stats, _centroids = cv2.connectedComponentsWithStats(
            mask,
            connectivity=8,
        )

        total_foreground = int(np.count_nonzero(mask))
        min_area = max(140, int(total_foreground * 0.08))
        min_height = max(20, int(h * 0.20))

        components: list[ForegroundComponent] = []
        for label in range(1, num_labels):
            x, y, width, height, area = stats[label]
            if area < min_area or height < min_height:
                continue
            components.append(
                ForegroundComponent(
                    x=int(x),
                    y=int(y),
                    width=int(width),
                    height=int(height),
                    area=int(area),
                )
            )

        components.sort(key=lambda item: item.area, reverse=True)
        return components

    def validate_single_character(self, image: Image.Image) -> None:
        components = self.detect_major_foreground_components(image)
        if len(components) > 1:
            raise ValueError(
                "Multiple characters detected. Please upload one isolated character image."
            )


character_validator = CharacterImageValidator()
