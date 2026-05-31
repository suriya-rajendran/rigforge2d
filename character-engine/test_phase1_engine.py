from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageDraw

from engine.config.generator import ConfigGenerator
from engine.config.loader import ConfigLoader
from engine.core.models import EngineError
from engine.core.phase1_engine import Phase1Engine
from engine.storage.folder_reader import FolderReader


def write_character(
    root: Path,
    *,
    config_patch: dict | None = None,
    omit: set[str] | None = None,
    name: str = "character_001",
    variant: int = 0,
) -> Path:
    omit = omit or set()
    char_dir = root / name
    char_dir.mkdir(parents=True)
    views = char_dir / "views"
    if "views" not in omit:
        views.mkdir()
        if "front.png" not in omit:
            make_front(variant).save(views / "front.png")
        if "left.png" not in omit:
            make_side(variant).save(views / "left.png")
    if "config.json" not in omit:
        config = base_config(name=name, variant=variant)
        deep_update(config, config_patch or {})
        (char_dir / "config.json").write_text(json.dumps(config), encoding="utf-8")
    return char_dir


def make_front(variant: int = 0) -> Image.Image:
    img = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((220, 45, 292, 117), fill=(210, 150, 105, 255))
    draw.rectangle((205, 125, 307, 285), fill=(230, 180, 70, 255))
    return img


def make_side(variant: int = 0) -> Image.Image:
    img = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    skin = (210, 150, 105, 255)
    skin_dark = (170, 115, 80, 255)
    shirt = (230, 180, 70, 255)
    pants = (235, 230, 210, 255)
    shoe = (85, 55, 30, 255)
    y_offset = variant * 8
    leg_extra = variant * 12
    draw.line((225, 160 + y_offset, 190, 245 + y_offset), fill=skin_dark, width=22)
    draw.line((190, 245 + y_offset, 180, 320 + y_offset), fill=skin_dark, width=18)
    draw.line((232, 295 + y_offset, 215, 380 + y_offset + leg_extra), fill=(205, 200, 180, 255), width=28)
    draw.line((215, 380 + y_offset + leg_extra, 205, 455 + y_offset + leg_extra), fill=(205, 200, 180, 255), width=22)
    draw.rectangle((190, 445, 240, 470), fill=shoe)
    draw.rectangle((215, 120, 285, 300), fill=shirt)
    draw.ellipse((225, 45, 300, 120), fill=skin)
    draw.polygon([(295, 82), (330, 92), (295, 103)], fill=skin)
    draw.line((275, 160, 315, 245), fill=skin, width=22)
    draw.line((315, 245, 355, 325), fill=skin, width=18)
    draw.line((265, 295, 290, 380), fill=pants, width=28)
    draw.line((290, 380, 315, 455), fill=pants, width=22)
    draw.rectangle((300, 445, 365, 470), fill=shoe)
    return img


def base_config(name: str = "character_001", variant: int = 0) -> dict:
    leg_extra = variant * 12
    return {
        "characterId": name,
        "skeletonType": "human",
        "viewMode": "left",
        "output": {"frameWidth": 512, "frameHeight": 512, "fps": 12, "scale": 1, "gifPreview": True},
        "partRegions": {
            "front": {
                "head": {"x": 220, "y": 45, "w": 72, "h": 72},
                "torso": {"x": 205, "y": 125, "w": 102, "h": 160},
            },
            "left": {
                "head": {"x": 225, "y": 45, "w": 105, "h": 75},
                "torso": {"x": 215, "y": 120, "w": 70, "h": 180},
                "frontUpperArm": {"x": 265, "y": 150, "w": 60, "h": 105},
                "frontLowerArm": {"x": 305, "y": 235, "w": 60, "h": 100},
                "frontHand": {"x": 345, "y": 305, "w": 35, "h": 35},
                "backUpperArm": {"x": 180, "y": 150, "w": 60, "h": 105},
                "backLowerArm": {"x": 165, "y": 235, "w": 45, "h": 95},
                "backHand": {"x": 165, "y": 305, "w": 35, "h": 35},
                "frontThigh": {"x": 255, "y": 285, "w": 55, "h": 105},
                "frontShin": {"x": 280, "y": 370, "w": 50, "h": 95 + leg_extra},
                "frontFoot": {"x": 300, "y": 440 + leg_extra, "w": 65, "h": 35},
                "backThigh": {"x": 200, "y": 285, "w": 55, "h": 105},
                "backShin": {"x": 190, "y": 370, "w": 50, "h": 95 + leg_extra},
                "backFoot": {"x": 190, "y": 440 + leg_extra, "w": 55, "h": 35},
            },
        },
        "manualCorrections": {
            "left": {
                "head": {"x": 0, "y": -4, "rotationOffset": 0, "scaleOffset": 1, "pivotX": 0, "pivotY": 0}
            }
        },
    }


