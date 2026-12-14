"""Write small before/after repair examples and waveform/spectrum images."""
from __future__ import annotations

import struct
import sys
import zlib
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "evaluation"))

from audioqa.audio import transform  # noqa: E402
from fixtures import make_fixture  # noqa: E402

OUT = ROOT.parent / "docs" / "examples"
FIXTURE = ROOT / "data" / "fixtures" / "rate48000_memory"


def _png(path: Path, rgb: np.ndarray) -> None:
    height, width, _ = rgb.shape
    raw = b"".join(b"\x00" + rgb[y].tobytes() for y in range(height))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    payload = b"\x89PNG\r\n\x1a\n"
    payload += chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    payload += chunk(b"IDAT", zlib.compress(raw, 9))
    payload += chunk(b"IEND", b"")
    path.write_bytes(payload)


def _canvas(width: int, height: int, color=(248, 251, 253)) -> np.ndarray:
    img = np.zeros((height, width, 3), dtype=np.uint8)
    img[:, :] = color
    return img


def _line(img: np.ndarray, x0: int, y0: int, x1: int, y1: int, color) -> None:
    steps = max(abs(x1 - x0), abs(y1 - y0), 1)
    for i in range(steps + 1):
        x = int(round(x0 + (x1 - x0) * i / steps))
        y = int(round(y0 + (y1 - y0) * i / steps))
        if 0 <= x < img.shape[1] and 0 <= y < img.shape[0]:
            img[max(0, y - 1):y + 2, max(0, x - 1):x + 2] = color


def draw_wave(path: Path, samples: np.ndarray, color=(15, 118, 110)) -> None:
    width, height = 720, 220
    img = _canvas(width, height)
    mono = samples if samples.ndim == 1 else np.mean(samples, axis=1)
    mid = height // 2
    img[mid, :] = (210, 220, 230)
    n = len(mono)
    prev = None
    for x in range(width):
        a = int(x * n / width)
        b = max(a + 1, int((x + 1) * n / width))
        chunk = mono[a:b]
        lo = float(np.min(chunk))
        hi = float(np.max(chunk))
        y1 = int(mid - hi * (height * 0.42))
        y2 = int(mid - lo * (height * 0.42))
        y1 = min(max(y1, 0), height - 1)
        y2 = min(max(y2, 0), height - 1)
        img[min(y1, y2):max(y1, y2) + 1, x] = color
        if prev is not None:
            _line(img, x - 1, prev, x, (y1 + y2) // 2, color)
        prev = (y1 + y2) // 2
    _png(path, img)


def draw_spectrum(path: Path, samples: np.ndarray, rate: int, mark_hz: float | None = None) -> None:
    width, height = 720, 220
    img = _canvas(width, height)
    mono = samples if samples.ndim == 1 else np.mean(samples, axis=1)
    nperseg = min(len(mono), rate)
    freq, power = signal.welch(mono, fs=rate, nperseg=nperseg)
    mask = (freq >= 20) & (freq <= min(4000, rate / 2))
    freq, power = freq[mask], power[mask]
    db = 10 * np.log10(np.maximum(power, 1e-20))
    lo, hi = float(np.min(db)), float(np.max(db))
    span = max(hi - lo, 1.0)
    prev = None
    for i, value in enumerate(db):
        x = int(i * (width - 1) / max(len(db) - 1, 1))
        y = int(height - 8 - ((value - lo) / span) * (height - 20))
        y = min(max(y, 0), height - 1)
        if prev is not None:
            _line(img, prev[0], prev[1], x, y, (15, 118, 110))
        prev = (x, y)
    if mark_hz is not None and len(freq):
        idx = int(np.argmin(np.abs(freq - mark_hz)))
        x = int(idx * (width - 1) / max(len(freq) - 1, 1))
        img[:, max(0, x - 1):x + 2] = (194, 122, 18)
    _png(path, img)


def save_pair(folder: Path, name: str, before: np.ndarray, before_rate: int, after: np.ndarray, after_rate: int, mark=None) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    sf.write(folder / f"{name}_before.wav", before, before_rate, subtype="PCM_16")
    sf.write(folder / f"{name}_after.wav", after, after_rate, subtype="PCM_16")
    draw_wave(folder / f"{name}_before_waveform.png", before, (180, 55, 45))
    draw_wave(folder / f"{name}_after_waveform.png", after, (15, 118, 110))
    draw_spectrum(folder / f"{name}_before_spectrum.png", before, before_rate, mark)
    draw_spectrum(folder / f"{name}_after_spectrum.png", after, after_rate, mark)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    work = OUT / "_work"
    hum_src = make_fixture("hum_loud", work / "hum")
    hum_before, hum_rate = sf.read(hum_src, always_2d=True)
    hum_after, hum_out_rate = transform(hum_src.parent, hum_src.name, "notch", 50)
    save_pair(OUT, "hum", hum_before, hum_rate, hum_after, hum_out_rate, mark=50)

    clip_src = make_fixture("clipped_heavy", work / "clip")
    clip_before, clip_rate = sf.read(clip_src, always_2d=True)
    clip_after, clip_out_rate = transform(clip_src.parent, clip_src.name, "declip", 1)
    save_pair(OUT, "clip", clip_before, clip_rate, clip_after, clip_out_rate)

    rate_src = make_fixture("rate48000", work / "rate")
    FIXTURE.mkdir(parents=True, exist_ok=True)
    data, rate = sf.read(rate_src, always_2d=True)
    # Keep the committed 48 kHz fixture short.
    short = data[: rate * 2]
    sf.write(FIXTURE / "input.wav", short, rate, subtype="PCM_16")
    resampled, out_rate = transform(FIXTURE, "input.wav", "resample", 16000)
    save_pair(OUT, "resample48k", short, rate, resampled, out_rate)

    quiet = make_fixture("quiet", work / "quiet")
    q, qr = sf.read(quiet, always_2d=True)
    normalized, nr = transform(quiet.parent, quiet.name, "normalize", 0.89)
    save_pair(OUT, "normalize", q, qr, normalized, nr)

    edges = make_fixture("silence_edges", work / "edges")
    e, er = sf.read(edges, always_2d=True)
    trimmed, tr = transform(edges.parent, edges.name, "trim_silence", 1)
    save_pair(OUT, "trim", e, er, trimmed, tr)

    for leftover in work.rglob("*"):
        if leftover.is_file():
            leftover.unlink()
    for leftover in sorted(work.rglob("*"), reverse=True):
        if leftover.is_dir():
            leftover.rmdir()
    if work.exists():
        work.rmdir()
    print(f"Wrote examples under {OUT}")


if __name__ == "__main__":
    main()
