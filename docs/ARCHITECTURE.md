# Final architecture (AudioQA V3)

Final submission architecture for the evidence-driven WAV quality agent. The host loop from V2 remains authoritative; V3 adds a FastAPI web console (`audioqa.web`) as an alternate front-end with waveform/spectrum visualization and browser approval. CLI and Web share the same agent loop, MCP tools, state, memory, traces, and approval gate.

```mermaid
flowchart TD
    User["User"] <--> UI["CLI and Web console"]
    UI <--> Agent["Agent loop<br/>Validation, limits, resume, evidence checks"]

    Agent <-->|Model requests and responses| Model["Language model<br/>DeepSeek / LM Studio / demo"]
    Agent <-->|Save and restore progress| State[("Saved state<br/>state.json")]
    Agent <-->|Advisory preferred_target_rate| Memory[("Memory<br/>preferred_target_rate")]
    User -->|Show / set / clear memory| Memory

    Agent -->|Call read-only tools| MCP["MCP server stdio"]
    MCP -->|Tool call| Inspect["MCP tool: inspect_audio<br/>Level / silence / clipping / rate"]
    MCP -->|Tool call| Spectrum["MCP tool: analyze_spectrum<br/>50 / 60 Hz candidates"]
    Inspect <-->|Read WAV metrics| Data[("WAV inputs and eval fixtures")]
    Spectrum <-->|Read spectrum| Data
    Inspect -->|Measurement results| Agent
    Spectrum -->|Spectrum evidence| Agent
    Agent -->|Bind trusted target_rate| Inspect

    Agent -->|Proposed repair preview| Approval{"Human approval"}
    User -->|Approve or deny<br/>CLI prompt or Web buttons| Approval
    Approval -->|Approved write| Write["Host writer<br/>Hash check / remeasure"]
    Approval -->|Denied: revise or stop| Agent
    Data -->|Original bytes for transform| Write
    Write -->|Write repaired copy| Output[("Processed WAVs")]
    Write -->|Action result| Agent

    Agent -->|Append calls, results, cost, time| Trace[("Execution traces<br/>trace.jsonl")]
    Agent -->|Validated findings| Report["Report<br/>JSON / HTML"]
    Output -.->|Playback in Web / report| Report

    Cases["≥20 evaluation cases<br/>deny / resume / injection / held-out"] --> Evaluation["Evaluation<br/>Baseline vs agent<br/>pass@k, pass^k, cost, time"]
    Trace --> Evaluation
    Report --> Evaluation
    Evaluation -.->|Independent trials| Agent

    classDef interface fill:#dbeafe,stroke:#2563eb,color:#172554;
    classDef agent fill:#ede9fe,stroke:#7c3aed,color:#3b0764;
    classDef tool fill:#cffafe,stroke:#0891b2,color:#164e63;
    classDef storage fill:#dcfce7,stroke:#16a34a,color:#14532d;
    classDef approval fill:#fef3c7,stroke:#d97706,color:#78350f;
    classDef evaluation fill:#fce7f3,stroke:#db2777,color:#831843;

    class User,UI interface;
    class Agent,Model agent;
    class MCP,Inspect,Spectrum,Write tool;
    class State,Memory,Data,Output,Trace storage;
    class Approval approval;
    class Report,Cases,Evaluation evaluation;
```

Standalone Mermaid source: [architecture.mmd](architecture.mmd).

## Boundaries and actual implementation

- `src/audioqa/web.py` + `web/static/`: FastAPI console — upload/library, waveform & spectrum preview, provider select (demo / DeepSeek / LM Studio / Ollama), live flow, threaded run so browser approval stays responsive, report/trace/cost.
- `src/audioqa/cli.py`: CLI host for the same loop; `--repair` prompts for approval; `--resume`, memory show/set/clear.
- `src/audioqa/engine.py`: application-controlled loop, Pydantic report validation, tool argument checks, step/time/token limits, approval and logging, resume without replaying completed external actions.
- `src/audioqa/model.py`: DeepSeek, LM Studio, and Ollama adapters; structured next-action proposals; a separately labeled scripted `demo` model for offline smoke tests.
- The LM Studio / OpenAI-compatible adapters constrain action-specific argument shapes and remove completed measurements from the next-step schema. They expose only evidence-supported, user-requested repair candidates; the model still chooses which available analyses/proposals to use and interprets the final findings. Baseline inference is constrained to a final report after its fixed pipeline.
- `src/audioqa/mcp_server.py` and `transport.py`: real MCP stdio server/client with two read-only tools (`inspect_audio`, `analyze_spectrum`). Direct mode is an offline adapter, not an MCP demonstration. No write tool is exposed through MCP.
- `src/audioqa/audio.py`: bounded DSP calculations and transformations used by tools and the host writer.
- `src/audioqa/memory.py`: single cross-run memory rule — `preferred_target_rate` under `AUDIOQA_MEMORY_PATH` / `~/.audioqa/memory.json`.
- `evaluation/run.py`: independent case fixtures (≥20), simulated approval responses, objective grader, repeated-trial `pass@k` / `pass^k` summaries.

Default limits: 24 actions, 180 seconds of agent work, 30,000 reported model tokens, 1,200 output tokens per model call, 15 seconds per measurement call. Approval waiting is human-paced and can exceed the wall-clock limit; no further model action starts once the limit is reached. The model token limit is checked between calls; one in-flight request can cross it.

Model and tool requests cannot approve themselves. Every approved repair is an independent alternative from the original; this version does not compose a multi-stage repair chain. Local reports and diagnostic logs are app-generated outputs; original user audio is never overwritten.

## Control points (final)

- **Host-bound target_rate:** when the user supplies a target (or memory supplies an advisory rate the host adopts), the host injects it into `inspect_audio` even if the model omits the argument.
- **Evidence reconcile:** finish findings cannot keep objective labels absent from measurement flags.
- **Resume:** `--resume RUN_DIR` restores `state.json` and continues; identical completed external actions are not re-executed.
- **Memory:** `preferred_target_rate` only; `--show-memory`, `--set-memory-target-rate`, `--clear-memory` (or edit/delete the JSON).
- **Approval:** every write goes through human approve/deny (CLI `yes` / Web Approve–Deny / eval fixtures). Denied repairs leave originals unchanged.
