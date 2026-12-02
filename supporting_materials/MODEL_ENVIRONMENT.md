# Actual local-model evaluation environment

- Evaluation date: November 6, 2026 (America/Los_Angeles).
- Model family: Meta Llama 3.1 8B Instruct; local model metadata publisher: `bartowski`.
- Requested loaded instance identifier: `meta-llama-3.1-8b-instruct:2`.
- Model architecture/format/quantization: `llama` / GGUF / `Q4_K_S`.
- Loaded context: 8,192 tokens; model-advertised maximum: 131,072 tokens. The loaded context is the operative limit.
- Model size reported by LM Studio CLI: 4.69 GB.
- LM Studio application version: 0.4.28.0 (file version 0.4.28+2); CLI commit: `43d4b26`.
- Local endpoint: `http://127.0.0.1:1234/v1/chat/completions`.
- CPU: AMD Ryzen 7 7745HX with Radeon Graphics.
- GPU reported by NVIDIA tools: NVIDIA GeForce RTX 4070 Laptop GPU, 8,188 MiB total VRAM. AMD integrated graphics also present. Exact layer offload and electricity use were not measured.
- Sampling: temperature 0; trial seed 0, 1 or 2; maximum 1,200 generated tokens per model call. LM Studio handles schema-constrained generation. Repeated deterministic decoding is not a broad estimate across arbitrary sampling settings.
- Run limits: 24 actions, 180 seconds, 30,000 reported tokens; model request timeout 60 seconds; measurement-tool timeout up to 15 seconds.
- Transport: actual MCP stdio subprocess, not the direct offline adapter.
- Approval decisions in evaluation: explicit simulated fixtures; source preservation and write authorization are checked by code.
- Local API fee: zero; hardware/electricity excluded. Input/output tokens are those reported by LM Studio, not estimates from audio length.

## Interpretation of runs

Preparatory runs during model loading or with the unloaded alias are integration diagnostics, not formal evaluation. Their failures remain in the repository's result folders and are identified separately. The formal batch is listed in `INITIAL_RESULTS.md`; every case in that batch, including errors/timeouts, must be counted.

The integration check also exposed repeated completed-tool requests. Before freezing the formal evaluation, the host/model interface was tightened: action-specific argument schemas, a report-only baseline schema, and state-dependent removal of completed tool actions. Both policies use the same model and sampling/budget settings; their prompts/action spaces differ because one is a fixed pipeline with one reporting call and the other is an agent loop. No test label or expected outcome is sent to the model.

Full system prompts, action schemas and raw model responses for the finalized interface are saved in model-response trace events. Source code reconstructs the exact context sent in each model-request event. No model judge is used.