def deep_update(target: dict, patch: dict) -> None:
    for key, value in patch.items():
        if value is None:
            target.pop(key, None)
            continue
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            deep_update(target[key], value)
        else:
            target[key] = value


class Phase1EngineTests(unittest.TestCase):
    def run_in_tmp(self, fn) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fn(Path(tmp))

    def assert_engine_error(self, pattern: str, fn) -> None:
        with self.assertRaisesRegex(EngineError, pattern):
            fn()

    def test_missing_views_folder(self) -> None:
        def case(tmp_path: Path) -> None:
            char_dir = write_character(tmp_path, omit={"views"})
            self.assert_engine_error("Missing views folder", lambda: FolderReader().read_character(char_dir))

        self.run_in_tmp(case)

    def test_missing_optional_directions_does_not_fail_reader(self) -> None:
        def case(tmp_path: Path) -> None:
            char_dir = write_character(tmp_path, omit={"front.png"})
            character_input = FolderReader().read_character(char_dir)
            self.assertEqual(character_input.available_directions, ["left"])
            self.assertIn("front", character_input.skipped_directions)

        self.run_in_tmp(case)

    def test_no_direction_images_fails(self) -> None:
        def case(tmp_path: Path) -> None:
            char_dir = write_character(tmp_path, omit={"front.png", "left.png"})
            self.assert_engine_error("No usable direction images", lambda: FolderReader().read_character(char_dir))

        self.run_in_tmp(case)

    def test_invalid_config_json(self) -> None:
        def case(tmp_path: Path) -> None:
            char_dir = tmp_path / "character_001"
            char_dir.mkdir()
            (char_dir / "config.json").write_text("{not json", encoding="utf-8")
            self.assert_engine_error("Invalid config.json", lambda: ConfigLoader().load(char_dir / "config.json"))

        self.run_in_tmp(case)

    def test_missing_part_regions(self) -> None:
        def case(tmp_path: Path) -> None:
            char_dir = write_character(tmp_path, config_patch={"partRegions": {"left": {"frontThigh": None}}})
            self.assert_engine_error(
                "Missing left part regions",
                lambda: Phase1Engine().build_character(char_dir, tmp_path / "output"),
            )

        self.run_in_tmp(case)

    def test_invalid_crop_region(self) -> None:
        def case(tmp_path: Path) -> None:
            char_dir = write_character(
                tmp_path,
                config_patch={"partRegions": {"left": {"head": {"x": 500, "y": 45, "w": 105, "h": 75}}}},
            )
            self.assert_engine_error(
                "Invalid crop region",
                lambda: Phase1Engine().build_character(char_dir, tmp_path / "output"),
            )

        self.run_in_tmp(case)

    def test_invalid_skeleton_correction(self) -> None:
        def case(tmp_path: Path) -> None:
            char_dir = write_character(
                tmp_path,
                config_patch={"manualCorrections": {"left": {"notReal": {"x": 1, "y": 0}}}},
            )
            self.assert_engine_error(
                "not a known part or joint",
                lambda: Phase1Engine().build_character(char_dir, tmp_path / "output"),
            )

        self.run_in_tmp(case)

    def test_phase1_success_exports_frames_sheet_gif_zip_metadata(self) -> None:
        def case(tmp_path: Path) -> None:
            char_dir = write_character(tmp_path)
            result = Phase1Engine().build_character(char_dir, tmp_path / "output")
            root = result.output_root
            expectations = {"front": ("idle",), "left": ("idle", "walk_stable", "walk_readable", "run", "jump")}
            expected_counts = {"idle": 12, "walk_stable": 12, "walk_readable": 12, "run": 12, "jump": 8}
            for direction, animations in expectations.items():
                for animation in animations:
                    direction_root = root / "directions" / direction
                    frame_dir = direction_root / "frames" / animation
                    self.assertTrue(frame_dir.exists())
                    self.assertEqual(len(list(frame_dir.glob("*.png"))), expected_counts[animation])
                    self.assertTrue((direction_root / "spritesheets" / f"{animation}_spritesheet.png").exists())
                    self.assertTrue((direction_root / "gif" / f"{animation}_preview.gif").exists())
            self.assertTrue((root / "debug" / "bone_transforms_walk.json").exists())
            self.assertTrue((root / "debug" / "pivot_debug.json").exists())
            self.assertTrue((root / "debug" / "animation_quality_report.json").exists())
            for name in ("character", "available_directions", "skipped_directions"):
                self.assertTrue((root / "metadata" / f"{name}.json").exists())
            self.assertTrue(result.zip_path.exists())
            with ZipFile(result.zip_path) as archive:
                names = set(archive.namelist())
            self.assertIn("directions/left/gif/walk_stable_preview.gif", names)
            self.assertIn("directions/left/gif/walk_readable_preview.gif", names)
            self.assertIn("metadata/character.json", names)

        self.run_in_tmp(case)

    def test_multi_character_walk_regression(self) -> None:
        def case(tmp_path: Path) -> None:
            for index in range(3):
                char_dir = write_character(tmp_path, name=f"test_human_0{index + 1}", variant=index)
                result = Phase1Engine().build_character(char_dir, tmp_path / "output")
                root = result.output_root
                self.assertTrue((root / "directions" / "left" / "gif" / "walk_stable_preview.gif").exists())
                self.assertTrue((root / "directions" / "left" / "gif" / "walk_readable_preview.gif").exists())
                self.assertTrue((root / "directions" / "left" / "spritesheets" / "walk_stable_spritesheet.png").exists())
                quality = json.loads((root / "debug" / "animation_quality_report.json").read_text(encoding="utf-8"))
                hard_failures = {
                    issue["issue"]
                    for issue in quality["left"]["issues"]
                    if issue["issue"] in {"invalid_parent_transform", "excessive_rotation", "excessive_foot_rotation"}
                    or issue["issue"].startswith("detached_")
                }
                self.assertFalse(hard_failures, quality["left"]["issues"])
                pivots = json.loads((root / "debug" / "pivot_debug.json").read_text(encoding="utf-8"))
                self.assertTrue(all(item["valid"] for item in pivots["left"]["parts"].values()))
                frame = Image.open(root / "directions" / "left" / "frames" / "walk_stable" / "walk_stable_001.png").convert("RGBA")
                arr = np.array(frame)
                opaque = arr[:, :, 3] > 10
                white = np.all(arr[:, :, :3] >= 245, axis=2) & opaque
                self.assertLess(float(white.sum() / max(1, opaque.sum())), 0.05)

        self.run_in_tmp(case)

    def test_generate_config_refuses_existing_without_force(self) -> None:
        def case(tmp_path: Path) -> None:
            char_dir = write_character(tmp_path)
            self.assert_engine_error(
                "Config already exists",
                lambda: ConfigGenerator().generate(char_dir, char_dir / "config.json"),
            )

        self.run_in_tmp(case)

    def test_generate_config_with_force_and_debug(self) -> None:
        def case(tmp_path: Path) -> None:
            char_dir = write_character(tmp_path, omit={"config.json"})
            config_path = char_dir / "config.json"
            ConfigGenerator().generate(char_dir, config_path, debug=True, force=True, output_root=tmp_path / "output")
            self.assertTrue(config_path.exists())
            payload = json.loads(config_path.read_text(encoding="utf-8"))
            self.assertIn("front", payload["partRegions"])
            self.assertIn("left", payload["partRegions"])
            self.assertIn("confidence", payload)
            self.assertIn("front", payload["confidence"])
            self.assertIn("left", payload["confidence"])
            self.assertTrue((tmp_path / "output" / "character_001" / "debug" / "front_regions.png").exists())
            self.assertTrue((tmp_path / "output" / "character_001" / "debug" / "left_regions.png").exists())
            self.assertTrue((tmp_path / "output" / "character_001" / "debug" / "front_skeleton.png").exists())
            self.assertTrue((tmp_path / "output" / "character_001" / "debug" / "left_skeleton.png").exists())

        self.run_in_tmp(case)

    def test_generate_config_auto_fix_writes_quality_parts_report_and_backups(self) -> None:
        def case(tmp_path: Path) -> None:
            char_dir = write_character(tmp_path, omit={"config.json"})
            config_path = char_dir / "config.json"
            ConfigGenerator().generate(
                char_dir,
                config_path,
                debug=True,
                auto_fix=True,
                force=True,
                output_root=tmp_path / "output",
            )
            payload = json.loads(config_path.read_text(encoding="utf-8"))
            self.assertIn("quality", payload)
            self.assertIn("front", payload["quality"])
            debug_root = tmp_path / "output" / "character_001" / "debug"
            self.assertTrue((debug_root / "validation_report.json").exists())
            self.assertTrue((debug_root / "extracted_parts" / "left" / "head.png").exists())
            self.assertTrue((char_dir / "config.generated.backup.json").exists())
            self.assertTrue((char_dir / "config.corrected.backup.json").exists())

        self.run_in_tmp(case)

    def test_generate_config_applies_corrections_and_learns_small_ratios(self) -> None:
        def case(tmp_path: Path) -> None:
            rules_path = Path(__file__).parent / "engine" / "config_learning" / "region_rules.json"
            previous_rules = rules_path.read_text(encoding="utf-8") if rules_path.exists() else None
            char_dir = write_character(tmp_path, omit={"config.json"})
            (char_dir / "corrections.json").write_text(
                json.dumps({"front": {"head": {"x": -5, "y": 2, "w": 4, "h": -3}}}),
                encoding="utf-8",
            )
            try:
                config_path = char_dir / "config.json"
                ConfigGenerator().generate(char_dir, config_path, auto_fix=True, force=True, output_root=tmp_path / "output")
                self.assertTrue(config_path.exists())
                self.assertTrue(rules_path.exists())
                rules = json.loads(rules_path.read_text(encoding="utf-8"))
                self.assertIn("head", rules["human"]["front"])
                self.assertLessEqual(abs(rules["human"]["front"]["head"]["xRatioDelta"]), 0.15)
            finally:
                if previous_rules is None:
                    rules_path.unlink(missing_ok=True)
                else:
                    rules_path.write_text(previous_rules, encoding="utf-8")

        self.run_in_tmp(case)

    def test_run_phase1_auto_generates_missing_config(self) -> None:
        def case(tmp_path: Path) -> None:
            char_dir = write_character(tmp_path, omit={"config.json"})
            completed = subprocess.run(
                [
                    sys.executable,
                    "run_phase1.py",
                    "--input",
                    str(char_dir),
                    "--output",
                    str(tmp_path / "output"),
                ],
                cwd=Path(__file__).parent,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertTrue((char_dir / "config.json").exists())
            self.assertTrue((tmp_path / "output" / "character_001" / "directions" / "left" / "gif" / "walk_stable_preview.gif").exists())
            self.assertTrue((tmp_path / "output" / "character_001" / "directions" / "left" / "gif" / "jump_preview.gif").exists())

        self.run_in_tmp(case)


if __name__ == "__main__":
    unittest.main()
