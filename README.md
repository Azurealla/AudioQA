# AudioQA V3 — 操作文档 / Operations Guide

Evidence-driven **WAV quality agent** for EE599. AudioQA diagnoses short recordings (silence, low level, clipping, sample-rate mismatch, candidate 50/60 Hz hum) and proposes bounded repairs **only after human approval**. Originals are never overwritten.

**V3** keeps the V2 agent loop (**MCP tools**, **approval**, traces, **resume**, **memory**) and adds:

1. Cleaner repo layout (`app/` product, `docs/` active docs, `results/v*/` by version, `Past Review/` archive)
2. An interactive **web console** that runs the full workflow with **waveform / spectrum** previews

| Requirement | Location |
| --- | --- |
| Runnable application | [app/README.md](app/README.md) |
| Plans | [PLAN_V1.md](PLAN_V1.md), [PLAN_V2.md](PLAN_V2.md), [PLAN_V3.md](PLAN_V3.md) |
| Evaluation cases (≥20) | [docs/EVALUATION_CASES.md](docs/EVALUATION_CASES.md), [app/evaluation/cases.json](app/evaluation/cases.json) |
| Results by version | [results/](results/) (`v1/`, `v2/`, `v3/`) |
| Architecture | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/architecture.mmd](docs/architecture.mmd) |
| Setup / evaluation (详细) | [docs/SETUP_AND_EVALUATION.md](docs/SETUP_AND_EVALUATION.md) |
| Threat model | [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) |
| Historical notes | [Past Review/](Past%20Review/) |
| Version notes | [VERSION.md](VERSION.md) |

---

## 安装 / Install

需要 **Python 3.11+**。所有应用命令都在 `app/` 目录下执行。

**Linux / macOS**

```bash
cd app
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
cp .env.example .env
```

**Windows PowerShell**

```powershell
cd app
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

可选：用 `requirements.txt` 复现已锁定的 Windows/Python 3.11 环境（详见 [docs/SETUP_AND_EVALUATION.md](docs/SETUP_AND_EVALUATION.md)）。

---

## 配置 `.env` / Configure providers

复制 `app/.env.example` → `app/.env`。**不要提交真实密钥**；`.env` 已在 `.gitignore` 中。下面只写占位示例：

| Mode | 需要设置的变量 | 说明 |
| --- | --- | --- |
| **demo** | 无需额外配置 | 脚本化控制逻辑模型（离线演示 / pytest / 快速冒烟） |
| **LM Studio** | `AUDIOQA_LMSTUDIO_URL=http://localhost:1234/v1`<br>`AUDIOQA_MODEL=<LM Studio 中的模型 id>` | 仅 localhost；先在 LM Studio Developer 页启动本地 server |
| **Ollama** | `AUDIOQA_OLLAMA_URL=http://localhost:11434`<br>`AUDIOQA_MODEL=<模型名>` | 仅 localhost |
| **DeepSeek** | `DEEPSEEK_API_KEY=sk-...`<br>可选 `DEEPSEEK_BASE_URL=https://api.deepseek.com`<br>`DEEPSEEK_MODEL=deepseek-flash`（或 `deepseek-v4-pro`；勿把本地 LM Studio 模型名塞给 DeepSeek） | 远程 API：会发送 prompt / tool JSON；**不会上传原始 WAV 字节** |

常用可选项（见 `.env.example`）：

- `AUDIOQA_MODEL_TIMEOUT=60`
- `AUDIOQA_WEB_HOST` / `AUDIOQA_WEB_PORT`（默认 `127.0.0.1:8765`）
- `AUDIOQA_MEMORY_PATH`（跨 run 的 `preferred_target_rate` 记忆文件）

---

## 启动 Web UI（推荐完整体验）

```bash
cd app
python scripts/make_demo.py          # 若还没有示例库
python -m audioqa.web
# 或: audioqa-web
```

浏览器打开 **http://127.0.0.1:8765**

页面流程：选择库内 fixture 或上传 WAV → 查看 **waveform / spectrum** → 选择 provider（demo / deepseek / lmstudio / ollama）→ 运行 agent 或 baseline → **Approve / Deny** 修复 → 查看 report、trace、tokens、cost，以及 inspect → spectrum → propose repair → approval → finish 的流程条。

Web 是另一套 host UI，**不绕过** MCP 工具、主机侧审批与 trace。

---

## CLI

```bash
cd app
python -m audioqa.cli data/generated/hum50 --model demo --transport mcp --repair
# 或: audioqa data/generated/hum50 --model demo --repair
```

对每次写盘修复输入 `yes` 批准；其它任意输入视为拒绝。也可用 `--deny-all` 演示全部拒绝。

