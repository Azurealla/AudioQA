# Final-oriented architecture (V3)

V3 keeps the V2 host loop and adds a FastAPI web console (`audioqa.web`) as an alternate front-end with waveform/spectrum visualization and browser approval. Final wrap-up adds **post-write interrupt recovery** (`recoverable_ops`) and a **three-arm** evaluation harness (Baseline / original V1 / Final).

```mermaid
flowchart TD
    USER["User"] -->|"Request / Target rate / Resume"| CLI["CLI / Web Console"]
    CLI --> HOST["Agent Host Loop<br/>Validation / Limits / Resume / Recoverable writes"]

    HOST -->|"Context"| MODEL["Model<br/>Demo / LM Studio / Ollama / DeepSeek"]
    MODEL -->|"Actions"| HOST

    HOST <-->|"MCP stdio (preferred) or direct"| MCP["MCP Server<br/>Read-only tools"]
    MCP <-->|"Metrics"| INSPECT["inspect_audio<br/>Level / Silence / Clipping / Rate"]
    MCP <-->|"Spectrum"| SPECTRUM["analyze_spectrum<br/>50 / 60 Hz"]
    INPUT[("Original WAVs")] --> INSPECT
    INPUT --> SPECTRUM

    HOST -->|"Bind trusted target_rate"| INSPECT
    HOST -->|"Evidence reconcile on finish"| HOST

    HOST -->|"Repair request"| PREP["Repair Preview<br/>Gain / Notch / Resample"]
    INPUT --> PREP
    PREP --> APPROVAL{"Human Approval"}
    USER -->|"Approve / Deny"| APPROVAL
    APPROVAL -->|"Denied"| HOST
    APPROVAL -->|"Approved"| WRITE["Host Writer<br/>Hash Check / Remeasure<br/>Recoverable op record"]
    WRITE --> OUTPUT[("Processed WAVs")]
    WRITE -->|"Results"| HOST

    HOST <-->|"Save / restore / post-write recover"| STATE[("State<br/>state.json + recoverable_ops")]
    HOST <-->|"Requested target when omitted"| MEMORY[("Memory<br/>preferred_target_rate")]
    HOST --> TRACE[("Traces<br/>trace.jsonl")]
    HOST --> REPORT["Report<br/>JSON / HTML"]
    OUTPUT -.->|"Playback"| REPORT
    USER -->|"--clear-memory / edit JSON"| MEMORY

    CASES["20 Frozen Cases<br/>held-out C13–C17 / deny / resume / injection"] --> EVAL["Evaluation<br/>Baseline vs V1 vs Final<br/>pass@k / pass^k"]
    EVAL -.->|"Trials"| HOST
    STATE --> EVAL
    REPORT --> EVAL

    classDef interface fill:#dbeafe,stroke:#3b82f6,color:#172554;
    classDef agent fill:#ede9fe,stroke:#8b5cf6,color:#3b0764;
    classDef tool fill:#cffafe,stroke:#06b6d4,color:#164e63;
    classDef storage fill:#dcfce7,stroke:#22c55e,color:#14532d;
    classDef approval fill:#fef3c7,stroke:#f59e0b,color:#78350f;
    classDef result fill:#fce7f3,stroke:#ec4899,color:#831843;
    class USER,CLI interface;
    class HOST,MODEL agent;
    class MCP,INSPECT,SPECTRUM,PREP,WRITE tool;
    class INPUT,OUTPUT,STATE,TRACE,MEMORY storage;
    class APPROVAL approval;
    class REPORT,CASES,EVAL result;
```

## Boundaries and actual implementation

- `src/audioqa/web.py` + `web/static/`: FastAPI console — upload/library, waveform & spectrum preview, provider select, live flow, threaded run so browser approval stays responsive, report/trace/cost.
- `src/audioqa/engine.py`: application-controlled loop, Pydantic report validation, tool argument checks, step/time/token limits, approval, logging, resume, and **recoverable approved-write records** for post-write crash recovery.
- `src/audioqa/model.py`: Demo / LM Studio / Ollama / DeepSeek adapters; structured next-action proposals; a separately labeled scripted demo.
- The LM Studio adapter constrains action-specific argument shapes and removes completed measurements from the next-step schema. It exposes only evidence-supported, user-requested repair candidates; the model still chooses which available analyses/proposals to use and interprets the final findings. Baseline inference is constrained to a final report after its fixed pipeline.
- `src/audioqa/mcp_server.py` and `transport.py`: real MCP stdio server/client, two read-only tools. Direct mode is an offline adapter, not an MCP demonstration.
- `src/audioqa/audio.py`: bounded DSP calculations and transformations.
- `evaluation/run.py`: baseline vs final agent (two policies).
- `evaluation/compare_three_way.py`: **Baseline / V1 Agent / Final Agent** on the same frozen `cases.json`, shared grader, k trials.
- `evaluation/v1_snapshot/`: frozen original V1 package (see `PROVENANCE.md`); `v1_adapter.py` maps I/O without changing V1 decision/approval behavior.

Default limits: 24 actions, 180 seconds of agent work, 30,000 reported model tokens, 1,200 output tokens per model call, 15 seconds per measurement call. Approval waiting is human-paced and can exceed the wall-clock limit; no further model action starts once the limit is reached. The model token limit is checked between calls; one in-flight request can cross it.

No audio write tool is exposed through MCP. Model and tool requests cannot approve themselves. Every approved repair is an independent alternative from the original; this version does not compose a multi-stage repair chain. Local reports and diagnostic logs are app-generated outputs; original user audio is never overwritten.

## Control points (V2 → final)

- **Host-bound target_rate:** when the user supplies a target, the host injects it into `inspect_audio` even if the model omits the argument.
- **Evidence reconcile:** finish findings cannot keep objective labels absent from measurement flags.
- **Resume:** `--resume RUN_DIR` restores `state.json` and continues; identical completed external actions are not re-executed. If an approved WAV was written but the completion checkpoint did not land, resume **remeasures** the existing output from `recoverable_ops` and continues.
- **Memory:** `preferred_target_rate` in `AUDIOQA_MEMORY_PATH` / `~/.audioqa/memory.json`; `--show-memory`, `--set-memory-target-rate`, `--clear-memory`. When a run omits the target rate, the saved preference is applied as the requested target and shown on the approval proposal. Memory never authorizes writes.
- **Edits:** gain, normalize-to-peak, silence trim, notch, resample, and clipped-peak softening are host proposals. `preview_repair` is a read-only MCP tool. CLI flags `--gain-db`, `--normalize`, `--trim-silence`, and `--declip` use the same approval gate.
