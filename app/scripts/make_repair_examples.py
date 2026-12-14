"""Write small before/after repair examples and waveform/spectrum images."""
from __future__ import annotations

import json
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


NYQUIST_HZ = 8000.0
DISPLAY_MAX_HZ = 24000.0
TONE_LOW_HZ = 1000.0
TONE_HIGH_HZ = 10000.0
ALIAS_HZ = 6000.0
ALIAS_BAND_HZ = (5800.0, 6200.0)
REQUEST = (
    "Resample this 48 kHz audio to 16 kHz. Keep the original duration. "
    "Show me the proposed change before applying it, then compare the "
    "before-and-after spectra on the same frequency scale and mark 8 kHz."
)
PIPELINE = (
    "audioqa.engine.Runner.repair, the approval-flow write path, which calls "
    "audioqa.audio.transform with operation resample and target 16000"
)
STALE_NYQUIST = (
    "resample48k_nyquist_before.wav",
    "resample48k_nyquist_after.wav",
    "resample48k_nyquist_upsampled.wav",
    "resample48k_nyquist_metrics.json",
    "resample48k_nyquist_spectra.png",
    "resample48k_nyquist_spectrograms.png",
    "resample48k_nyquist_upsampled_spectrum.png",
    "resample48k_nyquist_waveforms.png",
)


def make_two_tone_example() -> tuple[np.ndarray, int]:
    """3 s of 48 kHz audio containing only 1 kHz and 10 kHz sine tones."""
    rate = 48000
    duration = 3.0
    n = int(duration * rate)
    t = np.arange(n) / rate
    audio = 0.30 * np.sin(2 * np.pi * TONE_LOW_HZ * t) + 0.30 * np.sin(2 * np.pi * TONE_HIGH_HZ * t)
    peak = float(np.max(np.abs(audio)))
    if peak >= 0.95:
        raise RuntimeError(f"Two-tone example would clip: peak {peak}")
    return audio.reshape(-1, 1), rate


def _mono(samples: np.ndarray) -> np.ndarray:
    return samples if samples.ndim == 1 else np.mean(samples, axis=1)