常用参数：

| Flag | 作用 |
| --- | --- |
| `--model demo\|lmstudio\|ollama\|deepseek` | 模型后端 |
| `--transport mcp\|direct` | 默认 `mcp`（课程要求的 MCP 路径） |
| `--repair` | 提出修复并走人工审批 |
| `--policy agent\|baseline` | agent 对比固定基线 |
| `--target-rate 16000\|22050\|44100\|48000` | 覆盖目标采样率 |
| `--max-steps` / `--max-seconds` / `--max-tokens` | 运行预算 |

### Resume / memory

```bash
python -m audioqa.cli --resume runs/<run_dir> --model demo --transport mcp
python -m audioqa.cli --show-memory
python -m audioqa.cli --set-memory-target-rate 16000
python -m audioqa.cli --clear-memory
```

中断的 run 在 `state.json` 中标记 `status: interrupted`；resume **不会重复已完成的外部工具调用**。记忆规则只保存 `preferred_target_rate`，可用上述命令查看 / 修改 / 删除。

---

## 生成评测 WAV / Generate fixtures

```bash
cd app
python scripts/make_demo.py              # 小库 → data/generated/
python scripts/generate_eval_wavs.py     # 20-case pack → data/eval_cases_wav/
```

合成信号与损坏配方在 `app/evaluation/fixtures.py`；正式评测由 `evaluation/run.py` 按 case 重新生成输入。

---

## 运行评测 / Evaluation

```bash
cd app
pytest -q
python evaluation/run.py --model demo --transport direct --trials 3
```

冒烟（少量 case）：

```bash
python evaluation/run.py --model lmstudio --transport mcp --cases C01,C06 --trials 1
python evaluation/run.py --model deepseek --transport direct --cases C01 --trials 1
```

完整对比约为 **≥20 cases × trials × baseline/agent**。新跑次默认写到 `app/evaluation/results/`（gitignore）；已整理进仓库的历史批次在 `results/v1|v2|v3/`。

输出要点：`RESULTS.md`、`summary.json`（含 `pass@k` / `pass^k`）、`trials.json`、失败样例导出。评测中的审批是预定的模拟人工决策；交互审批用 CLI / Web 单独验证。

---

## 目录导航 / Where things live

| Path | 内容 |
| --- | --- |
| [`app/`](app/) | 可运行产品：CLI、FastAPI Web、evaluation、tests、`runs/` |
| [`docs/`](docs/) | **现行**架构、安装评测说明、case 目录、威胁模型、V2 结果说明 |
| [`results/v1/`](results/v1/)、[`v2/`](results/v2/)、[`v3/`](results/v3/) | 按版本归档的评测批次（见 [results/README.md](results/README.md)） |
| [`Past Review/`](Past%20Review/) | 被替代的分析、早期结果笔记、环境快照（见其 README） |
| [`PLAN_V*.md`](PLAN_V3.md)、[`VERSION.md`](VERSION.md) | 计划与版本溯源 |

Web 会话默认落在 `app/runs/web/`，直到整理进 `results/v3/`。

---

## Syllabus verification note

- **Models used:** scripted `DemoModel`; optional local Llama via LM Studio / Ollama; optional remote DeepSeek (`deepseek-flash` / `deepseek-v4-pro`).
- **How tested:** `pytest`; `evaluation/run.py` (≥20 cases × trials × baseline/agent, `pass@k` / `pass^k`); CLI + web console smoke with demo provider (MCP, approval, resume, memory, waveform UI).
- **Known limitation:** Synthetic speech-like fixtures; perceptual listening quality is not claimed. DeepSeek sends prompt/tool JSON off-machine (WAV bytes stay local).

---

## Comparison with sample projects

- **What did you use?** EE599 course patterns and MCP Python SDK ideas: tool-using agent loop, MCP-connected tools, human approval before mutation, explicit state/traces, `pass@k` / `pass^k` evaluation. No sample project was run unchanged.
- **What is different?** Domain is short-WAV DSP diagnosis/repair (not tickets, code patches, or RAG Q&A). Host-side approved writes preserve originals; V2 adds resume + single memory rule (`preferred_target_rate`); V3 adds FastAPI web host with waveform/spectrum visualization while keeping MCP/approval/traces as authority.
- **What did you contribute and test?** Agent + MCP tool server, graders and ≥20 cases under `app/evaluation/`, DeepSeek/LM Studio/Ollama adapters, resume/memory CLI, and `app/src/audioqa/web.py` + `app/web/static/` console. Evidence lives in `results/v*/` and active docs under `docs/`.

Presentation video (Unlisted YouTube) link: _to be added before Dec 4 class_.
