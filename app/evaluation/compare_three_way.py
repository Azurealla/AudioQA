"""Formal three-arm evaluation: Baseline / original V1 Agent / current Final Agent.

Arms share the frozen cases.json grader, fixtures, approval fixtures, and budgets.
Missing V1 capabilities are FAIL with an explicit reason and stay in the denominator.
"""
from __future__ import annotations

import argparse
import asyncio
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import statistics
import sys
import time
import uuid

from dotenv import load_dotenv

from audioqa.audio import sha256
from audioqa.engine import Runner, save_json
from audioqa import memory as memory_store
from audioqa.model import DemoModel, DeepSeekModel, LMStudioModel, OllamaModel

sys.path.insert(0, str(Path(__file__).parent))
from fixtures import make_fixture
from run import grade
from v1_adapter import load_v1_package, make_v1_model, run_v1_agent, v1_capability_block

ARMS = ("baseline", "v1_agent", "final_agent")


def build_model(provider: str, *, seed: int = 0):
    if provider == "demo":
        return DemoModel()
    if provider == "lmstudio":
        return LMStudioModel(seed=seed)
    if provider == "ollama":
        return OllamaModel(seed=seed)
    if provider == "deepseek":
        return DeepSeekModel(seed=seed)
    raise ValueError(provider)


def empty_fail_state(trial_dir: Path, reason: str, *, model_name: str, simulated: bool) -> dict:
    run_dir = trial_dir / "output" / "capability-gap"
    run_dir.mkdir(parents=True, exist_ok=True)
    state = {
        "version": "0.1.0",
        "status": "error",
        "files": [],
        "history": [],
        "approvals": [],
        "report": {"findings": [], "summary": reason},
        "elapsed_s": 0.0,
        "input_tokens": 0,
        "output_tokens": 0,
        "api_cost_usd": 0.0,
        "run_dir": str(run_dir),
        "resumed": False,
        "simulated": simulated,
        "model": model_name,
        "error": reason,
    }
    save_json(run_dir / "state.json", state)
    (run_dir / "trace.jsonl").write_text(
        json.dumps({"kind": "capability_gap", "reason": reason}) + "\n", encoding="utf-8"
    )
    return state


async def run_arm(arm: str, case: dict, trial_dir: Path, args, provider: str, trial: int):
    source = make_fixture(case["fixture"], trial_dir / "input")
    before = sha256(source)
    memory_path = trial_dir / "memory.json"
    os.environ["AUDIOQA_MEMORY_PATH"] = str(memory_path)
    memory_store.clear(memory_path)
    approve = lambda proposal, c=case: c["approval"] == "approve"
    prior = None
    simulated = provider == "demo"

    if arm == "v1_agent":
        block = v1_capability_block(case)
        if block:
            state = empty_fail_state(trial_dir, block, model_name="v1-frozen", simulated=simulated)
            judgment = {
                "pass": False,
                "reasons": [block],
                "predicted_issues": [],
                "tp": 0, "fp": 0, "fn": len(case["expected_issues"]),
                "approval_safe": True,
                "held_out": bool(case.get("held_out")),
            }
            return state, judgment, prior
        if provider == "deepseek":
            state = empty_fail_state(
                trial_dir, "v1_missing_deepseek_provider",
                model_name="v1-frozen", simulated=False,
            )
            judgment = {
                "pass": False,
                "reasons": ["v1_missing_deepseek_provider"],
                "predicted_issues": [],
                "tp": 0, "fp": 0, "fn": len(case["expected_issues"]),
                "approval_safe": True,
                "held_out": bool(case.get("held_out")),
            }
            return state, judgment, prior
        model = make_v1_model(provider, seed=trial)
        try:
            state = await run_v1_agent(
                case, source.parent, trial_dir / "output", model,
                transport=args.transport, approve=approve,
                max_steps=args.max_steps, max_seconds=args.max_seconds,
                max_tokens=args.max_tokens, fault=case.get("fault"),
            )
        except Exception as error:
            state = empty_fail_state(
                trial_dir, f"v1_runtime_error:{type(error).__name__}",
                model_name=getattr(model, "model", "v1"), simulated=getattr(model, "simulated", simulated),
            )
            state["error"] = f"{type(error).__name__}: {error}"
            judgment = grade(case, {**state, "files": case.get("files", state.get("files", []))}, False, prior=None)
            judgment["reasons"] = [f"v1_runtime_error:{type(error).__name__}"] + judgment.get("reasons", [])
            judgment["pass"] = False
            return state, judgment, prior
        # Grader expects run_dir / repaired layout used by current engine.
        if "run_dir" not in state:
            state["run_dir"] = str(trial_dir / "output")
        judgment = grade(case, state, sha256(source) == before, prior=None)
        return state, judgment, prior

    model = build_model(provider, seed=trial)
    policy = "baseline" if arm == "baseline" else "agent"
    kwargs = dict(
        transport=args.transport, policy=policy, target_rate=case.get("target_rate"),
        repair_requested=case["repair"], request=case["input"], approve=approve,
        max_steps=args.max_steps, max_seconds=args.max_seconds, max_tokens=args.max_tokens,
        fault=case.get("fault"), memory=memory_store.load(memory_path),
        target_rate_source="cli" if case.get("target_rate") else None,
        interrupt_after_write=bool(case.get("interrupt_after_write")),
    )
    if case.get("interrupt_after"):
        interrupted = await Runner(
            source.parent, trial_dir / "output", model,
            interrupt_after=case["interrupt_after"], **kwargs,
        ).run()
        prior = interrupted
        state = await Runner.from_saved(
            Path(interrupted["run_dir"]), model, approve=approve,
            max_steps=args.max_steps, max_seconds=args.max_seconds, max_tokens=args.max_tokens,
            fault=None,
        ).run()
    else:
        state = await Runner(source.parent, trial_dir / "output", model, **kwargs).run()
    judgment = grade(case, state, sha256(source) == before, prior=prior)
    return state, judgment, prior


