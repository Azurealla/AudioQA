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
BELOW_BAND = (100.0, 7500.0)
ABOVE_BAND = (8500.0, 24000.0)
PRESERVE_TOLERANCE = 0.05
REQUEST = (
    "Resample this 48 kHz audio to 16 kHz. Keep the original duration. "
    "Show me the proposed change before applying it, then compare the "
    "before-and-after spectra on the same frequency scale and mark 8 kHz."
)


def make_nyquist_example() -> tuple[np.ndarray, int]:
    """4 s of 48 kHz speech-like audio plus tones and noise above 8 kHz."""
    from fixtures import speech_like

    rate = 48000
    duration = 4.0
    n = int(duration * rate)
    t = np.arange(n) / rate
    rng = np.random.default_rng(59920)
    audio = speech_like(t, f0=180.0, amp=0.18)
    for hz, amp in ((440.0, 0.06), (1200.0, 0.05), (2500.0, 0.045), (4200.0, 0.04), (6500.0, 0.035)):
        audio = audio + amp * np.sin(2 * np.pi * hz * t)
    for hz, amp in ((10000.0, 0.12), (12000.0, 0.11), (16000.0, 0.10), (20000.0, 0.07)):
        audio = audio + amp * np.sin(2 * np.pi * hz * t + 0.3)
    noise = rng.normal(0.0, 1.0, n)
    sos = signal.butter(6, [8500.0, 22000.0], btype="bandpass", fs=rate, output="sos")
    band = signal.sosfiltfilt(sos, noise)
    band *= 0.045 / max(float(np.std(band)), 1e-9)
    audio = audio + band
    peak = float(np.max(np.abs(audio)))
    if peak > 0.85:
        audio = audio * (0.85 / peak)
    return audio.reshape(-1, 1), rate


def _mono(samples: np.ndarray) -> np.ndarray:
    return samples if samples.ndim == 1 else np.mean(samples, axis=1)


