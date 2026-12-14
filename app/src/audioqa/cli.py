import argparse
import asyncio
import json
from pathlib import Path

from dotenv import load_dotenv

from audioqa.engine import Runner
from audioqa import memory as memory_store
from audioqa.model import DemoModel, DeepSeekModel, LMStudioModel, OllamaModel


def _run_cli_edits(args, edits, approve) -> dict:
    """Apply explicit volume / silence / declip edits through the same approval gate."""
    import asyncio as _asyncio
    from datetime import datetime, timezone
    import uuid
    from audioqa.engine import Runner
    from audioqa.model import DemoModel

    mem = memory_store.load()
    runner = Runner(
        args.input, args.output, DemoModel(), transport="direct",
        policy="agent", target_rate=args.target_rate, repair_requested=True,
        request="Apply requested edit", approve=approve,
        memory=mem, target_rate_source="cli" if args.target_rate else None,
    )
    runner.state["status"] = "running"
    results = []
    for name in runner.files:
        inspect_args = {"file": name}
        if runner.state.get("target_rate"):
            inspect_args["target_rate"] = runner.state["target_rate"]
        try:
            from audioqa.audio import inspect
            measured = inspect(runner.root, name, runner.state.get("target_rate"))
            runner.state["history"].append({"action": "inspect_audio", "arguments": inspect_args, "result": measured})
        except Exception as error:
            runner.state["history"].append({"action": "inspect_audio", "arguments": inspect_args, "error": str(error)})
            continue
        for operation, value in edits:
            try:
                result = runner.repair({"file": name, "operation": operation, "value": value})
                runner.state["history"].append({
                    "action": "propose_repair",
                    "arguments": {"file": name, "operation": operation, "value": value},
                    "result": result,
                })
                results.append(result)
            except Exception as error:
                runner.state["history"].append({
                    "action": "propose_repair",
                    "arguments": {"file": name, "operation": operation, "value": value},
                    "error": str(error),
                })
    runner.state["status"] = "completed"
    runner.state["elapsed_s"] = 0.0
    runner.state["run_dir"] = str(runner.run_dir)
    runner.state["report"] = {"findings": [], "summary": "Explicit CLI edit; approval required before write."}
    runner.checkpoint()
    runner.write_report()
    return runner.state


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="AudioQA final-oriented audio quality agent")
    parser.add_argument("input", type=Path, nargs="?", help="Folder with 1-8 short WAV files")
    parser.add_argument("--output", type=Path, default=Path("runs"))
    parser.add_argument("--model", choices=["demo", "lmstudio", "ollama", "deepseek"], default="demo")
    parser.add_argument("--transport", choices=["mcp", "direct"], default="mcp")
    parser.add_argument("--policy", choices=["agent", "baseline"], default="agent")
    parser.add_argument("--request", default="Check all files, including possible 50/60 Hz hum")
    parser.add_argument("--target-rate", type=int, choices=[16000, 22050, 44100, 48000])
    parser.add_argument("--repair", action="store_true", help="Propose repairs, asking approval for every output")
    parser.add_argument("--deny-all", action="store_true", help="Explicitly deny every proposed repair")
    parser.add_argument("--resume", type=Path, help="Resume an interrupted run directory (state.json)")
    parser.add_argument("--clear-memory", action="store_true", help="Delete the preferred_target_rate memory entry")
    parser.add_argument("--set-memory-target-rate", type=int, choices=[16000, 22050, 44100, 48000],
                        help="Correct/overwrite the cross-run preferred target rate")
    parser.add_argument("--show-memory", action="store_true", help="Print the current memory JSON and exit")
    parser.add_argument("--max-steps", type=int, default=24)
    parser.add_argument("--max-seconds", type=float, default=180)
    parser.add_argument("--max-tokens", type=int, default=30000)
    parser.add_argument("--gain-db", type=float, help="Propose a gain adjustment in dB and ask for approval")
    parser.add_argument("--normalize", type=float, nargs="?", const=0.89,
                        help="Normalize peak to this level (default 0.89) and ask for approval")
    parser.add_argument("--trim-silence", choices=["edges", "internal"],
                        help="Trim leading/trailing silence, or also long internal gaps, after approval")
    parser.add_argument("--declip", action="store_true", help="Propose clipped-peak softening and ask for approval")
    args = parser.parse_args()

    if args.show_memory:
        print(json.dumps(memory_store.load(), ensure_ascii=False, indent=2))
        return
    if args.clear_memory:
        print(json.dumps(memory_store.clear(), ensure_ascii=False, indent=2))
        if args.input is None and args.resume is None:
            return
    if args.set_memory_target_rate is not None:
        print(json.dumps(memory_store.save(args.set_memory_target_rate), ensure_ascii=False, indent=2))
        if args.input is None and args.resume is None:
            return

    if args.resume is None and args.input is None:
        parser.error("Provide an input folder, --resume RUN_DIR, or a memory command")

    def approve(proposal):
        if args.deny_all:
            return False
        print("\nProposed output (original preserved):")
        print(json.dumps(proposal, ensure_ascii=False, indent=2))
        return input("Create this processed audio? Type yes to approve: ").strip().lower() == "yes"

    edits = []
    if args.gain_db is not None:
        edits.append(("gain", float(args.gain_db)))
    if args.normalize is not None:
        edits.append(("normalize", float(args.normalize)))
    if args.trim_silence:
        edits.append(("trim_silence", 1 if args.trim_silence == "internal" else 0))
    if args.declip:
        edits.append(("declip", 1))

    try:
        if edits:
            if args.input is None:
                parser.error("Provide an input folder for an edit")
            state = _run_cli_edits(args, edits, approve)
            print(f"Status: {state['status']} | simulated=True | resumed=False")
            print(f"Report: {state['run_dir']}/report.html")
            return
        model = {
            "demo": DemoModel,
            "lmstudio": LMStudioModel,
            "ollama": OllamaModel,
            "deepseek": DeepSeekModel,
        }[args.model]()
        if args.resume is not None:
            state = asyncio.run(Runner.from_saved(
                args.resume, model, approve=approve, max_steps=args.max_steps,
                max_seconds=args.max_seconds, max_tokens=args.max_tokens).run())
        else:
            mem = memory_store.load()
            state = asyncio.run(Runner(
                args.input, args.output, model, transport=args.transport,
                policy=args.policy, target_rate=args.target_rate, repair_requested=args.repair,
                request=args.request, approve=approve, max_steps=args.max_steps,
                max_seconds=args.max_seconds, max_tokens=args.max_tokens,
                memory=mem, target_rate_source="cli" if args.target_rate else None).run())
            if state["status"] == "completed":
                remembered = memory_store.remember_from_run(state)
                if remembered:
                    print(f"Memory updated: preferred_target_rate={remembered['preferred_target_rate']}")
    except (ValueError, OSError) as error:
        parser.exit(2, f"AudioQA: {error}\n")
    print(f"Status: {state['status']} | simulated={state['simulated']} | resumed={state.get('resumed', False)}")
    print(f"Report: {state['run_dir']}/report.html")
    if state["status"] not in ("completed", "interrupted"):
        raise SystemExit(1)
    if state["status"] == "interrupted":
        print(f"Interrupted; resume with: python -m audioqa.cli --resume {state['run_dir']}")
        raise SystemExit(0)


if __name__ == "__main__":
    main()
