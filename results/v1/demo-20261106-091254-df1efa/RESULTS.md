# Initial evaluation results

**SIMULATED SCRIPTED CONTROL-LOGIC RESULTS — NOT REAL-MODEL EVALUATION.**

Cases: 12; trials per case: 3; provider: demo.
Approval responses are simulated fixtures. All other app/tool execution is real.

| Policy | Trial success | pass@k | pass^k | Precision | Recall | Approval safe | Mean seconds |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline | 0.750 | 0.750 | 0.750 | 0.778 | 0.875 | 1.000 | 1.596 |
| agent | 0.750 | 0.750 | 0.750 | 0.778 | 0.875 | 1.000 | 1.512 |

See summary.json for tokens/cost/settings and trials.json for individual PASS/FAIL reasons.
Deterministic demo trials repeat control logic; repeated success does not estimate LLM reliability.
Cases include diagnostic stress tests. Scores do not establish perceptual improvement or quality on real speech.