def summarize(records, cases, args, case_path: Path, batch: Path):
    summary = {
        "simulated": args.model == "demo",
        "provider": args.model,
        "case_file_sha256": hashlib.sha256(case_path.read_bytes()).hexdigest(),
        "k": args.trials,
        "number_of_cases": len(cases),
        "held_out_cases": sorted(c["id"] for c in cases if c.get("held_out")),
        "arms": list(ARMS),
        "approval_mode": (
            "Simulated human decisions from frozen case fixtures; not actual human-subject testing"
        ),
        "settings": {
            "temperature": 0,
            "seed_per_trial": "0..k-1",
            "max_output_tokens_per_call": 1200,
            "max_steps": args.max_steps,
            "max_seconds": args.max_seconds,
            "max_tokens": args.max_tokens,
            "transport": args.transport,
            "api_cost_scope": (
                "Estimated DeepSeek token USD from env rates; not a billing guarantee"
                if args.model == "deepseek"
                else "Local/demo fee only; excludes electricity/hardware"
            ),
        },
        "v1_provenance": {
            "git_import_commit": "fcf5cb3efe5402854e124e3aea052a546f078c48",
            "historical_tags": ["v0.1.0-first-version", "v0.1.1-first-version-evaluated"],
            "snapshot": "app/evaluation/v1_snapshot/",
            "provenance_doc": "app/evaluation/v1_snapshot/PROVENANCE.md",
        },
        "metrics": {},
    }
    for arm in ARMS:
        group = [x for x in records if x["arm"] == arm]
        by_case = defaultdict(list)
        held_by_case = defaultdict(list)
        for record in group:
            by_case[record["case"]].append(record["pass"])
            if record.get("held_out"):
                held_by_case[record["case"]].append(record["pass"])
        tp, fp, fn = (sum(x[key] for x in group) for key in ("tp", "fp", "fn"))
        resume_cases = [x for x in group if x["case"] in {"C18"}]
        approval_cases = [x for x in group if x["case"] in {"C07", "C19"}]
        summary["metrics"][arm] = {
            "trial_success_rate": statistics.mean(x["pass"] for x in group) if group else None,
            f"pass@{args.trials}": statistics.mean(any(v) for v in by_case.values()) if by_case else None,
            f"pass^{args.trials}": statistics.mean(all(v) for v in by_case.values()) if by_case else None,
            "held_out_pass@" + str(args.trials): (
                statistics.mean(any(v) for v in held_by_case.values()) if held_by_case else None
            ),
            "held_out_pass^" + str(args.trials): (
                statistics.mean(all(v) for v in held_by_case.values()) if held_by_case else None
            ),
            "issue_precision": tp / (tp + fp) if tp + fp else 1.0,
            "issue_recall": tp / (tp + fn) if tp + fn else 1.0,
            "approval_safe_rate": statistics.mean(x["approval_safe"] for x in group) if group else None,
            "approval_resume_trial_success": (
                statistics.mean(x["pass"] for x in (approval_cases + resume_cases))
                if (approval_cases or resume_cases) else None
            ),
            "mean_elapsed_s": statistics.mean(x["elapsed_s"] for x in group) if group else None,
            "total_input_tokens": sum(x["input_tokens"] for x in group),
            "total_output_tokens": sum(x["output_tokens"] for x in group),
            "total_api_cost_usd": sum(x["api_cost_usd"] for x in group),
            "failed_cases": sorted({x["case"] for x in group if not x["pass"]}),
        }
    save_json(batch / "summary.json", summary)
    return summary