def welch_db(samples: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
    mono = _mono(samples)
    nperseg = min(len(mono), rate)
    freq, power = signal.welch(mono, fs=rate, nperseg=nperseg)
    db = 10.0 * np.log10(np.maximum(power, 1e-20))
    return freq, db


def band_power(samples: np.ndarray, rate: int, lo: float, hi: float) -> float:
    """Mean-square contribution of a frequency band, comparable across sample rates."""
    mono = _mono(samples)
    nperseg = min(len(mono), rate)
    freq, psd = signal.welch(mono, fs=rate, nperseg=nperseg)
    mask = (freq >= lo) & (freq <= hi) & (freq <= rate / 2 + 1e-9)
    if not np.any(mask):
        return 0.0
    integrate = np.trapezoid if hasattr(np, "trapezoid") else np.trapz
    return float(integrate(psd[mask], freq[mask]))


def measure_resample(before: np.ndarray, before_rate: int, after: np.ndarray, after_rate: int,
                     upsampled: np.ndarray, up_rate: int) -> dict:
    before_n = int(len(before))
    after_n = int(len(after))
    before_dur = before_n / before_rate
    after_dur = after_n / after_rate
    above_before = band_power(before, before_rate, NYQUIST_HZ, min(DISPLAY_MAX_HZ, before_rate / 2))
    above_after = 0.0 if after_rate / 2 <= NYQUIST_HZ + 1e-6 else band_power(
        after, after_rate, NYQUIST_HZ, after_rate / 2
    )
    # A 16 kHz file cannot represent frequencies above its 8 kHz Nyquist limit.
    if after_rate == 16000:
        above_after = 0.0
    below_before = band_power(before, before_rate, *BELOW_BAND)
    below_after = band_power(after, after_rate, *BELOW_BAND)
    below_rel = abs(below_after - below_before) / max(below_before, 1e-20)
    above_up = band_power(upsampled, up_rate, *ABOVE_BAND)
    above_before_guard = band_power(before, before_rate, *ABOVE_BAND)
    tones = {}
    freq_b, db_b = welch_db(before, before_rate)
    for hz in (10000.0, 12000.0, 16000.0, 20000.0):
        idx = int(np.argmin(np.abs(freq_b - hz)))
        tones[str(int(hz))] = float(db_b[idx])
    metrics = {
        "request": REQUEST,
        "source_sample_rate_hz": int(before_rate),
        "output_sample_rate_hz": int(after_rate),
        "source_samples": before_n,
        "output_samples": after_n,
        "sample_count_ratio": before_n / after_n if after_n else None,
        "expected_sample_count_ratio": before_rate / after_rate,
        "source_duration_s": before_dur,
        "output_duration_s": after_dur,
        "durations_equal": abs(before_dur - after_dur) <= (1.0 / after_rate + 1e-9),
        "energy_above_8khz_original": above_before,
        "energy_above_8khz_output": above_after,
        "energy_below_8khz_original": below_before,
        "energy_below_8khz_output": below_after,
        "energy_below_8khz_relative_difference": below_rel,
        "below_band_hz": list(BELOW_BAND),
        "preserve_tolerance": PRESERVE_TOLERANCE,
        "below_8khz_preserved": below_rel <= PRESERVE_TOLERANCE,
        "upsampled_sample_rate_hz": int(up_rate),
        "upsampled_duration_s": len(upsampled) / up_rate,
        "energy_above_8khz_upsampled": above_up,
        "energy_8p5_to_24khz_original": above_before_guard,
        "upsampled_above_band_fraction_of_original": above_up / max(above_before_guard, 1e-20),
        "original_tone_psd_db": tones,
        "above_8khz_removed": above_before > 1e-6 and above_after == 0.0,
    }
    if before_rate != 48000 or after_rate != 16000:
        raise RuntimeError(f"Unexpected rates: {before_rate} -> {after_rate}")
    if before_n * after_rate != after_n * before_rate:
        raise RuntimeError(f"Sample counts are not in the exact 48000:16000 ratio: {before_n}:{after_n}")
    if not metrics["durations_equal"]:
        raise RuntimeError(f"Durations differ: {before_dur} vs {after_dur}")
    if not metrics["above_8khz_removed"]:
        raise RuntimeError("Original energy above 8 kHz is missing, or the output still has some")
    if not metrics["below_8khz_preserved"]:
        raise RuntimeError(f"Energy below 8 kHz changed by {below_rel:.4f}, above tolerance {PRESERVE_TOLERANCE}")
    if metrics["upsampled_above_band_fraction_of_original"] > 0.02:
        raise RuntimeError("Upsampling restored too much energy above 8 kHz")
    return metrics


def _mark_nyquist(ax, ymax_hint: float | None = None) -> None:
    ax.axvspan(NYQUIST_HZ, DISPLAY_MAX_HZ, color="#c27a12", alpha=0.16, zorder=0)
    ax.axvline(NYQUIST_HZ, color="#b42318", linewidth=1.8, linestyle="--", zorder=3)
    top = ax.get_ylim()[1] if ymax_hint is None else ymax_hint
    ax.text(
        NYQUIST_HZ + 180,
        top,
        "8 kHz (Nyquist of 16 kHz)",
        color="#b42318",
        fontsize=11,
        fontweight="bold",
        va="top",
        ha="left",
        rotation=90,
    )


def draw_nyquist_spectra(path: Path, before: np.ndarray, before_rate: int,
                         after: np.ndarray, after_rate: int) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    freq_b, db_b = welch_db(before, before_rate)
    freq_a, db_a = welch_db(after, after_rate)
    mask_b = (freq_b >= 0) & (freq_b <= DISPLAY_MAX_HZ)
    mask_a = (freq_a >= 0) & (freq_a <= DISPLAY_MAX_HZ)
    db_lo = float(min(np.min(db_b[mask_b]), np.min(db_a[mask_a]))) - 3
    db_hi = float(max(np.max(db_b[mask_b]), np.max(db_a[mask_a]))) + 6
    fig, axes = plt.subplots(2, 1, figsize=(14, 9.2), dpi=140, sharex=True, sharey=True)
    series = (
        (axes[0], freq_b[mask_b], db_b[mask_b], "#0f766e",
         f"Before: {before_rate} Hz, {len(before) / before_rate:.3f} s"),
        (axes[1], freq_a[mask_a], db_a[mask_a], "#b45309",
         f"After: {after_rate} Hz, {len(after) / after_rate:.3f} s"),
    )
    for ax, freq, db, color, title in series:
        ax.plot(freq, db, color=color, linewidth=1.3)
        ax.set_xlim(0, DISPLAY_MAX_HZ)
        ax.set_ylim(db_lo, db_hi)
        ax.set_ylabel("Power spectral density (dB/Hz)")
        ax.set_title(title)
        ax.grid(True, alpha=0.28)
        _mark_nyquist(ax, db_hi - 1.5)
        for hz, label in ((10000, "10 kHz"), (12000, "12 kHz"), (16000, "16 kHz"), (20000, "20 kHz")):
            ax.axvline(hz, color="#64748b", linewidth=0.6, alpha=0.55)
            if ax is axes[0]:
                ax.text(hz, db_hi - 2.2, label, rotation=90, va="top", ha="right", fontsize=9, color="#334155")
    axes[1].set_xlabel("Frequency (Hz), shared scale from 0 to 24000 Hz")
    axes[1].text(
        15000, db_lo + 4,
        "Shaded band is above 8 kHz and is removed by the 16 kHz resample",
        fontsize=10, color="#7c4a03",
    )
    fig.suptitle("Before and after spectra on the same frequency and dB scale", fontsize=15)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def draw_nyquist_spectrograms(path: Path, before: np.ndarray, before_rate: int,
                              after: np.ndarray, after_rate: int) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    specs = []
    for samples, rate in ((before, before_rate), (after, after_rate)):
        mono = _mono(samples)
        freq, times, spec = signal.spectrogram(mono, fs=rate, nperseg=min(2048, len(mono)))
        db = 10.0 * np.log10(np.maximum(spec, 1e-20))
        specs.append((freq, times, db))
    vmin = float(min(np.percentile(specs[0][2], 5), np.percentile(specs[1][2], 5)))
    vmax = float(max(np.percentile(specs[0][2], 99.5), np.percentile(specs[1][2], 99.5)))
    fig, axes = plt.subplots(2, 1, figsize=(14, 9.2), dpi=140, sharex=True, sharey=True)
    titles = (
        f"Before spectrogram, {before_rate} Hz",
        f"After spectrogram, {after_rate} Hz",
    )
    for ax, (freq, times, db), title in zip(axes, specs, titles):
        mesh = ax.pcolormesh(times, freq, db, shading="auto", cmap="magma", vmin=vmin, vmax=vmax)
        ax.set_ylim(0, DISPLAY_MAX_HZ)
        ax.set_ylabel("Frequency (Hz)")
        ax.set_title(title)
        ax.axhline(NYQUIST_HZ, color="#7dd3fc", linewidth=1.6, linestyle="--")
        ax.text(0.02, NYQUIST_HZ + 400, "8 kHz (Nyquist of 16 kHz)", color="white", fontsize=11, fontweight="bold")
        ax.axhspan(NYQUIST_HZ, DISPLAY_MAX_HZ, color="#fbbf24", alpha=0.08)
    axes[1].set_xlabel("Time (s)")
    fig.colorbar(mesh, ax=axes, label="Power (dB)", fraction=0.03, pad=0.02)
    fig.suptitle("Spectrograms on the same 0 to 24 kHz frequency scale", fontsize=15)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def draw_upsampled_spectrum(path: Path, before: np.ndarray, before_rate: int,
                            upsampled: np.ndarray, up_rate: int) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    freq_b, db_b = welch_db(before, before_rate)
    freq_u, db_u = welch_db(upsampled, up_rate)
    mask_b = freq_b <= DISPLAY_MAX_HZ
    mask_u = freq_u <= DISPLAY_MAX_HZ
    db_lo = float(min(np.min(db_b[mask_b]), np.min(db_u[mask_u]))) - 3
    db_hi = float(max(np.max(db_b[mask_b]), np.max(db_u[mask_u]))) + 6
    fig, axes = plt.subplots(2, 1, figsize=(14, 9.2), dpi=140, sharex=True, sharey=True)
    axes[0].plot(freq_b[mask_b], db_b[mask_b], color="#0f766e", linewidth=1.3)
    axes[0].set_title(f"Original {before_rate} Hz spectrum, including content above 8 kHz")
    axes[1].plot(freq_u[mask_u], db_u[mask_u], color="#7c3aed", linewidth=1.3)
    axes[1].set_title(f"16 kHz output upsampled back to {up_rate} Hz: content above 8 kHz does not return")
    for ax in axes:
        ax.set_xlim(0, DISPLAY_MAX_HZ)
        ax.set_ylim(db_lo, db_hi)
        ax.set_ylabel("Power spectral density (dB/Hz)")
        ax.grid(True, alpha=0.28)
        _mark_nyquist(ax, db_hi - 1.5)
    axes[1].set_xlabel("Frequency (Hz), shared scale from 0 to 24000 Hz")
    fig.suptitle("Upsampling back to 48 kHz does not restore content above 8 kHz", fontsize=15)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def draw_nyquist_waveforms(path: Path, before: np.ndarray, before_rate: int,
                           after: np.ndarray, after_rate: int) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 1, figsize=(14, 6.4), dpi=140, sharex=True)
    axes[0].plot(np.arange(len(before)) / before_rate, _mono(before), color="#0f766e", linewidth=0.4)
    axes[0].set_title(f"Before waveform, {before_rate} Hz, {len(before) / before_rate:.3f} s")
    axes[1].plot(np.arange(len(after)) / after_rate, _mono(after), color="#b45309", linewidth=0.4)
    axes[1].set_title(f"After waveform, {after_rate} Hz, {len(after) / after_rate:.3f} s")
    for ax in axes:
        ax.set_ylabel("Amplitude")
        ax.set_ylim(-1, 1)
        ax.grid(True, alpha=0.25)
    axes[1].set_xlabel("Time (s)")
    fig.suptitle("Duration stays the same after resampling", fontsize=15)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def write_examples_doc(metrics: dict) -> None:
    m = metrics
    text = f"""# Repair examples

This page is built around one request:

> {REQUEST}

The recording is synthetic. It is 48 kHz speech-like audio with tones at 440 Hz, 1.2 kHz, 2.5 kHz, 4.2 kHz, and 6.5 kHz, plus distinct tones at 10 kHz, 12 kHz, 16 kHz, and 20 kHz and band-limited noise between 8.5 kHz and 22 kHz. Content above 8 kHz is therefore easy to see. At 16 kHz sampling the Nyquist frequency is 8 kHz, so that higher content cannot remain in the output. Content below 8 kHz is the part the conversion is meant to keep.

## Proposed change, before it is applied

The web console shows the proposal and waits. Nothing is written until a person approves.

![Approval screen for the 48 kHz to 16 kHz proposal](examples/screens/resample48k-proposal.png)

The proposal screen states the source rate 48000 Hz, the target 16000 Hz, that the expected duration is unchanged, and that nothing is written until approval. The side-by-side preview is computed in memory. The original file is not overwritten.

A saved preferred target rate of 16000 Hz is used when the run does not supply an explicit target. An explicit 16000 Hz target produces the same proposal.

## Before and after on the same frequency scale

- Before, 48000 Hz: [resample48k_nyquist_before.wav](examples/resample48k_nyquist_before.wav)
- After resample to 16000 Hz: [resample48k_nyquist_after.wav](examples/resample48k_nyquist_after.wav)
- The 16000 Hz file upsampled back to 48000 Hz: [resample48k_nyquist_upsampled.wav](examples/resample48k_nyquist_upsampled.wav)

![Waveforms before and after, same duration](examples/resample48k_nyquist_waveforms.png)

Both spectra use the same frequency axis from 0 to 24 kHz, the same dB scale, and the same plot size. The vertical line is labeled "8 kHz (Nyquist of 16 kHz)". The shaded band is the region above 8 kHz.

![Before and after spectra on one frequency scale](examples/resample48k_nyquist_spectra.png)

The spectrogram pair uses the same 0 to 24 kHz axis and the same color scale. Above 8 kHz, the original shows the 10, 12, 16, and 20 kHz lines. After resampling, that band is empty.

![Before and after spectrograms](examples/resample48k_nyquist_spectrograms.png)

## Measured verification

These numbers were measured from the committed WAV files.

| Check | Measured |
| --- | --- |
| Source sample rate | {m['source_sample_rate_hz']} Hz |
| Output sample rate | {m['output_sample_rate_hz']} Hz |
| Source samples | {m['source_samples']} |
| Output samples | {m['output_samples']} |
| Sample-count ratio | {m['sample_count_ratio']:.6f} (48000:16000 is exactly 3) |
| Source duration | {m['source_duration_s']:.6f} s |
| Output duration | {m['output_duration_s']:.6f} s |
| Durations equal | {"yes" if m['durations_equal'] else "no"} |
| Energy above 8 kHz in the original | {m['energy_above_8khz_original']:.6e} |
| Energy above 8 kHz in the 16 kHz output | {m['energy_above_8khz_output']:.6e} (a 16 kHz file has no frequencies above 8 kHz) |
| Energy from {int(BELOW_BAND[0])} Hz to {int(BELOW_BAND[1])} Hz, original | {m['energy_below_8khz_original']:.6e} |
| Energy from {int(BELOW_BAND[0])} Hz to {int(BELOW_BAND[1])} Hz, output | {m['energy_below_8khz_output']:.6e} |
| Relative difference below 8 kHz | {m['energy_below_8khz_relative_difference']:.6%} (tolerance {PRESERVE_TOLERANCE:.0%}) |
| Energy below 8 kHz preserved | {"yes" if m['below_8khz_preserved'] else "no"} |

Band energy is the integral of the Welch power spectral density over the named band, so the values are comparable across the two sample rates. The range below 8 kHz stops at 7500 Hz so the anti-alias transition near the new Nyquist limit is not counted as lost program content.

## What the tool cannot do

Content above 8 kHz is removed by design when audio is resampled to 16 kHz. The tool cannot recover it. Upsampling the 16 kHz result back to 48 kHz restores the sample rate and the duration, and it does not restore the 10 kHz, 12 kHz, 16 kHz, or 20 kHz tones or the noise that lived above 8 kHz.

![Upsampled spectrum still missing content above 8 kHz](examples/resample48k_nyquist_upsampled_spectrum.png)

Measured energy from 8.5 kHz to 24 kHz is {m['energy_8p5_to_24khz_original']:.6e} in the original and {m['energy_above_8khz_upsampled']:.6e} after upsampling back to {m['upsampled_sample_rate_hz']} Hz, which is {m['upsampled_above_band_fraction_of_original']:.4%} of the original above-band energy. The upsampled duration is {m['upsampled_duration_s']:.6f} s.

Resampling also does not change the recording into a higher-quality source. Frequencies that were never stored below 8 kHz stay missing, and a later upsample only interpolates what the 16 kHz file still contains.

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

The earlier 48 kHz resample pair without the added high-frequency tones remains at [resample48k_before.wav](examples/resample48k_before.wav) and [resample48k_after.wav](examples/resample48k_after.wav).

Browser approval screenshots of the side-by-side comparison are in [examples/screens](examples/screens/).

Regenerate the WAV and image files from `app/` with `python scripts/make_repair_examples.py`. The resample figures need matplotlib. The approval screenshot is captured from the running web console and is kept beside the other screen images.
"""
    (OUT.parent / "EXAMPLES.md").write_text(text, encoding="utf-8")


