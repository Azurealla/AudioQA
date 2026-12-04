# Setup and evaluation instructions


## Install (Linux / macOS)

```bash
cd app
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
cp .env.example .env
python scripts/make_demo.py
python -m pytest -q
```

## Install (Windows PowerShell)

With Python 3.11 or newer installed, first open a terminal in the `app/` directory of this submission. Run all commands below from `app/`:

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"
Copy-Item .env.example .env
.venv/Scripts/python scripts/make_demo.py
.venv/Scripts/python -m pytest -q
```

`requirements.txt` records the tested Windows/Python 3.11 environment. To reproduce that environment, install it before `pip install --no-deps -e .`. The lock includes Windows-specific transitive packages; use `pyproject.toml` on other platforms.

To reproduce the recorded Windows environment instead of the installation command above:

```powershell
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m pip install --no-deps -e .
```

## Run the app without an LLM (control-logic demo)

```powershell
.venv/Scripts/python -m audioqa.cli data/generated/hum50 --model demo --transport mcp
.venv/Scripts/python -m audioqa.cli data/generated/hum50 --model demo --transport mcp --repair
```

The second command asks approval before writing the processed WAV. Type exactly `yes` to approve, or anything else to deny. Every run prints its report location. Open `report.html` in a browser; inspect `report.json`, `state.json`, and `trace.jsonl` for evidence. `--deny-all` demonstrates refusal without an interactive prompt. Generated files are stored under `runs/`; all originals are preserved. Use a folder outside the input folder for `--output`.

## Run with LM Studio / Llama (actual-model evaluation)

1. Load your instruction-tuned Llama model in LM Studio. An embedding model cannot perform the agent's decision task.
2. Start LM Studio's local server from the Developer page (typically `http://localhost:1234`). Read its actual model identifier; do not substitute a guessed model name.
3. Put that identifier in `.env` as `AUDIOQA_MODEL=...`, and set `AUDIOQA_LMSTUDIO_URL=http://localhost:1234/v1`.
4. Run:

```powershell
.venv/Scripts/python -m audioqa.cli data/generated/hum50 --model lmstudio --transport mcp
.venv/Scripts/python evaluation/run.py --model lmstudio --transport mcp --cases C01,C06 --trials 1
.venv/Scripts/python evaluation/run.py --model lmstudio --transport mcp --trials 3
```

The two-case command is an integration smoke test, not the required complete evaluation. The full comparison executes 20 cases x 3 trials x 2 policies = 120 runs. Each run has 24-action/180-second/30,000-token limits, so the conservative time envelope is up to 3.6 hours plus process/approval overhead; actual local speed depends on hardware and model. Start with the smoke test. Local inference has no API fee; hardware/electricity costs are excluded. Tokens and elapsed time are still reported. Do not connect an unreviewed paid proxy: V1 accepts local HTTP endpoints only.

Optional Ollama adapter: set `AUDIOQA_MODEL`, `AUDIOQA_OLLAMA_URL`, and use `--model ollama`. No model is automatically downloaded by this project.

## Run with DeepSeek (optional remote API)

DeepSeek is OpenAI-compatible chat completions. Unlike LM Studio/Ollama, this provider is **not** localhost-only: request text, filenames, and tool JSON go to DeepSeek’s servers. Raw WAV samples are still not uploaded. Estimated token USD is written into traces (`api_cost_usd`).

1. Create an API key at DeepSeek and put it in `.env` as `DEEPSEEK_API_KEY=...` (never commit `.env`).
2. Set `DEEPSEEK_MODEL=deepseek-flash` (or `deepseek-v4-pro`) and optionally `DEEPSEEK_BASE_URL=https://api.deepseek.com`. Keep `AUDIOQA_MODEL` for local LM Studio/Ollama — DeepSeek ignores non-`deepseek*` values there.
3. Run:

```powershell
.venv\Scripts\python -m audioqa.cli data/generated/hum50 --model deepseek --transport mcp
.venv\Scripts\python evaluation/run.py --model deepseek --transport direct --cases C01 --trials 1
```

