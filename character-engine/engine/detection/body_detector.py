"""
Body Detection Module
Detects skeleton landmarks on character image.
Supports MediaPipe 0.10.x (solutions API) and 0.10.14+ (tasks API).
Falls back to 8-head proportion estimation if detection is unavailable.
"""

from PIL import Image
import numpy as np
import cv2
from dataclasses import dataclass
from typing import Optional

import mediapipe as mp

# Detect which MediaPipe API is available
_MP_SOLUTIONS_AVAILABLE = hasattr(mp, "solutions")
_MP_TASKS_AVAILABLE     = hasattr(mp, "tasks")


@dataclass
class BodyLandmarks:
    """
    Stores detected body landmark positions.
    All positions in pixel coordinates.
    """
    image_width:  int
    image_height: int

    # Head
    nose:         Optional[tuple] = None
    left_eye:     Optional[tuple] = None
    right_eye:    Optional[tuple] = None
    left_ear:     Optional[tuple] = None
    right_ear:    Optional[tuple] = None

    # Shoulders
    left_shoulder:  Optional[tuple] = None
    right_shoulder: Optional[tuple] = None

    # Arms
    left_elbow:  Optional[tuple] = None
    right_elbow: Optional[tuple] = None
    left_wrist:  Optional[tuple] = None
    right_wrist: Optional[tuple] = None

    # Hands
    left_pinky:  Optional[tuple] = None
    right_pinky: Optional[tuple] = None
    left_index:  Optional[tuple] = None
    right_index: Optional[tuple] = None
    left_thumb:  Optional[tuple] = None
    right_thumb: Optional[tuple] = None

    # Torso
    left_hip:  Optional[tuple] = None
    right_hip: Optional[tuple] = None

    # Legs
    left_knee:  Optional[tuple] = None
    right_knee: Optional[tuple] = None
    left_ankle:  Optional[tuple] = None
    right_ankle: Optional[tuple] = None

    # Feet
    left_heel:      Optional[tuple] = None
    right_heel:     Optional[tuple] = None
    left_foot_index:  Optional[tuple] = None
    right_foot_index: Optional[tuple] = None

    def get_center(self) -> tuple:
        """Returns the center point of the character."""
        if self.left_hip and self.right_hip:
            cx = (self.left_hip[0] + self.right_hip[0]) // 2
            cy = (self.left_hip[1] + self.right_hip[1]) // 2
            return (cx, cy)
        return (self.image_width // 2, self.image_height // 2)

    def get_weapon_hand_position(self) -> Optional[tuple]:
        """Returns right wrist position — weapon attach point."""
        return self.right_wrist or self.right_index

    def get_head_position(self) -> Optional[tuple]:
        """Returns head center position."""
        return self.nose or self.left_eye

    def get_chest_position(self) -> Optional[tuple]:
        """Returns chest center position."""
        if self.left_shoulder and self.right_shoulder:
            cx = (self.left_shoulder[0] + self.right_shoulder[0]) // 2
            cy = (self.left_shoulder[1] + self.right_shoulder[1]) // 2
            return (cx, cy)
        return None

    def to_dict(self) -> dict:
        """Serializes landmarks to dictionary for JSON export."""
        landmark_names = [
            "nose", "left_eye", "right_eye", "left_ear", "right_ear",
            "left_shoulder", "right_shoulder", "left_elbow", "right_elbow",
            "left_wrist", "right_wrist", "left_pinky", "right_pinky",
            "left_index", "right_index", "left_thumb", "right_thumb",
            "left_hip", "right_hip", "left_knee", "right_knee",
            "left_ankle", "right_ankle", "left_heel", "right_heel",
            "left_foot_index", "right_foot_index",
        ]
        return {
            "image_size": {
                "width": self.image_width,
                "height": self.image_height
            },
            "landmarks": {
                name: getattr(self, name)
                for name in landmark_names
            }
        }


class BodyDetector:
    """
    Detects body landmarks using MediaPipe Pose.
    Works on any upright human/humanoid character image.
    """

    # MediaPipe landmark indices
    LANDMARK_MAP = {
        "nose":              0,
        "left_eye":          2,
        "right_eye":         5,
        "left_ear":          7,
        "right_ear":         8,
        "left_shoulder":    11,
        "right_shoulder":   12,
        "left_elbow":       13,
        "right_elbow":      14,
        "left_wrist":       15,
        "right_wrist":      16,
        "left_pinky":       17,
        "right_pinky":      18,
        "left_index":       19,
        "right_index":      20,
        "left_thumb":       21,
        "right_thumb":      22,
        "left_hip":         23,
        "right_hip":        24,
        "left_knee":        25,
        "right_knee":       26,
        "left_ankle":       27,
        "right_ankle":      28,
        "left_heel":        29,
        "right_heel":       30,
        "left_foot_index":  31,
        "right_foot_index": 32,
    }

    def __init__(self):
        self._pose_solutions = None   # old solutions API
        self._pose_landmarker = None  # new tasks API

        if _MP_SOLUTIONS_AVAILABLE:
            try:
                mp_pose = mp.solutions.pose
                self._pose_solutions = mp_pose.Pose(
                    static_image_mode=True,
                    model_complexity=2,
                    enable_segmentation=False,
                    min_detection_confidence=0.5,
                )
            except Exception:
                pass

        if self._pose_solutions is None and _MP_TASKS_AVAILABLE:
            try:
                from mediapipe.tasks.python import vision as mp_vision
                from mediapipe.tasks import python as mp_python
                import urllib.request, pathlib, tempfile

                model_path = pathlib.Path(tempfile.gettempdir()) / "pose_landmarker_full.task"
                if not model_path.exists():
                    url = (
                        "https://storage.googleapis.com/mediapipe-models/"
                        "pose_landmarker/pose_landmarker_full/float16/latest/"
                        "pose_landmarker_full.task"
                    )
                    urllib.request.urlretrieve(url, str(model_path))

                opts = mp_vision.PoseLandmarkerOptions(
                    base_options=mp_python.BaseOptions(model_asset_path=str(model_path)),
                    running_mode=mp_vision.RunningMode.IMAGE,
                    num_poses=1,
                )
                self._pose_landmarker = mp_vision.PoseLandmarker.create_from_options(opts)
            except Exception:
                pass  # will fall back to proportion estimation

    def detect(self, image: Image.Image) -> Optional[BodyLandmarks]:
        """
        Detects body landmarks from PIL image.
        Returns BodyLandmarks or None if detection fails.
        """
        if self._pose_solutions is not None:
            return self._detect_solutions(image)
        if self._pose_landmarker is not None:
            return self._detect_tasks(image)
        return None

    def _detect_solutions(self, image: Image.Image) -> Optional[BodyLandmarks]:
        """Detection using the legacy mp.solutions.pose API."""
        w, h    = image.size
        img_rgb = np.array(image.convert("RGB"))

        results = self._pose_solutions.process(img_rgb)
        if not results.pose_landmarks:
            img_rgb = self._preprocess_for_detection(img_rgb)
            results = self._pose_solutions.process(img_rgb)
        if not results.pose_landmarks:
            return None

        landmarks    = BodyLandmarks(image_width=w, image_height=h)
        mp_landmarks = results.pose_landmarks.landmark
        for name, idx in self.LANDMARK_MAP.items():
            lm = mp_landmarks[idx]
            if lm.visibility > 0.3:
                setattr(landmarks, name, (int(lm.x * w), int(lm.y * h)))
        return landmarks

    def _detect_tasks(self, image: Image.Image) -> Optional[BodyLandmarks]:
        """Detection using the mediapipe.tasks API (0.10.14+)."""
        w, h    = image.size
        img_rgb = np.array(image.convert("RGB"))
        mp_img  = mp.Image(image_format=mp.ImageFormat.SRGB, data=img_rgb)

        result = self._pose_landmarker.detect(mp_img)
        if not result.pose_landmarks:
            return None

        landmarks = BodyLandmarks(image_width=w, image_height=h)
        lms = result.pose_landmarks[0]  # first (and only) pose
        for name, idx in self.LANDMARK_MAP.items():
            if idx < len(lms):
                lm = lms[idx]
                if lm.visibility > 0.3:
                    setattr(landmarks, name, (int(lm.x * w), int(lm.y * h)))
        return landmarks

    def detect_or_estimate(self, image: Image.Image) -> BodyLandmarks:
        """
        Tries detection first.
        If detection fails — estimates landmarks from image proportions.
        Always returns valid landmarks.
        """
        result = self.detect(image)
        estimate = self._estimate_landmarks(image)
        if not result:
            return self._correct_t_pose_arms(image, estimate)

        # MediaPipe can miss hands/feet on stylized sprites. Fill gaps with
        # proportional estimates while preserving every detected point.
        for name in self.LANDMARK_MAP.keys():
            if getattr(result, name, None) is None:
                setattr(result, name, getattr(estimate, name, None))
        return self._correct_t_pose_arms(image, result)

    def _estimate_landmarks(self, image: Image.Image) -> BodyLandmarks:
        """
        Estimates body landmarks using smart alpha-channel analysis.
        Works correctly for hooded/caped characters where bounding box is misleading.

        Strategy:
          - Use the CENTER COLUMN (middle third) to find true head top and foot bottom,
            ignoring capes/cloaks that extend far to the sides.
          - Detect shoulder level by finding where the top of the character widens
            significantly from head-width.
          - All other joints derived from shoulder-to-foot body height.
        """
        w, h = image.size
        rgba = np.array(image.convert("RGBA"))
        alpha = rgba[:, :, 3]

        # ── center-column bounds (ignores capes/cloaks) ───────────
        cx1, cx2 = w // 3, 2 * w // 3
        center   = alpha[:, cx1:cx2]
        c_rows   = np.any(center > 10, axis=1)

        if c_rows.any():
            top_y  = int(np.where(c_rows)[0][0])
            foot_y = int(np.where(c_rows)[0][-1])
        else:
            # fallback to full width
            rows = np.any(alpha > 10, axis=1)
            top_y  = int(np.where(rows)[0][0])  if rows.any() else 0
            foot_y = int(np.where(rows)[0][-1]) if rows.any() else h

        # ── horizontal center at head level ───────────────────────
        head_row = alpha[top_y] if top_y < h else alpha[0]
        hc = np.where(head_row > 10)[0]
        cx = int((hc[0] + hc[-1]) // 2) if len(hc) > 0 else w // 2

        # ── shoulder detection: scan downward until width > 1.8× head_width ─
        body_h     = foot_y - top_y
        head_scan_bottom = min(h, top_y + max(8, int(body_h * 0.16)))
        head_width = max(10, len(hc))
        for y in range(top_y, head_scan_bottom):
            row_cols = np.where(alpha[y] > 10)[0]
            if len(row_cols) >= 2:
                head_width = max(head_width, int(row_cols[-1] - row_cols[0] + 1))
        shoulder_y = top_y + max(int(body_h * 0.12), 8)   # default

        scan_start = top_y + int(body_h * 0.18)
        scan_limit = top_y + int(body_h * 0.38)
        for y in range(scan_start, min(scan_limit, h)):
            row = alpha[y]
            cols = np.where(row > 10)[0]
            if len(cols) > 0 and (cols[-1] - cols[0]) > head_width * 1.6:
                shoulder_y = y
                break

        # ── head size from top → shoulder ─────────────────────────
        raw_head = shoulder_y - top_y
        head_size = max(raw_head, int(body_h * 0.09))
        head_size = min(head_size, int(body_h * 0.22))

        # ── all joints derived from body_h (shoulder → foot) ──────
        sh_y     = shoulder_y                     # shoulder level from silhouette widening
        torso_h  = int(body_h * 0.40)             # torso is 40% of body height
        hip_y    = sh_y + torso_h
        knee_y   = hip_y + int(body_h * 0.25)
        ankle_y  = hip_y + int(body_h * 0.44)
        elbow_y  = sh_y + int(torso_h * 0.50)
        wrist_y  = sh_y + int(torso_h * 0.90)

        # ── shoulder width from actual pixels at shoulder level ────
        if 0 <= sh_y < h:
            sh_row  = alpha[sh_y]
            sh_cols = np.where(sh_row > 10)[0]
            if len(sh_cols) >= 2:
                sh_left  = int(sh_cols[len(sh_cols) // 4])
                sh_right = int(sh_cols[3 * len(sh_cols) // 4])
            else:
                sh_left  = cx - head_size
                sh_right = cx + head_size
        else:
            sh_left  = cx - head_size
            sh_right = cx + head_size

        sh_hw    = (sh_right - sh_left) // 2
        arm_off  = sh_hw + max(int(sh_hw * 0.15), 4)
        hip_hw   = max(int(sh_hw * 0.65), 8)

        face_y = min(sh_y - 4, top_y + int(head_size * 0.50))
        eye_y = min(face_y - 3, top_y + int(head_size * 0.44))
        ear_y = min(sh_y - 5, top_y + int(head_size * 0.58))
        face_half = max(head_size // 5, 2)
        ear_half = max(int(head_size * 0.52), 4)

        landmarks = BodyLandmarks(image_width=w, image_height=h)
        landmarks.nose           = (cx,              face_y)
        landmarks.left_eye       = (cx - face_half,  eye_y)
        landmarks.right_eye      = (cx + face_half,  eye_y)
        landmarks.left_ear       = (cx - ear_half,   ear_y)
        landmarks.right_ear      = (cx + ear_half,   ear_y)
        landmarks.left_shoulder  = (cx - sh_hw,      sh_y)
        landmarks.right_shoulder = (cx + sh_hw,      sh_y)
        landmarks.left_elbow     = (cx - arm_off,    elbow_y)
        landmarks.right_elbow    = (cx + arm_off,    elbow_y)
        landmarks.left_wrist     = (cx - arm_off,    wrist_y)
        landmarks.right_wrist    = (cx + arm_off,    wrist_y)
        landmarks.left_pinky     = (cx - arm_off - 3, wrist_y + 3)
        landmarks.right_pinky    = (cx + arm_off + 3, wrist_y + 3)
        landmarks.left_index     = (cx - arm_off - 1, wrist_y + 2)
        landmarks.right_index    = (cx + arm_off + 1, wrist_y + 2)
        landmarks.left_thumb     = (cx - arm_off + 3, wrist_y)
        landmarks.right_thumb    = (cx + arm_off - 3, wrist_y)
        landmarks.left_hip       = (cx - hip_hw,     hip_y)
        landmarks.right_hip      = (cx + hip_hw,     hip_y)
        landmarks.left_knee      = (cx - hip_hw + 4, min(knee_y, foot_y - 18))
        landmarks.right_knee     = (cx + hip_hw - 4, min(knee_y, foot_y - 18))
        landmarks.left_ankle     = (cx - hip_hw + 6, min(ankle_y, foot_y - 8))
        landmarks.right_ankle    = (cx + hip_hw - 6, min(ankle_y, foot_y - 8))
        landmarks.left_heel      = (cx - hip_hw + 2, foot_y)
        landmarks.right_heel     = (cx + hip_hw - 2, foot_y)
        landmarks.left_foot_index  = (cx - hip_hw + 12, foot_y)
        landmarks.right_foot_index = (cx + hip_hw - 12, foot_y)

        left_hand = self._estimate_outer_hand(rgba, cx, elbow_y, wrist_y, "left")
        right_hand = self._estimate_outer_hand(rgba, cx, elbow_y, wrist_y, "right")
        if left_hand:
            landmarks.left_wrist = left_hand
            landmarks.left_index = (left_hand[0] - 1, left_hand[1] + 2)
            landmarks.left_pinky = (left_hand[0] - 3, left_hand[1] + 3)
            landmarks.left_thumb = (left_hand[0] + 3, left_hand[1])
            landmarks.left_elbow = (
                int(round((landmarks.left_shoulder[0] + left_hand[0]) / 2)),
                elbow_y,
            )
        if right_hand:
            landmarks.right_wrist = right_hand
            landmarks.right_index = (right_hand[0] + 1, right_hand[1] + 2)
            landmarks.right_pinky = (right_hand[0] + 3, right_hand[1] + 3)
            landmarks.right_thumb = (right_hand[0] - 3, right_hand[1])
            landmarks.right_elbow = (
                int(round((landmarks.right_shoulder[0] + right_hand[0]) / 2)),
                elbow_y,
            )

        left_foot = self._estimate_outer_foot(alpha, cx, "left")
        right_foot = self._estimate_outer_foot(alpha, cx, "right")
        if left_foot:
            ankle, heel, toe = left_foot
            landmarks.left_ankle = ankle
            landmarks.left_heel = heel
            landmarks.left_foot_index = toe
            landmarks.left_knee = (
                int(round((landmarks.left_hip[0] + ankle[0]) / 2)),
                min(int(round((landmarks.left_hip[1] + ankle[1]) / 2)), ankle[1] - 6),
            )
        if right_foot:
            ankle, heel, toe = right_foot
            landmarks.right_ankle = ankle
            landmarks.right_heel = heel
            landmarks.right_foot_index = toe
            landmarks.right_knee = (
                int(round((landmarks.right_hip[0] + ankle[0]) / 2)),
                min(int(round((landmarks.right_hip[1] + ankle[1]) / 2)), ankle[1] - 6),
            )

        return landmarks

    def _correct_t_pose_arms(
        self,
        image: Image.Image,
        landmarks: BodyLandmarks,
    ) -> BodyLandmarks:
        """Snap outstretched T-pose arms to the visible silhouette edges."""
        rgba = np.array(image.convert("RGBA"))
        alpha = rgba[:, :, 3]
        h, w = alpha.shape
        rows = np.any(alpha > 10, axis=1)
        cols = np.any(alpha > 10, axis=0)
        if not rows.any() or not cols.any():
            return landmarks

        top_y = int(np.where(rows)[0][0])
        bottom_y = int(np.where(rows)[0][-1])
        body_h = max(1, bottom_y - top_y)
        cx = self._landmark_center_x(landmarks, int((np.where(cols)[0][0] + np.where(cols)[0][-1]) // 2))

        torso_y1 = max(0, min(h - 1, top_y + int(body_h * 0.43)))
        torso_y2 = max(torso_y1 + 1, min(h, top_y + int(body_h * 0.66)))
        torso_widths = []
        for y in range(torso_y1, torso_y2):
            row_cols = np.where(alpha[y] > 10)[0]
            if len(row_cols) >= 2:
                torso_widths.append(int(row_cols[-1] - row_cols[0] + 1))
        torso_width = int(np.median(torso_widths)) if torso_widths else max(12, int(w * 0.18))

        scan_y1 = max(0, min(h - 1, top_y + int(body_h * 0.20)))
        scan_y2 = max(scan_y1 + 1, min(h, top_y + int(body_h * 0.45)))
        best_y = None
        best_left = None
        best_right = None
        best_width = 0
        for y in range(scan_y1, scan_y2):
            y_pad = max(1, int(h * 0.008))
            region = alpha[max(0, y - y_pad) : min(h, y + y_pad + 1), :] > 10
            yy, xx = np.where(region)
            if len(xx) < 2:
                continue
            left_x = int(np.percentile(xx, 2))
            right_x = int(np.percentile(xx, 98))
            width = right_x - left_x
            left_reach = cx - left_x
            right_reach = right_x - cx
            if (
                width > best_width
                and left_reach > torso_width * 0.85
                and right_reach > torso_width * 0.85
            ):
                best_y = y
                best_left = left_x
                best_right = right_x
                best_width = width

        if best_y is None or best_left is None or best_right is None:
            return self._correct_a_pose_arms(alpha, landmarks, cx, top_y, bottom_y, torso_width)
        if best_width < max(w * 0.48, torso_width * 2.05, body_h * 0.42):
            return self._correct_a_pose_arms(alpha, landmarks, cx, top_y, bottom_y, torso_width)

        shoulder_half = int(
            max(
                torso_width * 0.42,
                min(best_width * 0.16, body_h * 0.095),
                8,
            )
        )
        shoulder_y = int(best_y + max(0, body_h * 0.015))
        left_shoulder = (self._clamp(cx - shoulder_half, 0, w - 1), self._clamp(shoulder_y, 0, h - 1))
        right_shoulder = (self._clamp(cx + shoulder_half, 0, w - 1), self._clamp(shoulder_y, 0, h - 1))
        left_wrist = (self._clamp(best_left, 0, w - 1), self._clamp(best_y, 0, h - 1))
        right_wrist = (self._clamp(best_right, 0, w - 1), self._clamp(best_y, 0, h - 1))

        # Only override when the current arms are clearly not using the full
        # horizontal silhouette, which is the common T-pose failure mode.
        current_width = self._point_distance_x(landmarks.left_wrist, landmarks.right_wrist)
        if current_width >= best_width * 0.82:
            return landmarks

        elbow_drop = max(0, int(body_h * 0.012))
        landmarks.left_shoulder = left_shoulder
        landmarks.right_shoulder = right_shoulder
        landmarks.left_wrist = left_wrist
        landmarks.right_wrist = right_wrist
        landmarks.left_elbow = (
            int(round((left_shoulder[0] + left_wrist[0]) / 2)),
            self._clamp(best_y + elbow_drop, 0, h - 1),
        )
        landmarks.right_elbow = (
            int(round((right_shoulder[0] + right_wrist[0]) / 2)),
            self._clamp(best_y + elbow_drop, 0, h - 1),
        )
        landmarks.left_index = (self._clamp(left_wrist[0] - 1, 0, w - 1), self._clamp(left_wrist[1] + 1, 0, h - 1))
        landmarks.left_pinky = (self._clamp(left_wrist[0] - 3, 0, w - 1), self._clamp(left_wrist[1] + 2, 0, h - 1))
        landmarks.left_thumb = (self._clamp(left_wrist[0] + 3, 0, w - 1), left_wrist[1])
        landmarks.right_index = (self._clamp(right_wrist[0] + 1, 0, w - 1), self._clamp(right_wrist[1] + 1, 0, h - 1))
        landmarks.right_pinky = (self._clamp(right_wrist[0] + 3, 0, w - 1), self._clamp(right_wrist[1] + 2, 0, h - 1))
        landmarks.right_thumb = (self._clamp(right_wrist[0] - 3, 0, w - 1), right_wrist[1])
        return landmarks

    def _correct_a_pose_arms(
        self,
        alpha: np.ndarray,
        landmarks: BodyLandmarks,
        center_x: int,
        top_y: int,
        bottom_y: int,
        torso_width: int,
    ) -> BodyLandmarks:
        """Snap diagonal A-pose arms when the silhouette is not horizontal."""
        h, w = alpha.shape
        body_h = max(1, bottom_y - top_y)
        left_shoulder = landmarks.left_shoulder
        right_shoulder = landmarks.right_shoulder
        if left_shoulder is None or right_shoulder is None:
            return landmarks

        hip_points = [point for point in (landmarks.left_hip, landmarks.right_hip) if point is not None]
        hip_y = int(round(sum(point[1] for point in hip_points) / len(hip_points))) if hip_points else top_y + int(body_h * 0.62)
        shoulder_y = int(round((left_shoulder[1] + right_shoulder[1]) / 2))
        search_top = self._clamp(shoulder_y - body_h * 0.02, 0, h - 1)
        search_bottom = self._clamp(hip_y + body_h * 0.16, search_top + 1, h)
        side_gap = max(5, int(torso_width * 0.34))

        left_wrist = self._find_a_pose_hand(alpha, center_x, search_top, search_bottom, side_gap, "left")
        right_wrist = self._find_a_pose_hand(alpha, center_x, search_top, search_bottom, side_gap, "right")
        if left_wrist is None or right_wrist is None:
            return landmarks

        left_reach = left_shoulder[0] - left_wrist[0]
        right_reach = right_wrist[0] - right_shoulder[0]
        left_drop = left_wrist[1] - left_shoulder[1]
        right_drop = right_wrist[1] - right_shoulder[1]
        if (
            left_reach < max(8, torso_width * 0.25)
            or right_reach < max(8, torso_width * 0.25)
            or left_drop < body_h * 0.10
            or right_drop < body_h * 0.10
        ):
            return landmarks

        current_width = self._point_distance_x(landmarks.left_wrist, landmarks.right_wrist)
        target_width = self._point_distance_x(left_wrist, right_wrist)
        if current_width >= target_width * 0.86:
            return landmarks

        landmarks.left_wrist = left_wrist
        landmarks.right_wrist = right_wrist
        landmarks.left_elbow = self._a_pose_elbow(left_shoulder, left_wrist, "left")
        landmarks.right_elbow = self._a_pose_elbow(right_shoulder, right_wrist, "right")
        landmarks.left_index = (self._clamp(left_wrist[0] - 1, 0, w - 1), self._clamp(left_wrist[1] + 2, 0, h - 1))
        landmarks.left_pinky = (self._clamp(left_wrist[0] - 3, 0, w - 1), self._clamp(left_wrist[1] + 3, 0, h - 1))
        landmarks.left_thumb = (self._clamp(left_wrist[0] + 3, 0, w - 1), left_wrist[1])
        landmarks.right_index = (self._clamp(right_wrist[0] + 1, 0, w - 1), self._clamp(right_wrist[1] + 2, 0, h - 1))
        landmarks.right_pinky = (self._clamp(right_wrist[0] + 3, 0, w - 1), self._clamp(right_wrist[1] + 3, 0, h - 1))
        landmarks.right_thumb = (self._clamp(right_wrist[0] - 3, 0, w - 1), right_wrist[1])
        return landmarks

    def _find_a_pose_hand(
        self,
        alpha: np.ndarray,
        center_x: int,
        search_top: int,
        search_bottom: int,
        side_gap: int,
        side: str,
    ) -> Optional[tuple]:
        region = alpha[search_top:search_bottom, :] > 10
        yy, xx = np.where(region)
        if len(xx) == 0:
            return None
        yy = yy + search_top
        if side == "left":
            mask = xx < center_x - side_gap
        else:
            mask = xx > center_x + side_gap
        if not np.any(mask):
            return None

        candidates_x = xx[mask]
        candidates_y = yy[mask]
        lower_y = int(np.percentile(candidates_y, 76))
        lower_mask = candidates_y >= lower_y - max(3, int(alpha.shape[0] * 0.012))
        if not np.any(lower_mask):
            return None
        lower_x = candidates_x[lower_mask]
        lower_candidates_y = candidates_y[lower_mask]

        if side == "left":
            outer_x = int(np.percentile(lower_x, 18))
            outer_mask = lower_x <= outer_x + max(3, int(alpha.shape[1] * 0.018))
        else:
            outer_x = int(np.percentile(lower_x, 82))
            outer_mask = lower_x >= outer_x - max(3, int(alpha.shape[1] * 0.018))
        if not np.any(outer_mask):
            outer_mask = np.ones_like(lower_x, dtype=bool)
        return (
            int(round(float(np.median(lower_x[outer_mask])))),
            int(round(float(np.median(lower_candidates_y[outer_mask])))),
        )

    def _a_pose_elbow(self, shoulder: tuple, wrist: tuple, side: str) -> tuple:
        bend = -3 if side == "left" else 3
        return (
            int(round((shoulder[0] + wrist[0]) / 2 + bend)),
            int(round((shoulder[1] + wrist[1]) / 2)),
        )

    def _landmark_center_x(self, landmarks: BodyLandmarks, fallback: int) -> int:
        pairs = [
            (landmarks.left_hip, landmarks.right_hip),
            (landmarks.left_shoulder, landmarks.right_shoulder),
        ]
        for first, second in pairs:
            if first is not None and second is not None:
                return int(round((first[0] + second[0]) / 2))
        if landmarks.nose is not None:
            return int(landmarks.nose[0])
        return fallback

    def _point_distance_x(self, first: Optional[tuple], second: Optional[tuple]) -> float:
        if first is None or second is None:
            return 0.0
        return abs(float(first[0]) - float(second[0]))

    def _clamp(self, value: float, low: int, high: int) -> int:
        return int(max(low, min(high, round(value))))

    def _estimate_outer_foot(
        self,
        alpha: np.ndarray,
        center_x: int,
        side: str,
    ) -> Optional[tuple[tuple[int, int], tuple[int, int], tuple[int, int]]]:
        """Find heel/toe/ankle on the visible bottom foot pixels."""
        h, w = alpha.shape
        rows = np.any(alpha > 10, axis=1)
        if not rows.any():
            return None
        bottom_y = int(np.where(rows)[0][-1])
        y1 = max(0, bottom_y - int(h * 0.12))
        region = alpha[y1 : bottom_y + 1, :] > 10
        yy, xx = np.where(region)
        if len(xx) == 0:
            return None

        yy = yy + y1
        side_gap = max(3, int(w * 0.025))
        if side == "left":
            side_mask = xx < center_x - side_gap
        else:
            side_mask = xx > center_x + side_gap
        if not np.any(side_mask):
            return None

        fx = xx[side_mask]
        fy = yy[side_mask]
        foot_y = int(round(float(np.percentile(fy, 78))))
        foot_top = int(round(float(np.percentile(fy, 18))))
        low_mask = fy >= foot_top
        if np.any(low_mask):
            fx = fx[low_mask]
            fy = fy[low_mask]

        left_x = int(np.percentile(fx, 12))
        right_x = int(np.percentile(fx, 88))
        mid_x = int(round(float(np.median(fx))))
        ankle = (mid_x, max(0, foot_top - max(4, int(h * 0.018))))
        if side == "left":
            heel = (left_x, foot_y)
            toe = (right_x, foot_y)
        else:
            heel = (right_x, foot_y)
            toe = (left_x, foot_y)
        return ankle, heel, toe

    def _estimate_outer_hand(
        self,
        rgba: np.ndarray,
        center_x: int,
        elbow_y: int,
        wrist_y: int,
        side: str,
    ) -> Optional[tuple]:
        """Find the visible outer hand blob for stylized sprites."""
        alpha = rgba[:, :, 3]
        h, w = alpha.shape
        y1 = max(0, min(elbow_y, wrist_y) - int(h * 0.04))
        y2 = min(h, max(elbow_y, wrist_y) + int(h * 0.10))
        if y1 >= y2:
            return None

        rgb = rgba[:, :, :3]
        skin = (
            (alpha > 10)
            & (rgb[:, :, 0] > 120)
            & (rgb[:, :, 0] < 240)
            & (rgb[:, :, 1] > 65)
            & (rgb[:, :, 1] < 170)
            & (rgb[:, :, 2] > 45)
            & (rgb[:, :, 2] < 150)
            & (rgb[:, :, 0] > rgb[:, :, 1] + 18)
            & (rgb[:, :, 0] < rgb[:, :, 1] + 115)
        )
        region = skin[y1:y2, :]
        if int(np.count_nonzero(region)) < 20:
            region = alpha[y1:y2, :] > 10
        yy, xx = np.where(region)
        if len(xx) == 0:
            return None

        yy = yy + y1
        side_gap = max(4, int(w * 0.04))
        if side == "left":
            side_mask = xx < center_x - side_gap
            if not np.any(side_mask):
                return None
            candidates_x = xx[side_mask]
            candidates_y = yy[side_mask]
        else:
            side_mask = xx > center_x + side_gap
            if not np.any(side_mask):
                return None
            candidates_x = xx[side_mask]
            candidates_y = yy[side_mask]

        lower_y = int(np.percentile(candidates_y, 78))
        lower_mask = candidates_y >= lower_y - max(3, int(h * 0.012))
        if not np.any(lower_mask):
            return None
        lower_x = candidates_x[lower_mask]
        lower_candidates_y = candidates_y[lower_mask]

        if side == "left":
            outer = int(np.percentile(lower_x, 18))
            outer_mask = lower_x <= outer + max(3, int(w * 0.025))
        else:
            outer = int(np.percentile(lower_x, 82))
            outer_mask = lower_x >= outer - max(3, int(w * 0.025))
        if not np.any(outer_mask):
            outer_mask = np.ones_like(lower_x, dtype=bool)

        hand_x = int(round(float(np.median(lower_x[outer_mask]))))
        hand_y = int(round(float(np.median(lower_candidates_y[outer_mask]))))
        return hand_x, hand_y

    def _find_character_bounds(self, image: Image.Image):
        """Finds character center x, top y, bottom y from alpha channel."""
        w, h   = image.size
        alpha  = np.array(image.convert("RGBA"))[:, :, 3]
        rows   = np.any(alpha > 10, axis=1)
        cols   = np.any(alpha > 10, axis=0)
        top    = int(np.where(rows)[0][0])  if rows.any() else 0
        bottom = int(np.where(rows)[0][-1]) if rows.any() else h
        left   = int(np.where(cols)[0][0])  if cols.any() else 0
        right  = int(np.where(cols)[0][-1]) if cols.any() else w
        cx     = (left + right) // 2
        return cx, top, bottom

    def _preprocess_for_detection(self, img_rgb: np.ndarray) -> np.ndarray:
        """Enhances image for better MediaPipe detection."""
        # Increase contrast
        lab = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2LAB)
        l, a, b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
        l = clahe.apply(l)
        enhanced = cv2.merge([l, a, b])
        return cv2.cvtColor(enhanced, cv2.COLOR_LAB2RGB)

    def draw_skeleton(
        self,
        image: Image.Image,
        landmarks: BodyLandmarks,
        simplified: bool = False,
    ) -> Image.Image:
        """
        Draws skeleton overlay on image for preview.
        Returns image with skeleton drawn on top.
        """
        img_np = np.array(image.convert("RGBA"))
        points = {
            name: getattr(landmarks, name, None)
            for name in self.LANDMARK_MAP.keys()
        }

        def midpoint(first: Optional[tuple], second: Optional[tuple]) -> Optional[tuple]:
            if not first or not second:
                return None
            return (
                int(round((first[0] + second[0]) / 2)),
                int(round((first[1] + second[1]) / 2)),
            )

        if simplified:
            points["neck"] = midpoint(points.get("left_shoulder"), points.get("right_shoulder"))
            points["pelvis"] = midpoint(points.get("left_hip"), points.get("right_hip"))
            points["left_foot"] = midpoint(points.get("left_heel"), points.get("left_foot_index"))
            points["right_foot"] = midpoint(points.get("right_heel"), points.get("right_foot_index"))
            connections = [
                ("neck", "left_shoulder"),
                ("neck", "right_shoulder"),
                ("left_shoulder", "left_elbow"),
                ("left_elbow", "left_wrist"),
                ("right_shoulder", "right_elbow"),
                ("right_elbow", "right_wrist"),
                ("neck", "pelvis"),
                ("pelvis", "left_hip"),
                ("pelvis", "right_hip"),
                ("left_hip", "left_knee"),
                ("left_knee", "left_ankle"),
                ("left_ankle", "left_foot"),
                ("right_hip", "right_knee"),
                ("right_knee", "right_ankle"),
                ("right_ankle", "right_foot"),
            ]
            point_names = {
                "nose", "neck", "pelvis",
                "left_shoulder", "right_shoulder",
                "left_elbow", "right_elbow",
                "left_wrist", "right_wrist",
                "left_hip", "right_hip",
                "left_knee", "right_knee",
                "left_ankle", "right_ankle",
                "left_foot", "right_foot",
            }
        else:
            connections = [
                ("nose",           "left_eye"),
                ("nose",           "right_eye"),
                ("left_eye",       "left_ear"),
                ("right_eye",      "right_ear"),
                ("left_shoulder",  "right_shoulder"),
                ("left_shoulder",  "left_elbow"),
                ("left_elbow",     "left_wrist"),
                ("left_wrist",     "left_index"),
                ("left_wrist",     "left_pinky"),
                ("left_wrist",     "left_thumb"),
                ("right_shoulder", "right_elbow"),
                ("right_elbow",    "right_wrist"),
                ("right_wrist",    "right_index"),
                ("right_wrist",    "right_pinky"),
                ("right_wrist",    "right_thumb"),
                ("left_shoulder",  "left_hip"),
                ("right_shoulder", "right_hip"),
                ("left_hip",       "right_hip"),
                ("left_hip",       "left_knee"),
                ("left_knee",      "left_ankle"),
                ("left_ankle",     "left_heel"),
                ("left_ankle",     "left_foot_index"),
                ("right_hip",      "right_knee"),
                ("right_knee",     "right_ankle"),
                ("right_ankle",    "right_heel"),
                ("right_ankle",    "right_foot_index"),
                ("nose",           "left_shoulder"),
                ("nose",           "right_shoulder"),
            ]
            point_names = set(self.LANDMARK_MAP.keys())

        # Draw connections
        for start_name, end_name in connections:
            start = points.get(start_name)
            end   = points.get(end_name)
            if start and end:
                line_color = (190, 0, 255, 255) if simplified else (200, 160, 40, 255)
                cv2.line(img_np, start, end, line_color, 1 if simplified else 2)

        # Draw landmark points
        for name in point_names:
            point = points.get(name)
            if point:
                if simplified:
                    color = (0, 255, 255, 255)
                    if name in {"nose", "neck", "pelvis"}:
                        color = (255, 0, 255, 255)
                    elif "wrist" in name:
                        color = (0, 255, 0, 255)
                    elif name.endswith("_foot"):
                        color = (255, 0, 0, 255)
                else:
                    color = (240, 200, 40, 255)
                    if "wrist" in name or name.endswith("_foot"):
                        color = (40, 200, 240, 255)  # Highlight hands/feet
                radius = 3 if simplified else 4
                if simplified and ("wrist" in name or name.endswith("_foot")):
                    radius = 4
                cv2.circle(img_np, point, radius, color, -1)

        return Image.fromarray(img_np, "RGBA")

    def close(self):
        if self._pose_solutions:
            self._pose_solutions.close()
        if self._pose_landmarker:
            self._pose_landmarker.close()


# Module-level instance
body_detector = BodyDetector()