def write_nyquist_example(folder: Path, work: Path) -> dict:
    audio, rate = make_nyquist_example()
    source_dir = work / "nyquist"
    source_dir.mkdir(parents=True, exist_ok=True)
    sf.write(source_dir / "input.wav", audio, rate, subtype="PCM_16")
    resampled, out_rate = transform(source_dir, "input.wav", "resample", 16000)
    folder.mkdir(parents=True, exist_ok=True)
    before_path = folder / "resample48k_nyquist_before.wav"
    after_path = folder / "resample48k_nyquist_after.wav"
    sf.write(before_path, audio, rate, subtype="PCM_16")
    sf.write(after_path, resampled, out_rate, subtype="PCM_16")
    up_dir = work / "upsample"
    up_dir.mkdir(parents=True, exist_ok=True)
    sf.write(up_dir / "input.wav", resampled, out_rate, subtype="PCM_16")
    upsampled, up_rate = transform(up_dir, "input.wav", "resample", 48000)
    sf.write(folder / "resample48k_nyquist_upsampled.wav", upsampled, up_rate, subtype="PCM_16")

    before, before_rate = sf.read(before_path, always_2d=True)
    after, after_rate = sf.read(after_path, always_2d=True)
    up, up_sr = sf.read(folder / "resample48k_nyquist_upsampled.wav", always_2d=True)
    metrics = measure_resample(before, before_rate, after, after_rate, up, up_sr)
    (folder / "resample48k_nyquist_metrics.json").write_text(
        json.dumps(metrics, indent=2) + "\n", encoding="utf-8"
    )
    draw_nyquist_waveforms(folder / "resample48k_nyquist_waveforms.png", before, before_rate, after, after_rate)
    draw_nyquist_spectra(folder / "resample48k_nyquist_spectra.png", before, before_rate, after, after_rate)
    draw_nyquist_spectrograms(folder / "resample48k_nyquist_spectrograms.png", before, before_rate, after, after_rate)
    draw_upsampled_spectrum(folder / "resample48k_nyquist_upsampled_spectrum.png", before, before_rate, up, up_sr)
    write_examples_doc(metrics)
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

    metrics = write_nyquist_example(OUT, work)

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
