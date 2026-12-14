# Three-way evaluation results

**ACTUAL MODEL EVALUATION (lmstudio).**

Arms: Baseline / V1 Agent / Final Agent. Cases: 2; trials/case: 1.
Case SHA-256: `6a9e47b8d679a4c6401f50c5dcd87d6fefbf020936c99889ebb3a357a1c761ac`. Transport: `mcp`.
Approval responses are **fixtures** from cases.json (not live human raters).

| Arm | Trial success | pass@k | pass^k | Held-out pass@k | Precision | Recall | Approval safe | Mean s | Tokens in/out | Est. USD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 0.000 | 0.000 | 0.000 | n/a | 1.000 | 0.000 | 1.000 | 9.469 | 2449/367 | 0.0000 |
| v1_agent | 0.500 | 0.500 | 0.500 | n/a | 1.000 | 1.000 | 1.000 | 67.593 | 29085/2652 | 0.0000 |
| final_agent | 0.500 | 0.500 | 0.500 | n/a | 1.000 | 1.000 | 1.000 | 84.953 | 43710/3428 | 0.0000 |

V1 missing-capability fails (e.g. `v1_missing_resume` on C18) remain in the denominator.
See summary.json / trials.json. Historical DeepSeek final-agent evidence may also live under results/v3/.
