# Repair examples

These before/after recordings are synthetic and short. Listen to the WAV files and compare the waveform and spectrum images. Metrics alone are not the evidence.

## Loud 50 Hz hum

- Before: [hum_before.wav](examples/hum_before.wav)
- After 50 Hz notch: [hum_after.wav](examples/hum_after.wav)

![Hum before waveform](examples/hum_before_waveform.png)
![Hum after waveform](examples/hum_after_waveform.png)
![Hum before spectrum](examples/hum_before_spectrum.png)
![Hum after spectrum](examples/hum_after_spectrum.png)

The before recording has a loud, steady 50 Hz tone under a speech-like carrier. The waveform looks thicker and more regular because the hum rides on every cycle. The spectrum shows a strong line at 50 Hz.

After the notch, that line is much weaker and the waveform loses the slow mains-frequency swing. The remaining sound is the carrier plus noise.

What the tool cannot fix: a narrow notch also removes some tonal content near 50 Hz, so a bass note or voice partial in that band can be reduced. It does not remove broadband noise, and it does not prove the tone was electrical interference.

## Heavy clipping

- Before: [clip_before.wav](examples/clip_before.wav)
- After clipped-peak softening: [clip_after.wav](examples/clip_after.wav)

![Clip before waveform](examples/clip_before_waveform.png)
![Clip after waveform](examples/clip_after_waveform.png)
![Clip before spectrum](examples/clip_before_spectrum.png)
![Clip after spectrum](examples/clip_after_spectrum.png)

The before recording is driven into the rails. Peaks are flat, and about 22% of samples sit at full scale. The waveform shows squared tops instead of rounded peaks. The spectrum has extra high-frequency energy from those sharp corners.

After softening, the flat tops are rounded and the clipped-sample fraction falls to zero. The result sounds less harsh than the squared waveform.

What the tool cannot fix: clipped peaks cannot be truly restored. The original peak shape above full scale is gone, so the repair only softens the damage. Distortion harmonics created by clipping are not fully recovered, and quiet detail lost under the clipped portions stays lost.

## 48 kHz to 16 kHz

- Before: [resample48k_before.wav](examples/resample48k_before.wav)
- After resample: [resample48k_after.wav](examples/resample48k_after.wav)

![Resample before waveform](examples/resample48k_before_waveform.png)
![Resample after waveform](examples/resample48k_after_waveform.png)
![Resample before spectrum](examples/resample48k_before_spectrum.png)
![Resample after spectrum](examples/resample48k_after_spectrum.png)

A saved preferred target rate of 16000 Hz is applied when no explicit target is given. The proposal names the change, for example "Resample 48000 Hz to 16000 Hz", and shows the target rate before approval. The output keeps the same duration at the lower sample rate.

Resampling does not add information above the new Nyquist frequency. Content that existed only above 8 kHz is removed by the conversion to 16 kHz.

## Volume and silence edits

- Normalize a quiet take to peak 0.89: [normalize_before.wav](examples/normalize_before.wav), [normalize_after.wav](examples/normalize_after.wav)
- Trim leading, trailing, and long internal silence: [trim_before.wav](examples/trim_before.wav), [trim_after.wav](examples/trim_after.wav)

![Normalize before waveform](examples/normalize_before_waveform.png)
![Normalize after waveform](examples/normalize_after_waveform.png)
![Trim before waveform](examples/trim_before_waveform.png)
![Trim after waveform](examples/trim_after_waveform.png)

Normalize raises a quiet recording to the requested peak without writing until approval. Gain in dB remains available for a fixed level change.

Silence trim removes quiet edges and, when requested, shortens long internal gaps. It is frame-energy based, not speech detection, so a very quiet passage can be shortened if it falls below the silence threshold. It does not restore audio that was never recorded.

Browser approval screenshots of the side-by-side comparison are in [examples/screens](examples/screens/).

Regenerate the WAV and image files from `app/` with `python scripts/make_repair_examples.py`.
