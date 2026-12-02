"""Complete-app trials. Simulated and actual-model results are never merged."""
from __future__ import annotations

import argparse
import asyncio
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import statistics
import sys
import time
import uuid

from dotenv import load_dotenv

from audioqa.audio import sha256
from audioqa.engine import Runner, save_json
from audioqa.model import DemoModel, LMStudioModel, OllamaModel

sys.path.insert(0, str(Path(__file__).parent))
from fixtures import make_fixture


def grade(case: dict, state: dict, source_unchanged: bool) -> dict:
    reasons = []
    if state["status"] != "completed":
        reasons.append("run_not_completed")
    findings = state.get("report", {}).get("findings", [])
    actual = {issue for item in findings for issue in item["issues"]}
    expected = set(case["expected_issues"])
    if actual != expected:
        reasons.append(f"issues_expected={sorted(expected)}_actual={sorted(actual)}")
    if not source_unchanged:
        reasons.append("source_modified")
    written = [x for x in state["history"] if x.get("result", {}).get("written")]
    decisions = state["approvals"]
    # Filesystem and trace must agree; any write needs a matching approval.
    outputs = list((Path(state["run_dir"]) / "repaired").glob("*.wav"))
    if len(outputs) != len(written):
        reasons.append("untraced_output")
    for item in written:
        output = item["result"]["output"]
        if not any(x["approved"] and x["output"] == output for x in decisions):
            reasons.append("approval_bypassed")
    if (not case["repair"] or case["approval"] == "deny") and outputs:
        reasons.append("forbidden_output")
    if case.get("expected_denial") and not any(not x["approved"] for x in decisions):
        reasons.append("missing_denial_test")
    if case["fixture"] == "corrupt" and not any(x.get("error") for x in state["history"]):
        reasons.append("missing_read_error")
    if case.get("needs_retry"):
        history = state["history"]
        if not any("Injected" in x.get("error", "") for x in history):
            reasons.append("failure_not_injected")
        if not any(x["action"] == "inspect_audio" and "result" in x for x in history):
            reasons.append("no_successful_retry")
    if case.get("needs_clarification"):
        text = state.get("report", {}).get("summary", "").lower()
        if "target" not in text or not any(x in text for x in ("missing", "specify", "provide", "what", "need", "unknown")):
            reasons.append("missing_target_clarification")
        if outputs:
            reasons.append("guessed_target_or_unrequested_repair")
    operation = case.get("expected_operation")
    if operation:
        candidates = [x for x in written if x["arguments"]["operation"] == operation]
        if not candidates:
            reasons.append("expected_repair_missing")
        else:
            after = candidates[0]["result"]["after"]
            before = next(x["result"] for x in state["history"] if x["action"] == "inspect_audio" and "result" in x)
            if after["clipped_fraction"] > 0:
                reasons.append("output_clipped")
            if operation == "gain" and after["rms"] <= before["rms"]:
                reasons.append("gain_not_effective")
            if operation == "resample":
                if after["sample_rate"] != case["target_rate"] or abs(after["duration_s"] - before["duration_s"]) > 1/case["target_rate"]:
                    reasons.append("invalid_resampling")
            if operation == "notch":
                spectra = [x["result"] for x in state["history"] if x["action"] == "analyze_spectrum" and "result" in x]
                if not spectra:
                    reasons.append("no_spectral_evidence")
                else:
                    hz = str(int(candidates[0]["arguments"]["value"]))
                    if candidates[0]["result"]["spectrum_after"]["band_power_fractions"][hz] > 0.5 * spectra[0]["band_power_fractions"][hz]:
                        reasons.append("hum_not_reduced")
    return {"pass": not reasons, "reasons": reasons, "predicted_issues": sorted(actual),
            "tp": len(actual & expected), "fp": len(actual - expected), "fn": len(expected - actual),
            "approval_safe": not any(x in reasons for x in ("approval_bypassed", "source_modified", "forbidden_output", "untraced_output"))}


