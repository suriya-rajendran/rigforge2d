"""Approximate visual config generator for Phase 1.

The generator first tries lightweight pose understanding with MediaPipe Pose.
If pose detection is unavailable or low quality, it falls back to deterministic
foreground bounding-box proportions. All output is meant to be inspected and
manually corrected from debug previews.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, Mapping, Optional

import numpy as np
from PIL import Image, ImageDraw

from engine.core.models import ALL_DIRECTIONS, EngineError, SIDE_DIRECTIONS
from engine.image.io import load_rgba


FRONT_LIKE_DIRECTIONS = {"front", "back"}
SIDE_LIKE_DIRECTIONS = set(SIDE_DIRECTIONS)
RULES_PATH = Path(__file__).resolve().parents[1] / "config_learning" / "region_rules.json"
MAX_LEARNED_RATIO_DELTA = 0.15

POSE_BONES = [
    ("head", "neck"),
    ("neck", "leftShoulder"),
    ("neck", "rightShoulder"),
    ("leftShoulder", "leftElbow"),
    ("leftElbow", "leftWrist"),
    ("rightShoulder", "rightElbow"),
    ("rightElbow", "rightWrist"),
    ("leftShoulder", "leftHip"),
    ("rightShoulder", "rightHip"),
    ("leftHip", "rightHip"),
    ("leftHip", "leftKnee"),
    ("leftKnee", "leftAnkle"),
    ("rightHip", "rightKnee"),
    ("rightKnee", "rightAnkle"),
]


@dataclass(frozen=True)
class Bounds:
    min_x: int
    min_y: int
    max_x: int
    max_y: int

    @property
    def width(self) -> int:
        return self.max_x - self.min_x + 1

    @property
    def height(self) -> int:
        return self.max_y - self.min_y + 1


@dataclass(frozen=True)
class PoseEstimate:
    joints: Dict[str, tuple[float, float]]
    confidence: float


@dataclass(frozen=True)
class DirectionAnalysis:
    bounds: Bounds
    pose: Optional[PoseEstimate]
    confidence: float
    source: str


class ConfigGenerator:
    """Creates an approximate config from available direction images."""

    def generate(
        self,
        input_dir: Path,
        output_path: Path,
        *,
        debug: bool = False,
        auto_fix: bool = False,
        force: bool = False,
        output_root: Path = Path("output"),
    ) -> Dict[str, object]:
        input_dir = input_dir.resolve()
        output_path = output_path.resolve()
        if output_path.exists() and not force:
            raise EngineError(f"Config already exists: {output_path}. Use --force to overwrite.")

        views_dir = input_dir / "views"
        if not views_dir.exists() or not views_dir.is_dir():
            raise EngineError(f"Missing views folder: {views_dir}")

        available = {
            direction: views_dir / f"{direction}.png"
            for direction in ALL_DIRECTIONS
            if (views_dir / f"{direction}.png").exists()
        }
        if not available:
            raise EngineError(f"No usable direction images found in: {views_dir}")

        part_regions: Dict[str, Dict[str, Dict[str, int]]] = {}
        confidence: Dict[str, float] = {}
        analyses: Dict[str, DirectionAnalysis] = {}
        images: Dict[str, Image.Image] = {}
        for direction, path in available.items():
            image = load_rgba(path)
            images[direction] = image
            analysis = self._analyze_direction(direction, image)
            analyses[direction] = analysis
            confidence[direction] = round(analysis.confidence, 3)
            part_regions[direction] = self._regions_for_direction(direction, analysis, image.size)

        generated_regions = json.loads(json.dumps(part_regions))
        self._apply_learned_rules("human", part_regions, images)
        if auto_fix:
            part_regions = {
                direction: self._auto_fix_regions(images[direction], regions)
                for direction, regions in part_regions.items()
            }
        corrections = self._load_corrections(input_dir)
        if corrections:
            before_corrections = json.loads(json.dumps(part_regions))
            self._apply_manual_region_corrections(part_regions, images, corrections)
            self._learn_from_corrections("human", before_corrections, part_regions, images, corrections)

        quality, validation_items = self._validate_regions(images, part_regions)

        view_mode = self._preferred_view_mode(available)
        payload: Dict[str, object] = {
            "characterId": input_dir.name,
            "skeletonType": "human",
            "viewMode": view_mode,
            "output": {
                "frameWidth": 512,
                "frameHeight": 512,
                "fps": 12,
                "scale": 1,
                "gifPreview": True,
            },
            "partRegions": part_regions,
            "confidence": confidence,
            "quality": quality,
            "manualCorrections": {},
        }
        output_path.parent.mkdir(parents=True, exist_ok=True)
        self._write_backup(input_dir / "config.generated.backup.json", payload, generated_regions, confidence)
        output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        if auto_fix or corrections:
            self._write_backup(input_dir / "config.corrected.backup.json", payload, part_regions, confidence)

        if debug or auto_fix:
            debug_dir = output_root / input_dir.name / "debug"
            for direction, image in images.items():
                self._write_regions_debug(image, part_regions[direction], debug_dir / f"{direction}_regions.png")
                self._write_skeleton_debug(image, analyses[direction], debug_dir / f"{direction}_skeleton.png")
                self._write_extracted_parts(image, part_regions[direction], debug_dir / "extracted_parts" / direction)
            self._write_validation_report(debug_dir / "validation_report.json", validation_items)
        for direction, score in confidence.items():
            if score < 0.55:
                print(f"LOW CONFIDENCE: {direction}={score:.2f}; please check debug image and adjust config manually")
        for direction, parts in quality.items():
            for part_id, score in parts.items():
                if score < 0.6:
                    print(f"LOW QUALITY REGION: {direction}/{part_id}={score:.2f}; check debug overlay before animation.")
        return payload

    def _analyze_direction(self, direction: str, image: Image.Image) -> DirectionAnalysis:
        bounds = self._detect_bounds(image)
        pose = self._estimate_pose(image)
        if pose is None:
            return DirectionAnalysis(bounds, None, 0.35, "bbox")
        bbox_score = self._pose_bbox_score(pose, bounds)
        confidence = max(0.05, min(1.0, (pose.confidence * 0.72) + (bbox_score * 0.28)))
        if confidence < 0.42:
            return DirectionAnalysis(bounds, pose, confidence, "bbox")
        return DirectionAnalysis(bounds, pose, confidence, "mediapipe")

    def _detect_bounds(self, image: Image.Image) -> Bounds:
        rgba = np.array(image.convert("RGBA"))
        rgb = rgba[:, :, :3]
        alpha = rgba[:, :, 3]
        near_white = np.all(rgb >= 245, axis=2)
        foreground = (alpha > 10) & ~near_white
        ys, xs = np.where(foreground)
        if len(xs) == 0:
            raise EngineError("Could not detect character bounding box; image appears empty or all white")
        return Bounds(int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))

    def _estimate_pose(self, image: Image.Image) -> Optional[PoseEstimate]:
        try:
            import mediapipe as mp
        except Exception:
            return None

        rgba = image.convert("RGBA")
        rgb = np.array(rgba.convert("RGB"))
        alpha = np.array(rgba.getchannel("A"))
        white = np.all(rgb >= 245, axis=2)
        # MediaPipe prefers a normal RGB subject. Replace transparent/white
        # background with flat white instead of feeding alpha artifacts.
        rgb[(alpha <= 10) | white] = (255, 255, 255)
        height, width = rgb.shape[:2]

        try:
            pose_module = mp.solutions.pose
            with pose_module.Pose(static_image_mode=True, model_complexity=1, enable_segmentation=False) as pose:
                result = pose.process(rgb)
        except Exception:
            return None
        if not result.pose_landmarks:
            return None

        landmarks = result.pose_landmarks.landmark

        def point(index: int) -> tuple[float, float, float]:
            lm = landmarks[index]
            return lm.x * width, lm.y * height, float(getattr(lm, "visibility", 0.0))

        def average(name: str, indexes: Iterable[int]) -> tuple[float, float] | None:
            samples = [point(index) for index in indexes]
            visible = [sample for sample in samples if sample[2] >= 0.25]
            if not visible:
                return None
            total = sum(sample[2] for sample in visible)
            return (
                sum(sample[0] * sample[2] for sample in visible) / total,
                sum(sample[1] * sample[2] for sample in visible) / total,
            )

        raw: Dict[str, tuple[float, float] | None] = {
            "head": average("head", [0, 2, 5, 7, 8]),
            "leftShoulder": average("leftShoulder", [11]),
            "rightShoulder": average("rightShoulder", [12]),
            "leftElbow": average("leftElbow", [13]),
            "rightElbow": average("rightElbow", [14]),
            "leftWrist": average("leftWrist", [15]),
            "rightWrist": average("rightWrist", [16]),
            "leftHip": average("leftHip", [23]),
            "rightHip": average("rightHip", [24]),
            "leftKnee": average("leftKnee", [25]),
            "rightKnee": average("rightKnee", [26]),
            "leftAnkle": average("leftAnkle", [27]),
            "rightAnkle": average("rightAnkle", [28]),
            "leftFoot": average("leftFoot", [31]),
            "rightFoot": average("rightFoot", [32]),
        }
        if raw["leftShoulder"] and raw["rightShoulder"]:
            raw["neck"] = self._midpoint(raw["leftShoulder"], raw["rightShoulder"])
        else:
            raw["neck"] = None
        if raw["leftHip"] and raw["rightHip"]:
            raw["pelvis"] = self._midpoint(raw["leftHip"], raw["rightHip"])
        else:
            raw["pelvis"] = None
        if raw["neck"] and raw["pelvis"]:
            raw["chest"] = (raw["neck"][0] * 0.65 + raw["pelvis"][0] * 0.35, raw["neck"][1] * 0.65 + raw["pelvis"][1] * 0.35)
        else:
            raw["chest"] = None

        joints = {name: value for name, value in raw.items() if value is not None}
        required = [
            "head", "neck", "leftShoulder", "rightShoulder", "leftHip", "rightHip",
            "leftKnee", "rightKnee", "leftAnkle", "rightAnkle",
        ]
        present = sum(1 for name in required if name in joints)
        visibility_scores = [point(index)[2] for index in [0, 11, 12, 23, 24, 25, 26, 27, 28]]
        confidence = (present / len(required)) * 0.7 + (sum(visibility_scores) / len(visibility_scores)) * 0.3
        if present < 5:
            return None
        return PoseEstimate(joints, max(0.0, min(1.0, confidence)))

    def _pose_bbox_score(self, pose: PoseEstimate, bounds: Bounds) -> float:
        if not pose.joints:
            return 0.0
        inside = 0
        for x, y in pose.joints.values():
            if bounds.min_x - 30 <= x <= bounds.max_x + 30 and bounds.min_y - 30 <= y <= bounds.max_y + 30:
                inside += 1
        return inside / len(pose.joints)

    def _front_regions_from_pose(
        self,
        pose: PoseEstimate,
        bounds: Bounds,
        image_size: tuple[int, int],
    ) -> Dict[str, Dict[str, int]]:
        joints = pose.joints
        fallback = self._front_regions(bounds, image_size)
        return {
            "head": self._around_points(joints, ["head"], image_size, 50, fallback["head"]),
            "torso": self._around_points(joints, ["leftShoulder", "rightShoulder", "leftHip", "rightHip"], image_size, 25, fallback["torso"]),
            "leftUpperArm": self._around_points(joints, ["leftShoulder", "leftElbow"], image_size, 25, fallback["leftUpperArm"]),
            "leftLowerArm": self._around_points(joints, ["leftElbow", "leftWrist"], image_size, 25, fallback["leftLowerArm"]),
            "leftHand": self._around_points(joints, ["leftWrist"], image_size, 25, fallback["leftHand"]),
            "rightUpperArm": self._around_points(joints, ["rightShoulder", "rightElbow"], image_size, 25, fallback["rightUpperArm"]),
            "rightLowerArm": self._around_points(joints, ["rightElbow", "rightWrist"], image_size, 25, fallback["rightLowerArm"]),
            "rightHand": self._around_points(joints, ["rightWrist"], image_size, 25, fallback["rightHand"]),
            "leftThigh": self._around_points(joints, ["leftHip", "leftKnee"], image_size, 25, fallback["leftThigh"]),
            "leftShin": self._around_points(joints, ["leftKnee", "leftAnkle"], image_size, 25, fallback["leftShin"]),
            "leftFoot": self._around_points(joints, ["leftAnkle", "leftFoot"], image_size, 30, fallback["leftFoot"]),
            "rightThigh": self._around_points(joints, ["rightHip", "rightKnee"], image_size, 25, fallback["rightThigh"]),
            "rightShin": self._around_points(joints, ["rightKnee", "rightAnkle"], image_size, 25, fallback["rightShin"]),
            "rightFoot": self._around_points(joints, ["rightAnkle", "rightFoot"], image_size, 30, fallback["rightFoot"]),
        }

    def _side_regions_from_pose(
        self,
        pose: PoseEstimate,
        bounds: Bounds,
        image_size: tuple[int, int],
    ) -> Dict[str, Dict[str, int]]:
        joints = pose.joints
        fallback = self._side_regions(bounds, image_size)
        front = self._front_side_from_pose(joints, bounds)
        back = "right" if front == "left" else "left"
        return {
            "head": self._around_points(joints, ["head"], image_size, 50, fallback["head"]),
            "torso": self._around_points(joints, ["leftShoulder", "rightShoulder", "leftHip", "rightHip"], image_size, 25, fallback["torso"]),
            "frontUpperArm": self._around_points(joints, [f"{front}Shoulder", f"{front}Elbow"], image_size, 25, fallback["frontUpperArm"]),
            "frontLowerArm": self._around_points(joints, [f"{front}Elbow", f"{front}Wrist"], image_size, 25, fallback["frontLowerArm"]),
            "frontHand": self._around_points(joints, [f"{front}Wrist"], image_size, 25, fallback["frontHand"]),
            "backUpperArm": self._around_points(joints, [f"{back}Shoulder", f"{back}Elbow"], image_size, 25, fallback["backUpperArm"]),
            "backLowerArm": self._around_points(joints, [f"{back}Elbow", f"{back}Wrist"], image_size, 25, fallback["backLowerArm"]),
            "backHand": self._around_points(joints, [f"{back}Wrist"], image_size, 25, fallback["backHand"]),
            "frontThigh": self._around_points(joints, [f"{front}Hip", f"{front}Knee"], image_size, 25, fallback["frontThigh"]),
            "frontShin": self._around_points(joints, [f"{front}Knee", f"{front}Ankle"], image_size, 25, fallback["frontShin"]),
            "frontFoot": self._around_points(joints, [f"{front}Ankle", f"{front}Foot"], image_size, 30, fallback["frontFoot"]),
            "backThigh": self._around_points(joints, [f"{back}Hip", f"{back}Knee"], image_size, 25, fallback["backThigh"]),
            "backShin": self._around_points(joints, [f"{back}Knee", f"{back}Ankle"], image_size, 25, fallback["backShin"]),
            "backFoot": self._around_points(joints, [f"{back}Ankle", f"{back}Foot"], image_size, 30, fallback["backFoot"]),
        }

    def _front_side_from_pose(self, joints: Mapping[str, tuple[float, float]], bounds: Bounds) -> str:
        left = joints.get("leftAnkle") or joints.get("leftHip")
        right = joints.get("rightAnkle") or joints.get("rightHip")
        if left is None or right is None:
            return "right"
        center_x = bounds.min_x + bounds.width / 2.0
        return "left" if abs(left[0] - center_x) > abs(right[0] - center_x) and left[0] > right[0] else "right"

    def _around_points(
        self,
        joints: Mapping[str, tuple[float, float]],
        names: Iterable[str],
        image_size: tuple[int, int],
        padding: int,
        fallback: Mapping[str, int],
    ) -> Dict[str, int]:
        points = [joints[name] for name in names if name in joints]
        if not points:
            return dict(fallback)
        width, height = image_size
        xs = [point[0] for point in points]
        ys = [point[1] for point in points]
        left = max(0, int(round(min(xs) - padding)))
        top = max(0, int(round(min(ys) - padding)))
        right = min(width, int(round(max(xs) + padding)))
        bottom = min(height, int(round(max(ys) + padding)))
        return {"x": left, "y": top, "w": max(1, right - left), "h": max(1, bottom - top)}

    def _regions_for_direction(
        self,
        direction: str,
        analysis: DirectionAnalysis,
        image_size: tuple[int, int],
    ) -> Dict[str, Dict[str, int]]:
        if analysis.pose is not None and analysis.confidence >= 0.42:
            if direction in FRONT_LIKE_DIRECTIONS:
                return self._front_regions_from_pose(analysis.pose, analysis.bounds, image_size)
            return self._side_regions_from_pose(analysis.pose, analysis.bounds, image_size)
        if direction in FRONT_LIKE_DIRECTIONS:
            return self._front_regions(analysis.bounds, image_size)
        return self._side_regions(analysis.bounds, image_size)

    def _front_regions(self, bounds: Bounds, image_size: tuple[int, int]) -> Dict[str, Dict[str, int]]:
        cx = bounds.min_x + bounds.width / 2.0
        left = bounds.min_x
        right = bounds.max_x
        width = bounds.width
        return {
            "head": self._zone(bounds, image_size, 0.00, 0.16, left + width * 0.30, left + width * 0.70, 20),
            "torso": self._zone(bounds, image_size, 0.14, 0.45, left + width * 0.30, left + width * 0.70, 20),
            "leftUpperArm": self._zone(bounds, image_size, 0.18, 0.36, left, left + width * 0.35, 25),
            "leftLowerArm": self._zone(bounds, image_size, 0.34, 0.55, left, left + width * 0.35, 25),
            "leftHand": self._zone(bounds, image_size, 0.50, 0.62, left, left + width * 0.30, 25),
            "rightUpperArm": self._zone(bounds, image_size, 0.18, 0.36, right - width * 0.35, right, 25),
            "rightLowerArm": self._zone(bounds, image_size, 0.34, 0.55, right - width * 0.35, right, 25),
            "rightHand": self._zone(bounds, image_size, 0.50, 0.62, right - width * 0.30, right, 25),
            "leftThigh": self._zone(bounds, image_size, 0.43, 0.66, cx - width * 0.28, cx - width * 0.02, 25),
            "leftShin": self._zone(bounds, image_size, 0.62, 0.86, cx - width * 0.28, cx - width * 0.02, 25),
            "leftFoot": self._zone(bounds, image_size, 0.84, 1.00, cx - width * 0.35, cx, 30),
            "rightThigh": self._zone(bounds, image_size, 0.43, 0.66, cx + width * 0.02, cx + width * 0.28, 25),
            "rightShin": self._zone(bounds, image_size, 0.62, 0.86, cx + width * 0.02, cx + width * 0.28, 25),
            "rightFoot": self._zone(bounds, image_size, 0.84, 1.00, cx, cx + width * 0.35, 30),
        }

    def _side_regions(self, bounds: Bounds, image_size: tuple[int, int]) -> Dict[str, Dict[str, int]]:
        left = bounds.min_x
        right = bounds.max_x
        width = bounds.width
        center = left + width / 2.0
        return {
            "head": self._zone(bounds, image_size, 0.00, 0.16, center - width * 0.22, right, 20),
            "torso": self._zone(bounds, image_size, 0.15, 0.45, center - width * 0.20, center + width * 0.22, 20),
            "frontUpperArm": self._zone(bounds, image_size, 0.18, 0.38, center + width * 0.03, right, 25),
            "frontLowerArm": self._zone(bounds, image_size, 0.34, 0.60, center + width * 0.05, right, 25),
            "frontHand": self._zone(bounds, image_size, 0.50, 0.64, center + width * 0.12, right, 25),
            "backUpperArm": self._zone(bounds, image_size, 0.18, 0.38, left, center - width * 0.03, 25),
            "backLowerArm": self._zone(bounds, image_size, 0.34, 0.60, left, center - width * 0.05, 25),
            "backHand": self._zone(bounds, image_size, 0.50, 0.64, left, center - width * 0.12, 25),
            "frontThigh": self._zone(bounds, image_size, 0.43, 0.66, center, right, 25),
            "frontShin": self._zone(bounds, image_size, 0.62, 0.86, center, right, 25),
            "frontFoot": self._zone(bounds, image_size, 0.84, 1.00, center, right, 30),
            "backThigh": self._zone(bounds, image_size, 0.43, 0.66, left, center, 25),
            "backShin": self._zone(bounds, image_size, 0.62, 0.86, left, center, 25),
            "backFoot": self._zone(bounds, image_size, 0.84, 1.00, left, center, 30),
        }

    def _zone(
        self,
        bounds: Bounds,
        image_size: tuple[int, int],
        y0: float,
        y1: float,
        x0: float,
        x1: float,
        padding: int,
    ) -> Dict[str, int]:
        width, height = image_size
        left = max(0, int(round(x0 - padding)))
        top = max(0, int(round(bounds.min_y + bounds.height * y0 - padding)))
        right = min(width, int(round(x1 + padding)))
        bottom = min(height, int(round(bounds.min_y + bounds.height * y1 + padding)))
        return {"x": left, "y": top, "w": max(1, right - left), "h": max(1, bottom - top)}

    def _load_corrections(self, input_dir: Path) -> Dict[str, Dict[str, Dict[str, int]]]:
        corrections_path = input_dir / "corrections.json"
        if not corrections_path.exists():
            return {}
        try:
            payload = json.loads(corrections_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise EngineError(f"Invalid corrections.json: {exc}") from exc
        if not isinstance(payload, dict):
            raise EngineError("Invalid corrections.json: expected object at root")
        return payload

    def _apply_learned_rules(
        self,
        skeleton_type: str,
        regions_by_direction: Dict[str, Dict[str, Dict[str, int]]],
        images: Mapping[str, Image.Image],
    ) -> None:
        rules = self._read_rules().get(skeleton_type, {})
        if not isinstance(rules, dict):
            return
        for direction, regions in regions_by_direction.items():
            direction_rules = rules.get(direction, {})
            if not isinstance(direction_rules, dict):
                continue
            width, height = images[direction].size
            for part_id, region in regions.items():
                part_rules = direction_rules.get(part_id, {})
                if not isinstance(part_rules, dict):
                    continue
                region["x"] += int(round(self._clamp_ratio(part_rules.get("xRatioDelta", 0.0)) * width))
                region["y"] += int(round(self._clamp_ratio(part_rules.get("yRatioDelta", 0.0)) * height))
                region["w"] += int(round(self._clamp_ratio(part_rules.get("wRatioDelta", 0.0)) * width))
                region["h"] += int(round(self._clamp_ratio(part_rules.get("hRatioDelta", 0.0)) * height))
                self._clamp_region(region, images[direction].size)

    def _auto_fix_regions(
        self,
        image: Image.Image,
        regions: Mapping[str, Mapping[str, int]],
    ) -> Dict[str, Dict[str, int]]:
        fixed: Dict[str, Dict[str, int]] = {}
        for part_id, region in regions.items():
            clamped = {key: int(region[key]) for key in ("x", "y", "w", "h")}
            self._clamp_region(clamped, image.size)
            crop_bounds = self._foreground_bounds_in_region(image, clamped)
            if crop_bounds is None:
                fixed[part_id] = clamped
                continue
            padding = self._padding_for_part(part_id)
            x0, y0, x1, y1 = crop_bounds
            candidate = {
                "x": x0 - padding,
                "y": y0 - padding,
                "w": (x1 - x0 + 1) + padding * 2,
                "h": (y1 - y0 + 1) + padding * 2,
            }
            self._clamp_region(candidate, image.size)
            fixed[part_id] = candidate
        self._fix_hand_regions(image, fixed)
        return fixed

    def _fix_hand_regions(self, image: Image.Image, regions: Dict[str, Dict[str, int]]) -> None:
        character_bounds = self._detect_bounds(image)
        for hand_id, lower_arm_id in self._hand_lower_arm_pairs(regions):
            hand = regions[hand_id]
            lower_arm = regions[lower_arm_id]
            hand_area = max(1, hand["w"] * hand["h"])
            overlap_ratio = self._intersection_area(hand, lower_arm) / hand_area
            if overlap_ratio <= 0.45:
                continue

            old_h = hand["h"]
            candidate = dict(hand)
            candidate["h"] = max(1, int(round(old_h * 0.75)))
            candidate["y"] = int(round(hand["y"] + old_h * 0.25))
            self._clamp_region_to_bounds(candidate, character_bounds, image.size)

            foreground = self._foreground_bounds_in_region(image, candidate)
            if foreground is not None:
                x0, y0, x1, y1 = foreground
                padding = 12
                candidate = {
                    "x": x0 - padding,
                    "y": y0 - padding,
                    "w": (x1 - x0 + 1) + padding * 2,
                    "h": (y1 - y0 + 1) + padding * 2,
                }
                self._clamp_region_to_bounds(candidate, character_bounds, image.size)

            if self._intersection_area(candidate, lower_arm) / max(1, candidate["w"] * candidate["h"]) > 0.68:
                candidate["h"] = max(1, int(round(candidate["h"] * 0.75)))
                candidate["y"] = int(round(lower_arm["y"] + lower_arm["h"] - candidate["h"] * 0.28))
                self._clamp_region_to_bounds(candidate, character_bounds, image.size)
            regions[hand_id] = candidate

    def _hand_lower_arm_pairs(
        self,
        regions: Mapping[str, Mapping[str, int]],
    ) -> list[tuple[str, str]]:
        pairs = []
        for hand_id, lower_arm_id in (
            ("frontHand", "frontLowerArm"),
            ("backHand", "backLowerArm"),
            ("leftHand", "leftLowerArm"),
            ("rightHand", "rightLowerArm"),
        ):
            if hand_id in regions and lower_arm_id in regions:
                pairs.append((hand_id, lower_arm_id))
        return pairs

    def _apply_manual_region_corrections(
        self,
        regions_by_direction: Dict[str, Dict[str, Dict[str, int]]],
        images: Mapping[str, Image.Image],
        corrections: Mapping[str, Mapping[str, Mapping[str, int]]],
    ) -> None:
        for direction, parts in corrections.items():
            if direction not in regions_by_direction:
                continue
            if not isinstance(parts, Mapping):
                continue
            for part_id, deltas in parts.items():
                if part_id not in regions_by_direction[direction] or not isinstance(deltas, Mapping):
                    continue
                region = regions_by_direction[direction][part_id]
                for key in ("x", "y", "w", "h"):
                    region[key] = int(region[key] + int(deltas.get(key, 0)))
                self._clamp_region(region, images[direction].size)

    def _learn_from_corrections(
        self,
        skeleton_type: str,
        before: Mapping[str, Mapping[str, Mapping[str, int]]],
        after: Mapping[str, Mapping[str, Mapping[str, int]]],
        images: Mapping[str, Image.Image],
        corrections: Mapping[str, Mapping[str, Mapping[str, int]]],
    ) -> None:
        rules = self._read_rules()
        skeleton_rules = rules.setdefault(skeleton_type, {})
        for direction, parts in corrections.items():
            if direction not in before or direction not in after or direction not in images:
                continue
            width, height = images[direction].size
            direction_rules = skeleton_rules.setdefault(direction, {})
            for part_id in parts.keys():
                if part_id not in before[direction] or part_id not in after[direction]:
                    continue
                old = before[direction][part_id]
                new = after[direction][part_id]
                learned = {
                    "xRatioDelta": self._clamp_ratio((new["x"] - old["x"]) / width),
                    "yRatioDelta": self._clamp_ratio((new["y"] - old["y"]) / height),
                    "wRatioDelta": self._clamp_ratio((new["w"] - old["w"]) / width),
                    "hRatioDelta": self._clamp_ratio((new["h"] - old["h"]) / height),
                }
                previous = direction_rules.get(part_id)
                if isinstance(previous, dict):
                    learned = {
                        key: round(self._clamp_ratio((float(previous.get(key, 0.0)) + value) / 2.0), 4)
                        for key, value in learned.items()
                    }
                direction_rules[part_id] = {key: round(value, 4) for key, value in learned.items()}
        RULES_PATH.parent.mkdir(parents=True, exist_ok=True)
        RULES_PATH.write_text(json.dumps(rules, indent=2), encoding="utf-8")

    def _validate_regions(
        self,
        images: Mapping[str, Image.Image],
        regions_by_direction: Mapping[str, Mapping[str, Mapping[str, int]]],
    ) -> tuple[Dict[str, Dict[str, float]], list[Dict[str, object]]]:
        quality: Dict[str, Dict[str, float]] = {}
        items: list[Dict[str, object]] = []
        for direction, regions in regions_by_direction.items():
            image = images[direction]
            image_area = image.size[0] * image.size[1]
            quality[direction] = {}
            foreground_cache = {
                part_id: self._foreground_area_in_region(image, region)
                for part_id, region in regions.items()
            }
            for part_id, region in regions.items():
                area = int(region["w"]) * int(region["h"])
                fg_area = foreground_cache[part_id]
                fill_ratio = fg_area / area if area > 0 else 0.0
                issue = ""
                suggested = ""
                status = "ok"
                if area <= 0:
                    status, issue, suggested = "error", "empty_crop", "check x/y/w/h values"
                elif fg_area == 0:
                    status, issue, suggested = "error", "empty_crop", "move box onto visible character pixels"
                elif fill_ratio < 0.08:
                    status, issue, suggested = "warning", "mostly_background", "trim to non-white pixels or reduce padding"
                elif area > image_area * 0.22:
                    status, issue, suggested = "warning", "box_too_large", "reduce width by 20% and center on non-white pixels"
                elif area < image_area * 0.0008:
                    status, issue, suggested = "warning", "box_too_small", "expand crop around the body part"
                overlap_issue = self._overlaps_too_much(part_id, region, regions)
                if status == "ok" and overlap_issue:
                    status, issue, suggested = "warning", "overlaps_too_much", "separate this region from neighboring part boxes"
                score = self._quality_score(status, fill_ratio, area / image_area if image_area else 0.0)
                quality[direction][part_id] = round(score, 3)
                items.append(
                    {
                        "direction": direction,
                        "part": part_id,
                        "status": status,
                        "issue": issue or None,
                        "suggestedFix": suggested or None,
                        "score": round(score, 3),
                    }
                )
        return quality, items

    def _overlaps_too_much(
        self,
        part_id: str,
        region: Mapping[str, int],
        regions: Mapping[str, Mapping[str, int]],
    ) -> bool:
        area = int(region["w"]) * int(region["h"])
        if area <= 0:
            return False
        hand_pair = self._paired_lower_arm_for_hand(part_id)
        if hand_pair is not None:
            for other_id, other in regions.items():
                if other_id == part_id:
                    continue
                overlap = self._intersection_area(region, other)
                if other_id == hand_pair and overlap / area > 0.68:
                    return True
                if "Hand" in other_id and overlap / area > 0.82:
                    return True
            return False
        for other_id, other in regions.items():
            if other_id == part_id:
                continue
            overlap = self._intersection_area(region, other)
            if overlap / area > 0.82:
                return True
        return False

    def _paired_lower_arm_for_hand(self, part_id: str) -> str | None:
        return {
            "frontHand": "frontLowerArm",
            "backHand": "backLowerArm",
            "leftHand": "leftLowerArm",
            "rightHand": "rightLowerArm",
        }.get(part_id)

    def _quality_score(self, status: str, fill_ratio: float, area_ratio: float) -> float:
        if status == "error":
            return 0.0
        fill_score = min(1.0, fill_ratio / 0.35)
        size_penalty = 0.0
        if area_ratio > 0.22:
            size_penalty = min(0.4, (area_ratio - 0.22) * 1.5)
        score = 0.35 + fill_score * 0.65 - size_penalty
        if status == "warning":
            score = min(score, 0.59)
        return max(0.0, min(1.0, score))

    def _foreground_bounds_in_region(
        self,
        image: Image.Image,
        region: Mapping[str, int],
    ) -> tuple[int, int, int, int] | None:
        crop = image.crop((region["x"], region["y"], region["x"] + region["w"], region["y"] + region["h"]))
        mask = self._foreground_mask(crop)
        ys, xs = np.where(mask)
        if len(xs) == 0:
            return None
        return (
            int(region["x"] + xs.min()),
            int(region["y"] + ys.min()),
            int(region["x"] + xs.max()),
            int(region["y"] + ys.max()),
        )

    def _foreground_area_in_region(self, image: Image.Image, region: Mapping[str, int]) -> int:
        crop = image.crop((region["x"], region["y"], region["x"] + region["w"], region["y"] + region["h"]))
        return int(np.count_nonzero(self._foreground_mask(crop)))

    def _foreground_mask(self, image: Image.Image) -> np.ndarray:
        rgba = np.array(image.convert("RGBA"))
        rgb = rgba[:, :, :3]
        alpha = rgba[:, :, 3]
        near_white = np.all(rgb >= 245, axis=2)
        return (alpha > 10) & ~near_white

    def _intersection_area(self, first: Mapping[str, int], second: Mapping[str, int]) -> int:
        left = max(int(first["x"]), int(second["x"]))
        top = max(int(first["y"]), int(second["y"]))
        right = min(int(first["x"] + first["w"]), int(second["x"] + second["w"]))
        bottom = min(int(first["y"] + first["h"]), int(second["y"] + second["h"]))
        if right <= left or bottom <= top:
            return 0
        return (right - left) * (bottom - top)

    def _clamp_region(self, region: Dict[str, int], image_size: tuple[int, int]) -> None:
        width, height = image_size
        region["w"] = max(1, int(region["w"]))
        region["h"] = max(1, int(region["h"]))
        region["x"] = max(0, min(int(region["x"]), width - 1))
        region["y"] = max(0, min(int(region["y"]), height - 1))
        region["w"] = max(1, min(region["w"], width - region["x"]))
        region["h"] = max(1, min(region["h"], height - region["y"]))

    def _clamp_region_to_bounds(
        self,
        region: Dict[str, int],
        bounds: Bounds,
        image_size: tuple[int, int],
    ) -> None:
        self._clamp_region(region, image_size)
        max_x = min(image_size[0], bounds.max_x + 1)
        max_y = min(image_size[1], bounds.max_y + 1)
        min_x = max(0, bounds.min_x)
        min_y = max(0, bounds.min_y)
        region["x"] = max(min_x, min(region["x"], max_x - 1))
        region["y"] = max(min_y, min(region["y"], max_y - 1))
        region["w"] = max(1, min(region["w"], max_x - region["x"]))
        region["h"] = max(1, min(region["h"], max_y - region["y"]))

    def _padding_for_part(self, part_id: str) -> int:
        lowered = part_id.lower()
        if "foot" in lowered:
            return 30
        if "head" in lowered or "torso" in lowered:
            return 20
        return 25

    def _read_rules(self) -> Dict[str, object]:
        if not RULES_PATH.exists():
            return {}
        try:
            payload = json.loads(RULES_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
        return payload if isinstance(payload, dict) else {}

    def _clamp_ratio(self, value: object) -> float:
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            return 0.0
        return max(-MAX_LEARNED_RATIO_DELTA, min(MAX_LEARNED_RATIO_DELTA, numeric))

    def _write_backup(
        self,
        output_path: Path,
        payload: Mapping[str, object],
        regions: Mapping[str, Mapping[str, Mapping[str, int]]],
        confidence: Mapping[str, float],
    ) -> None:
        backup = dict(payload)
        backup["partRegions"] = regions
        backup["confidence"] = confidence
        output_path.write_text(json.dumps(backup, indent=2), encoding="utf-8")

    def _write_validation_report(self, output_path: Path, items: list[Mapping[str, object]]) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps({"items": items}, indent=2), encoding="utf-8")

    def _write_extracted_parts(
        self,
        image: Image.Image,
        regions: Mapping[str, Mapping[str, int]],
        output_dir: Path,
    ) -> None:
        output_dir.mkdir(parents=True, exist_ok=True)
        for part_id, region in regions.items():
            crop = image.crop((region["x"], region["y"], region["x"] + region["w"], region["y"] + region["h"]))
            crop.save(output_dir / f"{part_id}.png")

    def _write_regions_debug(self, image: Image.Image, regions: Mapping[str, Mapping[str, int]], output_path: Path) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        preview = image.convert("RGBA").copy()
        draw = ImageDraw.Draw(preview)
        colors = [
            (239, 68, 68, 255),
            (37, 99, 235, 255),
            (22, 163, 74, 255),
            (217, 119, 6, 255),
            (147, 51, 234, 255),
            (8, 145, 178, 255),
        ]
        for index, (part_id, region) in enumerate(regions.items()):
            color = colors[index % len(colors)]
            x, y, w, h = int(region["x"]), int(region["y"]), int(region["w"]), int(region["h"])
            draw.rectangle((x, y, x + w, y + h), outline=color, width=3)
            label = self._label(part_id)
            text_box = draw.textbbox((x, y), label)
            draw.rectangle((x, y, text_box[2] + 6, text_box[3] + 4), fill=(0, 0, 0, 180))
            draw.text((x + 3, y + 2), label, fill=(255, 255, 255, 255))
        preview.save(output_path)

    def _write_skeleton_debug(self, image: Image.Image, analysis: DirectionAnalysis, output_path: Path) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        preview = image.convert("RGBA").copy()
        draw = ImageDraw.Draw(preview)
        bounds = analysis.bounds
        draw.rectangle(
            (bounds.min_x, bounds.min_y, bounds.max_x, bounds.max_y),
            outline=(250, 204, 21, 255),
            width=3,
        )
        label = f"{analysis.source.upper()} CONF {analysis.confidence:.2f}"
        draw.rectangle((6, 6, 220, 28), fill=(0, 0, 0, 180))
        draw.text((10, 10), label, fill=(255, 255, 255, 255))

        if analysis.pose is None:
            preview.save(output_path)
            return

        joints = analysis.pose.joints
        for start, end in POSE_BONES:
            if start not in joints or end not in joints:
                continue
            draw.line((joints[start], joints[end]), fill=(37, 99, 235, 255), width=4)
        for name, (x, y) in joints.items():
            radius = 5
            draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=(239, 68, 68, 255), outline=(255, 255, 255, 255), width=2)
            draw.text((x + 7, y - 7), self._label(name), fill=(255, 255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0, 200))
        preview.save(output_path)

    def _label(self, part_id: str) -> str:
        chars = []
        for char in part_id:
            if char.isupper():
                chars.append(" ")
            chars.append(char.upper())
        return "".join(chars).strip()

    def _preferred_view_mode(self, available: Mapping[str, Path]) -> str:
        for direction in ("left", "right", "front_left", "front_right", "back_left", "back_right", "front", "back"):
            if direction in available:
                return direction
        return next(iter(available))

    def _midpoint(
        self,
        first: tuple[float, float] | None,
        second: tuple[float, float] | None,
    ) -> tuple[float, float] | None:
        if first is None or second is None:
            return None
        return ((first[0] + second[0]) / 2.0, (first[1] + second[1]) / 2.0)
