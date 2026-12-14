"""Read-only MCP server. Mutation is deliberately unavailable to the model."""
import os
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from audioqa.audio import inspect, preview_metrics, spectrum

server = FastMCP("AudioQA measurements")


def root() -> Path:
    return Path(os.environ["AUDIOQA_INPUT_ROOT"]).resolve()


@server.tool()
def inspect_audio(file: str, target_rate: int | None = None) -> dict:
    """Measure WAV metadata, energy, clipping and silence; optional target rate."""
    if target_rate is not None and target_rate not in (16000, 22050, 44100, 48000):
        raise ValueError("Unsupported target rate")
    return inspect(root(), file, target_rate)


@server.tool()
def analyze_spectrum(file: str) -> dict:
    """Measure candidate 50/60 Hz narrowband components; not a root-cause diagnosis."""
    return spectrum(root(), file)


@server.tool()
def preview_repair(file: str, operation: str, value: float) -> dict:
    """Preview a bounded edit in memory. Never writes audio or approves a repair."""
    if operation not in ("gain", "notch", "resample", "normalize", "trim_silence", "declip"):
        raise ValueError("Unsupported repair")
    return preview_metrics(root(), file, operation, value)


if __name__ == "__main__":
    server.run(transport="stdio")
