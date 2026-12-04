import argparse
import asyncio
import json
from pathlib import Path

from dotenv import load_dotenv

from audioqa.engine import Runner
from audioqa.model import DemoModel, LMStudioModel, OllamaModel


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="AudioQA first-version audio quality agent")
    parser.add_argument("input", type=Path, help="Folder with 1-8 short WAV files")
    parser.add_argument("--output", type=Path, default=Path("runs"))
    parser.add_argument("--model", choices=["demo", "lmstudio", "ollama"], default="demo")
    parser.add_argument("--transport", choices=["mcp", "direct"], default="mcp")
    parser.add_argument("--policy", choices=["agent", "baseline"], default="agent")
    parser.add_argument("--request", default="Check all files, including possible 50/60 Hz hum")
    parser.add_argument("--target-rate", type=int, choices=[16000, 22050, 44100, 48000])
    parser.add_argument("--repair", action="store_true", help="Propose repairs, asking approval for every output")
    parser.add_argument("--deny-all", action="store_true", help="Explicitly deny every proposed repair")
    parser.add_argument("--max-steps", type=int, default=24)
    parser.add_argument("--max-seconds", type=float, default=180)
    parser.add_argument("--max-tokens", type=int, default=30000)
    args = parser.parse_args()

    def approve(proposal):
        if args.deny_all:
            return False
        print("\nProposed output (original preserved):")
        print(json.dumps(proposal, ensure_ascii=False, indent=2))
        return input("Create this processed audio? Type yes to approve: ").strip().lower() == "yes"

    try:
        model = {"demo": DemoModel, "lmstudio": LMStudioModel, "ollama": OllamaModel}[args.model]()
        state = asyncio.run(Runner(args.input, args.output, model, transport=args.transport,
            policy=args.policy, target_rate=args.target_rate, repair_requested=args.repair,
            request=args.request, approve=approve, max_steps=args.max_steps,
            max_seconds=args.max_seconds, max_tokens=args.max_tokens).run())
    except (ValueError, OSError) as error:
        parser.exit(2, f"AudioQA: {error}\n")
    print(f"Status: {state['status']} | simulated={state['simulated']}")
    print(f"Report: {state['run_dir']}/report.html")
    if state["status"] != "completed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
