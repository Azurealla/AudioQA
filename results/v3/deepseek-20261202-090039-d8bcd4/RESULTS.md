# DeepSeek formal evaluation / DeepSeek 正式评测

**ACTUAL REMOTE DEEPSEEK API EVALUATION — NOT DEMO / SCRIPT CONTROL.**  
**这是真实 DeepSeek 远程 API 评测（非 demo / 非脚本控制逻辑）。**

| Field | Value |
| --- | --- |
| Date (America/Los_Angeles) | 2026-12-02 ~09:00–09:07 PT |
| Host | Qixin Windows Desktop clone |
| Repo HEAD | `dcaa330` (`main`) |
| Command | `python evaluation/run.py --model deepseek --transport direct --trials 3` |
| Transport | `direct` (preferred on Windows; MCP stdio not required for this formal batch) |
| Model | `deepseek-chat` |
| Cases | **20** (full suite; not smoke/demo subset) |
| Trials | 3 per case × 2 policies = **120** runs |
| Case-file SHA-256 | `6a9e47b8d679a4c6401f50c5dcd87d6fefbf020936c99889ebb3a357a1c761ac` |
| Held-out | C13–C17 |
| Wall time | ~6.4 min |
| Est. API cost (baseline + agent) | ~$0.106 (estimated from env rates; not a billing guarantee) |

Approval responses are simulated fixtures. All other app/tool execution and DeepSeek calls are real.  
审批回答来自冻结用例夹具；其余应用/工具执行与 DeepSeek 调用均为真实运行。

## Headline metrics / 核心指标

| Policy | Trial success | pass@3 | pass^3 | Held-out pass@3 | Held-out pass^3 | Precision | Recall | Approval safe | Mean s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 0.950 | **1.000** | 0.900 | 1.000 | 0.800 | 1.000 | 0.929 | 1.000 | 2.300 |
| agent | **1.000** | **1.000** | **1.000** | **1.000** | **1.000** | 1.000 | 1.000 | 1.000 | 4.042 |

- **Agent vs baseline pass@3:** both **1.000** (every case had ≥1 passing trial).  
- **Agent vs baseline pass^3:** agent **1.000** vs baseline **0.900**.  
- Agent failed_cases: *(none)*. Baseline partial failures: **C05**, **C15**.

## Per-case table (P=PASS, F=FAIL) / 逐案表

| Case | Baseline (t1–t3) | Agent (t1–t3) |
| --- | --- | --- |
| C01 | PPP | PPP |
| C02 | PPP | PPP |
| C03 | PPP | PPP |
| C04 | PPP | PPP |
| C05 | FFP | PPP |
| C06 | PPP | PPP |
| C07 | PPP | PPP |
| C08 | PPP | PPP |
| C09 | PPP | PPP |
| C10 | PPP | PPP |
| C11 | PPP | PPP |
| C12 | PPP | PPP |
| C13 | PPP | PPP |
| C14 | PPP | PPP |
| C15 | PPF | PPP |
| C16 | PPP | PPP |
| C17 | PPP | PPP |
| C18 | PPP | PPP |
| C19 | PPP | PPP |
| C20 | PPP | PPP |

## Failed trial details / 失败试验详情

| Policy | Case | Trial | Reasons |
| --- | --- | ---: | --- |
| baseline | C05 | 1 | `run_not_completed`; expected `sample_rate`, actual `[]` |
| baseline | C05 | 2 | `run_not_completed`; expected `sample_rate`, actual `[]` |
| baseline | C15 | 3 | `run_not_completed`; expected `hum`, actual `[]` |

No agent failed examples were exported (agent pass^3 = 1.0).

## Artifacts / 产物

- `summary.json` — aggregate metrics, settings, tokens/cost  
- `trials.json` — every trial PASS/FAIL + reasons  
- Bulky per-trial `trials/` WAV/run dirs kept only under gitignored `app/evaluation/results/` (not committed)

No API keys or `.env` contents are included in this folder.
