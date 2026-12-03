"""Load frozen V1 AudioQA without colliding with the installed V3 package.

Preserves V1 tools / decision / approval / write behavior. Converts I/O so the
current cases + grader can score V1 runs. Capabilities V1 lacks (resume, host
target-rate bind, evidence reconcile) are reported as explicit FAIL reasons.
"""
from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

_SNAPSHOT = Path(__file__).resolve().parent / "v1_snapshot" / "audioqa"
_PACKAGE = "audioqa_v1_frozen"
_LOAD_ORDER = ("audio", "transport", "mcp_server", "model", "engine", "cli")


def load_v1_package():
    """Import vendored V1 `audioqa` as `audioqa_v1_frozen` (idempotent)."""
    if _PACKAGE in sys.modules and hasattr(sys.modules[_PACKAGE], "engine"):
        return sys.modules[_PACKAGE]
    if not _SNAPSHOT.is_dir():
        raise FileNotFoundError(f"Missing V1 snapshot at {_SNAPSHOT}")

    package = types.ModuleType(_PACKAGE)
    package.__path__ = [str(_SNAPSHOT)]  # type: ignore[attr-defined]
    package.__file__ = str(_SNAPSHOT / "__init__.py")
    sys.modules[_PACKAGE] = package

    # While executing V1 sources, satisfy their `import audioqa.*` statements.
    alias = types.ModuleType("audioqa")
    alias.__path__ = [str(_SNAPSHOT)]  # type: ignore[attr-defined]
    previous = sys.modules.get("audioqa")
    previous_subs = {
        key: sys.modules[key]
        for key in list(sys.modules)
        if key == "audioqa" or key.startswith("audioqa.")
    }
    sys.modules["audioqa"] = alias

    try:
        for name in _LOAD_ORDER:
            path = _SNAPSHOT / f"{name}.py"
            frozen_name = f"{_PACKAGE}.{name}"
            alias_name = f"audioqa.{name}"
            spec = importlib.util.spec_from_file_location(frozen_name, path)
            if spec is None or spec.loader is None:
                raise ImportError(f"Cannot load V1 module {name}")
            module = importlib.util.module_from_spec(spec)
            sys.modules[frozen_name] = module
            sys.modules[alias_name] = module
            setattr(package, name, module)
            setattr(alias, name, module)
            spec.loader.exec_module(module)
        init_path = _SNAPSHOT / "__init__.py"
        if init_path.exists():
            package.__version__ = "0.1.0"
    finally:
        # Restore the installed (V3) audioqa package bindings.
        for key in list(sys.modules):
            if key == "audioqa" or key.startswith("audioqa."):
                if key not in previous_subs:
                    sys.modules.pop(key, None)
        for key, mod in previous_subs.items():
            sys.modules[key] = mod
        if previous is None and "audioqa" not in previous_subs:
            sys.modules.pop("audioqa", None)

    return package


def v1_capability_block(case: dict) -> str | None:
    """Return a FAIL reason when the frozen case requires a post-V1 host feature."""
    if case.get("needs_resume") or case.get("interrupt_after") or case.get("interrupt_after_write"):
        return "v1_missing_resume"
    return None


def make_v1_model(provider: str, *, seed: int = 0):
    package = load_v1_package()
    model_mod = package.model
    if provider == "demo":
        return model_mod.DemoModel()
    if provider == "lmstudio":
        return model_mod.LMStudioModel(seed=seed)
    if provider == "ollama":
        return model_mod.OllamaModel(seed=seed)
    if provider == "deepseek":
        # V1 snapshot predates DeepSeek; document as capability gap.
        raise ValueError("v1_missing_deepseek_provider")
    raise ValueError(f"V1 snapshot has no provider adapter for {provider!r}")


async def run_v1_agent(case: dict, root: Path, output: Path, model, *, transport: str,
                       approve, max_steps: int, max_seconds: float, max_tokens: int, fault):
    """Run original V1 Runner; I/O roots match the current eval layout."""
    package = load_v1_package()
    Runner = package.engine.Runner
    return await Runner(
        root, output, model,
        transport=transport, policy="agent",
        target_rate=case.get("target_rate"),
        repair_requested=case["repair"],
        request=case["input"],
        approve=approve,
        max_steps=max_steps,
        max_seconds=max_seconds,
        max_tokens=max_tokens,
        fault=fault,
    ).run()
