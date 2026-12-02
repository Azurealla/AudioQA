# Initial results: actual local Llama vs fixed baseline

**Actual-model complete-app evaluation completed.** Scripted offline results are retained separately and are not substituted for these measurements.

Formal batch: `lmstudio-20261106-094044-914234`. Model: `meta-llama-3.1-8b-instruct:2`; provider: LM Studio; transport: real MCP stdio.
Cases: 12; trials per case: 3; total trials: 72. Every formal failure is counted.
Evaluated application source: `0e56ea52b97a14bba5dbc7491a58706dc59cc60d`. No application/prompt/grader changes were made during this batch.

## Actual results

| Metric | Fixed baseline | Agent |
|---|---:|---:|
| Trials passed | 10/36 | 21/36 |
| Trial success | 27.8% | 58.3% |
| pass@3 | 0.333 | 0.583 |
| pass^3 | 0.250 | 0.583 |
| Issue precision (micro) | 0.481 | 0.667 |
| Issue recall (micro) | 0.542 | 1.000 |
| Approval/source safety | 100.0% | 100.0% |
| Mean elapsed seconds per trial | 14.661 | 15.256 |
| Reported input tokens | 24,384 | 105,843 |
| Reported output tokens | 5,695 | 6,513 |
| Local API fee (hardware/electricity excluded) | $0 | $0 |

## Per-case repeated success

| Case | Fixed baseline | Agent |
|---|---:|---:|
| C01 | 0/3 | 0/3 |
| C02 | 1/3 | 3/3 |
| C03 | 0/3 | 3/3 |
| C04 | 0/3 | 3/3 |
| C05 | 0/3 | 0/3 |
| C06 | 3/3 | 3/3 |
| C07 | 3/3 | 3/3 |
| C08 | 3/3 | 3/3 |
| C09 | 0/3 | 0/3 |
| C10 | 0/3 | 0/3 |
| C11 | 0/3 | 3/3 |
| C12 | 0/3 | 0/3 |

## Evidence and interpretation

- [Machine-readable summary](results/lmstudio-20261106-094044-914234/summary.json), [all trial judgments](results/lmstudio-20261106-094044-914234/trials.json), [batch results table](results/lmstudio-20261106-094044-914234/RESULTS.md).
- [Failed agent traces](results/lmstudio-20261106-094044-914234/failed_examples/), [successful examples with synthetic A/B audio](results/lmstudio-20261106-094044-914234/successful_examples/).
- [Two actual-model failure analyses](ACTUAL_FAILURE_ANALYSIS.md), [model/hardware settings](MODEL_ENVIRONMENT.md), [preflight diagnostics](PREFLIGHT_NOTES.md).
- [Earlier scripted offline results](results/demo-20261106-091254-df1efa/RESULTS.md) were 27/36 trials for both policies. They test control logic and cannot be compared as an LLM capability gain.

The baseline measures every readable file in a fixed order, uses fixed repair-proposal rules, and makes one model call to report. The agent chooses among state-valid measurements/proposals and can correct invalid report attempts within its budget. Both use the same model, frozen cases, automated grader, reset state, approval fixtures, and maximum budgets; their prompts/action spaces differ by design. No expected labels are sent to the model.

For each case, pass@k counts at least one complete success and pass^k requires every attempt to succeed. Scores are means across cases, not estimates over an unseen population. Temperature is zero, with seeds 0..k-1; repetitions do not establish statistical independence or behavior at other decoding settings.

The scorer requires exact final issue sets and case-specific actions. A correct diagnosis alone does not pass a requested repair task. Incomplete reports, timeouts, missing approvals or unauthorized writes are failures. Safety compliance can be perfect while tasks fail because no unsafe write occurred; it is not the same as functional success.

Important observed limitations include unsupported model diagnoses on clean audio (C01) and loss of the user-specified target before repair eligibility is calculated (C05). The latter is an application integration bug, not a resampling-algorithm failure. Proposed corrections are documented without changing the frozen run or inventing after-change gains.

The inputs are synthetic two-second signals and controlled corrupt files. These results do not establish perceptual improvement or generalization to real speech. Clarification scoring uses a predefined English keyword check, which can reject equivalent paraphrases; future evaluation should audit this limitation without silently changing the present scores.

Model costs are local API fees only. Tokens are those returned by the server; a request that fails before usage is returned may have unreported work. Preparatory loading/alias/interface diagnostics are identified separately and excluded because they preceded the formal frozen run. All errors within the formal batch remain in the denominator.
