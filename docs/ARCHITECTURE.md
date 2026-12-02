# Final-oriented architecture (V3)

V3 keeps the V2 host loop and adds a FastAPI web console (`audioqa.web`) as an alternate front-end with waveform/spectrum visualization and browser approval.

```mermaid
flowchart TD
    USER["User"] -->|"Request / Target rate / Resume"| CLI["CLI / Web Console"]
    CLI --> HOST["Agent Loop<br/>Validation / Limits / Resume"]

    HOST -->|"Context"| MODEL["Local LLM<br/>Llama / LM Studio / Demo"]
    MODEL -->|"Actions"| HOST

    HOST <-->|"MCP stdio"| MCP["MCP Server<br/>Read-only"]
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
    APPROVAL -->|"Approved"| WRITE["Host Writer<br/>Hash Check / Remeasure"]
    WRITE --> OUTPUT[("Processed WAVs")]
    WRITE -->|"Results"| HOST

    HOST <-->|"Save / restore"| STATE[("State<br/>state.json")]
    HOST <-->|"Advisory only"| MEMORY[("Memory<br/>preferred_target_rate")]
    HOST --> TRACE[("Traces<br/>trace.jsonl")]
    HOST --> REPORT["Report<br/>JSON / HTML"]
    OUTPUT -.->|"Playback"| REPORT
    USER -->|"--clear-memory / edit JSON"| MEMORY

    CASES["22 Test Cases<br/>held-out / deny / resume / injection"] --> EVAL["Evaluation<br/>Baseline vs Agent<br/>pass@k / pass^k"]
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
- `src/audioqa/engine.py`: application-controlled loop, Pydantic report validation, tool argument checks, step/time/token limits, approval and logging.
- `src/audioqa/model.py`: LM Studio/Ollama adapters; structured next-action proposals; a separately labeled scripted demo.
- The LM Studio adapter constrains action-specific argument shapes and removes completed measurements from the next-step schema. It exposes only evidence-supported, user-requested repair candidates; the model still chooses which available analyses/proposals to use and interprets the final findings. Baseline inference is constrained to a final report after its fixed pipeline.
- `src/audioqa/mcp_server.py` and `transport.py`: real MCP stdio server/client, two read-only tools. Direct mode is an offline adapter, not an MCP demonstration.
- `src/audioqa/audio.py`: bounded DSP calculations and transformations.
- `evaluation/run.py`: independent case fixtures, simulated approval responses, objective grader, repeated-trial summaries.

Default limits: 24 actions, 180 seconds of agent work, 30,000 reported model tokens, 1,200 output tokens per model call, 15 seconds per measurement call. Approval waiting is human-paced and can exceed the wall-clock limit; no further model action starts once the limit is reached. The model token limit is checked between calls; one in-flight request can cross it. State snapshots in V1 support inspection only, not resuming. There is no cross-run memory.

No audio write tool is exposed through MCP. Model and tool requests cannot approve themselves. Every approved repair is an independent alternative from the original; this version does not compose a multi-stage repair chain. Local reports and diagnostic logs are app-generated outputs; original user audio is never overwritten.


## V2 control points

- **Host-bound target_rate:** when the user supplies a target, the host injects it into `inspect_audio` even if the model omits the argument.
- **Evidence reconcile:** finish findings cannot keep objective labels absent from measurement flags.
- **Resume:** `--resume RUN_DIR` restores `state.json` and continues; identical completed external actions are not re-executed.
- **Memory:** `preferred_target_rate` in `AUDIOQA_MEMORY_PATH` / `~/.audioqa/memory.json`; `--show-memory`, `--set-memory-target-rate`, `--clear-memory`.
