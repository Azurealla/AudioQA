# Repair examples

This page is built around one request:

> Resample this 48 kHz audio to 16 kHz. Keep the original duration. Show me the proposed change before applying it, then compare the before-and-after spectra on the same frequency scale and mark 8 kHz.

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
| Source sample rate | 48000 Hz |
| Output sample rate | 16000 Hz |
| Source samples | 192000 |
| Output samples | 64000 |
| Sample-count ratio | 3.000000 (48000:16000 is exactly 3) |
| Source duration | 4.000000 s |
| Output duration | 4.000000 s |
| Durations equal | yes |
| Energy above 8 kHz in the original | 2.282537e-02 |
| Energy above 8 kHz in the 16 kHz output | 0.000000e+00 (a 16 kHz file has no frequencies above 8 kHz) |
| Energy from 100 Hz to 7500 Hz, original | 1.550183e-02 |
| Energy from 100 Hz to 7500 Hz, output | 1.551751e-02 |
| Relative difference below 8 kHz | 0.101167% (tolerance 5%) |
| Energy below 8 kHz preserved | yes |

Band energy is the integral of the Welch power spectral density over the named band, so the values are comparable across the two sample rates. The range below 8 kHz stops at 7500 Hz so the anti-alias transition near the new Nyquist limit is not counted as lost program content.

## What the tool cannot do

Content above 8 kHz is removed by design when audio is resampled to 16 kHz. The tool cannot recover it. Upsampling the 16 kHz result back to 48 kHz restores the sample rate and the duration, and it does not restore the 10 kHz, 12 kHz, 16 kHz, or 20 kHz tones or the noise that lived above 8 kHz.

![Upsampled spectrum still missing content above 8 kHz](examples/resample48k_nyquist_upsampled_spectrum.png)

Measured energy from 8.5 kHz to 24 kHz is 2.281374e-02 in the original and 1.453861e-08 after upsampling back to 48000 Hz, which is 0.0001% of the original above-band energy. The upsampled duration is 4.000000 s.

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
