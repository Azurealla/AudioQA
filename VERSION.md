# Version provenance

- **V1 first version:** imported from the EE599 LMS export (Qixin Xiao). Historical tags `v0.1.0-first-version` / `v0.1.1-first-version-evaluated` refer to the original private repository; this GitHub repo records V1 as commit `fcf5cb3` (*Import AudioQA V1 submission as baseline for V2*). A frozen package copy for three-way eval lives at `app/evaluation/v1_snapshot/` (see `PROVENANCE.md`).
- **V2 final-oriented:** package version `0.2.0`. Includes host-bound `target_rate`, evidence reconcile, resume, memory rule, ≥20 cases, DeepSeek provider. Tag recommendation: `v0.2.0-final-oriented`.
- **V3 web console + hygiene:** package version `0.3.0`. Repo layout cleanup (`Past Review/`, `docs/`, `results/v1|v2|v3/`), FastAPI interactive console with waveform/spectrum, approval UI, and full agent workflow. Tag recommendation after merge: `v0.3.0-web-console`.
- **Final wrap-up (this branch):** still package `0.3.0`. Adds post-write interrupt recovery (`recoverable_ops`), three-arm eval (`compare_three_way.py`), frozen case SHA tracking, and aligned architecture/rerun docs. Frozen eval cases: `app/evaluation/cases.json` (20 cases; held-out C13–C17).
