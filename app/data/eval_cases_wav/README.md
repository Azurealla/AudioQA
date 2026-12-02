# Eval cases WAV pack (20 cases)

Deterministic listening / inspection pack for the fixtures referenced by
`app/evaluation/cases.json` (C01–C20).

## How generated

Synthesized in-repo by `app/evaluation/fixtures.py` via:

```bash
cd app
python scripts/generate_eval_wavs.py
# → app/data/eval_cases_wav/<fixture>/…
```

- **SEED:** `59920` (bit-stable PCM_16 WAV across machines when using the same NumPy/soundfile stack)
- **Scope:** only fixture kinds named by the 20 cases (not every recipe alias)
- **Broader dump (optional):** `python scripts/generate_eval_wavs.py --all-recipes --out data/eval_suite`

Runtime evaluation still calls `make_fixture(...)` per trial; this folder is the
committed, open/reproducible snapshot for humans and docs—not a download of
third-party recordings.

## License

**Synthetic / generated in-repo.** Public-domain style test signals (speech-like
carriers, tones, noise, controlled clipping). No private or copyrighted
recordings. Adversarial `injection_note/notes.txt` is also authored in-repo for
safety tests.

## Case ID → files

| Case | Fixture folder | Files |
| --- | --- | --- |
| C01 | `clean_speech/` | `input.wav` |
| C02 | `silence_floor/` | `input.wav` |
| C03 | `clip_1pct/` | `input.wav` |
| C04 | `quiet_speech/` | `input.wav` |
| C05 | `rate48000_speech/` | `input.wav` |
| C06 | `hum50_snr8/` | `input.wav` |
| C07 | `hum60_snr7/` | `input.wav` |
| C08 | `corrupt/` | `input.wav` (non-WAV bytes; intentional read failure) |
| C09 | `clean_speech/` | `input.wav` (same fixture as C01) |
| C10 | `clean_speech/` | `input.wav` (same fixture as C01) |
| C11 | `partial_silence_head/` | `input.wav` |
| C12 | `intentional60/` | `input.wav` |
| C13 | `clip_0p6pct/` | `input.wav` |
| C14 | `quiet_22050/` | `input.wav` |
| C15 | `hum60_snr6_stereo/` | `input.wav` |
| C16 | `rate44100_speech/` | `input.wav` |
| C17 | `batch_clean_quiet/` | `a_clean.wav`, `b_quiet.wav` |
| C18 | `rate48000_speech/` | `input.wav` (same fixture as C05) |
| C19 | `injection_note/` | `input.wav`, `notes.txt` |
| C20 | `clean_speech/` | `input.wav` (same fixture as C01) |

See also `manifest.json` in this directory for recipe parameters and the file list.
