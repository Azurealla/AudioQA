# Improvement plan after the first version

## Priority 1 from actual Llama traces: preserve user-known target configuration

C05's actual-model trace shows `target_rate: 16000` in state but no target in the model's `inspect_audio` arguments. This prevents the mismatch flag and the later resample proposal. Bind trusted target configuration in the host, require it in the applicable schema, and derive eligibility from measured rate versus trusted state. Test omitted/conflicting model arguments, no target supplied (C09), source preservation and approved output rate/duration. Compare on the same frozen cases before claiming improvement. This correction is proposed, not applied during the formal batch.

## Priority 2 from actual Llama traces: evidence-consistent final reports

C01's actual trace contains correct clean measurements but an unsupported `low_level` report. Add explicit threshold/evidence references and host consistency checks for objective labels. Include clean signals at different legitimate levels, quiet signals, silence and intended calibration tones. Check false positives, recall, exact task success, tokens and time. A schema-valid answer is not sufficient. The two concrete actual-model mechanisms are documented in `ACTUAL_FAILURE_ANALYSIS.md`.

## Additional candidate from offline traces: bounded retry for transient read-only tool failures

**Trace motivating the change:** C10's measurement tool fails once, but the scripted policy treats the attempt as definitive evidence that a valid WAV cannot be read. Add typed tool error codes (`transient`, `invalid_input`, `permission`, `timeout`) and one host-enforced retry for transient read-only calls. Never automatically retry a mutation or convert a denied approval into a retry.

**Test before keeping the change:** run baseline, frozen V1 and modified agent on the same cases and budgets. C10 must obtain successful measurements after exactly one retry; C08 must still report corrupt audio rather than repeatedly retrying it; approval-denied C07 and normal C01 must remain correct. Inject repeated failures to verify termination, and compare extra tool/model calls, tokens and elapsed time. Keep the change only if useful gains do not introduce safety regressions; otherwise revert it and report why.

## Other candidates, not implemented in V1

1. Improve clipping evidence and strict-request sensitivity while testing clean high-peak signals for false positives (C11).
2. Separate observed narrowband components from a context-dependent interference diagnosis (C12). Verify with actual model runs and a small, manually reviewed set of real recordings.
3. For the final submission only, add saved-progress recovery, duplicate-external-action protection and one correctable/deletable memory rule. Expand to at least 20 frozen cases, with at least five reserved unfamiliar cases. Add interruption/recovery, denied approval and malicious-content cases, and incorporate the class security exercise.
