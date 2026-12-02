"""Bounded DSP measurements. No model-generated Python or shell commands."""
from __future__ import annotations

import hashlib
import math
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

MAX_SECONDS = 30
MAX_BYTES = 32 * 1024 * 1024


def resolve_audio(root: Path, name: str) -> Path:
    if not isinstance(name, str) or not name or Path(name).is_absolute():
        raise ValueError("Use a relative WAV path within the selected input folder")
    root = root.resolve()
    path = (root / name).resolve()
    if not path.is_relative_to(root) or path.suffix.lower() != ".wav":
        raise ValueError("Path is outside input folder or is not WAV")
    if not path.is_file():
        raise FileNotFoundError(name)
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("File exceeds 32 MiB limit")
    return path


def load(root: Path, name: str) -> tuple[np.ndarray, int]:
    path = resolve_audio(root, name)
    info = sf.info(path)
    if not 8000 <= info.samplerate <= 96000 or not 1 <= info.channels <= 2:
        raise ValueError("Only 8-96 kHz mono/stereo WAV is supported")
    if info.frames <= 0 or info.duration > MAX_SECONDS:
        raise ValueError("Audio must be nonempty and at most 30 seconds")
    samples, rate = sf.read(path, dtype="float64", always_2d=True)
    if not np.isfinite(samples).all() or np.max(np.abs(samples)) > 1.001:
        raise ValueError("Nonfinite or out-of-range samples")
    return samples, rate


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect(root: Path, name: str, target_rate: int | None = None) -> dict:
    samples, rate = load(root, name)
    peak = float(np.max(np.abs(samples)))
    rms = float(np.sqrt(np.mean(samples ** 2)))
    clip = float(np.mean(np.abs(samples) >= 0.999))
    frame = max(1, int(rate * 0.02))
    frame_rms = [float(np.sqrt(np.mean(samples[i:i+frame] ** 2)))
                 for i in range(0, len(samples), frame)]
    silent = sum(x < 0.001 for x in frame_rms) / len(frame_rms)
    flags = []
    if silent >= 0.95:
        flags.append("silence")
    elif rms < 0.01:
        flags.append("low_level")
    if clip >= 0.005:
        flags.append("clipping")
    if target_rate and rate != target_rate:
        flags.append("sample_rate")
    # Per-channel RMS avoids hiding an active stereo channel by averaging phase.
    thresholds = {
        "silence_frame_fraction": 0.95,
        "low_level_rms": 0.01,
        "clipping_fraction": 0.005,
    }
    return {"file": name, "sample_rate": rate, "channels": samples.shape[1],
            "duration_s": len(samples) / rate, "peak": peak, "rms": rms,
            "rms_dbfs": 20 * math.log10(max(rms, 1e-12)),
            "clipped_fraction": clip, "silent_frame_fraction": silent,
            "flags": flags, "thresholds": thresholds,
            "sha256": sha256(resolve_audio(root, name)),
            "note": "Silence is frame-energy based, not speech detection; clipping cannot be faithfully undone. Issue labels must use these thresholds, not an alternate loudness interpretation."}


def spectrum(root: Path, name: str) -> dict:
    samples, rate = load(root, name)
    # Average channel powers rather than waveforms: antiphase does not cancel.
    nperseg = min(len(samples), rate * 2)
    freq, power = signal.welch(samples, fs=rate, nperseg=nperseg, axis=0)
    power = np.mean(power, axis=1)
    band = (freq >= 20) & (freq <= min(4000, rate / 2))
    total = max(float(np.sum(power[band])), 1e-20)
    hums = []
    ratios = {}
    for hz in (50, 60):
        ratio = float(np.sum(power[np.abs(freq-hz) <= 1.5]) / total)
        ratios[str(hz)] = ratio
        if ratio >= 0.12:
            hums.append(hz)
    return {"file": name, "hum_candidates_hz": hums,
            "band_power_fractions": ratios,
            "flags": ["hum"] if hums else [],
            "note": "A strong 50/60 Hz component is a candidate, not proof of electrical interference."}


def _downsample(values: np.ndarray, max_points: int) -> np.ndarray:
    if len(values) <= max_points:
        return values
    edges = np.linspace(0, len(values), max_points + 1).astype(int)
    return np.array([float(np.mean(values[edges[i]:edges[i + 1]])) for i in range(max_points)])


def waveform_preview(root: Path, name: str, max_points: int = 2400) -> dict:
    """Downsampled mono waveform for browser visualization."""
    samples, rate = load(root, name)
    mono = np.mean(samples, axis=1)
    points = _downsample(mono, max_points)
    return {
        "file": name,
        "sample_rate": rate,
        "channels": int(samples.shape[1]),
        "duration_s": len(samples) / rate,
        "points": [float(x) for x in points],
        "peak": float(np.max(np.abs(mono))),
        "rms": float(np.sqrt(np.mean(mono ** 2))),
    }


def spectrum_preview(root: Path, name: str, max_points: int = 512) -> dict:
    """Welch spectrum series (dB) plus hum diagnostics for browser plots."""
    samples, rate = load(root, name)
    nperseg = min(len(samples), rate * 2)
    freq, power = signal.welch(samples, fs=rate, nperseg=nperseg, axis=0)
    power = np.mean(power, axis=1)
    mask = (freq >= 20) & (freq <= min(4000, rate / 2))
    freq_b, power_b = freq[mask], power[mask]
    if len(freq_b) > max_points:
        idx = np.linspace(0, len(freq_b) - 1, max_points).astype(int)
        freq_b, power_b = freq_b[idx], power_b[idx]
    power_db = 10 * np.log10(np.maximum(power_b, 1e-20))
    diagnostics = spectrum(root, name)
    return {
        "file": name,
        "sample_rate": rate,
        "freq_hz": [float(x) for x in freq_b],
        "power_db": [float(x) for x in power_db],
        "hum_candidates_hz": diagnostics["hum_candidates_hz"],
        "band_power_fractions": diagnostics["band_power_fractions"],
        "flags": diagnostics["flags"],
        "note": diagnostics["note"],
    }


def transform(root: Path, name: str, operation: str, value: float) -> tuple[np.ndarray, int]:
    samples, rate = load(root, name)
    if not math.isfinite(value):
        raise ValueError("Parameter must be finite")
    if operation == "gain":
        if not -12 <= value <= 12:
            raise ValueError("Gain must be between -12 and +12 dB")
        samples = samples * 10 ** (value / 20)
        if float(np.max(np.abs(samples))) > 0.99:
            raise ValueError("Gain would exceed the 0.99 safety ceiling; no output written")
    elif operation == "notch":
        if value not in (50, 60):
            raise ValueError("Only 50/60 Hz notch supported")
        if len(samples) < 64:
            raise ValueError("Too few samples for notch filtering")
        b, a = signal.iirnotch(value, Q=30, fs=rate)
        samples = signal.filtfilt(b, a, samples, axis=0)
    elif operation == "resample":
        if value not in (16000, 22050, 44100, 48000):
            raise ValueError("Unsupported target rate")
        divisor = math.gcd(rate, int(value))
        samples = signal.resample_poly(samples, int(value)//divisor, rate//divisor, axis=0)
        rate = int(value)
    else:
        raise ValueError("Unknown repair operation")
    if np.max(np.abs(samples)) > 1:
        raise ValueError("Processing would overflow; no output written")
    return samples, rate