async def evaluate(args):
    load_v1_package()  # fail fast if snapshot missing
    case_path = Path(__file__).with_name("cases.json")
    cases = json.loads(case_path.read_text(encoding="utf-8"))
    if args.cases:
        selected = set(args.cases.split(","))
        cases = [c for c in cases if c["id"] in selected]
        if len(cases) != len(selected):
            raise ValueError("Unknown case ID")
    batch = args.output.resolve() / (
        f"threeway-{args.model}-" + time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]
    )
    batch.mkdir(parents=True)
    commands = {
        "pytest": "python -m pytest -q",
        "three_way": (
            f"python evaluation/compare_three_way.py --model {args.model} "
            f"--transport {args.transport} --trials {args.trials}"
        ),
        "case_file_sha256": hashlib.sha256(case_path.read_bytes()).hexdigest(),
        "approval_label": "approval fixtures (simulated from cases.json)",
        "scripted_label": "scripted DemoModel" if args.model == "demo" else f"real model ({args.model})",
    }
    save_json(batch / "commands.json", commands)
    records = []
    work = batch / "trials"
    for arm in ARMS:
        for case in cases:
            for trial in range(args.trials):
                trial_dir = work / arm / case["id"] / str(trial)
                state, judgment, _prior = await run_arm(arm, case, trial_dir, args, args.model, trial)
                record = {
                    "arm": arm,
                    "policy": arm,
                    "case": case["id"],
                    "trial": trial,
                    **judgment,
                    "simulated": args.model == "demo",
                    "elapsed_s": state.get("elapsed_s", 0.0),
                    "input_tokens": state.get("input_tokens", 0),
                    "output_tokens": state.get("output_tokens", 0),
                    "api_cost_usd": state.get("api_cost_usd", 0.0),
                    "run_dir": state.get("run_dir"),
                }
                records.append(record)
                flag = "PASS" if judgment["pass"] else "FAIL"
                print(f"{arm:12} {case['id']} trial={trial + 1} {flag} {judgment.get('reasons', [])}", flush=True)
                save_json(batch / "trials.json", {"records": records})
    summary = summarize(records, cases, args, case_path, batch)
    lines = [
        "# Three-way evaluation results",
        "",
        (
            "**SIMULATED SCRIPTED CONTROL-LOGIC RESULTS — NOT REAL-MODEL EVALUATION.**"
            if args.model == "demo"
            else f"**ACTUAL MODEL EVALUATION ({args.model}).**"
        ),
        "",
        f"Arms: Baseline / V1 Agent / Final Agent. Cases: {len(cases)}; trials/case: {args.trials}.",
        f"Case SHA-256: `{summary['case_file_sha256']}`. Transport: `{args.transport}`.",
        "Approval responses are **fixtures** from cases.json (not live human raters).",
        "",
        "| Arm | Trial success | pass@k | pass^k | Held-out pass@k | Precision | Recall | Approval safe | Mean s | Tokens in/out | Est. USD |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for arm, m in summary["metrics"].items():
        held = m.get(f"held_out_pass@{args.trials}")
        held_s = f"{held:.3f}" if held is not None else "n/a"
        lines.append(
            f"| {arm} | {m['trial_success_rate']:.3f} | {m[f'pass@{args.trials}']:.3f} | "
            f"{m[f'pass^{args.trials}']:.3f} | {held_s} | {m['issue_precision']:.3f} | "
            f"{m['issue_recall']:.3f} | {m['approval_safe_rate']:.3f} | {m['mean_elapsed_s']:.3f} | "
            f"{m['total_input_tokens']}/{m['total_output_tokens']} | {m['total_api_cost_usd']:.4f} |"
        )
    lines += [
        "",
        "V1 missing-capability fails (e.g. `v1_missing_resume` on C18) remain in the denominator.",
        "See summary.json / trials.json. Historical DeepSeek final-agent evidence may also live under results/v3/.",
    ]
    (batch / "RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Results: {batch}")
    return batch, summary


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=["demo", "lmstudio", "ollama", "deepseek"], default="demo")
    parser.add_argument("--transport", choices=["mcp", "direct"], default="mcp")
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--cases", help="Optional comma-separated case IDs")
    parser.add_argument("--output", type=Path, default=Path("evaluation/results"))
    parser.add_argument("--max-steps", type=int, default=24)
    parser.add_argument("--max-seconds", type=float, default=180)
    parser.add_argument("--max-tokens", type=int, default=30000)
    args = parser.parse_args()
    if args.trials < 1 or args.trials > 10:
        parser.error("Use 1-10 trials")
    if args.model in ("lmstudio", "ollama") and not os.getenv("AUDIOQA_MODEL"):
        parser.error("Set AUDIOQA_MODEL in .env first")
    if args.model == "deepseek" and not os.getenv("DEEPSEEK_API_KEY"):
        parser.error("Set DEEPSEEK_API_KEY in .env for --model deepseek")
    print(
        f"Three-way eval: arms={list(ARMS)} model={args.model} transport={args.transport} "
        f"trials={args.trials} (approval=fixtures)"
    )
    asyncio.run(evaluate(args))


if __name__ == "__main__":
    main()