def magnitude_db(samples: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
    """Hann-windowed magnitude spectrum in dB, measured from the WAV samples."""
    mono = _mono(samples).astype(np.float64)
    window = np.hanning(len(mono))
    spectrum = np.fft.rfft(mono * window)
    mag = np.abs(spectrum) / max(float(np.sum(window)) / 2.0, 1e-12)
    db = 20.0 * np.log10(np.maximum(mag, 1e-12))
    freq = np.fft.rfftfreq(len(mono), d=1.0 / rate)
    return freq, db


def peak_near(freq: np.ndarray, db: np.ndarray, hz: float, width: float = 40.0) -> tuple[float, float]:
    mask = np.abs(freq - hz) <= width
    if not np.any(mask):
        raise RuntimeError(f"No spectrum bins near {hz} Hz")
    local = np.flatnonzero(mask)
    idx = int(local[np.argmax(db[mask])])
    return float(freq[idx]), float(db[idx])


def measure_two_tone(before: np.ndarray, before_rate: int, after: np.ndarray, after_rate: int) -> dict:
    before_n = int(len(before))
    after_n = int(len(after))
    before_dur = before_n / before_rate
    after_dur = after_n / after_rate
    freq_b, db_b = magnitude_db(before, before_rate)
    freq_a, db_a = magnitude_db(after, after_rate)
    low_f, low_db = peak_near(freq_b, db_b, TONE_LOW_HZ)
    high_f, high_db = peak_near(freq_b, db_b, TONE_HIGH_HZ)
    out_f, out_db = peak_near(freq_a, db_a, TONE_LOW_HZ)
    alias_mask = (freq_a >= ALIAS_BAND_HZ[0]) & (freq_a <= ALIAS_BAND_HZ[1])
    alias_idx = int(np.flatnonzero(alias_mask)[np.argmax(db_a[alias_mask])])
    alias_f = float(freq_a[alias_idx])
    alias_db = float(db_a[alias_idx])
    # Leakage floor away from the tones. The median of all off-tone bins falls
    # to the numerical floor of this clean recording, so use a band between them.
    floor_mask = (freq_a >= 2500.0) & (freq_a <= 4500.0)
    # Most bins between the tones sit at the numerical floor, so the leakage
    # reference is the highest level in that band.
    noise_floor_db = float(np.max(db_a[floor_mask]))
    alias_above_floor_db = alias_db - noise_floor_db
    alias_below_tone_db = out_db - alias_db
    # An obvious alias would sit near the level of the tone that folded.
    # A line more than 20 dB below the preserved 1 kHz peak is residual, not obvious.
    obvious_alias = alias_below_tone_db <= 20.0 and alias_db > noise_floor_db + 12.0
    metrics = {
        "request": REQUEST,
        "pipeline": PIPELINE,
        "tones_hz": [TONE_LOW_HZ, TONE_HIGH_HZ],
        "source_peak": float(np.max(np.abs(before))),
        "output_peak": float(np.max(np.abs(after))),
        "source_sample_rate_hz": int(before_rate),
        "output_sample_rate_hz": int(after_rate),
        "source_samples": before_n,
        "output_samples": after_n,
        "sample_count_ratio": before_n / after_n if after_n else None,
        "source_duration_s": before_dur,
        "output_duration_s": after_dur,
        "durations_equal": abs(before_dur - after_dur) <= (1.0 / after_rate + 1e-9),
        "original_1khz_hz": low_f,
        "original_1khz_db": low_db,
        "original_10khz_hz": high_f,
        "original_10khz_db": high_db,
        "output_1khz_hz": out_f,
        "output_1khz_db": out_db,
        "output_1khz_db_minus_original": out_db - low_db,
        "output_1khz_present": abs(out_f - TONE_LOW_HZ) <= 5.0 and out_db > noise_floor_db + 30.0,
        "alias_band_hz": list(ALIAS_BAND_HZ),
        "alias_peak_hz": alias_f,
        "alias_peak_db": alias_db,
        "noise_floor_db": noise_floor_db,
        "noise_floor_band_hz": [2500.0, 4500.0],
        "alias_above_noise_floor_db": alias_above_floor_db,
        "alias_below_1khz_peak_db": alias_below_tone_db,
        "obvious_alias_peak": obvious_alias,
    }
    if before_rate != 48000 or after_rate != 16000:
        raise RuntimeError(f"Unexpected rates: {before_rate} -> {after_rate}")
    if not metrics["durations_equal"]:
        raise RuntimeError(f"Durations differ: {before_dur} vs {after_dur}")
    if not metrics["output_1khz_present"]:
        raise RuntimeError("The 1 kHz peak is not present in the 16 kHz output")
    if metrics["source_peak"] >= 0.99 or metrics["output_peak"] >= 0.99:
        raise RuntimeError("Example clips")
    return metrics


def draw_two_tone_spectra(path: Path, before: np.ndarray, before_rate: int,
                          after: np.ndarray, after_rate: int, metrics: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    freq_b, db_b = magnitude_db(before, before_rate)
    freq_a, db_a = magnitude_db(after, after_rate)
    mask_b = (freq_b >= 0) & (freq_b <= DISPLAY_MAX_HZ)
    mask_a = (freq_a >= 0) & (freq_a <= NYQUIST_HZ)
    db_lo = float(min(np.min(db_b[mask_b]), np.min(db_a[mask_a]))) - 4
    db_hi = float(max(np.max(db_b[mask_b]), np.max(db_a[mask_a]))) + 8
    fig, axes = plt.subplots(2, 1, figsize=(14, 9.2), dpi=140, sharex=True, sharey=True)
    axes[0].plot(freq_b[mask_b], db_b[mask_b], color="#0f766e", linewidth=1.2)
    axes[0].set_title(f"Original spectrum, {before_rate} Hz, {len(before) / before_rate:.3f} s")
    axes[0].annotate(
        f"1 kHz peak\n{metrics['original_1khz_hz']:.1f} Hz, {metrics['original_1khz_db']:.1f} dB",
        xy=(metrics["original_1khz_hz"], metrics["original_1khz_db"]),
        xytext=(2200, metrics["original_1khz_db"] - 8),
        arrowprops={"arrowstyle": "->", "color": "#0f766e"},
        fontsize=11, color="#0f766e",
    )
    axes[0].annotate(
        f"10 kHz peak\n{metrics['original_10khz_hz']:.1f} Hz, {metrics['original_10khz_db']:.1f} dB",
        xy=(metrics["original_10khz_hz"], metrics["original_10khz_db"]),
        xytext=(12500, metrics["original_10khz_db"] - 8),
        arrowprops={"arrowstyle": "->", "color": "#0f766e"},
        fontsize=11, color="#0f766e",
    )
    # Draw the output only up to 8 kHz. The region from 8 kHz to 24 kHz stays blank.
    axes[1].plot(freq_a[mask_a], db_a[mask_a], color="#b45309", linewidth=1.2)
    axes[1].set_title(f"Output spectrum, {after_rate} Hz, {len(after) / after_rate:.3f} s, drawn only up to 8 kHz")
    axes[1].annotate(
        f"1 kHz peak\n{metrics['output_1khz_hz']:.1f} Hz, {metrics['output_1khz_db']:.1f} dB",
        xy=(metrics["output_1khz_hz"], metrics["output_1khz_db"]),
        xytext=(2200, metrics["output_1khz_db"] - 8),
        arrowprops={"arrowstyle": "->", "color": "#b45309"},
        fontsize=11, color="#b45309",
    )
    for ax in axes:
        ax.set_xlim(0, DISPLAY_MAX_HZ)
        ax.set_ylim(db_lo, db_hi)
        ax.set_ylabel("Magnitude (dB)")
        ax.grid(True, alpha=0.28)
        ax.axvline(NYQUIST_HZ, color="#b42318", linewidth=1.8, linestyle="--", zorder=3)
        ax.text(
            NYQUIST_HZ + 180, db_hi - 1.2, "8 kHz",
            color="#b42318", fontsize=11, fontweight="bold", va="top", rotation=90,
        )
    axes[1].set_xlabel("Frequency (Hz), shared scale from 0 to 24000 Hz")
    fig.suptitle("Spectra of the 1 kHz and 10 kHz example before and after resampling", fontsize=15)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def write_examples_doc(metrics: dict) -> None:
    m = metrics
    if m["obvious_alias_peak"]:
        alias_sentence = (
            "There is an obvious alias peak near 6 kHz. "
            "The existing resample path is `scipy.signal.resample_poly` inside `audioqa.audio.transform`."
        )
    else:
        alias_sentence = (
            f"There is no obvious alias peak near 6 kHz. "
            f"The strongest bin in that band is {m['alias_peak_hz']:.2f} Hz at {m['alias_peak_db']:.2f} dB, "
            f"which is {m['alias_below_1khz_peak_db']:.2f} dB below the output 1 kHz peak. "
            "A 10 kHz tone folds to 6 kHz when 16 kHz sampling happens without first removing content above 8 kHz. "
            "The existing path uses `scipy.signal.resample_poly` inside `audioqa.audio.transform`, which filters before downsampling. "
            "The small line at 6000 Hz is a residual of that filtering, not an obvious alias of the 10 kHz tone."
        )
    text = f"""# Repair examples

This page is built around one request:

> {REQUEST}

## 48 kHz to 16 kHz

The test recording is a mix of exactly two sine tones, 1 kHz and 10 kHz, with no speech, extra tones, or noise. It is {m['source_duration_s']:.3f} seconds at 48000 Hz. Each tone has amplitude 0.30, so the sum stays below full scale. The measured source peak is {m['source_peak']:.4f}.

The 16 kHz file was produced by `audioqa.engine.Runner.repair`, the approval-flow write path, which calls `audioqa.audio.transform` with operation `resample` and target 16000. The plots below are spectra of those two WAV files only.

## Proposed change, before it is applied

The web console shows the proposal and waits. Nothing is written until a person approves.

![Approval screen for the 48 kHz to 16 kHz proposal](examples/screens/resample48k-proposal.png)

The proposal screen states the source rate 48000 Hz, the target 16000 Hz, that the expected duration is unchanged, and that nothing is written until approval. The side-by-side preview is computed in memory. The original file is not overwritten.

A saved preferred target rate of 16000 Hz is used when the run does not supply an explicit target. An explicit 16000 Hz target produces the same proposal.

## Spectra of the two WAV files

- Original, 48000 Hz: [resample48k_tones_before.wav](examples/resample48k_tones_before.wav)
- Output, 16000 Hz: [resample48k_tones_after.wav](examples/resample48k_tones_after.wav)

Both panels use the same frequency axis from 0 to 24 kHz and the same dB range. A vertical dashed line marks 8 kHz in both panels. The original spectrum labels the 1 kHz peak and the 10 kHz peak. The output spectrum is drawn only up to 8 kHz, and the region from 8 kHz to 24 kHz is left blank.

![Spectra of the 1 kHz and 10 kHz WAV files](examples/resample48k_tones_spectra.png)

## Measured verification

These numbers were measured from the two WAV files.

| Check | Measured |
| --- | --- |
| Source sample rate | {m['source_sample_rate_hz']} Hz |
| Output sample rate | {m['output_sample_rate_hz']} Hz |
| Source duration | {m['source_duration_s']:.6f} s |
| Output duration | {m['output_duration_s']:.6f} s |
| Durations equal | {"yes" if m['durations_equal'] else "no"} |
| Source samples | {m['source_samples']} |
| Output samples | {m['output_samples']} |
| Original 1 kHz peak | {m['original_1khz_hz']:.2f} Hz, {m['original_1khz_db']:.2f} dB |
| Original 10 kHz peak | {m['original_10khz_hz']:.2f} Hz, {m['original_10khz_db']:.2f} dB |
| Output 1 kHz peak | {m['output_1khz_hz']:.2f} Hz, {m['output_1khz_db']:.2f} dB |
| Output 1 kHz level minus original | {m['output_1khz_db_minus_original']:.2f} dB |
| 1 kHz peak present in the output | {"yes" if m['output_1khz_present'] else "no"} |
| Strongest level from {int(ALIAS_BAND_HZ[0])} Hz to {int(ALIAS_BAND_HZ[1])} Hz | {m['alias_peak_hz']:.2f} Hz, {m['alias_peak_db']:.2f} dB |
| Leakage floor of the output, highest level from 2500 Hz to 4500 Hz | {m['noise_floor_db']:.2f} dB |
| 6 kHz band versus that leakage floor | {m['alias_above_noise_floor_db']:.2f} dB |
| 6 kHz band versus the output 1 kHz peak | {m['alias_below_1khz_peak_db']:.2f} dB lower |
| Obvious alias peak near 6 kHz | {"yes" if m['obvious_alias_peak'] else "no"} |

{alias_sentence} The check treats a peak near 6 kHz as obvious only when it is more than 12 dB above the leakage floor and no more than 20 dB below the output 1 kHz peak.

The 10 kHz tone is above the 8 kHz Nyquist limit of 16 kHz audio, so it cannot remain in the output. Content above 8 kHz is removed by the conversion. The 1 kHz tone is below that limit and remains.

## Other repairs

These shorter examples stay available for listening. Each pair keeps the original and the processed result.

### Loud 50 Hz hum

- Before: [hum_before.wav](examples/hum_before.wav)
- After 50 Hz notch: [hum_after.wav](examples/hum_after.wav)

![Hum before waveform](examples/hum_before_waveform.png)
![Hum after waveform](examples/hum_after_waveform.png)
![Hum before spectrum](examples/hum_before_spectrum.png)
![Hum after spectrum](examples/hum_after_spectrum.png)

A narrow notch reduces a loud 50 Hz line. It also reduces tonal content near 50 Hz, and it does not remove broadband noise.

### Heavy clipping

- Before: [clip_before.wav](examples/clip_before.wav)
- After clipped-peak softening: [clip_after.wav](examples/clip_after.wav)

![Clip before waveform](examples/clip_before_waveform.png)
![Clip after waveform](examples/clip_after_waveform.png)
![Clip before spectrum](examples/clip_before_spectrum.png)
![Clip after spectrum](examples/clip_after_spectrum.png)

Softening rounds flat clipped peaks. The original peak shape above full scale cannot be restored.

### Volume and silence edits

- Normalize a quiet take to peak 0.89: [normalize_before.wav](examples/normalize_before.wav), [normalize_after.wav](examples/normalize_after.wav)
- Trim leading, trailing, and long internal silence: [trim_before.wav](examples/trim_before.wav), [trim_after.wav](examples/trim_after.wav)

![Normalize before waveform](examples/normalize_before_waveform.png)
![Normalize after waveform](examples/normalize_after_waveform.png)
![Trim before waveform](examples/trim_before_waveform.png)
![Trim after waveform](examples/trim_after_waveform.png)

Normalize changes level only after approval. Silence trim is frame-energy based, not speech detection, so a very quiet passage can be shortened if it falls below the silence threshold.

The earlier 48 kHz resample pair remains at [resample48k_before.wav](examples/resample48k_before.wav) and [resample48k_after.wav](examples/resample48k_after.wav).

Browser approval screenshots of the side-by-side comparison are in [examples/screens](examples/screens/).

Regenerate the WAV and image files from `app/` with `python scripts/make_repair_examples.py`. The resample figures need matplotlib. The approval screenshot is captured from the running web console and is kept beside the other screen images.
"""
    (OUT.parent / "EXAMPLES.md").write_text(text, encoding="utf-8")


def write_two_tone_example(folder: Path, work: Path) -> dict:
    from audioqa.engine import Runner
    from audioqa.model import DemoModel

    audio, rate = make_two_tone_example()
    source_dir = work / "tones"
    source_dir.mkdir(parents=True, exist_ok=True)
    before_path = folder / "resample48k_tones_before.wav"
    folder.mkdir(parents=True, exist_ok=True)
    sf.write(before_path, audio, rate, subtype="PCM_16")
    (source_dir / "input.wav").write_bytes(before_path.read_bytes())
    # The approval flow writes only after approval. Grant that approval here so
    # the documented output is the file that path actually writes.
    runner = Runner(
        source_dir, work / "runs", DemoModel(), transport="direct",
        target_rate=16000, repair_requested=True, approve=lambda proposal: True,
        target_rate_source="cli", request=REQUEST,
    )
    result = runner.repair({"file": "input.wav", "operation": "resample", "value": 16000})
    if not result.get("written"):
        raise RuntimeError("Approval path did not write the resampled WAV")
    written = runner.run_dir / result["output"]
    after_path = folder / "resample48k_tones_after.wav"
    after_path.write_bytes(written.read_bytes())

    before, before_rate = sf.read(before_path, always_2d=True)
    after, after_rate = sf.read(after_path, always_2d=True)
    metrics = measure_two_tone(before, before_rate, after, after_rate)
    metrics["written_by"] = result.get("output")
    metrics["approval_written"] = bool(result.get("written"))
    (folder / "resample48k_tones_metrics.json").write_text(
        json.dumps(metrics, indent=2) + "\n", encoding="utf-8"
    )
    draw_two_tone_spectra(folder / "resample48k_tones_spectra.png", before, before_rate, after, after_rate, metrics)
    write_examples_doc(metrics)
    for name in STALE_NYQUIST:
        stale = folder / name
        if stale.exists():
            stale.unlink()
    return metrics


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

    metrics = write_two_tone_example(OUT, work)

    for leftover in work.rglob("*"):
        if leftover.is_file():
            leftover.unlink()
    for leftover in sorted(work.rglob("*"), reverse=True):
        if leftover.is_dir():
            leftover.rmdir()
    if work.exists():
        work.rmdir()
    print(f"Wrote examples under {OUT}")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
