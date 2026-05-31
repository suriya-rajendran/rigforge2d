"""Layer renderer for Phase 1 config-driven parts."""

from __future__ import annotations

import math
from typing import Dict, Mapping, Tuple

from PIL import Image

from engine.core.models import Part, Point, Skeleton


class Phase1Renderer:
    """Applies bone transform deltas to configured part layers."""

    def __init__(self) -> None:
        self._source_cache: Dict[tuple[tuple[int, ...], Tuple[int, int]], Image.Image] = {}
        self._joint_patch_cache: Dict[tuple[tuple[int, ...], Tuple[int, int], int, int, int], Image.Image | None] = {}

    def render(
        self,
        parts: Mapping[str, Part],
        source_skeleton: Skeleton,
        target_joints: Mapping[str, Point],
        canvas_size: Tuple[int, int],
    ) -> Image.Image:
        canvas = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
        for part in sorted(parts.values(), key=lambda item: item.layer_order):
            source_angle = self._bone_angle(source_skeleton, part.bone_id)
            target_angle = self._target_bone_angle(source_skeleton, target_joints, part.bone_id)
            angle = (target_angle - source_angle) + part.rotation_offset
            source_anchor = self._source_joint(source_skeleton, part.anchor)
            target_anchor = target_joints.get(part.anchor, source_anchor)
            dx = target_anchor[0] - source_anchor[0]
            dy = target_anchor[1] - source_anchor[1]
            transformed = part.image.rotate(
                angle,
                center=part.pivot,
                resample=Image.Resampling.BICUBIC,
                fillcolor=(0, 0, 0, 0),
            )
            if part.scale_offset != 1.0:
                transformed = self._scale_about_pivot(transformed, part.pivot, part.scale_offset)
            moved = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
            moved.alpha_composite(transformed, (int(round(dx)), int(round(dy))))
            canvas.alpha_composite(moved)
        return canvas

    def render_bone_pose(
        self,
        parts: Mapping[str, Part],
        source_skeleton: Skeleton,
        bone_rotations: Mapping[str, float],
        canvas_size: Tuple[int, int],
        *,
        root_offset: Point = (0.0, 0.0),
    ) -> Image.Image:
        transforms = self._world_transforms(source_skeleton, bone_rotations, root_offset)
        canvas = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
        for part in sorted(parts.values(), key=lambda item: item.layer_order):
            matrix = transforms.get(part.bone_id)
            if matrix is None:
                matrix = transforms.get("spine", self._identity())
            transformed = self._transform_layer(part.image, matrix, canvas_size)
            canvas.alpha_composite(transformed)
        self._heal_joint_gaps(canvas, parts, source_skeleton, transforms)
        return canvas

    def render_skeleton_overlay(
        self,
        source_skeleton: Skeleton,
        bone_rotations: Mapping[str, float],
        canvas_size: Tuple[int, int],
        *,
        parts: Mapping[str, Part] | None = None,
        root_offset: Point = (0.0, 0.0),
    ) -> Image.Image:
        transforms = self._world_transforms(source_skeleton, bone_rotations, root_offset)
        canvas = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
        from PIL import ImageDraw

        draw = ImageDraw.Draw(canvas)
        if parts:
            for part in sorted(parts.values(), key=lambda item: item.layer_order):
                matrix = transforms.get(part.bone_id, transforms.get("spine", self._identity()))
                x0, y0 = part.region.x, part.region.y
                x1, y1 = part.region.x + part.region.w, part.region.y + part.region.h
                corners = [
                    self._apply(matrix, (x0, y0)),
                    self._apply(matrix, (x1, y0)),
                    self._apply(matrix, (x1, y1)),
                    self._apply(matrix, (x0, y1)),
                ]
                draw.line(corners + [corners[0]], fill=(34, 197, 94, 180), width=2)
                pivot = self._apply(matrix, part.pivot)
                draw.ellipse(
                    (pivot[0] - 4, pivot[1] - 4, pivot[0] + 4, pivot[1] + 4),
                    fill=(168, 85, 247, 255),
                    outline=(255, 255, 255, 255),
                    width=1,
                )
        for bone in source_skeleton.bones.values():
            matrix = transforms.get(bone.id, self._identity())
            start = self._apply(matrix, self._source_joint(source_skeleton, bone.start_joint))
            end = self._apply(matrix, self._source_joint(source_skeleton, bone.end_joint))
            draw.line((start, end), fill=(37, 99, 235, 255), width=4)
            px, py = start
            draw.ellipse((px - 5, py - 5, px + 5, py + 5), fill=(250, 204, 21, 255), outline=(0, 0, 0, 255), width=2)
        for joint_id, joint in source_skeleton.joints.items():
            owning_bone = self._owning_bone_for_joint(source_skeleton, joint_id)
            matrix = transforms.get(owning_bone, transforms.get("spine", self._identity()))
            x, y = self._apply(matrix, (joint.x, joint.y))
            draw.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(239, 68, 68, 255))
        return canvas

    def _world_transforms(
        self,
        skeleton: Skeleton,
        bone_rotations: Mapping[str, float],
        root_offset: Point,
    ) -> Dict[str, tuple[float, float, float, float, float, float]]:
        transforms: Dict[str, tuple[float, float, float, float, float, float]] = {}
        root = (1.0, 0.0, float(root_offset[0]), 0.0, 1.0, float(root_offset[1]))

        def build(bone_id: str) -> tuple[float, float, float, float, float, float]:
            if bone_id in transforms:
                return transforms[bone_id]
            bone = skeleton.bones[bone_id]
            parent = root if bone.parent is None else build(bone.parent)
            pivot = self._source_joint(skeleton, bone.start_joint)
            local = self._rotation_about(pivot, bone_rotations.get(bone_id, 0.0))
            transforms[bone_id] = self._mul(parent, local)
            return transforms[bone_id]

        for bone_id in skeleton.bones:
            build(bone_id)
        return transforms

    def world_transforms(
        self,
        skeleton: Skeleton,
        bone_rotations: Mapping[str, float],
        root_offset: Point = (0.0, 0.0),
    ) -> Dict[str, tuple[float, float, float, float, float, float]]:
        return self._world_transforms(skeleton, bone_rotations, root_offset)

    def apply_transform(self, matrix: tuple[float, float, float, float, float, float], point: Point) -> Point:
        return self._apply(matrix, point)

    def _transform_layer(
        self,
        image: Image.Image,
        matrix: tuple[float, float, float, float, float, float],
        canvas_size: Tuple[int, int],
    ) -> Image.Image:
        inverse = self._invert(matrix)
        return image.transform(
            canvas_size,
            Image.Transform.AFFINE,
            inverse,
            resample=Image.Resampling.BICUBIC,
            fillcolor=(0, 0, 0, 0),
        )

    def _heal_joint_gaps(
        self,
        canvas: Image.Image,
        parts: Mapping[str, Part],
        skeleton: Skeleton,
        transforms: Mapping[str, tuple[float, float, float, float, float, float]],
    ) -> None:
        parts_key = self._parts_cache_key(parts)
        source_key = (parts_key, canvas.size)
        source = self._source_cache.get(source_key)
        if source is None:
            source = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            for part in sorted(parts.values(), key=lambda item: item.layer_order):
                source.alpha_composite(part.image)
            self._source_cache[source_key] = source
        for child_id, bone in skeleton.bones.items():
            if bone.parent is None or bone.parent not in transforms:
                continue
            if bone.start_joint not in skeleton.joints:
                continue
            joint = skeleton.joints[bone.start_joint]
            radius = self._joint_patch_radius(skeleton, child_id, bone.parent)
            patch_key = (parts_key, canvas.size, int(round(joint.x)), int(round(joint.y)), radius)
            if patch_key in self._joint_patch_cache:
                patch = self._joint_patch_cache[patch_key]
            else:
                patch = self._joint_patch(source, (joint.x, joint.y), radius)
                self._joint_patch_cache[patch_key] = patch
            if patch is None:
                continue
            parent_matrix = transforms[bone.parent]
            angle = math.degrees(math.atan2(parent_matrix[3], parent_matrix[0]))
            rotated = patch.rotate(
                angle,
                resample=Image.Resampling.BICUBIC,
                expand=True,
                fillcolor=(0, 0, 0, 0),
            )
            world = self._apply(parent_matrix, (joint.x, joint.y))
            canvas.alpha_composite(
                rotated,
                (int(round(world[0] - rotated.width / 2.0)), int(round(world[1] - rotated.height / 2.0))),
            )

    def _parts_cache_key(self, parts: Mapping[str, Part]) -> tuple[int, ...]:
        return tuple(id(part.image) for part in sorted(parts.values(), key=lambda item: item.id))

    def _joint_patch(self, source: Image.Image, center: Point, radius: int) -> Image.Image | None:
        from PIL import ImageDraw

        cx, cy = center
        left = max(0, int(round(cx)) - radius)
        top = max(0, int(round(cy)) - radius)
        right = min(source.width, int(round(cx)) + radius + 1)
        bottom = min(source.height, int(round(cy)) + radius + 1)
        if right <= left or bottom <= top:
            return None
        crop = source.crop((left, top, right, bottom))
        patch = Image.new("RGBA", (radius * 2 + 1, radius * 2 + 1), (0, 0, 0, 0))
        paste_x = left - (int(round(cx)) - radius)
        paste_y = top - (int(round(cy)) - radius)
        patch.alpha_composite(crop, (paste_x, paste_y))
        mask = Image.new("L", patch.size, 0)
        draw = ImageDraw.Draw(mask)
        draw.ellipse((0, 0, patch.width - 1, patch.height - 1), fill=255)
        alpha = patch.getchannel("A")
        alpha = Image.composite(alpha, Image.new("L", patch.size, 0), mask)
        patch.putalpha(alpha)
        return patch if patch.getbbox() else None

    def _joint_patch_radius(self, skeleton: Skeleton, child_id: str, parent_id: str) -> int:
        child = skeleton.bones.get(child_id)
        parent = skeleton.bones.get(parent_id)
        lengths = []
        for bone in (child, parent):
            if bone is None:
                continue
            start = skeleton.joints.get(bone.start_joint)
            end = skeleton.joints.get(bone.end_joint)
            if start is None or end is None:
                continue
            lengths.append(math.hypot(end.x - start.x, end.y - start.y))
        base = min(lengths) if lengths else 40.0
        return int(max(4, min(18, round(base * 0.12))))

    def _rotation_about(self, pivot: Point, degrees: float) -> tuple[float, float, float, float, float, float]:
        radians = math.radians(degrees)
        cos_v = math.cos(radians)
        sin_v = math.sin(radians)
        px, py = pivot
        return (
            cos_v,
            -sin_v,
            px - cos_v * px + sin_v * py,
            sin_v,
            cos_v,
            py - sin_v * px - cos_v * py,
        )

    def _mul(
        self,
        first: tuple[float, float, float, float, float, float],
        second: tuple[float, float, float, float, float, float],
    ) -> tuple[float, float, float, float, float, float]:
        a, b, c, d, e, f = first
        g, h, i, j, k, l = second
        return (
            a * g + b * j,
            a * h + b * k,
            a * i + b * l + c,
            d * g + e * j,
            d * h + e * k,
            d * i + e * l + f,
        )

    def _invert(
        self,
        matrix: tuple[float, float, float, float, float, float],
    ) -> tuple[float, float, float, float, float, float]:
        a, b, c, d, e, f = matrix
        det = a * e - b * d
        if abs(det) < 0.000001:
            return self._identity()
        return (
            e / det,
            -b / det,
            (b * f - e * c) / det,
            -d / det,
            a / det,
            (d * c - a * f) / det,
        )

    def _apply(self, matrix: tuple[float, float, float, float, float, float], point: Point) -> Point:
        a, b, c, d, e, f = matrix
        x, y = point
        return a * x + b * y + c, d * x + e * y + f

    def _identity(self) -> tuple[float, float, float, float, float, float]:
        return 1.0, 0.0, 0.0, 0.0, 1.0, 0.0

    def _owning_bone_for_joint(self, skeleton: Skeleton, joint_id: str) -> str | None:
        for bone in skeleton.bones.values():
            if bone.end_joint == joint_id:
                return bone.id
        for bone in skeleton.bones.values():
            if bone.start_joint == joint_id:
                return bone.id
        return None

    def _scale_about_pivot(self, image: Image.Image, pivot: Point, scale: float) -> Image.Image:
        if abs(scale - 1.0) < 0.0001:
            return image
        width, height = image.size
        scaled = image.resize(
            (max(1, int(round(width * scale))), max(1, int(round(height * scale)))),
            Image.Resampling.BICUBIC,
        )
        canvas = Image.new("RGBA", image.size, (0, 0, 0, 0))
        paste_x = int(round(pivot[0] - pivot[0] * scale))
        paste_y = int(round(pivot[1] - pivot[1] * scale))
        canvas.alpha_composite(scaled, (paste_x, paste_y))
        return canvas

    def _bone_angle(self, skeleton: Skeleton, bone_id: str) -> float:
        bone = skeleton.bones.get(bone_id)
        if bone is None:
            return 0.0
        start = skeleton.joints[bone.start_joint]
        end = skeleton.joints[bone.end_joint]
        return math.degrees(math.atan2(end.y - start.y, end.x - start.x))

    def _target_bone_angle(
        self,
        skeleton: Skeleton,
        target_joints: Mapping[str, Point],
        bone_id: str,
    ) -> float:
        bone = skeleton.bones.get(bone_id)
        if bone is None:
            return 0.0
        start = target_joints.get(bone.start_joint, self._source_joint(skeleton, bone.start_joint))
        end = target_joints.get(bone.end_joint, self._source_joint(skeleton, bone.end_joint))
        return math.degrees(math.atan2(end[1] - start[1], end[0] - start[0]))

    def _source_joint(self, skeleton: Skeleton, joint_id: str) -> Point:
        joint = skeleton.joints[joint_id]
        return joint.x, joint.y
