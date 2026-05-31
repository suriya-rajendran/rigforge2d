"""Generate approximate Phase 1 config.json from direction images.

Usage:
    python generate_config.py --input input\\character_001 --output input\\character_001\\config.json --debug
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from engine.config.generator import ConfigGenerator
from engine.core.models import EngineError


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate approximate Phase 1 config.json.")
    parser.add_argument("--input", required=True, type=Path, help="Character folder containing views/")
    parser.add_argument("--output", required=True, type=Path, help="Output config.json path")
    parser.add_argument("--debug", action="store_true", help="Write debug region preview images")
    parser.add_argument("--auto-fix", action="store_true", help="Trim generated boxes to visible pixels and write validation previews")
    parser.add_argument("--force", action="store_true", help="Overwrite existing config.json")
    parser.add_argument("--debug-output", type=Path, default=Path("output"), help="Debug output root")
    args = parser.parse_args()

    try:
        ConfigGenerator().generate(
            args.input,
            args.output,
            debug=args.debug,
            auto_fix=args.auto_fix,
            force=args.force,
            output_root=args.debug_output,
        )
    except EngineError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2

    print(f"config={args.output.resolve()}")
    if args.debug:
        print(f"debug={(args.debug_output / args.input.name / 'debug').resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
