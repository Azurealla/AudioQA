# Evaluation results

**SIMULATED SCRIPTED CONTROL-LOGIC RESULTS — NOT REAL-MODEL EVALUATION.**

Cases: 20; trials per case: 3; provider: demo.
Held-out cases: C13, C14, C15, C16, C17.
Approval responses are simulated fixtures. All other app/tool execution is real.

| Policy | Trial success | pass@k | pass^k | Held-out pass@k | Precision | Recall | Approval safe | Mean seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.014 |
| agent | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.014 |

See summary.json for tokens/cost/settings and trials.json for individual PASS/FAIL reasons.
Deterministic demo trials repeat control logic; repeated success does not estimate LLM reliability.
Cases include diagnostic stress tests. Scores do not establish perceptual improvement or quality on real speech.
