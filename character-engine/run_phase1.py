"""CLI entry point for the backend-only Phase 1 engine.

Usage:
    .venv\\Scripts\\python.exe run_phase1.py --input input/character_001 --output output
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from engine.config.generator import ConfigGenerator
from engine.core.models import EngineError
from engine.core.phase1_engine import Phase1Engine


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Phase 1 folder-based character animation build.")
    parser.add_argument("--input", required=True, type=Path, help="Character folder containing views/ and optional config.json")
    parser.add_argument("--output", default=Path("output"), type=Path, help="Output root folder")
    parser.add_argument("--debug-config", action="store_true", help="Write config region debug previews when auto-generating config")
    args = parser.parse_args()

    try:
        config_path = args.input / "config.json"
        if not config_path.exists():
            print(f"[info] Missing config.json; generating approximate config at {config_path}")
            ConfigGenerator().generate(
                args.input,
                config_path,
                debug=args.debug_config,
                auto_fix=True,
                force=False,
                output_root=args.output,
            )
        result = Phase1Engine().build_character(args.input, args.output)
    except EngineError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2

    print(f"characterId={result.character_id}")
    print(f"output={result.output_root.resolve()}")
    print(f"zip={result.zip_path.resolve()}")
    for name, path in result.gifs.items():
        print(f"gif.{name}={path.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
