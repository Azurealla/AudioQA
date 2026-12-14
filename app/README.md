# AudioQA Application (V3)

Python 3.11+ CLI **and** FastAPI web console for WAV quality diagnosis with approved processing.

```bash
python3 -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
cp .env.example .env       # Windows: Copy-Item .env.example .env
python scripts/make_demo.py
```

## Web console (full workflow)

```bash
python -m audioqa.web
# open http://127.0.0.1:8765
```

Upload or pick library audio, visualize waveform/spectrum, run agent/baseline against demo / DeepSeek / LM Studio / Ollama, compare original and repaired preview side by side, approve repairs in the browser, and read report + trace + cost. Normalize, gain, silence trim, and declip can also be proposed from the console and still require approval.

## CLI

```bash
python -m audioqa.cli data/generated/hum50 --model demo --transport mcp --repair
```

Approve each output by typing `yes`; any other answer denies it. Open the printed `report.html` path. Demo mode is scripted, not LLM evaluation, but uses real DSP and MCP tools.

### Resume and memory

```bash
python -m audioqa.cli --resume runs/<run_dir> --model demo --transport mcp
python -m audioqa.cli --show-memory
python -m audioqa.cli --set-memory-target-rate 16000
python -m audioqa.cli --clear-memory
```

### Providers

- LM Studio: start the local server, set `AUDIOQA_MODEL`, use `--model lmstudio`
- DeepSeek: set `DEEPSEEK_API_KEY` (see `.env.example`), use `--model deepseek`

```bash
python -m pytest -q
python evaluation/run.py --model demo --transport direct --trials 3
```

See [setup](../docs/SETUP_AND_EVALUATION.md), [architecture](../docs/ARCHITECTURE.md), [V2 results](../docs/V2_RESULTS.md), and archived notes in [Past Review](../Past%20Review/). Originals are preserved. Model weights are not included.
