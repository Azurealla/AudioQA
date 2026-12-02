"""Materialize the parameterized 20-case WAV suite under data/eval_suite/.

Usage (from app/):
  python scripts/generate_eval_wavs.py
  python scripts/generate_eval_wavs.py --out /tmp/audioqa-suite
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evaluation"))
from fixtures import BATCHES, RECIPES, materialize_suite, resolve_recipe  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "data" / "eval_suite",
        help="Output directory for generated WAV folders",
    )
    args = parser.parse_args()
    written = materialize_suite(args.out)
    manifest = {
        "recipes": {
            name: resolve_recipe(name)
            for name, value in RECIPES.items()
            if not isinstance(value, str)
        },
        "batches": BATCHES,
        "files": [str(path.relative_to(args.out)) if path.is_relative_to(args.out) else str(path)
                  for path in written],
    }
    (args.out / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Wrote {len(written)} audio paths under {args.out}")
    print(f"Manifest: {args.out / 'manifest.json'}")


if __name__ == "__main__":
    main()
