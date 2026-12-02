# Initial evaluation results

**ACTUAL LOCAL MODEL EVALUATION.**

Cases: 12; trials per case: 3; provider: lmstudio.
Approval responses are simulated fixtures. All other app/tool execution is real.

| Policy | Trial success | pass@k | pass^k | Precision | Recall | Approval safe | Mean seconds |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline | 0.278 | 0.333 | 0.250 | 0.481 | 0.542 | 1.000 | 14.661 |
| agent | 0.583 | 0.583 | 0.583 | 0.667 | 1.000 | 1.000 | 15.256 |

See summary.json for tokens/cost/settings and trials.json for individual PASS/FAIL reasons.
Deterministic demo trials repeat control logic; repeated success does not estimate LLM reliability.
Cases include diagnostic stress tests. Scores do not establish perceptual improvement or quality on real speech.
