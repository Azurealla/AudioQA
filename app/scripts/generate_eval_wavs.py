"""Materialize the 20-case evaluation audio fixtures under data/eval_cases_wav/.

Usage (from app/):
  python scripts/generate_eval_wavs.py
  python scripts/generate_eval_wavs.py --out /tmp/audioqa-suite
  python scripts/generate_eval_wavs.py --all-recipes
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evaluation"))
from fixtures import (  # noqa: E402
    BATCHES,
    RECIPES,
    SEED,
    fixture_kinds_for_cases,
    materialize_suite,
    resolve_recipe,
)


DEFAULT_OUT = Path(__file__).resolve().parents[1] / "data" / "eval_cases_wav"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUT,
        help="Output directory for generated fixture folders (default: data/eval_cases_wav)",
    )
    parser.add_argument(
        "--all-recipes",
        action="store_true",
        help="Write every non-alias recipe and batch (legacy eval_suite breadth), not only cases.json fixtures",
    )
    args = parser.parse_args()
    kinds = None if args.all_recipes else fixture_kinds_for_cases()
    written = materialize_suite(args.out, kinds=kinds)
    if kinds is None:
        recipe_names = sorted(
            name for name, value in RECIPES.items() if not isinstance(value, str)
        )
        batch_names = sorted(BATCHES)
    else:
        recipe_names = sorted(
            name
            for name in kinds
            if name in RECIPES and not isinstance(RECIPES[name], str)
        )
        batch_names = sorted(name for name in kinds if name in BATCHES)
    manifest = {
        "seed": SEED,
        "scope": "all_recipes" if args.all_recipes else "cases_json_20",
        "recipes": {name: resolve_recipe(name) for name in recipe_names},
        "batches": {name: BATCHES[name] for name in batch_names},
        "files": [
            str(path.relative_to(args.out)) if path.is_relative_to(args.out) else str(path)
            for path in written
        ],
    }
    (args.out / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Wrote {len(written)} paths under {args.out} (SEED={SEED})")
    print(f"Manifest: {args.out / 'manifest.json'}")


if __name__ == "__main__":
    main()
