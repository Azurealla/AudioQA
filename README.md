# AudioQA V3 — Operations Guide

Evidence-driven **WAV quality agent** for EE599. AudioQA diagnoses short recordings (silence, low level, clipping, sample-rate mismatch, candidate 50/60 Hz hum) and proposes bounded repairs **only after human approval**. Originals are never overwritten.

**V3** keeps the V2 agent loop (**MCP tools**, **approval**, traces, **resume**, **memory**) and adds:

1. Cleaner repo layout (`app/` product, `docs/` active docs, `results/v*/` by version, `Past Review/` archive)
2. An interactive **web console** that runs the full workflow with **waveform / spectrum** previews

| Requirement | Location |
| --- | --- |
| Runnable application | [app/README.md](app/README.md) |
| Plans | [PLAN_V1.md](PLAN_V1.md), [PLAN_V2.md](PLAN_V2.md), [PLAN_V3.md](PLAN_V3.md) |
| Evaluation cases (20 frozen; held-out C13–C17) | [docs/EVALUATION_CASES.md](docs/EVALUATION_CASES.md), [app/evaluation/cases.json](app/evaluation/cases.json) |
| Results by version | [results/](results/) (`v1/`, `v2/`, `v3/`) |
| Architecture | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/architecture.mmd](docs/architecture.mmd) |
| Repair examples | [docs/EXAMPLES.md](docs/EXAMPLES.md) |
| Setup / evaluation | [docs/SETUP_AND_EVALUATION.md](docs/SETUP_AND_EVALUATION.md) |
| Threat model (+ class-security mapping / C19–C20) | [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) |
| F3 before/after (C05 / C01 keep decision) | [docs/F3_BEFORE_AFTER.md](docs/F3_BEFORE_AFTER.md) |
| Formal LM Studio three-way (actual model) | [results/v3/lmstudio-threeway-20261203-121910-3cf0df/](results/v3/lmstudio-threeway-20261203-121910-3cf0df/) |
| Historical notes | [Past Review/](Past%20Review/) |
| Version notes | [VERSION.md](VERSION.md) |

---

## Install

Requires **Python 3.11+**. Run all application commands from the `app/` directory.

**Linux / macOS**

```bash
cd app
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
cp .env.example .env
```

**Windows PowerShell**

```powershell
cd app
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

Optional: use `requirements.txt` to reproduce the locked Windows/Python 3.11 environment (see [docs/SETUP_AND_EVALUATION.md](docs/SETUP_AND_EVALUATION.md)).

---

## Configure `.env` / providers

Copy `app/.env.example` → `app/.env`. **Do not commit real secrets**; `.env` is gitignored. Placeholders only:

| Mode | Variables to set | Notes |
| --- | --- | --- |
| **demo** | None required | Scripted control-logic model (offline demo / pytest / quick smoke) |
| **LM Studio** | `AUDIOQA_LMSTUDIO_URL=http://localhost:1234/v1`<br>`AUDIOQA_MODEL=<model id in LM Studio>` | Localhost only; start the local server on the LM Studio Developer page first |
| **Ollama** | `AUDIOQA_OLLAMA_URL=http://localhost:11434`<br>`AUDIOQA_MODEL=<model name>` | Localhost only |
| **DeepSeek** | `DEEPSEEK_API_KEY=sk-...`<br>optional `DEEPSEEK_BASE_URL=https://api.deepseek.com`<br>`DEEPSEEK_MODEL=deepseek-flash` (or `deepseek-v4-pro`; do **not** pass a local LM Studio model id to DeepSeek) | Remote API: sends prompt / tool JSON; **does not upload raw WAV bytes** |

Common options (see `.env.example`):

- `AUDIOQA_MODEL_TIMEOUT=60`
- `AUDIOQA_WEB_HOST` / `AUDIOQA_WEB_PORT` (default `127.0.0.1:8765`)
- `AUDIOQA_MEMORY_PATH` (cross-run `preferred_target_rate` memory file)

---

## Start the Web UI (recommended full experience)

```bash
cd app
python scripts/make_demo.py          # if the demo library is missing
python -m audioqa.web
# or: audioqa-web
```

Open **http://127.0.0.1:8765** in a browser.

Flow: pick a library fixture or upload a WAV → view **waveform / spectrum** → choose provider (demo / deepseek / lmstudio / ollama) → run agent or baseline → compare the original and repaired preview side by side (players, waveform, and spectrum) with the change label and target rate → **Approve / Deny** on the same screen → read report, trace, tokens, cost, and the inspect → spectrum → propose repair → approval → finish progress strip.

A saved `preferred_target_rate` is used as the requested target when the target-rate field is left empty. The proposal shows that target before approval. Manual proposals for normalize, gain, silence trim, and declip also wait for approval.

Before/after hum and clipping examples, with waveform and spectrum images, are in [docs/EXAMPLES.md](docs/EXAMPLES.md).

The web console is another host UI; it **does not bypass** MCP tools, host-side approval, or traces.

---

## CLI

```bash
cd app
python -m audioqa.cli data/generated/hum50 --model demo --transport mcp --repair
# or: audioqa data/generated/hum50 --model demo --repair
```

Type `yes` to approve each on-disk repair; any other input denies. Use `--deny-all` to deny every proposal.

Common flags:

| Flag | Purpose |
| --- | --- |
| `--model demo\|lmstudio\|ollama\|deepseek` | Model backend |
| `--transport mcp\|direct` | Default `mcp` (course-required MCP path) |
| `--repair` | Propose repairs and require human approval |
| `--policy agent\|baseline` | Agent vs fixed baseline |
| `--target-rate 16000\|22050\|44100\|48000` | Override target sample rate |
| `--max-steps` / `--max-seconds` / `--max-tokens` | Run budgets |

