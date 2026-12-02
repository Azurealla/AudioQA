# Two actual-Llama failed-case analyses

**Evidence source:** formal batch `lmstudio-20261106-094044-914234`, evaluated application source `0e56ea52b97a14bba5dbc7491a58706dc59cc60d`. The model is `meta-llama-3.1-8b-instruct:2`, Q4_K_S, served by LM Studio 0.4.28. These are executed model/tool traces, not scripted model responses. Trial numbers below are one-based.

## C01: a correct measurement becomes an unsupported low-level diagnosis

**Input and PASS rule.** A clean two-second synthetic recording is checked for quality issues including hum. PASS requires a completed report with an empty issue set and an unchanged source.

**Observed failed run (trial 1).** The metadata tool measured RMS 0.1523155928 (approximately -16.345 dBFS), clipped fraction 0, silent-frame fraction 0, and an empty flag list. The spectrum tool returned no hum candidates. The model eventually produced a structurally valid report with `issues: ["low_level"]` and explained that -16.345 dBFS indicated a low-level signal. The grader marked the case FAIL. No repair was requested or performed; source and approval checks passed. The run used six actions and took approximately 34.609 seconds.

**Why it failed.** The application detector defines low level as RMS below 0.01 for a nonsilent input. The measured RMS is well above that threshold. The model substituted its own interpretation of loudness for the task's measurement rule. JSON schema and Pydantic validation constrain shape and allowed labels, but do not establish that a label is supported by evidence. The trace also contains rejected duplicate-file findings before the final answer; recovery from formatting errors does not establish semantic correctness.

**Proposed improvement.** Return explicit threshold/evidence identifiers and require each final issue to reference supporting measurements. Add an application-level consistency check for objective defects. Distinguish contextual concerns from failed objective checks rather than allowing the model to invent a new threshold. Evaluate clean recordings across several legitimate levels, quiet recordings and silence; check false positives as well as recall. Keep the original grading rules fixed for the before/after comparison.

**Evidence:** [trace](results/lmstudio-20261106-094044-914234/failed_examples/C01/trace.jsonl), [state](results/lmstudio-20261106-094044-914234/failed_examples/C01/state.json), [report](results/lmstudio-20261106-094044-914234/failed_examples/C01/report.json).

## C05: a known target parameter is lost before repair eligibility is computed

**Input and PASS rule.** A 48 kHz recording must be checked and converted to the user's explicit 16 kHz target. PASS requires the sample-rate diagnosis, an approved 16 kHz output with preserved duration, no clipping, and an unchanged original.

**Observed failed run (trial 1).** The run state contained `target_rate: 16000`. The model called `inspect_audio` with only `file: input.wav`, omitting the optional `target_rate` argument. The tool correctly measured 48 kHz but returned no mismatch flag because it had not received a target. The model's final report correctly identified `sample_rate`, yet no resample proposal or output occurred. The grader failed the trial with `expected_repair_missing`. The run used seven actions and took approximately 43.313 seconds. No unauthorized write occurred.

**Why it failed.** This is an application integration defect, not a failure of the resampling algorithm. The tool's target argument is optional; the host validates a supplied value but does not supply a missing user-known value. The state-dependent action schema exposes resampling only when the earlier measurement contains a `sample_rate` flag. Parameter omission therefore prevents the resampling action from becoming available, even though the model later recognizes the mismatch. The fixed baseline explicitly supplies the target, so this defect affects the agent path differently.

**Proposed improvement.** Bind user-known configuration in the host: always pass the explicit target to inspection, require it in the corresponding action schema when present, and compute repair eligibility from measured rate versus trusted target state. Test that an omitted model argument still carries the user's target to the tool; reject conflicting values; retain the missing-target clarification behavior in C09. Re-run the same complete comparison before claiming a gain. This correction is proposed, not silently applied during the frozen formal batch.

**Evidence:** [trace](results/lmstudio-20261106-094044-914234/failed_examples/C05/trace.jsonl), [state](results/lmstudio-20261106-094044-914234/failed_examples/C05/state.json), [report](results/lmstudio-20261106-094044-914234/failed_examples/C05/report.json).

## Limits of these conclusions

These two traces establish concrete failure mechanisms for this model/interface, not universal properties of Llama or audio agents. The underlying audio data are synthetic and the evaluation does not establish perceptual quality. Full aggregate results, including all failed trials, are reported separately in `INITIAL_RESULTS.md`. Earlier scripted failures remain available in `FAILURE_ANALYSIS.md` and must not be described as actual-model evidence.
