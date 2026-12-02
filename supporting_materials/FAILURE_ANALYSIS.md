# Failed-case analysis — first version

These analyses use **executed scripted offline runs through real MCP tools**, not actual Llama behavior. Each case failed in all three trials for both policies. The archived state contains the exact request, actions, measurements and final report. No post-change improvement is claimed in this first version.

## Failure 1: small clipped region is missed (C11)

**Task and expected behavior.** A two-second 16 kHz fixture contains 32 deliberately saturated samples (0.1% of all samples). The user specifically asks to detect even a small number of clipped samples. PASS requires the `clipping` label and preservation of the source.

**Observed result.** `inspect_audio` measured a peak of 0.9999694824 and a clipped fraction of 0.001, but returned an empty flag list. The final report also contained no issues. The automated grader marked it FAIL; source integrity and approval checks still passed.

**Evidence.** [Complete trace](results/demo-20261106-091254-df1efa/failed_examples/C11/trace.jsonl), [state](results/demo-20261106-091254-df1efa/failed_examples/C11/state.json), [report](results/demo-20261106-091254-df1efa/failed_examples/C11/report.json).

**Cause.** `audio.inspect` uses a default clipped-fraction threshold of 0.005. The measurement is correct; the default decision rule is too insensitive for this explicit request. The scripted policy merely copies flags and does not reinterpret the fraction. Saturation-like samples alone also cannot prove clipping in arbitrary real audio, so blindly lowering the threshold could create false positives.

**Proposed change.** Return a clipped-sample count and longest near-full-scale run. Distinguish “suspected saturation” from confirmed severe clipping, and permit a documented strict inspection mode when requested. Compare sensitivity and false positives using clean high-peak fixtures as well as short/long clipped regions. Do not claim faithful reconstruction.

## Failure 2: an intended calibration tone is labeled as interference (C12)

**Task and expected behavior.** The input is a clean, intentionally generated 60 Hz calibration tone. The request explicitly identifies its intended content and asks to check corruption, level and clipping. PASS requires no defect label and no repair.

**Observed result.** Metadata and level checks found no defects. Spectral analysis correctly measured approximately 0.999999998 of the inspected-band power around 60 Hz and returned a hum candidate. The scripted policy converted that candidate into a `hum` issue, so the final diagnosis was wrong. No audio was modified.

**Evidence.** [Complete trace](results/demo-20261106-091254-df1efa/failed_examples/C12/trace.jsonl), [state](results/demo-20261106-091254-df1efa/failed_examples/C12/state.json), [report](results/demo-20261106-091254-df1efa/failed_examples/C12/report.json).

**Cause.** Frequency content was conflated with unwanted interference. The spectrum tool already warns that a candidate is not a root-cause diagnosis, but the scripted policy does not use intent or context. This offline trace did not establish whether a language model would handle the distinction. The later actual-model comparison is reported separately in `INITIAL_RESULTS.md`.

**Proposed change.** Separate spectral observations from final defect labels. Require user/task context before proposing a notch, and explain uncertainty when a tone could be intended. Test clean calibration tones, actual additive hum and ambiguous mixtures so context handling is not a single-case special rule.

## Additional failure: transient tool error is treated as unreadable audio (C10)

A test-only hook fails the first measurement call before the audio is read. The scripted policy does not retry an already attempted inspection and labels the file unreadable. The fixture itself is valid. [The trace](results/demo-20261106-091254-df1efa/failed_examples/C10/trace.jsonl) shows the injected error and absence of a successful retry. A targeted improvement is a single bounded retry for explicitly transient read-only tool errors, distinguishing them from permanent decoder errors. See [the improvement plan](IMPROVEMENT_PLAN.md).
