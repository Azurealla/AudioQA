# Audio Quality Diagnosis and Controlled Repair
**Qixin Xiao 4743700537 November 6, 2026**

**Target users.** 

Students and junior audio/ML engineers checking short recordings before experiments or dataset preparation.

**Task and scope.**

Inspect 1-8 mono or stereo WAV files, up to 30 seconds each at 8-96 kHz. Produce a viewable HTML/JSON report covering silence, low level, clipping, sample-rate mismatch and candidate 50/60 Hz interference. When requested, propose bounded gain, notch filtering or resampling. Each output requires explicit approval and preserves the original. Each repair is an independent alternative. Transcription, general denoising, clipping reconstruction, persistent memory and interruption recovery are outside V1.

**Tools and workflow.** 

A Python CLI hosts a local Llama model through LM Studio. Two read-only MCP tools, `inspect_audio` and `analyze_spectrum`, provide numerical evidence. The host validates actions and parameters, records state and traces, handles tool errors, and enforces step/time/token limits. Approved processing runs in the host and is remeasured. Logs include model/tool calls, results, approvals, tokens, API fees and elapsed time.

**Baseline.**

A fixed pipeline inspects every file, analyzes readable files spectrally, applies rule-based repair proposals, then makes one model call for the report. Agent and baseline use the same model, inputs, tools, approval fixtures and maximum budgets. Scripted demo results are kept separate.

**Evaluation and metrics.** 

Use 12 frozen synthetic cases with explicit PASS/FAIL rules and three reset trials per case per policy. Require exact issue labels, required actions, source preservation and approval compliance. Report task success, pass@3, pass^3, issue precision/recall, repair checks, approval safety, tokens, API fees and time. Analyze two actual-model failures and propose targeted improvements. Synthetic scores do not establish perceptual quality or real-speech generalization.
