"""Deterministic Phase 1 animation presets."""

from __future__ import annotations

import math
from typing import Any, Dict, Mapping

import numpy as np

from engine.animation.preset_loader import AnimationPresetLoader
from engine.core.models import AnimationName, AnimationResult, MotionTuning, OutputConfig, Part, Point, Skeleton
from engine.renderer.phase1_renderer import Phase1Renderer


class Phase1Animator:
    """Generates deterministic Phase 1 animations from config-driven parts."""

    def __init__(self) -> None:
        self._renderer = Phase1Renderer()
        self._presets = AnimationPresetLoader()

    def idle(
        self,
        parts: Mapping[str, Part],
        skeleton: Skeleton,
        output: OutputConfig,
        tuning: MotionTuning | None = None,
    ) -> AnimationResult:
        preset = self._presets.load(skeleton.skeleton_type, "idle")
        frame_count = int(preset.get("frames", 12))
        metrics = self._metrics(skeleton)
        breath = self._curve_ratio(preset, "breathBob") * metrics["characterHeight"]
        frames = []
        metadata_frames = []
        for frame_index in range(frame_count):
            phase = (frame_index / frame_count) * math.tau
            joints = self._source_points(skeleton)
            dy = -math.sin(phase) * breath
            for name in ("head", "neck", "chest", "spine"):
                if name in joints:
                    joints[name] = (joints[name][0], joints[name][1] + dy)
            frames.append(self._renderer.render(parts, skeleton, joints, (output.frame_width, output.frame_height)))
            metadata_frames.append({"frame": frame_index, "phase": round(phase, 4), "rootY": round(dy, 3)})
        return AnimationResult(skeleton.view, "idle", output.fps, frames, {"frames": metadata_frames, "loop": True})

    def walk(
        self,
        parts: Mapping[str, Part],
        skeleton: Skeleton,
        output: OutputConfig,
        *,
        run: bool = False,
        style: str = "stable",
        name: AnimationName | None = None,
        tuning: MotionTuning | None = None,
    ) -> AnimationResult:
        if run:
            animation_name: AnimationName = "run"
            preset_name = "run"
        elif style == "readable":
            animation_name = name or "walk_readable"
            preset_name = "walkReadable"
        else:
            animation_name = name or "walk_stable"
            preset_name = "walkStable"
        preset = self._presets.load(skeleton.skeleton_type, preset_name)
        frame_count = int(preset.get("frames", 12))
        metrics = self._metrics(skeleton)
        tuning = tuning or MotionTuning()
        thigh_swing = self._curve_degrees(preset, "thighSwing", "thighSwingDegrees") * tuning.leg_swing_scale
        knee_bend = self._curve_degrees(preset, "shinBend", "shinBendDegrees") * tuning.leg_swing_scale
        arm_swing = self._curve_degrees(preset, "armSwing", "armSwingDegrees") * tuning.arm_swing_scale
        lower_arm_bend = self._curve_degrees(preset, "lowerArmBend", "lowerArmBendDegrees") * tuning.arm_swing_scale
        foot_rotation = self._curve_degrees(preset, "footCounterRotation", "footRotationDegrees") * tuning.foot_rotation_scale
        pelvis_counter = self._curve_degrees(preset, "pelvisCounter", "pelvisRotationDegrees") * tuning.leg_swing_scale
        torso_counter = self._curve_degrees(preset, "torsoCounter", "torsoRotationDegrees") * tuning.leg_swing_scale
        bob = metrics["characterHeight"] * self._curve_ratio(preset, "pelvisBob", "pelvisBobRatio") * tuning.pelvis_bob_scale
        frames = []
        skeleton_frames = []
        metadata_frames = []
        for frame_index in range(frame_count):
            t = frame_index / frame_count
            pose = self._walk_pose(preset, t) if style == "readable" and not run else {}
            if pose:
                rotations = {
                    "pelvis": -float(pose["pelvisY"]) * pelvis_counter * 0.35,
                    "spine": float(pose["pelvisY"]) * torso_counter * 0.45,
                    "frontThigh": float(pose["frontThigh"]) * thigh_swing,
                    "backThigh": float(pose["backThigh"]) * thigh_swing,
                    "frontShin": float(pose["frontShin"]) * knee_bend,
                    "backShin": float(pose["backShin"]) * knee_bend,
                    "frontFoot": float(pose["frontFoot"]) * foot_rotation,
                    "backFoot": float(pose["backFoot"]) * foot_rotation,
                    "frontUpperArm": float(pose["frontArm"]) * arm_swing,
                    "backUpperArm": float(pose["backArm"]) * arm_swing,
                    "frontLowerArm": max(0.0, -float(pose["frontArm"])) * lower_arm_bend,
                    "backLowerArm": max(0.0, -float(pose["backArm"])) * lower_arm_bend,
                }
                root_y = float(pose["pelvisY"]) * bob
                pose_name = str(pose["name"])
            else:
                phase = t * math.tau
                front = math.sin(phase)
                back = math.sin(phase + math.pi)
                front_lift = max(0.0, -math.cos(phase))
                back_lift = max(0.0, -math.cos(phase + math.pi))
                rotations = {
                    "pelvis": math.sin(phase * 2.0) * pelvis_counter,
                    "spine": -math.sin(phase * 2.0) * torso_counter,
                    "frontThigh": front * (thigh_swing * 0.82),
                    "backThigh": back * (thigh_swing * 0.82),
                    "frontShin": -front * (knee_bend * 0.18) + front_lift * (knee_bend * 0.45),
                    "backShin": -back * (knee_bend * 0.18) + back_lift * (knee_bend * 0.45),
                    "frontFoot": -front * (foot_rotation * 0.22) - front_lift * (foot_rotation * 0.25),
                    "backFoot": -back * (foot_rotation * 0.22) - back_lift * (foot_rotation * 0.25),
                    "frontUpperArm": -front * arm_swing,
                    "backUpperArm": -back * arm_swing,
                    "frontLowerArm": max(0.0, front) * lower_arm_bend,
                    "backLowerArm": max(0.0, back) * lower_arm_bend,
                }
                root_y = -abs(math.sin(phase * 2.0)) * bob
                pose_name = "curve"
            root_offset = (0.0, root_y)
            frames.append(
                self._renderer.render_bone_pose(
                    parts,
                    skeleton,
                    rotations,
                    (output.frame_width, output.frame_height),
                    root_offset=root_offset,
                )
            )
            skeleton_frames.append(
                self._renderer.render_skeleton_overlay(
                    skeleton,
                    rotations,
                    (output.frame_width, output.frame_height),
                    parts=parts,
                    root_offset=root_offset,
                )
            )
            metadata_frames.append(
                {
                    "frame": frame_index,
                    "phase": round(t, 4),
                    "frontLegPhase": round(t, 4),
                    "backLegPhase": round((t + 0.5) % 1.0, 4),
                    "frontArmPhase": round((t + 0.5) % 1.0, 4),
                    "backArmPhase": round(t, 4),
                    "pose": pose_name,
                    "boneRotations": {key: round(value, 3) for key, value in rotations.items()},
                    "rootOffset": {"x": round(root_offset[0], 3), "y": round(root_offset[1], 3)},
                }
            )
        debug = self._debug_payload(parts, skeleton, metadata_frames, metrics, frames)
        return AnimationResult(
            skeleton.view,
            animation_name,
            output.fps,
            frames,
            {
                "frames": metadata_frames,
                "loop": bool(preset.get("loop", True)),
                "skeletonOverlayFrames": skeleton_frames,
                "debug": debug,
            },
        )

    def jump(
        self,
        parts: Mapping[str, Part],
        skeleton: Skeleton,
        output: OutputConfig,
    ) -> AnimationResult:
        frame_count = 8
        frames = []
        metadata_frames = []
        for frame_index in range(frame_count):
            t = frame_index / (frame_count - 1)
            arc = math.sin(t * math.pi)
            anticipation = max(0.0, 1.0 - abs(t - 0.12) / 0.12) if t <= 0.24 else 0.0
            landing = max(0.0, 1.0 - abs(t - 0.92) / 0.12) if t >= 0.80 else 0.0
            root_y = 18.0 * anticipation - 58.0 * arc + 14.0 * landing
            joints = self._source_points(skeleton)
            self._translate(joints, list(joints.keys()), 0.0, root_y)
            self._jump_leg(joints, "front", arc, anticipation, landing, forward=1.0)
            self._jump_leg(joints, "back", arc, anticipation, landing, forward=-1.0)
            self._jump_arm(joints, "front", arc, anticipation, forward=1.0)
            self._jump_arm(joints, "back", arc, anticipation, forward=-1.0)
            frames.append(self._renderer.render(parts, skeleton, joints, (output.frame_width, output.frame_height)))
            metadata_frames.append(
                {
                    "frame": frame_index,
                    "phase": round(t, 4),
                    "rootY": round(root_y, 3),
                    "arc": round(arc, 4),
                }
            )
        return AnimationResult(skeleton.view, "jump", output.fps, frames, {"frames": metadata_frames, "loop": True})

    def _leg(self, joints: Dict[str, Point], prefix: str, phase: float, stride: float, lift: float) -> None:
        hip_id = f"{prefix}Hip"
        knee_id = f"{prefix}Knee"
        ankle_id = f"{prefix}Ankle"
        toe_id = f"{prefix}Toe"
        if hip_id not in joints or ankle_id not in joints:
            return
        hip = joints[hip_id]
        source_ankle = joints[ankle_id]
        wave = math.sin(phase)
        raised = max(0.0, -math.cos(phase))
        ankle = (source_ankle[0] + stride * wave, source_ankle[1] - lift * raised)
        knee = (
            (hip[0] + ankle[0]) / 2.0 + stride * 0.16 * wave,
            (hip[1] + ankle[1]) / 2.0 - lift * 0.65 * raised,
        )
        joints[knee_id] = knee
        joints[ankle_id] = ankle
        if toe_id in joints:
            source_toe = joints[toe_id]
            joints[toe_id] = (ankle[0] + (source_toe[0] - source_ankle[0]), ankle[1] + (source_toe[1] - source_ankle[1]))

    def _arm(self, joints: Dict[str, Point], prefix: str, phase: float, swing: float) -> None:
        shoulder_id = f"{prefix}Shoulder"
        elbow_id = f"{prefix}Elbow"
        wrist_id = f"{prefix}Wrist"
        hand_id = f"{prefix}Hand"
        if shoulder_id not in joints or wrist_id not in joints:
            return
        shoulder = joints[shoulder_id]
        source_wrist = joints[wrist_id]
        wave = math.sin(phase)
        bend = max(0.0, math.cos(phase))
        wrist = (source_wrist[0] + swing * wave, source_wrist[1] + 8.0 * bend)
        elbow = ((shoulder[0] + wrist[0]) / 2.0 + swing * 0.12 * wave, (shoulder[1] + wrist[1]) / 2.0 + 8.0 * bend)
        joints[elbow_id] = elbow
        joints[wrist_id] = wrist
        if hand_id in joints:
            source_hand = joints[hand_id]
            joints[hand_id] = (wrist[0] + (source_hand[0] - source_wrist[0]), wrist[1] + (source_hand[1] - source_wrist[1]))

    def _jump_leg(
        self,
        joints: Dict[str, Point],
        prefix: str,
        arc: float,
        anticipation: float,
        landing: float,
        *,
        forward: float,
    ) -> None:
        hip_id = f"{prefix}Hip"
        knee_id = f"{prefix}Knee"
        ankle_id = f"{prefix}Ankle"
        toe_id = f"{prefix}Toe"
        if hip_id not in joints or knee_id not in joints or ankle_id not in joints:
            return
        hip = joints[hip_id]
        knee = joints[knee_id]
        ankle = joints[ankle_id]
        tuck = arc * 16.0
        crouch = (anticipation + landing) * 18.0
        joints[knee_id] = (knee[0] + forward * tuck * 0.25, knee[1] + crouch - tuck)
        joints[ankle_id] = (ankle[0] + forward * tuck * 0.55, ankle[1] + crouch - tuck * 0.45)
        if toe_id in joints:
            toe = joints[toe_id]
            joints[toe_id] = (toe[0] + forward * tuck * 0.55, toe[1] + crouch - tuck * 0.45)

    def _jump_arm(
        self,
        joints: Dict[str, Point],
        prefix: str,
        arc: float,
        anticipation: float,
        *,
        forward: float,
    ) -> None:
        shoulder_id = f"{prefix}Shoulder"
        elbow_id = f"{prefix}Elbow"
        wrist_id = f"{prefix}Wrist"
        hand_id = f"{prefix}Hand"
        if shoulder_id not in joints or elbow_id not in joints or wrist_id not in joints:
            return
        elbow = joints[elbow_id]
        wrist = joints[wrist_id]
        swing = arc * 22.0 - anticipation * 8.0
        joints[elbow_id] = (elbow[0] + forward * swing * 0.45, elbow[1] - arc * 12.0)
        joints[wrist_id] = (wrist[0] + forward * swing, wrist[1] - arc * 24.0)
        if hand_id in joints:
            hand = joints[hand_id]
            joints[hand_id] = (hand[0] + forward * swing, hand[1] - arc * 24.0)

    def _translate(self, joints: Dict[str, Point], names: list[str], dx: float, dy: float) -> None:
        for name in names:
            if name in joints:
                x, y = joints[name]
                joints[name] = (x + dx, y + dy)

    def _source_points(self, skeleton: Skeleton) -> Dict[str, Point]:
        return {name: (joint.x, joint.y) for name, joint in skeleton.joints.items()}

    def _curve_degrees(self, preset: Mapping[str, Any], name: str, flat_key: str | None = None) -> float:
        if flat_key and flat_key in preset.get("curves", {}):
            return float(preset["curves"][flat_key])
        curve = preset.get("curves", {}).get(name, {})
        return float(curve.get("amplitudeDegrees", 0.0))

    def _curve_ratio(self, preset: Mapping[str, Any], name: str, flat_key: str | None = None) -> float:
        if flat_key and flat_key in preset.get("curves", {}):
            return float(preset["curves"][flat_key])
        curve = preset.get("curves", {}).get(name, {})
        return float(curve.get("amplitudeRatio", 0.0))

    def _walk_pose(self, preset: Mapping[str, Any], t: float) -> Dict[str, float | str]:
        poses = preset.get("poses")
        if not poses:
            return {}
        keyed = sorted(poses, key=lambda item: float(item["phase"]))
        wrapped = t % 1.0
        for index, current in enumerate(keyed):
            nxt = keyed[(index + 1) % len(keyed)]
            start = float(current["phase"])
            end = float(nxt["phase"])
            local_t = wrapped
            if index == len(keyed) - 1:
                end += 1.0
                if local_t < start:
                    local_t += 1.0
            if start <= local_t <= end:
                span = max(0.0001, end - start)
                amount = self._smoothstep((local_t - start) / span)
                payload: Dict[str, float | str] = {"name": str(current["name"])}
                for key, value in current.items():
                    if key in {"name", "phase"}:
                        continue
                    payload[key] = self._lerp(float(value), float(nxt[key]), amount)
                if amount > 0.5:
                    payload["name"] = str(nxt["name"])
                return payload
        return {key: value for key, value in keyed[0].items() if key != "phase"}

    def _smoothstep(self, value: float) -> float:
        value = max(0.0, min(1.0, value))
        return value * value * (3.0 - 2.0 * value)

    def _lerp(self, first: float, second: float, amount: float) -> float:
        return first + (second - first) * amount

    def _metrics(self, skeleton: Skeleton) -> Dict[str, float]:
        joints = list(skeleton.joints.values())
        min_y = min(joint.y for joint in joints)
        max_y = max(joint.y for joint in joints)
        return {
            "characterHeight": max(1.0, max_y - min_y),
            "frontUpperLegLength": self._joint_distance(skeleton, "frontHip", "frontKnee"),
            "frontLowerLegLength": self._joint_distance(skeleton, "frontKnee", "frontAnkle"),
            "frontFootLength": self._joint_distance(skeleton, "frontAnkle", "frontToe"),
            "backUpperLegLength": self._joint_distance(skeleton, "backHip", "backKnee"),
            "backLowerLegLength": self._joint_distance(skeleton, "backKnee", "backAnkle"),
            "backFootLength": self._joint_distance(skeleton, "backAnkle", "backToe"),
            "frontArmLength": self._joint_distance(skeleton, "frontShoulder", "frontWrist"),
            "backArmLength": self._joint_distance(skeleton, "backShoulder", "backWrist"),
        }

    def _joint_distance(self, skeleton: Skeleton, first: str, second: str) -> float:
        if first not in skeleton.joints or second not in skeleton.joints:
            return 0.0
        a = skeleton.joints[first]
        b = skeleton.joints[second]
        return math.hypot(b.x - a.x, b.y - a.y)

    def _debug_payload(
        self,
        parts: Mapping[str, Part],
        skeleton: Skeleton,
        metadata_frames: list[Dict[str, object]],
        metrics: Mapping[str, float],
        rendered_frames: list[Any] | None = None,
    ) -> Dict[str, object]:
        pivot_debug = self._pivot_debug(parts, skeleton)
        transform_frames = []
        quality_issues = []
        previous_pelvis: Point | None = None
        max_jitter = 0.0
        alpha_areas: list[int] = []
        foot_positions: Dict[str, list[Point]] = {"frontFoot": [], "backFoot": []}
        source_alpha = self._source_alpha(parts) if rendered_frames is not None else None
        for frame in metadata_frames:
            frame_index = int(frame["frame"])
            rotations = frame["boneRotations"]
            root = frame.get("rootOffset", {"x": 0.0, "y": 0.0})
            root_offset = (float(root["x"]), float(root["y"]))
            transforms = self._renderer.world_transforms(skeleton, rotations, root_offset)
            transform_frames.append(
                {
                    "frame": frame_index,
                    "rootOffset": root,
                    "boneRotations": rotations,
                    "matrices": {
                        bone_id: [round(value, 6) for value in matrix]
                        for bone_id, matrix in transforms.items()
                    },
                    "attachments": self._attachment_report(skeleton, transforms),
                }
            )
            if rendered_frames is not None and frame_index < len(rendered_frames):
                quality_issues.extend(
                    self._joint_gap_issues(
                        rendered_frames[frame_index],
                        skeleton,
                        transforms,
                        metrics,
                        frame_index,
                        source_alpha,
                    )
                )
                alpha_areas.append(self._opaque_area(rendered_frames[frame_index]))
            for foot_id in ("frontFoot", "backFoot"):
                bone = skeleton.bones.get(foot_id)
                matrix = transforms.get(foot_id)
                if bone is None or matrix is None:
                    continue
                ankle = skeleton.joints.get(bone.start_joint)
                toe = skeleton.joints.get(bone.end_joint)
                if ankle is None or toe is None:
                    continue
                ankle_point = self._renderer.apply_transform(matrix, (ankle.x, ankle.y))
                toe_point = self._renderer.apply_transform(matrix, (toe.x, toe.y))
                foot_positions[foot_id].append(((ankle_point[0] + toe_point[0]) / 2.0, (ankle_point[1] + toe_point[1]) / 2.0))
            pelvis_matrix = transforms.get("pelvis")
            if pelvis_matrix is not None and "pelvis" in skeleton.joints:
                pelvis = skeleton.joints["pelvis"]
                pelvis_point = self._renderer.apply_transform(pelvis_matrix, (pelvis.x, pelvis.y))
                if previous_pelvis is not None:
                    max_jitter = max(max_jitter, math.hypot(pelvis_point[0] - previous_pelvis[0], pelvis_point[1] - previous_pelvis[1]))
                previous_pelvis = pelvis_point
            quality_issues.extend(self._attachment_issues(skeleton, transforms))
            max_foot_rotation = max(abs(float(rotations.get("frontFoot", 0.0))), abs(float(rotations.get("backFoot", 0.0))))
            max_limb_rotation = max(abs(float(value)) for value in rotations.values()) if rotations else 0.0
            if max_foot_rotation > 8.0:
                quality_issues.append({"issue": "excessive_foot_rotation", "value": round(max_foot_rotation, 3)})
            if max_limb_rotation > 38.0:
                quality_issues.append({"issue": "excessive_rotation", "value": round(max_limb_rotation, 3)})
        if max_jitter > metrics["characterHeight"] * 0.20:
            quality_issues.append({"issue": "frame_jitter", "value": round(max_jitter, 3)})
        if alpha_areas:
            smallest = max(1, min(alpha_areas))
            largest = max(alpha_areas)
            if largest / smallest > 1.60:
                quality_issues.append(
                    {
                        "issue": "ghost_limb_effect",
                        "alphaAreaMin": smallest,
                        "alphaAreaMax": largest,
                    }
                )
        foot_slide = self._foot_slide_report(foot_positions, metrics)
        quality_issues.extend(foot_slide["issues"])
        for part_id, pivot in pivot_debug.items():
            if not pivot["valid"]:
                quality_issues.append({"issue": "missing_pivot", "part": part_id})
        for frame in transform_frames:
            for attachment in frame["attachments"]:
                if attachment["distance"] > 1.5:
                    quality_issues.append(
                        {
                            "issue": f"detached_{attachment['childBone']}",
                            "frame": frame["frame"],
                            "distance": attachment["distance"],
                        }
                    )
        return {
            "boneTransforms": {"direction": skeleton.view, "frames": transform_frames},
            "pivotDebug": {"direction": skeleton.view, "parts": pivot_debug},
            "qualityReport": {
                "direction": skeleton.view,
                "status": "ok" if not quality_issues else "warning",
                "issues": quality_issues,
                "checks": [
                    "detached_foot",
                    "detached_shin",
                    "detached_hand",
                    "duplicated_limb_appearance",
                    "ghost_limb_effect",
                    "excessive_overlap",
                    "missing_pivot",
                    "invalid_parent_transform",
                    "excessive_rotation",
                    "large_transparent_gaps_at_joints",
                    "foot_sliding",
                ],
                "measurements": {
                    "alphaArea": {
                        "min": min(alpha_areas) if alpha_areas else None,
                        "max": max(alpha_areas) if alpha_areas else None,
                    },
                    "footSlide": foot_slide["measurements"],
                },
                "metrics": {key: round(value, 3) for key, value in metrics.items()},
            },
        }

    def _pivot_debug(self, parts: Mapping[str, Part], skeleton: Skeleton) -> Dict[str, Dict[str, object]]:
        payload: Dict[str, Dict[str, object]] = {}
        for part_id, part in parts.items():
            joint = skeleton.joints.get(part.anchor)
            distance = None
            valid = False
            if joint is not None:
                distance = math.hypot(part.pivot[0] - joint.x, part.pivot[1] - joint.y)
                valid = distance <= 1.5
            payload[part_id] = {
                "anchor": part.anchor,
                "pivot": {"x": round(part.pivot[0], 3), "y": round(part.pivot[1], 3)},
                "valid": valid,
                "distanceFromAnchor": None if distance is None else round(distance, 3),
            }
        return payload

    def _attachment_report(
        self,
        skeleton: Skeleton,
        transforms: Mapping[str, tuple[float, float, float, float, float, float]],
    ) -> list[Dict[str, object]]:
        report = []
        for child_id, bone in skeleton.bones.items():
            if bone.parent is None or bone.parent not in skeleton.bones:
                continue
            child_matrix = transforms[child_id]
            parent_matrix = transforms[bone.parent]
            joint = skeleton.joints[bone.start_joint]
            child_point = self._renderer.apply_transform(child_matrix, (joint.x, joint.y))
            parent_point = self._renderer.apply_transform(parent_matrix, (joint.x, joint.y))
            distance = math.hypot(child_point[0] - parent_point[0], child_point[1] - parent_point[1])
            report.append(
                {
                    "parentBone": bone.parent,
                    "childBone": child_id,
                    "joint": bone.start_joint,
                    "distance": round(distance, 4),
                }
            )
        return report

    def _joint_gap_issues(
        self,
        frame_image: Any,
        skeleton: Skeleton,
        transforms: Mapping[str, tuple[float, float, float, float, float, float]],
        metrics: Mapping[str, float],
        frame_index: int,
        source_alpha: np.ndarray | None,
    ) -> list[Dict[str, object]]:
        issues = []
        alpha = np.array(frame_image.convert("RGBA"))[:, :, 3]
        radius = int(max(3, min(8, round(metrics["characterHeight"] * 0.014))))
        critical_joints = {
            bone.start_joint
            for bone in skeleton.bones.values()
            if bone.parent is not None and bone.start_joint in skeleton.joints
        }
        for joint_id in sorted(critical_joints):
            owner = self._owner_for_joint(skeleton, joint_id)
            matrix = transforms.get(owner or "", next(iter(transforms.values())))
            joint = skeleton.joints[joint_id]
            if source_alpha is not None and self._source_joint_coverage(source_alpha, joint, radius) < 0.05:
                continue
            x, y = self._renderer.apply_transform(matrix, (joint.x, joint.y))
            x0 = max(0, int(round(x)) - radius)
            y0 = max(0, int(round(y)) - radius)
            x1 = min(alpha.shape[1], int(round(x)) + radius + 1)
            y1 = min(alpha.shape[0], int(round(y)) + radius + 1)
            if x1 <= x0 or y1 <= y0:
                continue
            patch = alpha[y0:y1, x0:x1]
            coverage = float((patch > 12).sum() / max(1, patch.size))
            wide_radius = radius * 3
            wx0 = max(0, int(round(x)) - wide_radius)
            wy0 = max(0, int(round(y)) - wide_radius)
            wx1 = min(alpha.shape[1], int(round(x)) + wide_radius + 1)
            wy1 = min(alpha.shape[0], int(round(y)) + wide_radius + 1)
            wide = alpha[wy0:wy1, wx0:wx1]
            wide_coverage = float((wide > 12).sum() / max(1, wide.size))
            if wide_coverage < 0.25:
                continue
            if coverage < 0.025:
                issues.append(
                    {
                        "issue": "large_transparent_gap_at_joint",
                        "joint": joint_id,
                        "frame": frame_index,
                        "coverage": round(coverage, 4),
                        "wideCoverage": round(wide_coverage, 4),
                    }
                )
        return issues

    def _source_alpha(self, parts: Mapping[str, Part]) -> np.ndarray:
        first = next(iter(parts.values()), None)
        if first is None:
            return np.zeros((1, 1), dtype=np.uint8)
        source = np.zeros((first.image.height, first.image.width), dtype=np.uint8)
        for part in parts.values():
            source = np.maximum(source, np.array(part.image.convert("RGBA"))[:, :, 3])
        return source

    def _source_joint_coverage(self, alpha: np.ndarray, joint: Any, radius: int) -> float:
        x0 = max(0, int(round(joint.x)) - radius)
        y0 = max(0, int(round(joint.y)) - radius)
        x1 = min(alpha.shape[1], int(round(joint.x)) + radius + 1)
        y1 = min(alpha.shape[0], int(round(joint.y)) + radius + 1)
        if x1 <= x0 or y1 <= y0:
            return 0.0
        patch = alpha[y0:y1, x0:x1]
        return float((patch > 12).sum() / max(1, patch.size))

    def _opaque_area(self, frame_image: Any) -> int:
        alpha = np.array(frame_image.convert("RGBA"))[:, :, 3]
        return int((alpha > 12).sum())

    def _foot_slide_report(
        self,
        foot_positions: Mapping[str, list[Point]],
        metrics: Mapping[str, float],
    ) -> Dict[str, object]:
        issues = []
        measurements: Dict[str, float] = {}
        for foot_id, points in foot_positions.items():
            if len(points) < 2:
                continue
            xs = [point[0] for point in points]
            slide = max(xs) - min(xs)
            measurements[foot_id] = round(slide, 3)
            if slide > metrics["characterHeight"] * 0.28:
                issues.append({"issue": "foot_sliding", "foot": foot_id, "distance": round(slide, 3)})
        return {"issues": issues, "measurements": measurements}

    def _owner_for_joint(self, skeleton: Skeleton, joint_id: str) -> str | None:
        for bone in skeleton.bones.values():
            if bone.end_joint == joint_id:
                return bone.id
        for bone in skeleton.bones.values():
            if bone.start_joint == joint_id:
                return bone.id
        return None

    def _attachment_issues(
        self,
        skeleton: Skeleton,
        transforms: Mapping[str, tuple[float, float, float, float, float, float]],
    ) -> list[Dict[str, object]]:
        issues = []
        for attachment in self._attachment_report(skeleton, transforms):
            if attachment["distance"] > 1.5:
                issues.append({"issue": "invalid_parent_transform", **attachment})
        return issues
