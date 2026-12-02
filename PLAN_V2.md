# AudioQA V2 plan (final-oriented)

**Title:** AudioQA — evidence-driven short-WAV quality agent  
**User:** Student / junior audio or ML engineer checking 1–8 clips ≤30s.  
**Task / scope:** Diagnose silence, low_level, clipping, sample_rate mismatch, candidate 50/60 Hz hum; optional bounded gain / notch / resample after approval; HTML/JSON report; originals preserved.  
**Tools:** MCP `inspect_audio`, `analyze_spectrum` (read-only); host `propose_repair` with human approval before write.  
**Baseline:** Fixed inspect+spectrum order, rule-based repair candidates, one model call for the report.  
**V2 additions:** Host-bound target rate; evidence-consistent finish labels; interrupt/resume; one memory rule (`preferred_target_rate`, deletable); ≥20 cases with held-out ≥5.  
**Metrics:** Binary PASS/FAIL per case; `pass@k` / `pass^k` (k=3); precision/recall; approval_safe; tokens; elapsed; held-out subset.
