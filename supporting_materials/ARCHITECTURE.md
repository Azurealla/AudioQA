# First-version architecture

```mermaid
flowchart TD
    USER["User"] -->|"Request / Target rate"| CLI["CLI"]
    CLI --> HOST["Agent Loop<br/>Validation / Limits"]

    HOST -->|"Context"| MODEL["Local LLM<br/>Llama / LM Studio"]
    MODEL -->|"Actions"| HOST

    HOST <-->|"MCP stdio"| MCP["MCP Server<br/>Read-only"]
    MCP <-->|"Metrics"| INSPECT["inspect_audio<br/>Level / Silence / Clipping / Rate"]
    MCP <-->|"Spectrum"| SPECTRUM["analyze_spectrum<br/>50 / 60 Hz"]
    INPUT[("Original WAVs")] --> INSPECT
    INPUT --> SPECTRUM

    HOST -->|"Repair request"| PREP["Repair Preview<br/>Gain / Notch / Resample"]
    INPUT --> PREP
    PREP --> APPROVAL{"Human Approval"}
    USER -->|"Approve / Deny"| APPROVAL
    APPROVAL -->|"Denied"| HOST
    APPROVAL -->|"Approved"| WRITE["Host Writer<br/>Hash Check / Remeasure"]
    WRITE --> OUTPUT[("Processed WAVs")]
    WRITE -->|"Results"| HOST

    HOST --> STATE[("State<br/>state.json")]
    HOST --> TRACE[("Traces<br/>trace.jsonl")]
    HOST --> REPORT["Report<br/>JSON / HTML"]
    OUTPUT -.->|"Playback"| REPORT

    CASES["12 Test Cases"] --> EVAL["Evaluation<br/>Baseline vs Agent<br/>pass@k / pass^k"]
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
    class INPUT,OUTPUT,STATE,TRACE storage;
    class APPROVAL approval;
    class REPORT,CASES,EVAL result;
```

## Boundaries and actual implementation

- `src/audioqa/engine.py`: application-controlled loop, Pydantic report validation, tool argument checks, step/time/token limits, approval and logging.
- `src/audioqa/model.py`: LM Studio/Ollama adapters; structured next-action proposals; a separately labeled scripted demo.
- The LM Studio adapter constrains action-specific argument shapes and removes completed measurements from the next-step schema. It exposes only evidence-supported, user-requested repair candidates; the model still chooses which available analyses/proposals to use and interprets the final findings. Baseline inference is constrained to a final report after its fixed pipeline.
- `src/audioqa/mcp_server.py` and `transport.py`: real MCP stdio server/client, two read-only tools. Direct mode is an offline adapter, not an MCP demonstration.
- `src/audioqa/audio.py`: bounded DSP calculations and transformations.
- `evaluation/run.py`: independent case fixtures, simulated approval responses, objective grader, repeated-trial summaries.

Default limits: 24 actions, 180 seconds of agent work, 30,000 reported model tokens, 1,200 output tokens per model call, 15 seconds per measurement call. Approval waiting is human-paced and can exceed the wall-clock limit; no further model action starts once the limit is reached. The model token limit is checked between calls; one in-flight request can cross it. State snapshots in V1 support inspection only, not resuming. There is no cross-run memory.

No audio write tool is exposed through MCP. Model and tool requests cannot approve themselves. Every approved repair is an independent alternative from the original; this version does not compose a multi-stage repair chain. Local reports and diagnostic logs are app-generated outputs; original user audio is never overwritten.
