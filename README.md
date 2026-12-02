# AudioQA V3

Evidence-driven WAV quality agent for EE599. Diagnoses short recordings (silence, low level, clipping, sample-rate mismatch, candidate 50/60 Hz hum) and proposes bounded repairs only after human approval. Originals are never overwritten.

**V3** keeps the V2 agent loop (MCP tools, approval, traces, resume, memory) and adds:

1. Cleaner repo layout (`app/` product, `docs/` active docs, `results/v*/` by version, `Past Review/` archive)
2. An interactive webpage that runs the **full** workflow in one place

| Requirement | Location |
| --- | --- |
| Runnable application | [app/README.md](app/README.md) |
| Plans | [PLAN_V1.md](PLAN_V1.md), [PLAN_V2.md](PLAN_V2.md), [PLAN_V3.md](PLAN_V3.md) |
| Evaluation cases (≥20) | [docs/EVALUATION_CASES.md](docs/EVALUATION_CASES.md), [app/evaluation/cases.json](app/evaluation/cases.json) |
| Results by version | [results/](results/) (`v1/`, `v2/`, `v3/`) |
| Architecture | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/architecture.mmd](docs/architecture.mmd) |
| Setup / evaluation | [docs/SETUP_AND_EVALUATION.md](docs/SETUP_AND_EVALUATION.md) |
| Threat model | [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) |
| Historical notes | [Past Review/](Past%20Review/) |
| Version notes | [VERSION.md](VERSION.md) |

## 安装 / Install

```bash
cd app
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env
```

## 配置 `.env` / Configure providers

Copy `app/.env.example` → `app/.env`:

| Mode | What to set |
| --- | --- |
| **demo** | nothing required (scripted control-logic model) |
| **LM Studio** | `AUDIOQA_LMSTUDIO_URL=http://localhost:1234/v1`, `AUDIOQA_MODEL=…` |
| **Ollama** | `AUDIOQA_OLLAMA_URL=http://localhost:11434`, `AUDIOQA_MODEL=…` |
| **DeepSeek** | `DEEPSEEK_API_KEY=…`, optional `DEEPSEEK_BASE_URL`, `AUDIOQA_MODEL=deepseek-chat` |

LM Studio / Ollama stay localhost-only. DeepSeek sends prompt/tool JSON off-machine; raw WAV bytes are not uploaded.

## 生成评测 WAV / Generate fixtures

```bash
cd app
python scripts/make_demo.py              # small library under data/generated/
python scripts/generate_eval_wavs.py     # full evaluation suite
```

## CLI

```bash
cd app
python -m audioqa.cli data/generated/hum50 --model demo --transport mcp --repair
# or: audioqa data/generated/hum50 --model demo --repair
```

Approve each write by typing `yes`. Resume / memory:

```bash
python -m audioqa.cli --resume runs/<run_dir> --model demo
python -m audioqa.cli --show-memory
```

## Web UI（推荐完整体验）

```bash
cd app
python -m audioqa.web
# or: audioqa-web
```

Open **http://127.0.0.1:8765**

In the page you can: pick a library fixture or upload WAVs → view waveform/spectrum → choose provider (demo / deepseek / lmstudio / ollama) → run agent or baseline → **Approve / Deny** repairs → inspect report, trace, tokens, cost, and the live flow strip (inspect → spectrum → propose repair → approval → finish).

Optional: `AUDIOQA_WEB_HOST`, `AUDIOQA_WEB_PORT` in `.env`.

## Evaluation

```bash
cd app
pytest -q
python evaluation/run.py --model demo --transport direct --trials 3
```

## Syllabus verification note

- **Models used:** scripted `DemoModel`; optional local Llama via LM Studio/Ollama; optional remote DeepSeek.
- **How tested:** `pytest`; `evaluation/run.py` (≥20 cases × trials × baseline/agent); web console smoke via FastAPI + demo provider.
- **Known limitation:** Synthetic speech-like fixtures; perceptual quality is not claimed.

## Comparison with sample projects

- **What did you use?** EE599 patterns: tool-using agents, MCP, approval before mutation, `pass@k` / `pass^k`.
- **What is different?** Short-WAV DSP domain; host-side approved writes; V2 control points; V3 interactive web host with visualization.
- **What did you contribute and test?** See V2 notes plus `app/src/audioqa/web.py` + `app/web/static/` console; layout under `docs/`, `results/`, `Past Review/`.

Presentation video (Unlisted YouTube) link: _to be added before Dec 4 class_.
