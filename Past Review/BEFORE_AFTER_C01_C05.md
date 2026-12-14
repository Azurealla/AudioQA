# Before / after: C01 and C05 host fixes

**Canonical F3 write-up (paths + honest LM Studio aggregate):** see [`docs/F3_BEFORE_AFTER.md`](../docs/F3_BEFORE_AFTER.md).

**Change kept:** (1) host-bind explicit `target_rate` into `inspect_audio`; (2) host evidence reconcile that strips final issue labels unsupported by measurement flags/thresholds.

## Before (V1 formal LM Studio batch)

Source: `results/lmstudio-20261106-094044-914234/`.

| Case | Mechanism | Formal agent outcome |
| --- | --- | --- |
| C01 | Model reported `low_level` despite empty flags and RMS ≫ 0.01 | FAIL (unsupported label) |
| C05 | Model omitted optional `target_rate`; no mismatch flag; no resample eligibility | FAIL (`expected_repair_missing`) |

V1 demo scripted batch also failed C10/C11/C12 for unrelated reasons (`demo-20261106-091254-df1efa`).

## After (V2)

| Check | Result |
| --- | --- |
| Unit: omitted `target_rate` still reaches tool with host value | `test_host_binds_omitted_target_rate` PASS |
| Unit: invented `low_level` stripped before accept | `test_evidence_reconcile_strips_unsupported_low_level` PASS |
| Demo eval C01 / C05 (baseline + agent, k=3) | PASS |
| Demo eval overall agent `pass@3` | **0.955** (21/22; only C11 stress case fails) |
| Held-out C13–C17 `pass@3` | **1.000** |

Batch: `app/evaluation/results/demo-20261202-003333-028ab4/` (also mirrored under `results/v2/demo-20261202-003333-028ab4/`).

## Keep / undo decision

**Keep both changes.** They fix concrete V1 failure mechanisms without weakening approval, source preservation, or C09 missing-target clarification. C11 remains an intentional failing stress case (clipping below detector threshold) and was not “fixed away.”

## Formal LM Studio three-way honesty (2026-12-03 batch A)

Do **not** read the demo rows above as actual-model capability. Under `results/v3/lmstudio-threeway-20261203-121910-3cf0df/`:

- Overall **Final pass@3 = 0.500** vs **V1 pass@3 = 0.550** (Final lower).
- **C05 Final = FFF (0/3)**; V1 C05 also FFF via `expected_repair_missing`.
- Keep decision rests on unit/mechanism evidence + other Final behaviors (e.g. resume), not on a C05 or aggregate pass@3 win in batch A.

Details: `docs/F3_BEFORE_AFTER.md`.
