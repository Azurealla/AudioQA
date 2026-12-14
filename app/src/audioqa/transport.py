"""Real MCP stdio client and explicitly labeled in-process offline adapter."""
from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
import sys

from audioqa.audio import inspect, preview_metrics, spectrum


class DirectTools:
    def __init__(self, root: Path):
        self.root = root

    async def call(self, action: str, arguments: dict) -> dict:
        if action == "inspect_audio":
            return inspect(self.root, arguments["file"], arguments.get("target_rate"))
        if action == "analyze_spectrum":
            return spectrum(self.root, arguments["file"])
        if action == "preview_repair":
            return preview_metrics(self.root, arguments["file"], arguments["operation"], arguments["value"])
        raise ValueError("Unknown measurement tool")


class MCPTools:
    def __init__(self, session):
        self.session = session

    async def call(self, action: str, arguments: dict) -> dict:
        result = await self.session.call_tool(action, arguments=arguments)
        if result.isError:
            raise RuntimeError("; ".join(c.text for c in result.content if c.type == "text"))
        if result.structuredContent is not None:
            return result.structuredContent
        return json.loads("".join(c.text for c in result.content if c.type == "text"))


@asynccontextmanager
async def connect(root: Path, transport: str):
    if transport == "direct":
        yield DirectTools(root)
        return
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    env = dict(os.environ, AUDIOQA_INPUT_ROOT=str(root.resolve()))
    params = StdioServerParameters(command=sys.executable,
                                  args=["-m", "audioqa.mcp_server"], env=env)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield MCPTools(session)