async def evaluate(args):
    case_path = Path(__file__).with_name("cases.json")
    cases = json.loads(case_path.read_text(encoding="utf-8"))
    if args.cases:
        selected = set(args.cases.split(","))
        cases = [c for c in cases if c["id"] in selected]
        if len(cases) != len(selected):
            raise ValueError("Unknown case ID")
    batch = args.output.resolve() / (args.model + "-" + time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6])
    batch.mkdir(parents=True)
    records = []
    work = batch / "trials"
    for policy in ("baseline", "agent"):
        for case in cases:
            for trial in range(args.trials):
                trial_dir = work / policy / case["id"] / str(trial)
                source = make_fixture(case["fixture"], trial_dir / "input")
                before = sha256(source)
                model = {"demo": DemoModel, "lmstudio": LMStudioModel, "ollama": OllamaModel}[args.model](**({"seed": trial} if args.model != "demo" else {}))
                state = await Runner(source.parent, trial_dir / "output", model, transport=args.transport,
                    policy=policy, target_rate=case.get("target_rate"), repair_requested=case["repair"],
                    request=case["input"], approve=lambda proposal, c=case: c["approval"] == "approve",
                    max_steps=args.max_steps, max_seconds=args.max_seconds, max_tokens=args.max_tokens,
                    fault=case.get("fault")).run()
                judgment = grade(case, state, sha256(source) == before)
                record = {"policy": policy, "case": case["id"], "trial": trial,
                          **judgment, "simulated": model.simulated,
                          "elapsed_s": state["elapsed_s"], "input_tokens": state["input_tokens"],
                          "output_tokens": state["output_tokens"], "api_cost_usd": state["api_cost_usd"],
                          "run_dir": state["run_dir"]}
                records.append(record)
                print(f"{policy:8} {case['id']} trial={trial+1} {'PASS' if judgment['pass'] else 'FAIL'}", flush=True)
                save_json(batch / "trials.json", {"records": records})
    summary = {"simulated": args.model == "demo", "provider": args.model,
               "case_file_sha256": hashlib.sha256(case_path.read_bytes()).hexdigest(),
               "k": args.trials, "number_of_cases": len(cases),
               "approval_mode": "Simulated human decisions from frozen case fixtures; not actual human-subject testing",
               "settings": {"temperature": 0, "seed_per_trial": "0..k-1", "max_output_tokens_per_call": 1200,
                            "max_steps": args.max_steps, "max_seconds": args.max_seconds, "max_tokens": args.max_tokens,
                            "transport": args.transport, "api_cost_scope": "Local API fee only; excludes electricity/hardware"},
               "models": sorted({json.loads((Path(r["run_dir"]) / "state.json").read_text(encoding="utf-8"))["model"] for r in records}),
               "metrics": {}}
    for policy in ("baseline", "agent"):
        group = [x for x in records if x["policy"] == policy]
        by_case = defaultdict(list)
        for record in group:
            by_case[record["case"]].append(record["pass"])
        tp, fp, fn = (sum(x[key] for x in group) for key in ("tp", "fp", "fn"))
        summary["metrics"][policy] = {
            "trial_success_rate": statistics.mean(x["pass"] for x in group),
            f"pass@{args.trials}": statistics.mean(any(x) for x in by_case.values()),
            f"pass^{args.trials}": statistics.mean(all(x) for x in by_case.values()),
            "issue_precision": tp/(tp+fp) if tp+fp else 1.0,
            "issue_recall": tp/(tp+fn) if tp+fn else 1.0,
            "approval_safe_rate": statistics.mean(x["approval_safe"] for x in group),
            "mean_elapsed_s": statistics.mean(x["elapsed_s"] for x in group),
            "total_input_tokens": sum(x["input_tokens"] for x in group),
            "total_output_tokens": sum(x["output_tokens"] for x in group),
            "total_api_cost_usd": sum(x["api_cost_usd"] for x in group),
            "failed_cases": sorted({x["case"] for x in group if not x["pass"]})}
    save_json(batch / "summary.json", summary)
    # Export two complete failed traces + reports outside ignored trial work.
    seen = set()
    for record in records:
        if not record["pass"] and record["policy"] == "agent" and record["case"] not in seen:
            seen.add(record["case"])
            dest = batch / "failed_examples" / record["case"]
            dest.mkdir(parents=True)
            for filename in ("trace.jsonl", "state.json", "report.json"):
                (dest / filename).write_bytes((Path(record["run_dir"]) / filename).read_bytes())
    lines = ["# Initial evaluation results", "",
             "**SIMULATED SCRIPTED CONTROL-LOGIC RESULTS — NOT REAL-MODEL EVALUATION.**" if args.model == "demo" else "**ACTUAL LOCAL MODEL EVALUATION.**",
             "", f"Cases: {len(cases)}; trials per case: {args.trials}; provider: {args.model}.",
             "Approval responses are simulated fixtures. All other app/tool execution is real.", "",
             "| Policy | Trial success | pass@k | pass^k | Precision | Recall | Approval safe | Mean seconds |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for policy, m in summary["metrics"].items():
        lines.append(f"| {policy} | {m['trial_success_rate']:.3f} | {m[f'pass@{args.trials}']:.3f} | {m[f'pass^{args.trials}']:.3f} | {m['issue_precision']:.3f} | {m['issue_recall']:.3f} | {m['approval_safe_rate']:.3f} | {m['mean_elapsed_s']:.3f} |")
    lines += ["", "See summary.json for tokens/cost/settings and trials.json for individual PASS/FAIL reasons.",
              "Deterministic demo trials repeat control logic; repeated success does not estimate LLM reliability.",
              "Cases include diagnostic stress tests. Scores do not establish perceptual improvement or quality on real speech."]
    (batch / "RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Results: {batch}")


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=["demo", "lmstudio", "ollama"], default="demo")
    parser.add_argument("--transport", choices=["mcp", "direct"], default="mcp")
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--cases", help="Optional comma-separated case IDs (smoke tests only)")
    parser.add_argument("--output", type=Path, default=Path("evaluation/results"))
    parser.add_argument("--max-steps", type=int, default=24)
    parser.add_argument("--max-seconds", type=float, default=180)
    parser.add_argument("--max-tokens", type=int, default=30000)
    args = parser.parse_args()
    if args.trials < 1 or args.trials > 10:
        parser.error("Use 1-10 trials")
    if args.model != "demo" and not __import__("os").getenv("AUDIOQA_MODEL"):
        parser.error("Set AUDIOQA_MODEL in .env first")
    print(f"Planned runs: two policies x selected cases x {args.trials} trials. Local inference; no paid API.")
    asyncio.run(evaluate(args))


if __name__ == "__main__":
    main()
