# Local-model integration diagnostics (excluded from formal scores)

The following small or interrupted batches were used to connect the local model and validate the host/model interface. They are not the 12-case, three-trial comparison. The exact formal batch is identified in `INITIAL_RESULTS.md` after completion. Do not combine preparatory trials with that batch, or silently discard any failures within the formal batch.

| Preparatory batch | Purpose / outcome |
|---|---|
| `lmstudio-20261106-093203-bee223` | Original model alias was loading; timeouts; interrupted at the user's loading update. |
| `lmstudio-20261106-093416-12d59d` | Original alias had become unloaded while the loaded instance used suffix `:2`; interrupted after diagnosis. |
| `lmstudio-20261106-093517-691b7e` | Loaded alias worked; baseline requested another measurement rather than finishing; interrupted for interface correction. |
| `lmstudio-20261106-093712-efbe4c` | Action-specific schema and baseline-only report shape; agent still repeated completed measurements. Saved complete two-case results and traces. |
| `lmstudio-20261106-093910-0542e1` | State-dependent action schema. Both flows completed; actual model still misdiagnosed clean audio, while 50 Hz repair passed. Saved complete two-case results. |

The first interface allowed action and argument shapes to diverge. The correction uses action-specific schemas and restricts the fixed baseline to report generation. A later trace showed repeated successful-tool requests; state-dependent schema generation now removes completed measurements and already-attempted repair operations. These were integration changes made before the formal run; no full-benchmark before/after improvement is claimed.

Initial ungraded-version tag `v0.1.0-first-version` is preserved. The connected-model source snapshot was committed as `0e56ea52b97a14bba5dbc7491a58706dc59cc60d` before starting the formal comparison. Future result-summary/documentation commits do not change the evaluated application.