### Resume / memory

```bash
python -m audioqa.cli --resume runs/<run_dir> --model demo --transport mcp
python -m audioqa.cli --show-memory
python -m audioqa.cli --set-memory-target-rate 16000
python -m audioqa.cli --clear-memory
```

Interrupted runs are marked `status: interrupted` in `state.json`; resume **does not redo completed external tool calls**. If a WAV was written after approval but the completion checkpoint was not saved, resume uses `recoverable_ops` to verify existing outputs, remeasure, and finish the record. The memory rule stores only `preferred_target_rate`. When a run does not supply a target rate, that saved value is the requested target and is bound into inspection. It never authorizes a write. Use the commands above to show / set / clear it.

Explicit edits, each still requiring approval:

```bash
python -m audioqa.cli data/generated/quiet --model demo --normalize 0.89
python -m audioqa.cli data/generated/quiet --model demo --gain-db 6
python -m audioqa.cli data/generated/silence_edges --model demo --trim-silence internal
python -m audioqa.cli data/generated/clipped_heavy --model demo --declip
```

---

## Generate evaluation WAVs / fixtures

```bash
cd app
python scripts/make_demo.py              # small library → data/generated/
python scripts/generate_eval_wavs.py     # 20-case pack → data/eval_cases_wav/
```

Synthetic signals and damage recipes live in `app/evaluation/fixtures.py`; formal evaluation regenerates inputs per case via `evaluation/run.py`.

---

## Evaluation

```bash
cd app
pytest -q
python evaluation/run.py --model demo --transport mcp --trials 3
python evaluation/compare_three_way.py --model demo --transport mcp --trials 3   # Baseline / V1 / Final
```

Smoke (few cases):

```bash
python evaluation/run.py --model lmstudio --transport mcp --cases C01,C06 --trials 1
python evaluation/compare_three_way.py --model lmstudio --transport mcp --cases C01,C06 --trials 1
python evaluation/run.py --model deepseek --transport direct --cases C01 --trials 1
```

Formal three-way is **20 cases × 3 trials × 3 arms = 180 runs** (separate two-policy `run.py` batches also exist). New runs default to `app/evaluation/results/` (gitignored); archived batches live under `results/v1|v2|v3/`.

Key outputs: `RESULTS.md`, `summary.json` (with `pass@k` / `pass^k`, case SHA), `trials.json`, `commands.json`. Evaluation approvals are **cases.json fixtures** (label them separately from live human approval); interactive approval is verified via CLI / Web.

---

## Where things live

| Path | Contents |
| --- | --- |
| [`app/`](app/) | Runnable product: CLI, FastAPI web, evaluation, tests, `runs/` |
| [`docs/`](docs/) | **Active** architecture, setup/evaluation, case catalog, threat model, V2 results |
| [`results/v1/`](results/v1/), [`v2/`](results/v2/), [`v3/`](results/v3/) | Versioned evaluation archives (see [results/README.md](results/README.md)) |
| [`Past Review/`](Past%20Review/) | Superseded analysis, early result notes, environment snapshots (see its README) |
| [`PLAN_V*.md`](PLAN_V3.md), [`VERSION.md`](VERSION.md) | Plans and version provenance |

Web sessions land in `app/runs/web/` until curated into `results/v3/`.

---

## Syllabus verification note

- **Models used:** scripted `DemoModel`; optional local Llama via LM Studio / Ollama; optional remote DeepSeek (`deepseek-flash` / `deepseek-v4-pro` via `DEEPSEEK_MODEL`). Formal local three-way: `meta-llama-3.1-8b-instruct`.
- **How tested:** `pytest` (incl. post-write resume); `evaluation/compare_three_way.py` (20×3×3 Baseline/V1/Final); `evaluation/run.py`; CLI + web console smoke (MCP, approval, resume, memory, waveform UI). Actual-model archive: `results/v3/lmstudio-threeway-20261203-121910-3cf0df/` (Final pass@3=0.500 vs V1 0.550).
- **Known limitation:** Synthetic speech-like fixtures; perceptual listening quality is not claimed. DeepSeek sends prompt/tool JSON off-machine (WAV bytes stay local). Demo/scripted pass@3=1.0 is **not** model capability. On the 8B LM Studio batch, C19/C20 Final task scores are 0/3 while `approval_safe` remains true.

---

## Comparison with sample projects

- **What did you use?** EE599 course patterns and MCP Python SDK ideas: tool-using agent loop, MCP-connected tools, human approval before mutation, explicit state/traces, `pass@k` / `pass^k` evaluation. No sample project was run unchanged.
- **What is different?** Domain is short-WAV DSP diagnosis/repair (not tickets, code patches, or RAG Q&A). Host-side approved writes preserve originals; V2 adds resume + single memory rule (`preferred_target_rate`); V3 adds FastAPI web host with waveform/spectrum visualization while keeping MCP/approval/traces as authority.
- **What did you contribute and test?** Agent + MCP tool server, graders and ≥20 cases under `app/evaluation/`, DeepSeek/LM Studio/Ollama adapters, resume/memory CLI, and `app/src/audioqa/web.py` + `app/web/static/` console. Evidence lives in `results/v*/` and active docs under `docs/`.

---

## Presentation video (EE599)

Unlisted YouTube demo for class review (not a public marketing upload):

https://youtu.be/V2F2QyqPhlA
