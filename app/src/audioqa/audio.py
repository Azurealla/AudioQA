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


def _edge_silence(samples: np.ndarray, rate: int) -> tuple[float, float, float]:
    """Leading, trailing, and longest internal quiet span, in seconds."""
    mono = np.max(np.abs(samples), axis=1)
    frame = max(1, int(rate * 0.02))
    quiet = []
    for i in range(0, len(mono), frame):
        chunk = mono[i:i + frame]
        quiet.append(float(np.sqrt(np.mean(chunk ** 2))) < 0.0015)
    if not quiet:
        return 0.0, 0.0, 0.0
    lead = 0
    while lead < len(quiet) and quiet[lead]:
        lead += 1
    trail = 0
    while trail < len(quiet) and quiet[-1 - trail]:
        trail += 1
    longest = 0
    run = 0
    # Internal runs exclude a leading or trailing span that reaches the edge.
    for idx, flag in enumerate(quiet):
        if flag:
            run += 1
        else:
            if idx - run > 0 and idx < len(quiet):
                longest = max(longest, run)
            run = 0
    if run and trail < len(quiet) and lead < len(quiet):
        longest = max(longest, 0)
    step = frame / rate
    return lead * step, trail * step, longest * step


def inspect(root: Path, name: str, target_rate: int | None = None) -> dict:
    samples, rate = load(root, name)
    peak = float(np.max(np.abs(samples)))
    rms = float(np.sqrt(np.mean(samples ** 2)))
    clip = float(np.mean(np.abs(samples) >= 0.999))
    frame = max(1, int(rate * 0.02))
    frame_rms = [float(np.sqrt(np.mean(samples[i:i+frame] ** 2)))
                 for i in range(0, len(samples), frame)]
    silent = sum(x < 0.001 for x in frame_rms) / len(frame_rms)
    lead_s, trail_s, internal_s = _edge_silence(samples, rate)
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
            "leading_silence_s": lead_s, "trailing_silence_s": trail_s,
            "longest_internal_silence_s": internal_s,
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
    peaks = []
    if len(mono):
        buckets = min(max_points, len(mono))
        edges = np.linspace(0, len(mono), buckets + 1).astype(int)
        for i in range(buckets):
            chunk = mono[edges[i]:max(edges[i] + 1, edges[i + 1])]
            peaks.append([float(np.min(chunk)), float(np.max(chunk))])
    return {
        "file": name,
        "sample_rate": rate,
        "channels": int(samples.shape[1]),
        "duration_s": len(samples) / rate,
        "points": [float(x) for x in points],
        "peaks": peaks,
        "peak": float(np.max(np.abs(mono))),
        "rms": float(np.sqrt(np.mean(mono ** 2))),
    }


def spectrum_preview(root: Path, name: str, max_points: int = 512, full_band: bool = False) -> dict:
    """Welch spectrum series (dB) plus hum diagnostics for browser plots."""
    samples, rate = load(root, name)
    nperseg = min(len(samples), rate * 2)
    freq, power = signal.welch(samples, fs=rate, nperseg=nperseg, axis=0)
    power = np.mean(power, axis=1)
    upper = min(rate / 2, 16000) if full_band else min(4000, rate / 2)
    mask = (freq >= 20) & (freq <= upper)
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
        "max_hz": float(upper),
    }


def describe_change(operation: str, value: float, source_rate: int | None = None) -> str:
    if operation == "resample":
        src = f"{source_rate} Hz" if source_rate else "source rate"
        return f"Resample {src} to {int(value)} Hz"
    if operation == "notch":
        return f"Notch {int(value)} Hz"
    if operation == "gain":
        return f"Gain {value:+g} dB"
    if operation == "normalize":
        return f"Normalize peak to {value:g}"
    if operation == "trim_silence":
        if int(value) == 1:
            return "Silence trim (leading/trailing and long internal silences)"
        return "Silence trim (leading/trailing)"
    if operation == "declip":
        return "Declip: soften clipped peaks (original peaks cannot be restored)"
    return f"{operation} {value}"


