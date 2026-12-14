# Repair examples

This page is built around one request:

> Resample this 48 kHz audio to 16 kHz. Keep the original duration. Show me the proposed change before applying it, then compare the before-and-after spectra on the same frequency scale and mark 8 kHz.

## 48 kHz to 16 kHz

The test recording is a mix of exactly two sine tones, 1 kHz and 10 kHz, with no speech, extra tones, or noise. It is 3.000 seconds at 48000 Hz. Each tone has amplitude 0.30, so the sum stays below full scale. The measured source peak is 0.5872.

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
| Source sample rate | 48000 Hz |
| Output sample rate | 16000 Hz |
| Source duration | 3.000000 s |
| Output duration | 3.000000 s |
| Durations equal | yes |
| Source samples | 144000 |
| Output samples | 48000 |
| Original 1 kHz peak | 1000.00 Hz, -10.46 dB |
| Original 10 kHz peak | 10000.00 Hz, -10.46 dB |
| Output 1 kHz peak | 1000.00 Hz, -10.45 dB |
| Output 1 kHz level minus original | 0.01 dB |
| 1 kHz peak present in the output | yes |
| Strongest level from 5800 Hz to 6200 Hz | 6000.00 Hz, -67.75 dB |
| Leakage floor of the output, highest level from 2500 Hz to 4500 Hz | -101.93 dB |
| 6 kHz band versus that leakage floor | 34.19 dB |
| 6 kHz band versus the output 1 kHz peak | 57.30 dB lower |
| Obvious alias peak near 6 kHz | no |

There is no obvious alias peak near 6 kHz. The strongest bin in that band is 6000.00 Hz at -67.75 dB, which is 57.30 dB below the output 1 kHz peak. A 10 kHz tone folds to 6 kHz when 16 kHz sampling happens without first removing content above 8 kHz. The existing path uses `scipy.signal.resample_poly` inside `audioqa.audio.transform`, which filters before downsampling. The small line at 6000 Hz is a residual of that filtering, not an obvious alias of the 10 kHz tone. The check treats a peak near 6 kHz as obvious only when it is more than 12 dB above the leakage floor and no more than 20 dB below the output 1 kHz peak.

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
