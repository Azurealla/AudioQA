"""Application-controlled loop, validation, trace, limits and approval boundary."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import html
import json
import math
import os
from pathlib import Path
import time
import uuid

from pydantic import BaseModel, ConfigDict, Field
from typing import Literal
import soundfile as sf

from audioqa.audio import inspect, resolve_audio, sha256, spectrum, transform
from audioqa.model import findings_from_history
from audioqa.transport import connect


class Finding(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    file: str
    issues: list[Literal["silence", "low_level", "clipping", "sample_rate", "hum", "unreadable"]]
    explanation: str = Field(max_length=2000)


class FinalArguments(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    findings: list[Finding]
    summary: str = Field(max_length=4000)


def save_json(path: Path, data: dict):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    os.replace(temp, path)


def describe_error(error: BaseException) -> str:
    if isinstance(error, BaseExceptionGroup):
        return "; ".join(describe_error(child) for child in error.exceptions)
    return f"{type(error).__name__}: {error}"


def validate(proposal: dict, files: list[str], target_rate: int | None) -> tuple[str, dict]:
    if not isinstance(proposal, dict) or set(proposal) != {"action", "arguments"}:
        raise ValueError("Action must contain exactly action and arguments")
    action, args = proposal["action"], proposal["arguments"]
    if not isinstance(action, str) or not isinstance(args, dict):
        raise ValueError("Invalid action types")
    schemas = {"inspect_audio": ({"file"}, {"file", "target_rate"}),
               "analyze_spectrum": ({"file"}, {"file"}),
               "propose_repair": ({"file", "operation", "value"}, {"file", "operation", "value"})}
    if action == "finish":
        parsed = FinalArguments.model_validate(args).model_dump()
        names = [x["file"] for x in parsed["findings"]]
        if len(names) != len(set(names)) or set(names) != set(files):
            raise ValueError("Final findings must cover each input exactly once")
        return action, parsed
    if action not in schemas:
        raise ValueError("Action is not allowed")
    required, allowed = schemas[action]
    if not required <= set(args) <= allowed:
        raise ValueError("Unexpected or missing tool arguments")
    if not isinstance(args["file"], str) or args["file"] not in files:
        raise ValueError("Tool file must be one of the selected files")
    if "target_rate" in args and (type(args["target_rate"]) is not int or args["target_rate"] != target_rate):
        raise ValueError("Target rate must match the user's explicit target")
    if action == "propose_repair":
        if args["operation"] not in ("gain", "notch", "resample"):
            raise ValueError("Unsupported repair")
        value = args["value"]
        if type(value) not in (float, int) or not math.isfinite(value):
            raise ValueError("Repair value must be a finite number")
        if args["operation"] == "gain" and not -12 <= value <= 12:
            raise ValueError("Gain outside +/-12 dB")
        if args["operation"] == "notch" and value not in (50, 60):
            raise ValueError("Only 50/60 Hz notch is supported")
        if args["operation"] == "resample" and (not target_rate or value != target_rate):
            raise ValueError("Resampling requires the user's explicit target rate")
    return action, args


class Runner:
    def __init__(self, root: Path, output: Path, model, *, transport="mcp", policy="agent",
                 target_rate=None, repair_requested=False, request="Check audio quality",
                 approve=None, max_steps=24, max_seconds=180, max_tokens=30000,
                 fault=None):
        self.root = root.resolve()
        if not self.root.is_dir():
            raise ValueError("Input directory does not exist")
        if output.resolve().is_relative_to(self.root):
            raise ValueError("Output folder must be outside the selected input folder")
        if target_rate not in (None, 16000, 22050, 44100, 48000):
            raise ValueError("Unsupported target rate")
        if max_steps < 1 or max_steps > 100 or max_seconds <= 0 or max_tokens <= 0:
            raise ValueError("Invalid run limits")
        self.files = sorted(p.relative_to(self.root).as_posix() for p in self.root.glob("*.wav"))
        if not self.files or len(self.files) > 8:
            raise ValueError("Select a folder containing 1-8 top-level .wav files")
        self.run_dir = output.resolve() / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:8])
        self.run_dir.mkdir(parents=True)
        self.model, self.transport, self.policy = model, transport, policy
        self.approve = approve or (lambda proposal: False)
        self.max_steps, self.max_seconds, self.max_tokens = max_steps, max_seconds, max_tokens
        self.fault = fault
        self.fault_used = False
        self.state = {"version": "0.1.0", "status": "running", "files": self.files,
                      "target_rate": target_rate, "repair_requested": bool(repair_requested),
                      "request": request[:4000], "history": [], "approvals": [], "steps": 0,
                      "model": model.model, "simulated": model.simulated,
                      "transport": transport, "policy": policy,
                      "input_tokens": 0, "output_tokens": 0, "api_cost_usd": 0.0,
                      "limits": {"max_steps": max_steps, "max_seconds": max_seconds, "max_tokens": max_tokens},
                      "baseline": "Fixed inspect + spectrum per readable file, rule-based repair proposals, one model call for report" if policy == "baseline" else None}

    def trace(self, kind: str, **data):
        event = {"time": datetime.now(timezone.utc).isoformat(), "kind": kind, **data}
        with (self.run_dir / "trace.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(event, ensure_ascii=False, allow_nan=False) + "\n")

    def checkpoint(self):
        save_json(self.run_dir / "state.json", self.state)

    def baseline_action(self):
        # Fixed, nonadaptive measurement order; same tools and approvals as agent.
        from audioqa.model import DemoModel
        action, _ = DemoModel().decide(self.state)
        if action["action"] == "finish":
            return None  # Exactly one actual model call formats final diagnosis.
        return action

    def repair(self, args: dict) -> dict:
        if not self.state["repair_requested"]:
            raise ValueError("User requested report-only; repair is forbidden")
        source = resolve_audio(self.root, args["file"])
        digest = sha256(source)
        # Compute and validate in memory before asking for approval; no mutation.
        samples, rate = transform(self.root, args["file"], args["operation"], args["value"])
        proposal = {**args, "source_sha256": digest,
                    "output": f"repaired/{Path(args['file']).stem}-{args['operation']}-{len(self.state['approvals'])}.wav",
                    "warning": "Each repair is an independent alternative from the original, not a chained pipeline."}
        allowed = self.approve(proposal) is True
        decision = {**proposal, "approved": allowed}
        self.state["approvals"].append(decision)
        self.trace("approval", **decision)
        self.checkpoint()
        if not allowed:
            return {"approval": "denied", "written": False}
        if sha256(source) != digest:
            raise RuntimeError("Source changed after approval; refusing write")
        target = self.run_dir / proposal["output"]
        if target.exists():
            raise RuntimeError("Refusing to overwrite an output")
        target.parent.mkdir(exist_ok=True)
        sf.write(target, samples, rate, subtype="PCM_16")
        # Re-measure the actual encoded output; do not claim perceptual improvement.
        after = inspect(target.parent, target.name, self.state["target_rate"])
        spec_after = spectrum(target.parent, target.name)
        return {"approval": "approved", "written": True, "output": proposal["output"],
                "after": after, "spectrum_after": spec_after,
                "note": "Measured output only; listening and task-specific quality evaluation are still needed."}

    async def run(self) -> dict:
        start = time.monotonic()
        self.trace("run_start", configuration={k: v for k, v in self.state.items() if k != "history"})
        self.checkpoint()
        baseline_report_called = False
        try:
            async with connect(self.root, self.transport) as tools:
                for step in range(self.max_steps):
                    elapsed = time.monotonic() - start
                    if elapsed >= self.max_seconds or self.state["input_tokens"] + self.state["output_tokens"] >= self.max_tokens:
                        self.state["status"] = "limit_reached"
                        break
                    self.state["steps"] = step + 1
                    proposal = self.baseline_action() if self.policy == "baseline" else None
                    if proposal is None:
                        context = dict(self.state)
                        if self.policy == "baseline":
                            if baseline_report_called:
                                self.state["status"] = "model_error"
                                break
                            context["baseline_instruction"] = "All fixed measurements are complete. Return finish now; no more tools."
                            baseline_report_called = True
                        self.trace("model_request", context=context)
                        call_start = time.monotonic()
                        proposal, usage = await asyncio.wait_for(asyncio.to_thread(self.model.decide, context),
                            timeout=min(65, max(0.01, self.max_seconds - elapsed)))
                        self.state["input_tokens"] += usage.get("input_tokens", 0)
                        self.state["output_tokens"] += usage.get("output_tokens", 0)
                        self.state["api_cost_usd"] += usage.get("api_cost_usd", 0)
                        self.trace("model_response", proposal=proposal, usage=usage, elapsed_s=time.monotonic()-call_start)
                        if self.policy == "baseline" and proposal.get("action") != "finish":
                            raise ValueError("Baseline's single model call must return finish")
                    try:
                        action, args = validate(proposal, self.files, self.state["target_rate"])
                    except (ValueError, TypeError) as error:
                        self.trace("validation_error", proposal=proposal, error=str(error))
                        self.state["history"].append({"action": "invalid", "arguments": {}, "error": str(error)})
                        self.checkpoint()
                        continue
                    if action == "finish":
                        inspected = {x["arguments"].get("file") for x in self.state["history"] if x["action"] == "inspect_audio"}
                        if inspected != set(self.files):
                            self.state["history"].append({"action": "invalid", "arguments": {}, "error": "Inspect every file before finishing"})
                            self.checkpoint()
                            continue
                        self.state["report"] = args
                        self.state["status"] = "completed"
                        break
                    record = {"action": action, "arguments": args}
                    tool_start = time.monotonic()
                    self.trace("tool_request", **record)
                    try:
                        if any(x["action"] == action and x["arguments"] == args and "result" in x for x in self.state["history"]):
                            raise ValueError("Identical completed action is not repeated")
                        if action == "propose_repair":
                            measured = any(x["action"] == "inspect_audio" and x["arguments"].get("file") == args["file"] and "result" in x for x in self.state["history"])
                            if not measured:
                                raise ValueError("Inspect the file before proposing repair")
                            result = self.repair(args)
                        else:
                            if self.fault == "once" and not self.fault_used:
                                self.fault_used = True
                                raise RuntimeError("Injected test-only transient tool failure")
                            result = await asyncio.wait_for(tools.call(action, args), timeout=min(15, max(0.01, self.max_seconds-(time.monotonic()-start))))
                        record["result"] = result
                    except Exception as error:
                        record["error"] = f"{type(error).__name__}: {error}"
                    self.state["history"].append(record)
                    self.trace("tool_result", **record, elapsed_s=time.monotonic()-tool_start)
                    self.checkpoint()
                else:
                    self.state["status"] = "limit_reached"
        except Exception as error:
            self.state["status"] = "error"
            self.state["error"] = describe_error(error)
            self.trace("run_error", error=self.state["error"])
        self.state["elapsed_s"] = time.monotonic() - start
        self.state["run_dir"] = str(self.run_dir)
        self.checkpoint()
        self.write_report()
        self.trace("run_end", status=self.state["status"], elapsed_s=self.state["elapsed_s"])
        return self.state

    def write_report(self):
        report = {"status": self.state["status"], "simulated": self.state["simulated"],
                  "model_report": self.state.get("report"),
                  "measured_findings": findings_from_history(self.state["history"]),
                  "approvals": self.state["approvals"],
                  "elapsed_s": self.state["elapsed_s"], "api_cost_usd": self.state["api_cost_usd"],
                  "input_tokens": self.state["input_tokens"], "output_tokens": self.state["output_tokens"]}
        save_json(self.run_dir / "report.json", report)
        label = "SIMULATED CONTROL-LOGIC DEMO — NOT LLM EVALUATION" if self.model.simulated else "REAL MODEL RUN"
        content = html.escape(json.dumps(report, ensure_ascii=False, indent=2))
        links = []
        for decision in self.state["approvals"]:
            path = self.run_dir / decision["output"]
            if path.exists():
                escaped = html.escape(decision["output"], quote=True)
                links.append(f'<p>{escaped}<br><audio controls src="{escaped}"></audio></p>')
        page = f'<!doctype html><html lang="en"><meta charset="utf-8"><title>AudioQA report</title><style>body{{font:16px system-ui;max-width:960px;margin:40px auto;padding:20px;background:#f5f7fb;color:#172238}}pre{{white-space:pre-wrap;background:white;padding:24px;border-radius:12px}}h1{{color:#155e75}}</style><h1>AudioQA v0.1</h1><p>{label}</p><p>Threshold-based diagnostics; candidate hum is not a confirmed hardware diagnosis. Originals preserved.</p>{"".join(links)}<pre>{content}</pre></html>'
        (self.run_dir / "report.html").write_text(page, encoding="utf-8")