def preview_metrics(root: Path, name: str, operation: str, value: float) -> dict:
    """Measure a proposed edit in memory. Does not write audio."""
    samples, rate = transform(root, name, operation, value)
    source, source_rate = load(root, name)
    return {
        "file": name,
        "operation": operation,
        "value": value,
        "change_summary": describe_change(operation, value, source_rate),
        "source_sample_rate": source_rate,
        "output_sample_rate": rate,
        "source_duration_s": len(source) / source_rate,
        "output_duration_s": len(samples) / rate,
        "source_peak": float(np.max(np.abs(source))),
        "output_peak": float(np.max(np.abs(samples))),
        "written": False,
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
    elif operation == "normalize":
        if not 0.1 <= value <= 0.95:
            raise ValueError("Normalize target peak must be between 0.1 and 0.95")
        peak = float(np.max(np.abs(samples)))
        if peak < 1e-6:
            raise ValueError("Cannot normalize near-silent audio")
        samples = samples * (value / peak)
    elif operation == "trim_silence":
        if int(value) not in (0, 1) or float(value) not in (0.0, 1.0):
            raise ValueError("Silence trim value must be 0 (edges) or 1 (edges and long internal gaps)")
        samples = _trim_silence(samples, rate, internal=int(value) == 1)
    elif operation == "declip":
        samples = _soften_clipped(samples)
    else:
        raise ValueError("Unknown repair operation")
    if np.max(np.abs(samples)) > 1:
        raise ValueError("Processing would overflow; no output written")
    return samples, rate


def _trim_silence(samples: np.ndarray, rate: int, *, internal: bool) -> np.ndarray:
    mono = np.max(np.abs(samples), axis=1)
    frame = max(1, int(rate * 0.02))
    quiet = []
    for i in range(0, len(mono), frame):
        chunk = mono[i:i + frame]
        quiet.append(float(np.sqrt(np.mean(chunk ** 2))) < 0.0015)
    if not quiet or all(quiet):
        raise ValueError("Nothing to trim: recording is silent or has no quiet edges")
    pad = max(1, int(0.05 * rate))
    lead = 0
    while lead < len(quiet) and quiet[lead]:
        lead += 1
    trail = 0
    while trail < len(quiet) and quiet[-1 - trail]:
        trail += 1
    start = max(0, lead * frame - pad)
    end = len(samples) - max(0, trail * frame - pad)
    if end <= start:
        raise ValueError("Silence trim would remove the entire recording")
    kept = samples[start:end]
    if internal:
        # Rebuild from the trimmed buffer, shortening long internal quiet runs.
        mono_k = np.max(np.abs(kept), axis=1)
        quiet_k = []
        for i in range(0, len(mono_k), frame):
            chunk = mono_k[i:i + frame]
            quiet_k.append(float(np.sqrt(np.mean(chunk ** 2))) < 0.0015)
        min_run = max(1, int(0.45 / 0.02))
        keep_frames = max(1, int(0.12 / 0.02))
        pieces = []
        i = 0
        n = len(quiet_k)
        while i < n:
            if not quiet_k[i]:
                j = i + 1
                while j < n and not quiet_k[j]:
                    j += 1
                pieces.append(kept[i * frame:min(len(kept), j * frame)])
                i = j
                continue
            j = i + 1
            while j < n and quiet_k[j]:
                j += 1
            run = j - i
            span = kept[i * frame:min(len(kept), j * frame)]
            if run >= min_run and len(span) > keep_frames * frame:
                pieces.append(span[: keep_frames * frame])
            else:
                pieces.append(span)
            i = j
        if pieces:
            kept = np.concatenate(pieces, axis=0)
    removed = len(samples) - len(kept)
    if removed < int(0.04 * rate):
        raise ValueError("No leading, trailing, or long internal silence to remove")
    if len(kept) < 1:
        raise ValueError("Silence trim produced empty audio")
    return kept


def _soften_clipped(samples: np.ndarray) -> np.ndarray:
    """Round flat clipped plateaus. This cannot restore the original peaks."""
    out = np.array(samples, dtype=np.float64, copy=True)
    changed = False
    for ch in range(out.shape[1]):
        x = out[:, ch]
        clipped = np.abs(x) >= 0.999
        clipped = np.abs(x) >= 0.98
        if not np.any(clipped):
            continue
        changed = True
        i = 0
        n = len(x)
        while i < n:
            if not clipped[i]:
                i += 1
                continue
            j = i + 1
            while j < n and clipped[j]:
                j += 1
            left = x[i - 1] if i > 0 else 0.0
            right = x[j] if j < n else 0.0
            width = j - i
            sign = 1.0 if x[i] >= 0 else -1.0
            for k in range(width):
                # Cosine ease from the neighboring sample toward a softened plateau.
                t = (k + 1) / (width + 1)
                ease = 0.5 - 0.5 * math.cos(math.pi * t)
                neighbor = left if k < width / 2 else right
                shaped = sign * (0.92 + 0.06 * math.sin(math.pi * t))
                x[i + k] = 0.65 * shaped + 0.35 * (neighbor * (1 - ease) + shaped * ease)
            i = j
        # Keep a little headroom so the softened result is not still at the rail.
        peak = float(np.max(np.abs(x)))
        if peak > 0.98:
            x *= 0.98 / peak
        out[:, ch] = x
    if not changed:
        raise ValueError("No clipped samples to soften")
    return out
