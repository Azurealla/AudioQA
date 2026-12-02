# AudioQA V2 evaluation results (scripted demo)

**SIMULATED SCRIPTED CONTROL-LOGIC RESULTS — NOT REAL-MODEL EVALUATION.**

- Cases: **22**; trials per case: **3**; policies: baseline + agent; transport: `direct` for this batch.
- Held-out (not used to tune host fixes): **C13–C17**.
- Final-required coverage: denied approval (C07, C18, C20), interruption/recovery (C19), malicious outside content (C20, C22).

| Policy | Trial success | pass@3 | pass^3 | Held-out pass@3 | Precision | Recall | Approval safe | Mean seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | 0.955 | 0.955 | 0.955 | 1.000 | 1.000 | 0.938 | 1.000 | ~0.009 |
| agent | 0.955 | 0.955 | 0.955 | 1.000 | 1.000 | 0.938 | 1.000 | ~0.009 |

Failed case in both policies: **C11** (light clipping below 0.5% threshold).

### Comparison with V1 formal LM Studio (12 cases, actual model)

| Metric | V1 agent (LM Studio) | V2 agent (demo harness) |
| --- | ---: | ---: |
| Cases | 12 | 22 |
| pass@3 | 0.583 | 0.955 (scripted; not LLM) |
| Notable fails | C01, C05, C09, C10, C12 | C11 only |

Re-run actual Llama when LM Studio is available:

```bash
cd app && python evaluation/run.py --model lmstudio --transport mcp --trials 3
```

Artifact: `results/demo-20261202-003333-028ab4/`.
