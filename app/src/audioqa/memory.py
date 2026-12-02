"""One cross-run memory rule: preferred target sample rate.

Rule: keep the last user-supplied or approved resample target rate across runs
so a later diagnosis can surface the remembered preference. The value is never
an automatic write authorization. Clear or overwrite it via CLI, env path, or
editing the JSON file.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path

ALLOWED_RATES = {16000, 22050, 44100, 48000}
MEMORY_VERSION = 1


def default_path() -> Path:
    override = os.getenv("AUDIOQA_MEMORY_PATH")
    if override:
        return Path(override).expanduser().resolve()
    return (Path.home() / ".audioqa" / "memory.json").resolve()


def _write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    os.replace(temp, path)


def load(path: Path | None = None) -> dict:
    target = path or default_path()
    if not target.is_file():
        return {"version": MEMORY_VERSION, "preferred_target_rate": None, "updated_at": None, "path": str(target)}
    data = json.loads(target.read_text(encoding="utf-8"))
    rate = data.get("preferred_target_rate")
    if rate is not None and rate not in ALLOWED_RATES:
        rate = None
    return {
        "version": MEMORY_VERSION,
        "preferred_target_rate": rate,
        "updated_at": data.get("updated_at"),
        "path": str(target),
    }


def save(preferred_target_rate: int | None, path: Path | None = None) -> dict:
    if preferred_target_rate is not None and preferred_target_rate not in ALLOWED_RATES:
        raise ValueError("Unsupported preferred target rate")
    target = path or default_path()
    payload = {
        "version": MEMORY_VERSION,
        "preferred_target_rate": preferred_target_rate,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "rule": (
            "Remember the last user-supplied or approved resample target rate. "
            "It is advisory only and never authorizes writes. Delete or overwrite "
            "this file, or run --clear-memory / --set-memory-target-rate."
        ),
    }
    _write(target, payload)
    return {**payload, "path": str(target)}


def clear(path: Path | None = None) -> dict:
    return save(None, path)


def remember_from_run(state: dict, path: Path | None = None) -> dict | None:
    """Update memory after a completed run when a trusted target is known."""
    rate = state.get("target_rate")
    if rate not in ALLOWED_RATES:
        return None
    approved_resample = any(
        x.get("approved") and x.get("operation") == "resample"
        for x in state.get("approvals", [])
    )
    if state.get("target_rate_source") == "cli" or approved_resample:
        return save(rate, path)
    return None
