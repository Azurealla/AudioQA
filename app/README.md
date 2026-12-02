# AudioQA Application (V2)

A Python CLI for WAV quality diagnosis and approved processing. Python 3.11+ is required.

Run these commands from this `app/` directory:

```bash
python3 -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
cp .env.example .env       # Windows: Copy-Item .env.example .env
python scripts/make_demo.py
python -m audioqa.cli data/generated/hum50 --model demo --transport mcp --repair
```

Approve each output by typing `yes`; any other answer denies it. Open the printed `report.html` path. Demo mode is scripted, not LLM evaluation, but uses real DSP and MCP tools.

### Resume and memory

```bash
# After an interrupted run:
python -m audioqa.cli --resume runs/<run_dir> --model demo --transport mcp

# Cross-run preferred target rate (advisory only; never authorizes writes):
python -m audioqa.cli --show-memory
python -m audioqa.cli --set-memory-target-rate 16000
python -m audioqa.cli --clear-memory
```

For actual model inference, start LM Studio, set `AUDIOQA_MODEL` in `.env`, and use `--model lmstudio`.

Optional remote DeepSeek (OpenAI-compatible chat completions; context leaves the machine):

```bash
# .env: DEEPSEEK_API_KEY=...  AUDIOQA_MODEL=deepseek-chat  DEEPSEEK_BASE_URL=https://api.deepseek.com
python -m audioqa.cli data/generated/hum50 --model deepseek --transport mcp
python evaluation/run.py --model deepseek --transport direct --cases C01 --trials 1
```

```bash
python -m pytest -q
python evaluation/run.py --model demo --transport direct --trials 3
python evaluation/run.py --model lmstudio --transport mcp --trials 3
```

See [setup and evaluation](../supporting_materials/SETUP_AND_EVALUATION.md), [architecture](../supporting_materials/ARCHITECTURE.md), [V2 results](../supporting_materials/V2_RESULTS.md), and [before/after C01–C05](../supporting_materials/BEFORE_AFTER_C01_C05.md). Originals are preserved. Model weights are not included.
