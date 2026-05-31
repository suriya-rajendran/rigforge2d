"""
Background Removal Module
Removes background from any character image
Returns clean PNG with transparent background
"""

from PIL import Image
import numpy as np
import cv2
import io
from pathlib import Path

try:
    from rembg import remove as rembg_remove
    REMBG_AVAILABLE = True
except ImportError:
    REMBG_AVAILABLE = False


class BackgroundRemover:
    """
    Removes background from character images.
    Uses rembg (AI-based) as primary method.
    Falls back to OpenCV if rembg unavailable.
    """

    def remove(self, image: Image.Image) -> Image.Image:
        """
        Main entry point.
        Input:  PIL Image (any format)
        Output: PIL Image with transparent background (RGBA)

        Priority:
          1. Solid-color background detection (corners are uniform) — fast, exact
          2. rembg AI removal
          3. OpenCV GrabCut fallback
        """
        if image.mode != "RGBA":
            image = image.convert("RGBA")

        existing_alpha = np.array(image.getchannel("A"))
        if np.any(existing_alpha < 250) and np.any(existing_alpha > 10):
            return image

        bg_color = self._detect_background_color(image)
        if bg_color is not None:
            return self._remove_solid_background(image, bg_color)

        if REMBG_AVAILABLE:
            return self._remove_with_rembg(image)
        else:
            return self._remove_with_opencv(image)

    def _detect_background_color(self, image: Image.Image):
        """
        Samples the four corners to detect a uniform solid background.
        Returns mean RGB array if corners are consistent, else None.
        """
        img_np = np.array(image.convert("RGB"))
        h, w   = img_np.shape[:2]
        s      = max(10, min(20, h // 10, w // 10))

        patches = [
            img_np[:s,  :s].reshape(-1, 3),
            img_np[:s,  -s:].reshape(-1, 3),
            img_np[-s:, :s].reshape(-1, 3),
            img_np[-s:, -s:].reshape(-1, 3),
        ]
        all_px   = np.vstack(patches).astype(np.float32)
        mean_col = all_px.mean(axis=0)
        std_col  = all_px.std(axis=0)

        # If all corners share a uniform color (low std), it's a solid background
        if std_col.max() < 25:
            return mean_col
        return None

    def _remove_solid_background(
        self,
        image: Image.Image,
        bg_color: np.ndarray,
        tolerance: float = 45,
    ) -> Image.Image:
        """
        Removes a solid background using Euclidean color distance.
        Works for any background color — green, white, grey, etc.
        Preserves every non-background pixel including dark hoods and capes.

        tolerance: max color distance (0-255 scale) to classify as background
        """
        img_np = np.array(image.convert("RGBA"), dtype=np.float32)
        rgb    = img_np[:, :, :3]

        # Per-pixel Euclidean distance from background color
        diff = rgb - bg_color
        dist = np.sqrt((diff ** 2).sum(axis=2))

        # Hard zone: clearly background
        hard_t   = tolerance * 0.6
        # Soft zone: anti-aliased edge pixels
        soft_t   = tolerance

        alpha = np.full((img_np.shape[0], img_np.shape[1]), 255, dtype=np.float32)
        alpha[dist < hard_t] = 0

        soft_mask = (dist >= hard_t) & (dist < soft_t)
        blend = (dist[soft_mask] - hard_t) / (soft_t - hard_t)   # 0=hard, 1=character
        alpha[soft_mask] = blend * 255

        result       = img_np.astype(np.uint8).copy()
        result[:, :, 3] = np.clip(alpha, 0, 255).astype(np.uint8)

        return Image.fromarray(result, "RGBA")

    def _remove_with_rembg(self, image: Image.Image) -> Image.Image:
        """
        AI-based background removal using rembg.
        Best quality — handles complex backgrounds.
        """
        # Convert PIL to bytes
        img_bytes = io.BytesIO()
        image.save(img_bytes, format="PNG")
        img_bytes = img_bytes.getvalue()

        # Remove background
        result_bytes = rembg_remove(img_bytes)

        # Convert back to PIL
        result = Image.open(io.BytesIO(result_bytes)).convert("RGBA")
        return result

    def _remove_with_opencv(self, image: Image.Image) -> Image.Image:
        """
        OpenCV GrabCut fallback.
        Works without rembg but lower quality.
        """
        # Convert PIL to numpy array
        img_np = np.array(image.convert("RGB"))
        img_bgr = cv2.cvtColor(img_np, cv2.COLOR_RGB2BGR)

        h, w = img_bgr.shape[:2]

        # GrabCut mask
        mask = np.zeros((h, w), np.uint8)
        bg_model = np.zeros((1, 65), np.float64)
        fg_model = np.zeros((1, 65), np.float64)

        # Rectangle — assume character is in center 80% of image
        margin_x = int(w * 0.1)
        margin_y = int(h * 0.05)
        rect = (margin_x, margin_y, w - margin_x * 2, h - margin_y * 2)

        cv2.grabCut(img_bgr, mask, rect, bg_model, fg_model, 5, cv2.GC_INIT_WITH_RECT)

        # Create final mask
        final_mask = np.where((mask == 2) | (mask == 0), 0, 1).astype("uint8")

        # Apply mask
        result_rgb = img_np * final_mask[:, :, np.newaxis]

        # Create RGBA image
        result_rgba = np.zeros((h, w, 4), dtype=np.uint8)
        result_rgba[:, :, :3] = result_rgb
        result_rgba[:, :, 3] = final_mask * 255

        return Image.fromarray(result_rgba, "RGBA")

    def clean_edges(self, image: Image.Image, blur_radius: int = 1) -> Image.Image:
        """
        Cleans rough edges after background removal.
        Applies slight alpha blur to smooth jagged edges.
        """
        if image.mode != "RGBA":
            return image

        img_np = np.array(image)
        alpha = img_np[:, :, 3]

        # Slight blur on alpha channel only
        alpha_smooth = cv2.GaussianBlur(alpha, (2 * blur_radius + 1, 2 * blur_radius + 1), 0)
        img_np[:, :, 3] = alpha_smooth

        return Image.fromarray(img_np, "RGBA")

    def remove_detached_foreground(
        self,
        image: Image.Image,
        min_area: int = 80,
        bbox_expand_ratio: float = 0.18,
    ) -> Image.Image:
        """
        Drops small foreground blobs that are not part of the character.
        Keeps the largest component plus nearby/meaningful components so hands
        and clothing details survive, while isolated red dots or upload marks do not.
        """
        if image.mode != "RGBA":
            image = image.convert("RGBA")

        img_np = np.array(image)
        alpha = img_np[:, :, 3]
        mask = (alpha > 18).astype("uint8")
        count, labels, stats, centroids = cv2.connectedComponentsWithStats(mask, 8)
        if count <= 2:
            return image

        largest = max(range(1, count), key=lambda index: stats[index, cv2.CC_STAT_AREA])
        lx, ly, lw, lh, largest_area = [int(value) for value in stats[largest]]
        expand_x = max(10, int(lw * bbox_expand_ratio))
        expand_y = max(10, int(lh * bbox_expand_ratio))
        keep_left = max(0, lx - expand_x)
        keep_top = max(0, ly - expand_y)
        keep_right = min(mask.shape[1], lx + lw + expand_x)
        keep_bottom = min(mask.shape[0], ly + lh + expand_y)
        meaningful_area = max(min_area, int(largest_area * 0.012))

        keep = np.zeros_like(mask, dtype=bool)
        for index in range(1, count):
            area = int(stats[index, cv2.CC_STAT_AREA])
            cx, cy = centroids[index]
            centroid_near_character = (
                keep_left <= cx <= keep_right
                and keep_top <= cy <= keep_bottom
            )
            if index == largest or area >= meaningful_area or centroid_near_character:
                keep[labels == index] = True

        removed = ~keep
        alpha[removed] = 0
        img_np[:, :, 3] = alpha
        img_np[alpha == 0, :3] = 0
        return Image.fromarray(img_np, "RGBA")

    def autocrop(self, image: Image.Image, padding: int = 20) -> Image.Image:
        """
        Crops image to character bounding box with padding.
        Removes empty transparent space around character.
        """
        if image.mode != "RGBA":
            return image

        img_np = np.array(image)
        alpha = img_np[:, :, 3]

        # Find non-transparent rows and cols
        rows = np.any(alpha > 10, axis=1)
        cols = np.any(alpha > 10, axis=0)

        if not rows.any() or not cols.any():
            return image

        rmin, rmax = np.where(rows)[0][[0, -1]]
        cmin, cmax = np.where(cols)[0][[0, -1]]

        h, w = img_np.shape[:2]

        # Add padding
        rmin = max(0, rmin - padding)
        rmax = min(h, rmax + padding)
        cmin = max(0, cmin - padding)
        cmax = min(w, cmax + padding)

        cropped = img_np[rmin:rmax, cmin:cmax]
        return Image.fromarray(cropped, "RGBA")

    def save(self, image: Image.Image, output_path: Path) -> Path:
        """Saves the processed image as PNG."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        image.save(str(output_path), "PNG")
        return output_path


# Module-level instance
background_remover = BackgroundRemover()