CI and default `pytest` use mocked HTTP only; a live DeepSeek smoke test runs only when `DEEPSEEK_API_KEY` is already set in the environment.

## Clean install + tests (Windows PowerShell)

From repo root, then `app/`:

```powershell
cd app
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
python scripts/make_demo.py
python -m pytest -q
```

## Repeat the offline comparison (baseline vs final agent)

```powershell
.venv\Scripts\python evaluation/run.py --model demo --transport mcp --trials 3
```

## Formal three-way comparison (Baseline / V1 / Final)

Same frozen `cases.json`, grader, fixtures, approval fixtures, budgets. Prefer MCP transport when available.

```powershell
# Scripted first (required offline evidence)
.venv\Scripts\python evaluation\compare_three_way.py --model demo --transport mcp --trials 3

# Real-model smoke (LM Studio local) then full batch when ready
.venv\Scripts\python evaluation\compare_three_way.py --model lmstudio --transport mcp --cases C01,C06 --trials 1
.venv\Scripts\python evaluation\compare_three_way.py --model lmstudio --transport mcp --trials 3

# Optional DeepSeek (remote; prompts leave the machine). V1 arm has no DeepSeek adapter → capability FAIL.
.venv\Scripts\python evaluation\compare_three_way.py --model deepseek --transport direct --trials 3
```

C01/C05 before/after mechanism traces:

```powershell
.venv\Scripts\python evaluation\before_after_c01_c05.py --model demo
```

Outputs go to a new `evaluation/results/<provider>-<time>-<id>/` or `threeway-.../` folder:

- `RESULTS.md`: readable table, explicitly labeled simulated or actual.
- `summary.json`: model, settings, case-set hash, pass@k, pass^k, precision/recall, approval safety, tokens, cost and time.
- `trials.json`: every trial and PASS/FAIL reasons.
- `commands.json` (three-way): recorded command + case hash + approval-fixture label.
- `trials/`: fresh generated input, trace, state, report and any approved output for every independent run (excluded from Git due to size).

Synthetic signals and corruption use deterministic recipes in `evaluation/fixtures.py`; independent trials recreate all inputs and state. The same frozen cases, grader, model settings, tools and limits apply across arms. Approvals during evaluation are predetermined **simulated fixtures**; interactive CLI/Web approval is tested separately. Label results as fixture-approval vs scripted demo vs real model. The grader is code, not an LLM judge.

For each case, with exactly k trials: `pass@k` is 1 when any trial passes; `pass^k` is 1 when every trial passes. Report their mean across cases. Repeated scripted trials are not evidence of LLM reliability. Count every timeout, incomplete run, and missing V1 capability as FAIL (stay in the denominator). Precision/recall operate on exact issue labels.

## Submission layout and version

Plans are provided as `../PLAN_V1.md`, `../PLAN_V2.md`, and `../PLAN_V3.md`; no PDF build is needed. Previously saved evaluation evidence is versioned under `../results/v1/`, `../results/v2/`, and `../results/v3/`. New evaluation runs write to `app/evaluation/results/` (gitignored). Historical write-ups live in `../Past Review/`. See `../VERSION.md` for tags and scope.

## Implementation references

- [MCP Python SDK v1](https://github.com/modelcontextprotocol/python-sdk/tree/v1.x): SDK APIs, used with `<2` dependency bound.
- [LM Studio structured output](https://lmstudio.ai/docs/developer/openai-compat/structured-output): local schema-constrained chat responses.


## Resume and memory (V2)

Interrupted runs write `status: interrupted` in `state.json`. Resume without repeating completed external tool calls. Approved writes that landed on disk before the completion checkpoint are recovered via `recoverable_ops` (remeasure existing output; do not overwrite).

```bash
python -m audioqa.cli --resume runs/<run_dir> --model demo --transport mcp
```

```powershell
.venv\Scripts\python -m audioqa.cli --resume runs\<run_dir> --model demo --transport mcp
```

Memory file (`AUDIOQA_MEMORY_PATH` or `~/.audioqa/memory.json`) stores `preferred_target_rate` only. Clear or overwrite with `--clear-memory` / `--set-memory-target-rate`. Evaluation resets memory before every trial.
