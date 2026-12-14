# Three-way evaluation results

**SIMULATED SCRIPTED CONTROL-LOGIC RESULTS — NOT REAL-MODEL EVALUATION.**

Arms: Baseline / V1 Agent / Final Agent. Cases: 20; trials/case: 3.
Case SHA-256: `4408180961df87cb6fd6ca8b5deab974b8ee48ea6836100c86abaf84e47014c5`. Transport: `mcp`.
Approval responses are **fixtures** from cases.json (not live human raters).

| Arm | Trial success | pass@k | pass^k | Held-out pass@k | Precision | Recall | Approval safe | Mean s | Tokens in/out | Est. USD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.082 | 0/0 | 0.0000 |
| v1_agent | 0.850 | 0.850 | 0.850 | 1.000 | 0.867 | 0.929 | 1.000 | 0.978 | 0/0 | 0.0000 |
| final_agent | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.088 | 0/0 | 0.0000 |

V1 missing-capability fails (e.g. `v1_missing_resume` on C18) remain in the denominator.
See summary.json / trials.json. Historical DeepSeek final-agent evidence may also live under results/v3/.
