"""Reproducible, public-domain synthetic test signals; no private recordings."""
from pathlib import Path

import numpy as np
import soundfile as sf


def make_fixture(kind: str, root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    path = root / "input.wav"
    if kind == "corrupt":
        path.write_bytes(b"Not a WAV file: controlled tool failure fixture.")
        return path
    rate = 48000 if kind == "rate48000" else 16000
    t = np.arange(2 * rate) / rate
    clean = 0.20 * np.sin(2*np.pi*220*t) + 0.08*np.sin(2*np.pi*440*t)
    audio = clean.copy()
    if kind == "silence":
        audio[:] = 0
    elif kind == "clipped":
        audio = np.clip(6*clean, -1, 1)
    elif kind == "quiet":
        audio = clean * 0.025
    elif kind in ("hum50", "hum60"):
        hz = 50 if kind == "hum50" else 60
        audio += 0.25 * np.sin(2*np.pi*hz*t)
    elif kind == "light_clipping":
        audio[1000:1032] = 1.0  # 0.1% known clipped samples: below V1 threshold.
    elif kind == "intentional60":
        audio = 0.20 * np.sin(2*np.pi*60*t)
    elif kind not in ("clean", "rate48000"):
        raise ValueError(f"Unknown fixture: {kind}")
    sf.write(path, audio, rate, subtype="PCM_16")
    return path
