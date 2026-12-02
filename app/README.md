# AudioQA Application

A Python CLI for WAV quality diagnosis and approved processing. Python 3.11+ is required.

Run these commands from this `app/` directory:

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"
.venv/Scripts/python scripts/make_demo.py
.venv/Scripts/python -m audioqa.cli data/generated/hum50 --model demo --transport mcp --repair
```

Approve each output by typing `yes`; any other answer denies it. Open the printed `report.html` path to inspect the results and play processed audio. Demo mode is scripted, not LLM evaluation, but uses real DSP and MCP tools.

For actual model inference, start LM Studio, copy `.env.example` to `.env`, set `AUDIOQA_MODEL` to the loaded model identifier, and replace `--model demo` with `--model lmstudio`.

```powershell
.venv/Scripts/python -m pytest -q
.venv/Scripts/python evaluation/run.py --model demo --transport mcp --trials 3
.venv/Scripts/python evaluation/run.py --model lmstudio --transport mcp --trials 3
```

See [setup and evaluation](../supporting_materials/SETUP_AND_EVALUATION.md), [architecture](../supporting_materials/ARCHITECTURE.md), [known failures](../supporting_materials/ACTUAL_FAILURE_ANALYSIS.md), and [improvement plan](../supporting_materials/IMPROVEMENT_PLAN.md). Originals are preserved. Model weights are not included. `requirements.txt` records the original Windows environment; use `pyproject.toml` on other platforms. Local API fees exclude hardware and electricity.
