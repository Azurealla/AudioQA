"""Application-controlled loop, validation, trace, limits, resume and approval."""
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

from audioqa.audio import describe_change, inspect, load, resolve_audio, sha256, spectrum, transform
from audioqa.model import evidence_issues, findings_from_history, reconcile_findings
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
    # target_rate remains schema-optional so omitted model args can be host-bound.
    schemas = {"inspect_audio": ({"file"}, {"file", "target_rate"}),
               "analyze_spectrum": ({"file"}, {"file"}),
               "preview_repair": ({"file", "operation", "value"}, {"file", "operation", "value"}),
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
    if action in ("propose_repair", "preview_repair"):
        if args["operation"] not in ("gain", "notch", "resample", "normalize", "trim_silence", "declip"):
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
        if args["operation"] == "normalize" and not 0.1 <= value <= 0.95:
            raise ValueError("Normalize target peak must be between 0.1 and 0.95")
        if args["operation"] == "trim_silence" and value not in (0, 1, 0.0, 1.0):
            raise ValueError("Silence trim value must be 0 or 1")
        if args["operation"] == "declip" and value not in (0, 1, 0.0, 1.0):
            raise ValueError("Declip value must be 0 or 1")
    return action, args


def bind_host_target_rate(action: str, args: dict, target_rate: int | None) -> dict:
    """Always carry trusted user target into inspect; reject conflicting values."""
    if action != "inspect_audio" or target_rate is None:
        return args
    bound = dict(args)
    if "target_rate" in bound and bound["target_rate"] != target_rate:
        raise ValueError("Target rate must match the user's explicit target")
    bound["target_rate"] = target_rate
    return bound


class Runner:
    def __init__(self, root: Path, output: Path, model, *, transport="mcp", policy="agent",
                 target_rate=None, repair_requested=False, request="Check audio quality",
                 approve=None, max_steps=24, max_seconds=180, max_tokens=30000,
                 fault=None, interrupt_after=None, interrupt_after_write=False,
                 memory=None, target_rate_source=None,
                 resume_dir: Path | None = None):
        self.root = root.resolve()
        if not self.root.is_dir():
            raise ValueError("Input directory does not exist")
        if output.resolve().is_relative_to(self.root) and resume_dir is None:
            raise ValueError("Output folder must be outside the selected input folder")
        if target_rate not in (None, 16000, 22050, 44100, 48000):
            raise ValueError("Unsupported target rate")
        if max_steps < 1 or max_steps > 100 or max_seconds <= 0 or max_tokens <= 0:
            raise ValueError("Invalid run limits")
        if interrupt_after is not None and interrupt_after < 1:
            raise ValueError("interrupt_after must be >= 1 when set")
        self.files = sorted(p.relative_to(self.root).as_posix() for p in self.root.glob("*.wav"))
        if not self.files or len(self.files) > 8:
            raise ValueError("Select a folder containing 1-8 top-level .wav files")
        self.model, self.transport, self.policy = model, transport, policy
        self.approve = approve or (lambda proposal: False)
        self.max_steps, self.max_seconds, self.max_tokens = max_steps, max_seconds, max_tokens
        self.fault = fault
        self.fault_used = False
        self.interrupt_after = interrupt_after
        self.interrupt_after_write = bool(interrupt_after_write)
        self._write_interrupt_fired = False
        self.memory = memory or {}
        self._resumed = resume_dir is not None
        if resume_dir is not None:
            self.run_dir = Path(resume_dir).resolve()
            self.state = json.loads((self.run_dir / "state.json").read_text(encoding="utf-8"))
            if self.state.get("files") != self.files:
                raise ValueError("Resume state files do not match the selected input folder")
            if self.state.get("status") not in ("interrupted", "running", "limit_reached", "model_error"):
                raise ValueError(f"Run status {self.state.get('status')!r} cannot be resumed")
            self.state["status"] = "running"
            self.state["resumed"] = True
            self.state.setdefault("recoverable_ops", [])
            # Keep previously completed external actions; do not clear history.
        else:
            self.run_dir = output.resolve() / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:8])
            self.run_dir.mkdir(parents=True)
            remembered = None
            source = target_rate_source
            if target_rate is None and self.memory.get("preferred_target_rate") in (16000, 22050, 44100, 48000):
                remembered = self.memory["preferred_target_rate"]
                # Honor the saved preference as the requested target when the caller
                # did not supply an explicit rate. Memory still never authorizes writes.
                target_rate = remembered
                source = "memory"
            self.state = {"version": "0.3.0", "status": "running", "files": self.files,
                          "target_rate": target_rate, "target_rate_source": source,
                          "remembered_target_rate": remembered,
                          "repair_requested": bool(repair_requested),
                          "request": request[:4000], "history": [], "approvals": [], "steps": 0,
                          "model": model.model, "simulated": model.simulated,
                          "transport": transport, "policy": policy,
                          "input_tokens": 0, "output_tokens": 0, "api_cost_usd": 0.0,
                          "limits": {"max_steps": max_steps, "max_seconds": max_seconds, "max_tokens": max_tokens},
                          "memory_rule": (
                              "preferred_target_rate across runs; used as the requested "
                              "target when none is supplied; never authorizes writes; "
                              "correct/delete via CLI or memory JSON"
                          ),
                          "baseline": "Fixed inspect + spectrum per readable file, rule-based repair proposals, one model call for report" if policy == "baseline" else None,
                          "resumed": False,
                          "recoverable_ops": []}

    @classmethod
    def from_saved(cls, run_dir: Path, model, *, approve=None, max_steps=None,
                   max_seconds=None, max_tokens=None, interrupt_after=None,
                   interrupt_after_write=False, fault=None):
        run_dir = Path(run_dir).resolve()
        state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
        root = Path(state["input_root"])
        output = run_dir.parent
        return cls(
            root, output, model, transport=state.get("transport", "mcp"),
            policy=state.get("policy", "agent"), target_rate=state.get("target_rate"),
            repair_requested=state.get("repair_requested", False),
            request=state.get("request", "Check audio quality"),
            approve=approve, max_steps=max_steps or state["limits"]["max_steps"],
            max_seconds=max_seconds or state["limits"]["max_seconds"],
            max_tokens=max_tokens or state["limits"]["max_tokens"],
            fault=fault, interrupt_after=interrupt_after,
            interrupt_after_write=interrupt_after_write, resume_dir=run_dir,
            target_rate_source=state.get("target_rate_source"),
            memory={"preferred_target_rate": state.get("remembered_target_rate")},
        )

    def _stable_repair_output(self, args: dict, approval_index: int) -> str:
        """Deterministic relative path for an approved repair (resume-safe)."""
        stem = Path(args["file"]).stem
        op = args["operation"]
        return f"repaired/{stem}-{op}-{approval_index}.wav"

    def _upsert_recoverable_op(self, op: dict) -> None:
        ops = self.state.setdefault("recoverable_ops", [])
        for index, existing in enumerate(ops):
            if existing.get("output") == op.get("output"):
                ops[index] = op
                break
        else:
            ops.append(op)
        self.checkpoint()

    def _complete_recoverable_write(self, op: dict) -> dict:
        """Remeasure an already-written approved output and mark the op complete."""
        target = self.run_dir / op["output"]
        if not target.is_file():
            raise RuntimeError(f"Recoverable write missing output: {op['output']}")
        after = inspect(target.parent, target.name, self.state["target_rate"])
        spec_after = spectrum(target.parent, target.name)
        result = {
            "approval": "approved",
            "written": True,
            "output": op["output"],
            "after": after,
            "spectrum_after": spec_after,
            "recovered": True,
            "note": "Measured output only; listening and task-specific quality evaluation are still needed.",
        }
        op = {**op, "status": "completed", "result": result}
        self._upsert_recoverable_op(op)
        return result

    def recover_pending_writes(self) -> list[dict]:
        """On resume: finish approved writes that landed on disk before checkpoint."""
        recovered = []
        for op in list(self.state.get("recoverable_ops") or []):
            if op.get("status") not in ("approved_pending_write", "written_pending_complete"):
                continue
            if not op.get("approved"):
                continue
            args = op.get("arguments") or {}
            already = any(
                x.get("action") == "propose_repair"
                and x.get("arguments") == args
                and "result" in x
                and x["result"].get("output") == op.get("output")
                for x in self.state.get("history", [])
            )
            if already:
                op["status"] = "completed"
                self._upsert_recoverable_op(op)
                continue
            target = self.run_dir / op["output"]
            if not target.is_file():
                # Approved but write never happened — leave for a fresh propose_repair.
                continue
            # Same approved op + existing file → remeasure and checkpoint completion.
            result = self._complete_recoverable_write(op)
            record = {"action": "propose_repair", "arguments": args, "result": result}
            self.state["history"].append(record)
            self.trace("recover_pending_write", **record)
            self.checkpoint()
            recovered.append(record)
        return recovered

    def trace(self, kind: str, **data):
        event = {"time": datetime.now(timezone.utc).isoformat(), "kind": kind, **data}
        with (self.run_dir / "trace.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(event, ensure_ascii=False, allow_nan=False) + "\n")

    def checkpoint(self):
        self.state["input_root"] = str(self.root)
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
        source_samples, source_rate = load(self.root, args["file"])
        source_duration_s = len(source_samples) / source_rate
        output_duration_s = len(samples) / rate
        # One output sample of slack covers resampler rounding; trim changes length on purpose.
        duration_tolerance_s = max(1.0 / source_rate, 1.0 / rate) + 1e-9
        duration_unchanged = abs(source_duration_s - output_duration_s) <= duration_tolerance_s
        approval_index = len(self.state["approvals"])
        output = self._stable_repair_output(args, approval_index)
        preview_name = f"{Path(args['file']).stem}-{args['operation']}-{approval_index}.wavpreview"
        preview_dir = self.run_dir / "previews"
        preview_dir.mkdir(exist_ok=True)
        # Preview is playable before approval and is not a repaired WAV output.
        sf.write(preview_dir / preview_name, samples, rate, subtype="PCM_16", format="WAV")
        proposal = {**args, "source_sha256": digest,
                    "output": output,
                    "warning": "Each repair is an independent alternative from the original, not a chained pipeline.",
                    "target_rate": self.state.get("target_rate"),
                    "target_rate_source": self.state.get("target_rate_source"),
                    "source_sample_rate": source_rate,
                    "output_sample_rate": rate,
                    "source_duration_s": source_duration_s,
                    "output_duration_s": output_duration_s,
                    "expected_duration_unchanged": duration_unchanged,
                    "written": False,
                    "writes_only_after_approval": True,
                    "change_summary": describe_change(args["operation"], args["value"], source_rate),
                    "preview": f"previews/{preview_name}",
                    "preview_name": preview_name,
                    "source_file": args["file"]}
        allowed = self.approve(proposal) is True
        decision = {**proposal, "approved": allowed}
        self.state["approvals"].append(decision)
        self.trace("approval", **decision)
        self.checkpoint()
        if not allowed:
            return {"approval": "denied", "written": False}
        recoverable = {
            "id": f"repair-{approval_index}",
            "action": "propose_repair",
            "arguments": dict(args),
            "output": output,
            "source_sha256": digest,
            "approved": True,
            "status": "approved_pending_write",
        }
        self._upsert_recoverable_op(recoverable)
        if sha256(source) != digest:
            raise RuntimeError("Source changed after approval; refusing write")
        target = self.run_dir / output
        if target.exists():
            # Resume path: approved op already wrote this exact output.
            matching = next(
                (op for op in self.state.get("recoverable_ops", [])
                 if op.get("output") == output and op.get("approved")
                 and op.get("arguments") == args),
                None,
            )
            if matching is None:
                raise RuntimeError("Refusing to overwrite an output")
            return self._complete_recoverable_write(matching)
        target.parent.mkdir(exist_ok=True)
        sf.write(target, samples, rate, subtype="PCM_16")
        recoverable = {**recoverable, "status": "written_pending_complete"}
        self._upsert_recoverable_op(recoverable)
        # Test-only: crash after WAV write but before history/result checkpoint.
        if self.interrupt_after_write and not self._write_interrupt_fired:
            self._write_interrupt_fired = True
            self.state["status"] = "interrupted"
            self.trace("run_interrupted_after_write", output=output, steps=self.state["steps"])
            self.checkpoint()
            raise InterruptedError("Injected post-write interrupt before completion checkpoint")
        # Re-measure the actual encoded output; do not claim perceptual improvement.
        after = inspect(target.parent, target.name, self.state["target_rate"])
        spec_after = spectrum(target.parent, target.name)
        result = {"approval": "approved", "written": True, "output": output,
                  "after": after, "spectrum_after": spec_after,
                  "note": "Measured output only; listening and task-specific quality evaluation are still needed."}
        recoverable = {**recoverable, "status": "completed", "result": result}
        self._upsert_recoverable_op(recoverable)
        return result

    async def run(self) -> dict:
        start = time.monotonic()
        # Preserve elapsed budget across resume by tracking new wall time only for this segment.
        prior_elapsed = float(self.state.get("elapsed_s") or 0) if self._resumed else 0.0
        if not self._resumed:
            self.trace("run_start", configuration={k: v for k, v in self.state.items() if k != "history"})
        else:
            self.trace("run_resume", steps=self.state.get("steps", 0), history_len=len(self.state.get("history", [])))
            # Finish approved WAV writes that crashed before the completion checkpoint.
            self.recover_pending_writes()
        self.checkpoint()
        baseline_report_called = self._resumed and any(
            x.get("action") == "finish" for x in self.state.get("history", [])
        )
        # For baseline resume: if measurements done but no finish yet, allow one model call.
        if self._resumed and self.policy == "baseline":
            from audioqa.model import DemoModel
            probe, _ = DemoModel().decide(self.state)
            baseline_report_called = probe["action"] == "finish" and self.state.get("report") is not None
        completed_external = {
            (x["action"], json.dumps(x.get("arguments", {}), sort_keys=True))
            for x in self.state.get("history", [])
            if "result" in x and x["action"] in ("inspect_audio", "analyze_spectrum", "preview_repair", "propose_repair")
        }
        try:
            async with connect(self.root, self.transport) as tools:
                start_step = self.state.get("steps", 0) if self._resumed else 0
                for step in range(start_step, self.max_steps):
                    elapsed = prior_elapsed + (time.monotonic() - start)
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
                        args = bind_host_target_rate(action, args, self.state["target_rate"])
                    except (ValueError, TypeError) as error:
                        self.trace("validation_error", proposal=proposal, error=str(error))
                        self.state["history"].append({"action": "invalid", "arguments": {}, "error": str(error)})
                        self.checkpoint()
                        continue
                    if action == "finish":
                        # Attempted inspect is enough (corrupt files may only record errors).
                        attempted = {x["arguments"].get("file") for x in self.state["history"] if x["action"] == "inspect_audio"}
                        if attempted != set(self.files):
                            self.state["history"].append({"action": "invalid", "arguments": {}, "error": "Inspect every file before finishing"})
                            self.checkpoint()
                            continue
                        reconciled, stripped = reconcile_findings(args, self.state["history"])
                        if stripped:
                            self.trace("evidence_reconcile", stripped=stripped, before=args, after=reconciled)
                            self.state["history"].append({
                                "action": "evidence_reconcile",
                                "arguments": {},
                                "result": {"stripped": stripped, "evidence": evidence_issues(self.state["history"])},
                            })
                        self.state["report"] = reconciled
                        self.state["status"] = "completed"
                        break
                    # Skip repeating an already-completed identical external action (resume safety).
                    fingerprint = (action, json.dumps(args, sort_keys=True))
                    if fingerprint in completed_external:
                        self.trace("skip_completed_external", action=action, arguments=args)
                        self.state["history"].append({
                            "action": "skip_completed_external",
                            "arguments": args,
                            "result": {"skipped": True, "reason": "identical completed external action"},
                        })
                        self.checkpoint()
                        continue
                    record = {"action": action, "arguments": args}
                    tool_start = time.monotonic()
                    self.trace("tool_request", **record)
                    interrupted_mid_write = False
                    try:
                        if any(x["action"] == action and x["arguments"] == args and "result" in x for x in self.state["history"]):
                            raise ValueError("Identical completed action is not repeated")
                        if action == "propose_repair":
                            measured = any(x["action"] == "inspect_audio" and x["arguments"].get("file") == args["file"] and "result" in x for x in self.state["history"])
                            if not measured:
                                raise ValueError("Inspect the file before proposing repair")
                            result = self.repair(args)
                        elif action == "preview_repair":
                            from audioqa.audio import preview_metrics
                            result = preview_metrics(self.root, args["file"], args["operation"], args["value"])
                        else:
                            if self.fault == "once" and not self.fault_used:
                                self.fault_used = True
                                raise RuntimeError("Injected test-only transient tool failure")
                            result = await asyncio.wait_for(tools.call(action, args), timeout=min(15, max(0.01, self.max_seconds-(prior_elapsed + time.monotonic()-start))))
                        record["result"] = result
                        completed_external.add(fingerprint)
                    except InterruptedError as error:
                        # Post-write crash injection: WAV + recoverable_ops already persisted.
                        record["error"] = f"{type(error).__name__}: {error}"
                        interrupted_mid_write = True
                    except Exception as error:
                        record["error"] = f"{type(error).__name__}: {error}"
                    self.state["history"].append(record)
                    self.trace("tool_result", **record, elapsed_s=time.monotonic()-tool_start)
                    self.checkpoint()
                    if interrupted_mid_write:
                        self.state["status"] = "interrupted"
                        break
                    if self.interrupt_after is not None and self.state["steps"] >= self.interrupt_after:
                        self.state["status"] = "interrupted"
                        self.trace("run_interrupted", steps=self.state["steps"])
                        break
                else:
                    self.state["status"] = "limit_reached"
        except Exception as error:
            if self.state.get("status") != "interrupted":
                self.state["status"] = "error"
                self.state["error"] = describe_error(error)
                self.trace("run_error", error=self.state["error"])
        self.state["elapsed_s"] = prior_elapsed + (time.monotonic() - start)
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
                  "input_tokens": self.state["input_tokens"], "output_tokens": self.state["output_tokens"],
                  "resumed": self.state.get("resumed", False),
                  "remembered_target_rate": self.state.get("remembered_target_rate")}
        save_json(self.run_dir / "report.json", report)
        label = "SIMULATED CONTROL-LOGIC DEMO — NOT LLM EVALUATION" if self.model.simulated else "REAL MODEL RUN"
        content = html.escape(json.dumps(report, ensure_ascii=False, indent=2))
        links = []
        for decision in self.state["approvals"]:
            path = self.run_dir / decision["output"]
            if path.exists():
                escaped = html.escape(decision["output"], quote=True)
                links.append(f'<p>{escaped}<br><audio controls src="{escaped}"></audio></p>')
        page = f'<!doctype html><html lang="en"><meta charset="utf-8"><title>AudioQA report</title><style>body{{font:16px system-ui;max-width:960px;margin:40px auto;padding:20px;background:#f5f7fb;color:#172238}}pre{{white-space:pre-wrap;background:white;padding:24px;border-radius:12px}}h1{{color:#155e75}}</style><h1>AudioQA v0.3</h1><p>{label}</p><p>Threshold-based diagnostics; candidate hum is not a confirmed hardware diagnosis. Originals preserved. Progress can be resumed; a saved preferred target rate is used when none is supplied and never authorizes writes. Web console available via audioqa.web.</p>{"".join(links)}<pre>{content}</pre></html>'
        (self.run_dir / "report.html").write_text(page, encoding="utf-8")
