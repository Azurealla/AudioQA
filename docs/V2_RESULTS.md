# AudioQA evaluation results (scripted demo)

**SIMULATED SCRIPTED CONTROL-LOGIC RESULTS — NOT REAL-MODEL EVALUATION.**

## Better 20-case suite (parameterized fixtures)

- Cases: **20**; trials per case: **3**; policies: baseline + agent; transport: `direct`.
- Held-out (not used to tune host/fixture design): **C13–C17**.
- Final-required coverage: denied approval (C07, C19), interruption/recovery (C10, C18), malicious outside content (C19, C20), unclear/missing info (C09), tool failure (C10).

| Policy | Trial success | pass@3 | pass^3 | Held-out pass@3 | Approval safe |
| --- | ---: | ---: | ---: | ---: | ---: |
| baseline | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| agent | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |

Generate WAVs: `python scripts/generate_eval_wavs.py` → `app/data/eval_cases_wav/`. Design note (Chinese): project store `docs/audioqa-better-20-cases.md`.

### Comparison with prior suites

| Metric | V1 agent (LM Studio) | V2 22-case demo | Better 20-case demo |
| --- | ---: | ---: | ---: |
| Cases | 12 | 22 | 20 |
| pass@3 | 0.583 | 0.955 (C11 stress fail) | 1.000 (scripted; not LLM) |

Re-run actual Llama when LM Studio is available:

```bash
cd app && python evaluation/run.py --model lmstudio --transport mcp --trials 3
```

Artifact: `results/demo-20261202-033007-3685cc/`.

Prior V2 22-case artifact (historical): `results/demo-20261202-003333-028ab4/`.
