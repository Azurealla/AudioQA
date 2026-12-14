# V1 agent snapshot provenance

Frozen copy of the original AudioQA **V1** application package used as the third comparison arm.

| Field | Value |
| --- | --- |
| Source tree (agent store) | `/cursor/stores/bc-4e108c15-b5b1-47b6-a641-04b62a51b169/internal/ee599-v1-source/` |
| Teacher/LMS export folder | `ee599-designing-and-building-autonomous-ee599-agentic-applic-qixin-xiao-main/` (same `app/src/audioqa` bytes) |
| Git import commit on `Azurealla/AudioQA` | `fcf5cb3efe5402854e124e3aea052a546f078c48` — *Import AudioQA V1 submission as baseline for V2* |
| Historical tags (original private repo) | `v0.1.0-first-version`, `v0.1.1-first-version-evaluated` |
| Package version in snapshot | `0.1.0` (`state["version"]`) |
| Snapshot tree SHA-256 (this folder) | `96e8b97ae04b6223d2f1ba7d7266b3704b771ed5ed99f25bababff7bb877a4ab` |
| Engine SHA-256 | `a6186d2012d51c506cfbcda0f7e7220f87aee3d9cbc6bc95a88aacaa79cb05bc` |

This snapshot preserves V1 tools, decision loop, approval, and recovery behavior (V1 has **no** interrupt/resume and **no** host-bound `target_rate` / evidence reconcile). An external adapter (`evaluation/v1_adapter.py`) loads this package under a separate module name and maps I/O into the current frozen case grader.
