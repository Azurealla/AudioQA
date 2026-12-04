# Version provenance

## V1 Git tags (course first-version markers)

| Tag | Commit (original private repo history) | Notes |
| --- | --- | --- |
| `v0.1.0-first-version` | `3b05aebfaa1dc392cb71801063a496ab97858f2b` | Author Qixin Xiao, 2026-11-06; original tree used `src/audioqa/` (not `app/src/…`) |
| `v0.1.1-first-version-evaluated` | `ca6dc2d7d060abf51a039813a4205b089a50509d` | Adds 72 actual Llama trial evidence |

These tags were created on the **original local AudioQA Git repository** (also mirrored under `Documents/ChatGPT/EE599/AudioQA`). They have been **pushed to the fork** `https://github.com/Qixin-Xiao/AudioQA` so graders can resolve them there.

**Do not treat** GitHub import commit `fcf5cb3efe5402854e124e3aea052a546f078c48` (*Import AudioQA V1 submission as baseline for V2*) as the original tagged tip: it is a later re-import into `Azurealla/AudioQA` with a different layout (`app/src/…`) and is **not** byte-identical to the tagged trees. Three-way eval uses the frozen package at `app/evaluation/v1_snapshot/` (see `PROVENANCE.md`).

As of 2026-12-04, push access from this Desktop clone to `origin` (`Azurealla/AudioQA`) returned **403** for user `Qixin-Xiao`. Tags on the **upstream** `Azurealla/AudioQA` default remote may still be empty until an owner with write access pushes the same tag refs (or merges a PR that documents them).

## Later versions

- **V2 final-oriented:** package version `0.2.0`. Host-bound `target_rate`, evidence reconcile, resume, memory rule, ≥20 cases, DeepSeek provider.
- **V3 web console + hygiene:** package version `0.3.0`. Repo layout cleanup, FastAPI console, waveform/spectrum, approval UI.
- **Final wrap-up + submit docs:** package still `0.3.0`. Post-write interrupt recovery, three-arm eval, LM Studio 180-trial archive, threat-model class-exercise section, F3 before/after note. Recommended tag after this commit lands: `v0.3.1-ee599-final` (see branch `cursor/ee599-final-submit-docs-b59f`).

Frozen eval cases: `app/evaluation/cases.json` (20 cases; held-out C13–C17).
