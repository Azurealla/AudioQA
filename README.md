# AudioQA

Evidence-driven WAV quality agent for EE599 (final-oriented V2). Diagnoses short recordings (silence, low level, clipping, sample-rate mismatch, candidate 50/60 Hz hum) and proposes bounded repairs only after human approval. Originals are never overwritten.

| Requirement | Location |
| --- | --- |
| Runnable application | [app/README.md](app/README.md) |
| Plan | [PLAN_V1.md](PLAN_V1.md), [PLAN_V2.md](PLAN_V2.md) |
| Evaluation cases (≥20) | [supporting_materials/EVALUATION_CASES.md](supporting_materials/EVALUATION_CASES.md), [app/evaluation/cases.json](app/evaluation/cases.json) |
| Results + baseline | [supporting_materials/INITIAL_RESULTS.md](supporting_materials/INITIAL_RESULTS.md), [supporting_materials/V2_RESULTS.md](supporting_materials/V2_RESULTS.md) |
| Architecture | [supporting_materials/ARCHITECTURE.md](supporting_materials/ARCHITECTURE.md), [architecture.mmd](supporting_materials/architecture.mmd) |
| Setup / evaluation | [supporting_materials/SETUP_AND_EVALUATION.md](supporting_materials/SETUP_AND_EVALUATION.md) |
| Failure analysis + before/after | [supporting_materials/ACTUAL_FAILURE_ANALYSIS.md](supporting_materials/ACTUAL_FAILURE_ANALYSIS.md), [supporting_materials/BEFORE_AFTER_C01_C05.md](supporting_materials/BEFORE_AFTER_C01_C05.md) |
| Threat model | [supporting_materials/THREAT_MODEL.md](supporting_materials/THREAT_MODEL.md) |
| Version notes | [VERSION.md](VERSION.md) |

## Syllabus verification note

- **Models used:** scripted `DemoModel` for control-logic/regression; optional local Llama via LM Studio or Ollama (`AUDIOQA_MODEL`); optional remote DeepSeek (`--model deepseek`, `DEEPSEEK_API_KEY`). Default path stays local; DeepSeek sends context off-machine and traces estimated API cost.
- **How tested:** `pytest` unit/integration tests (MCP round-trip, approval, host binds, evidence reconcile, resume, memory); `evaluation/run.py` with 20 parameterized cases × 3 trials × baseline/agent; held-out C13–C17 reserved from tuning; WAVs via `scripts/generate_eval_wavs.py`.
- **Known failure / limitation:** Fixtures are speech-like synthetics (not real speech); perceptual quality is not claimed. Optional `light_clipping` (~0.1%) remains available for sensitivity probing but is outside the main 20-case PASS set.

## Comparison with sample projects

- **What did you use?** Ideas from the EE599 sample subjects (tool-using agents, MCP, approval before mutation, `pass@k` / `pass^k`) and the course MCP/local-model patterns. No third-party agent framework is required; the loop is a small host in `app/src/audioqa/engine.py`. V1 code from the Qixin Xiao first-version submission is the starting point.
- **What is different?** Domain is short-WAV quality diagnosis with read-only MCP DSP tools and host-side approved writes. V2 adds host-bound `target_rate` (C05), evidence-consistent final labels (C01), interrupt/resume without repeating completed external actions, one correctable cross-run memory rule (`preferred_target_rate`), and ≥20 cases including held-out, denial, recovery, and malicious outside content.
- **What did you contribute and test?** Host bind + reconcile in `engine.py` / `model.py`; `memory.py`; resume via `Runner.from_saved`; expanded `cases.json` and graders; docs packaging (`.env.example`, architecture update). Tests and demo eval results are under `app/tests/` and `supporting_materials/results/`.

## Quick start

```bash
cd app
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env
python scripts/make_demo.py
python -m audioqa.cli data/generated/hum50 --model demo --transport mcp --repair
pytest -q
python evaluation/run.py --model demo --transport direct --trials 3
```

Presentation video (Unlisted YouTube) link: _to be added before Dec 4 class_.
