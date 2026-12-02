# AudioQA V3 plan (web console + repo hygiene)

**Title:** AudioQA — interactive evidence-driven WAV quality agent  
**User:** Student / junior audio or ML engineer checking 1–8 clips ≤30s.  
**Task / scope:** Same diagnostics as V2 (silence, low_level, clipping, sample_rate, candidate 50/60 Hz hum) with bounded repairs after human approval. V3 adds a single interactive webpage that runs the full host loop.  
**Tools:** MCP `inspect_audio`, `analyze_spectrum` (read-only); host `propose_repair` with human approval before write (CLI prompt or web Approve/Deny).  
**Baseline:** Unchanged fixed inspect+spectrum + rule-based repairs + one model call for the report.  
**V3 additions:**
- Repo hygiene: historical materials under `Past Review/`; versioned eval artifacts under `results/v1|v2|v3/`; active docs under `docs/`.
- FastAPI web console (`audioqa-web`): library/upload, waveform + spectrum visualization, provider select (demo / DeepSeek / LM Studio / Ollama), live flow strip, approval gate, report/trace/cost display.
- Package version `0.3.0`.

**Metrics:** Same as V2 (`pass@k` / `pass^k`, approval safety, tokens, elapsed). Web path is an alternate host UI, not a new grader.
