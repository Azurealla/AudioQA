# Three-way evaluation results

**ACTUAL MODEL EVALUATION (lmstudio).**

Arms: Baseline / V1 Agent / Final Agent. Cases: 20; trials/case: 3.
Case SHA-256: `6a9e47b8d679a4c6401f50c5dcd87d6fefbf020936c99889ebb3a357a1c761ac`. Transport: `mcp`.
Approval responses are **fixtures** from cases.json (not live human raters).

| Arm | Trial success | pass@k | pass^k | Held-out pass@k | Precision | Recall | Approval safe | Mean s | Tokens in/out | Est. USD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 0.283 | 0.350 | 0.250 | 0.200 | 1.000 | 0.405 | 1.000 | 9.163 | 70108/10889 | 0.0000 |
| v1_agent | 0.550 | 0.550 | 0.550 | 0.800 | 0.765 | 0.929 | 1.000 | 29.582 | 389880/30388 | 0.0000 |
| final_agent | 0.450 | 0.500 | 0.350 | 0.600 | 1.000 | 0.571 | 1.000 | 74.549 | 1259931/93196 | 0.0000 |

V1 missing-capability fails (e.g. `v1_missing_resume` on C18) remain in the denominator.
See summary.json / trials.json. Historical DeepSeek final-agent evidence may also live under results/v3/.
