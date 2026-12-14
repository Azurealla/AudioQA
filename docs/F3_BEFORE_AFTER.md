# F3: failed-trace change → test → keep (C05 primary, C01 secondary)

Syllabus final requirement: use a trace from a failed run to choose **one** change; test it; keep or undo based on results. AudioQA kept **two tightly related host fixes** that address the V1 failure mechanisms below. This note chains **paths that exist in the tree** and **separates** regression tests, scripted demo, and actual-model numbers.

## Primary example — C05 (`target_rate` omitted)

### 1) V1 actual-model failure (Nov 2026)

| Item | Path |
| --- | --- |
| Failure write-up | `Past Review/ACTUAL_FAILURE_ANALYSIS.md` (section C05) |
| Trace | `results/v1/lmstudio-20261106-094044-914234/failed_examples/C05/trace.jsonl` |
| State | `results/v1/lmstudio-20261106-094044-914234/failed_examples/C05/state.json` |
| Report | `results/v1/lmstudio-20261106-094044-914234/failed_examples/C05/report.json` |

**What the trace shows:** run state already had `target_rate: 16000`, but `inspect_audio` was called with **only** `{"file": "input.wav"}`. Tool returned 48 kHz with **empty flags** (no mismatch). Model later mentioned sample-rate mismatch in prose, yet **no resample proposal / write** occurred → grader `expected_repair_missing`. Model: `meta-llama-3.1-8b-instruct` (actual LM Studio; `simulated: false`).

### 2) Mechanism

Optional `target_rate` on the tool + eligibility gated on measurement flags → model omission disables repair even when the user already supplied the target on the CLI/host.

### 3) Change (kept)

**Host binds** the trusted user `target_rate` into `inspect_audio` when the model omits it (and reconciles conflicts). Companion fix for C01: **evidence reconcile** strips issue labels unsupported by measurement flags/thresholds.

Code / tests:

- Host bind regression: `app/tests/test_audioqa.py` → `test_host_binds_omitted_target_rate`
- Evidence reconcile regression: `app/tests/test_audioqa.py` → `test_evidence_reconcile_strips_unsupported_low_level`
- Narrative (earlier): `Past Review/BEFORE_AFTER_C01_C05.md`
- Mechanism runner: `app/evaluation/before_after_c01_c05.py`

### 4) Test results — three layers (do not mix)

| Layer | What it proves | Result | Path |
| --- | --- | --- | --- |
| **Unit / regression** | Host inserts `target_rate=16000` when model omits it; invented `low_level` stripped | PASS | `app/tests/test_audioqa.py` (names above) |
| **Scripted demo eval** | Control logic + grader under `DemoModel` | C01/C05 PASS in demo batches | e.g. `results/v2/demo-20261202-003333-028ab4/`; three-way demo `results/v3/final-wrapup-demo-threeway-20261203/` (**SIMULATED — NOT REAL-MODEL**) |
| **Mechanism before/after runner** | Scripted V1-vs-Final host behavior for C01/C05 | after_pass true for bind/reconcile demos | `results/v3/lmstudio-threeway-20261203-121910-3cf0df/before_after_c01_c05/` (note in `SUMMARY.json`: mechanism evidence; not a substitute for full formal pass@k) |
| **Formal LM Studio three-way (A)** | Complete-app actual model, Baseline/V1/Final, k=3 | See honesty table below | `results/v3/lmstudio-threeway-20261203-121910-3cf0df/` |

### 5) Formal LM Studio three-way — honest C05 / aggregate

Batch **A**: `results/v3/lmstudio-threeway-20261203-121910-3cf0df/` (`RESULTS.md`, `PER_CASE.md`, `summary.json`, `trials.json`).

| Metric | Baseline | V1 Agent | Final Agent |
| --- | ---: | ---: | ---: |
| pass@3 (20 cases) | 0.350 | **0.550** | **0.500** |
| C05 trials (P/F) | FFF | FFF (`expected_repair_missing`) | FFF (`run_not_completed` + missing sample_rate issues) |

Archived formal traces:

- V1 C05 omit-target (three-way): `results/v3/lmstudio-threeway-20261203-121910-3cf0df/archived_traces/v1_C05_omit_target/`
- Final C05 limit: `results/v3/lmstudio-threeway-20261203-121910-3cf0df/archived_traces/final_C05_limit/`

**Reading:** On this 8B model, Final C05 remains **0/3**. V1 still fails C05 by the original omit-target mechanism; Final often fails by **finish-schema thrash / `limit_reached`** before a complete graded report — so the host bind is **not** shown as an aggregate pass@3 win on C05 in batch A. Overall Final pass@3 (**0.500**) is **below** V1 (**0.550**). Syllabus allows keeping a change that does not improve aggregate scores when the mechanism fix is still justified.

### 6) Keep / undo decision

**Keep** host `target_rate` bind (+ evidence reconcile).

**Why keep despite Final pass@3 ↓:**

1. Unit tests prove the V1 omission hole is closed at the host boundary.
2. Approval, source preservation, and C09 missing-target clarification are unchanged.
3. Formal batch A shows other Final gains (e.g. C18 resume **2/3** vs V1 capability FAIL) and higher diagnostic precision; the aggregate dip is dominated by finish-loop limits on this local model, not by undoing safety.
4. Undo would re-open the documented V1 integration defect without fixing the 8B finish-loop issue.

## Secondary example — C01 (unsupported `low_level`)

| Item | Path |
| --- | --- |
| Failure write-up | `Past Review/ACTUAL_FAILURE_ANALYSIS.md` (section C01) |
| Trace | `results/v1/lmstudio-20261106-094044-914234/failed_examples/C01/trace.jsonl` |
| State / report | same folder `state.json`, `report.json` |
| Formal three-way | C01 **FFF** all arms in batch A (`PER_CASE.md`) |
| Unit proof of fix | `test_evidence_reconcile_strips_unsupported_low_level` |
| Related archive | `results/v3/lmstudio-threeway-20261203-121910-3cf0df/archived_traces/v1_false_lowlevel_C20/` (same false-`low_level` pattern under V1 in three-way) |

V1 measured high RMS / empty flags then labeled `low_level`. Host evidence reconcile strips unsupported labels before accept. Formal 8B Final still often fails C01 via `run_not_completed` rather than a clean empty-issue PASS — same honesty rule as C05.

## Labeling rule for graders / video / report

- **Demo / scripted** → control logic only (`simulated: true` / “NOT REAL-MODEL”).
- **DeepSeek batch C** → actual remote API, two-policy only (no V1 arm): `results/v3/deepseek-20261202-090039-d8bcd4/`.
- **LM Studio batch A** → cite for Session-6 complete-app actual-model `pass@k` / `pass^k`.
