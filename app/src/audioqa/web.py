"""Interactive FastAPI console for the full AudioQA agent workflow (V3)."""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from audioqa import __version__
from audioqa.audio import inspect, spectrum_preview, waveform_preview
from audioqa.engine import Runner
from audioqa import memory as memory_store
from audioqa.model import DemoModel, DeepSeekModel, LMStudioModel, OllamaModel

APP_ROOT = Path(__file__).resolve().parents[2]
STATIC_DIR = APP_ROOT / "web" / "static"
UPLOAD_ROOT = APP_ROOT / "data" / "web_uploads"
RUN_ROOT = APP_ROOT / "runs" / "web"
LIBRARY_ROOT = APP_ROOT / "data" / "generated"

FLOW_STEPS = ("inspect", "spectrum", "propose_repair", "approval", "finish")


class ApprovalGate:
    """Block the host writer until the browser posts approve/deny."""

    def __init__(self):
        self._lock = threading.Lock()
        self._event = threading.Event()
        self.pending: dict | None = None
        self._decision = False
        self._closed = False

    def __call__(self, proposal: dict) -> bool:
        with self._lock:
            if self._closed:
                return False
            self.pending = dict(proposal)
            self._decision = False
            self._event.clear()
        # Human-paced; wall-clock agent limit does not cover approval wait.
        self._event.wait(timeout=900)
        with self._lock:
            decision = self._decision
            self.pending = None
            return decision

    def respond(self, approved: bool) -> bool:
        with self._lock:
            if self.pending is None:
                return False
            self._decision = bool(approved)
            self._event.set()
            return True

    def close(self):
        with self._lock:
            self._closed = True
            self.pending = None
            self._event.set()


class RunSession:
    def __init__(self, run_id: str, gate: ApprovalGate):
        self.id = run_id
        self.gate = gate
        self.status = "queued"
        self.error: str | None = None
        self.state: dict[str, Any] = {}
        self.created_at = datetime.now(timezone.utc).isoformat()
        self.input_dir: Path | None = None
        self.source: str | None = None
        self.task: asyncio.Task | None = None


SESSIONS: dict[str, RunSession] = {}


class StartRunRequest(BaseModel):
    source: str = Field(description="library fixture name, upload session id, or absolute folder under app/")
    model: str = "demo"
    transport: str = "mcp"
    policy: str = "agent"
    repair: bool = True
    target_rate: int | None = None
    request: str = "Check all files, including possible 50/60 Hz hum"
    max_steps: int = 24
    max_seconds: float = 180
    max_tokens: int = 30000


class ApprovalRequest(BaseModel):
    approved: bool


class EditRequest(BaseModel):
    source: str
    file: str
    operation: str
    value: float
    target_rate: int | None = None


def create_app() -> FastAPI:
    load_dotenv(APP_ROOT / ".env")
    UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
    RUN_ROOT.mkdir(parents=True, exist_ok=True)

    app = FastAPI(title="AudioQA V3 Web Console", version=__version__)
    if STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/", response_class=HTMLResponse)
    def index():
        page = STATIC_DIR / "index.html"
        if not page.is_file():
            raise HTTPException(500, "Web UI assets missing")
        return HTMLResponse(page.read_text(encoding="utf-8"))

    @app.get("/api/health")
    def health():
        deepseek = bool(os.getenv("DEEPSEEK_API_KEY"))
        return {
            "ok": True,
            "version": __version__,
            "providers": {
                "demo": True,
                "deepseek": deepseek,
                "lmstudio": True,
                "ollama": True,
            },
            "memory": memory_store.load(),
            "preferred_target_rate": memory_store.load().get("preferred_target_rate"),
        }

    @app.get("/api/library")
    def library():
        ensure_demo_library()
        items = []
        if LIBRARY_ROOT.is_dir():
            for folder in sorted(LIBRARY_ROOT.iterdir()):
                wavs = sorted(folder.glob("*.wav"))
                if folder.is_dir() and wavs:
                    items.append({
                        "id": folder.name,
                        "path": str(folder.relative_to(APP_ROOT)),
                        "files": [p.name for p in wavs],
                    })
        return {"items": items}

    @app.post("/api/upload")
    async def upload(files: list[UploadFile] = File(...)):
        if not files or len(files) > 8:
            raise HTTPException(400, "Upload 1-8 WAV files")
        session = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:8]
        dest = UPLOAD_ROOT / session
        dest.mkdir(parents=True)
        saved = []
        for upload in files:
            name = Path(upload.filename or "input.wav").name
            if not name.lower().endswith(".wav"):
                shutil.rmtree(dest, ignore_errors=True)
                raise HTTPException(400, "Only .wav uploads are supported")
            target = dest / name
            target.write_bytes(await upload.read())
            saved.append(name)
        return {"upload_id": session, "files": saved, "path": str(dest.relative_to(APP_ROOT))}

    @app.get("/api/preview/{kind}/{source}/{filename}")
    def preview(kind: str, source: str, filename: str):
        if kind not in ("waveform", "spectrum", "inspect"):
            raise HTTPException(400, "Unknown preview kind")
        root = resolve_source(source)
        try:
            if kind == "waveform":
                return waveform_preview(root, filename)
            if kind == "spectrum":
                return spectrum_preview(root, filename, full_band=True)
            return inspect(root, filename)
        except (ValueError, FileNotFoundError, OSError) as error:
            raise HTTPException(400, str(error)) from error

    @app.get("/api/audio-file/{source}/{filename}")
    def audio_file(source: str, filename: str):
        root = resolve_source(source)
        path = (root / filename).resolve()
        if not path.is_file() or not path.is_relative_to(root.resolve()) or path.suffix.lower() != ".wav":
            raise HTTPException(404, "Audio not found")
        return FileResponse(path, media_type="audio/wav", filename=path.name)

    @app.post("/api/runs")
    async def start_run(body: StartRunRequest):
        if body.model not in ("demo", "lmstudio", "ollama", "deepseek"):
            raise HTTPException(400, "Unsupported model")
        if body.model == "deepseek" and not os.getenv("DEEPSEEK_API_KEY"):
            raise HTTPException(400, "DEEPSEEK_API_KEY is not configured")
        if body.transport not in ("mcp", "direct"):
            raise HTTPException(400, "Unsupported transport")
        if body.policy not in ("agent", "baseline"):
            raise HTTPException(400, "Unsupported policy")
        root = resolve_source(body.source)
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:8]
        gate = ApprovalGate()
        session = RunSession(run_id, gate)
        session.input_dir = root
        session.source = body.source
        session.status = "running"
        SESSIONS[run_id] = session

        model_cls = {
            "demo": DemoModel,
            "lmstudio": LMStudioModel,
            "ollama": OllamaModel,
            "deepseek": DeepSeekModel,
        }[body.model]

        def worker():
            try:
                model = model_cls()
                runner = Runner(
                    root, RUN_ROOT, model,
                    transport=body.transport, policy=body.policy,
                    target_rate=body.target_rate, repair_requested=body.repair,
                    request=body.request, approve=gate,
                    max_steps=body.max_steps, max_seconds=body.max_seconds,
                    max_tokens=body.max_tokens, memory=memory_store.load(),
                    target_rate_source="web" if body.target_rate else None,
                )
                # Live state object for polling while this thread blocks on approval.
                session.state = runner.state
                runner.state["run_dir"] = str(runner.run_dir)
                session.run_dir = str(runner.run_dir)
                # Own event loop in a worker thread so ApprovalGate.wait does not
                # freeze FastAPI (poll + approve endpoints must stay responsive).
                state = asyncio.run(runner.run())
                session.state = state
                session.status = state.get("status", "completed")
                if state.get("status") == "completed":
                    memory_store.remember_from_run(state)
            except Exception as error:  # noqa: BLE001 — surface to UI
                session.status = "error"
                session.error = f"{type(error).__name__}: {error}"
            finally:
                gate.close()

        # Dedicated thread (not request-scoped asyncio tasks) so sync TestClient
        # and multi-request polling both see a durable run.
        thread = threading.Thread(target=worker, name=f"audioqa-run-{run_id}", daemon=True)
        session.task = thread
        thread.start()
        return {"run_id": run_id, "status": session.status}

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: str):
        session = SESSIONS.get(run_id)
        if not session:
            raise HTTPException(404, "Unknown run")
        state = session.state or {}
        history = state.get("history", [])
        flow = derive_flow(history, session.gate.pending is not None, state.get("status"))
        report = None
        run_dir = state.get("run_dir")
        if run_dir:
            report_path = Path(run_dir) / "report.json"
            if report_path.is_file():
                report = json.loads(report_path.read_text(encoding="utf-8"))
        return {
            "run_id": run_id,
            "status": session.status,
            "error": session.error,
            "created_at": session.created_at,
            "pending_approval": session.gate.pending,
            "flow": flow,
            "state": {
                "status": state.get("status"),
                "steps": state.get("steps"),
                "files": state.get("files"),
                "model": state.get("model"),
                "simulated": state.get("simulated"),
                "policy": state.get("policy"),
                "transport": state.get("transport"),
                "repair_requested": state.get("repair_requested"),
                "target_rate": state.get("target_rate"),
                "target_rate_source": state.get("target_rate_source"),
                "remembered_target_rate": state.get("remembered_target_rate"),
                "input_source": session.source,
                "elapsed_s": state.get("elapsed_s"),
                "input_tokens": state.get("input_tokens"),
                "output_tokens": state.get("output_tokens"),
                "api_cost_usd": state.get("api_cost_usd"),
                "history": history,
                "approvals": state.get("approvals", []),
                "report": state.get("report"),
                "run_dir": run_dir,
            },
            "report": report,
            "trace": read_trace(run_dir),
        }

    def _run_preview_file(run_id: str, filename: str) -> Path:
        session = SESSIONS.get(run_id)
        if not session:
            raise HTTPException(404, "Unknown run")
        state = session.state or {}
        run_dir = Path(state.get("run_dir") or "")
        if not run_dir.is_dir():
            # Runner sets run_dir on the live state after construction.
            run_dir = Path(getattr(session, "run_dir", "") or "")
        name = Path(filename).name
        candidates = [
            run_dir / "previews" / name,
            run_dir / "repaired" / name,
        ]
        for path in candidates:
            if path.is_file() and path.resolve().is_relative_to(run_dir.resolve()):
                return path
        raise HTTPException(404, "Preview audio not found")

    def _preview_as_wav(path: Path) -> tuple[Path, Path]:
        import tempfile
        folder = Path(tempfile.mkdtemp(prefix="audioqa-preview-"))
        dest = folder / "preview.wav"
        dest.write_bytes(path.read_bytes())
        return folder, dest

    @app.get("/api/runs/{run_id}/preview-audio/{filename}")
    def preview_audio(run_id: str, filename: str):
        path = _run_preview_file(run_id, filename)
        return FileResponse(path, media_type="audio/wav", filename=Path(filename).name)

    @app.get("/api/runs/{run_id}/preview/{kind}/{filename}")
    def run_preview(run_id: str, kind: str, filename: str):
        if kind not in ("waveform", "spectrum"):
            raise HTTPException(400, "Unknown preview kind")
        path = _run_preview_file(run_id, filename)
        folder, wav = _preview_as_wav(path)
        try:
            if kind == "waveform":
                return waveform_preview(folder, wav.name)
            return spectrum_preview(folder, wav.name, full_band=True)
        except (ValueError, FileNotFoundError, OSError) as error:
            raise HTTPException(400, str(error)) from error
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    @app.get("/api/runs/{run_id}/repaired-audio/{filename}")
    def repaired_audio(run_id: str, filename: str):
        session = SESSIONS.get(run_id)
        if not session:
            raise HTTPException(404, "Unknown run")
        run_dir = Path((session.state or {}).get("run_dir") or "")
        name = Path(filename).name
        path = (run_dir / "repaired" / name).resolve()
        if not path.is_file() or not path.is_relative_to(run_dir.resolve()):
            raise HTTPException(404, "Repaired audio not found")
        return FileResponse(path, media_type="audio/wav", filename=name)

    @app.post("/api/edits")
    async def start_edit(body: EditRequest):
        if body.operation not in ("gain", "normalize", "trim_silence", "declip", "notch", "resample"):
            raise HTTPException(400, "Unsupported edit")
        root = resolve_source(body.source)
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:8]
        gate = ApprovalGate()
        session = RunSession(run_id, gate)
        session.input_dir = root
        session.source = body.source
        session.status = "running"
        SESSIONS[run_id] = session

        def worker():
            try:
                runner = Runner(
                    root, RUN_ROOT, DemoModel(),
                    transport="direct", policy="agent",
                    target_rate=body.target_rate, repair_requested=True,
                    request=f"Apply {body.operation}", approve=gate,
                    memory=memory_store.load(),
                    target_rate_source="web" if body.target_rate else None,
                )
                session.state = runner.state
                runner.state["run_dir"] = str(runner.run_dir)
                session.run_dir = str(runner.run_dir)
                from audioqa.audio import inspect as inspect_audio
                measured = inspect_audio(root, body.file, runner.state.get("target_rate"))
                runner.state["history"].append({
                    "action": "inspect_audio",
                    "arguments": {"file": body.file},
                    "result": measured,
                })
                result = runner.repair({"file": body.file, "operation": body.operation, "value": body.value})
                runner.state["history"].append({
                    "action": "propose_repair",
                    "arguments": {"file": body.file, "operation": body.operation, "value": body.value},
                    "result": result,
                })
                runner.state["status"] = "completed"
                runner.state["elapsed_s"] = 0.0
                runner.state["run_dir"] = str(runner.run_dir)
                runner.state["report"] = {
                    "findings": [],
                    "summary": "Explicit edit proposal; approval required before write.",
                }
                runner.checkpoint()
                runner.write_report()
                session.state = runner.state
                session.status = "completed"
                if result.get("written"):
                    memory_store.remember_from_run(runner.state)
            except Exception as error:  # noqa: BLE001
                session.status = "error"
                session.error = f"{type(error).__name__}: {error}"
            finally:
                gate.close()

        thread = threading.Thread(target=worker, name=f"audioqa-edit-{run_id}", daemon=True)
        session.task = thread
        thread.start()
        return {"run_id": run_id, "status": session.status}

    @app.post("/api/runs/{run_id}/approval")
    def post_approval(run_id: str, body: ApprovalRequest):
        session = SESSIONS.get(run_id)
        if not session:
            raise HTTPException(404, "Unknown run")
        if not session.gate.respond(body.approved):
            raise HTTPException(409, "No pending repair approval")
        return {"ok": True, "approved": body.approved}

    return app


def resolve_source(source: str) -> Path:
    ensure_demo_library()
    source = source.strip().replace("\\", "/")
    if (LIBRARY_ROOT / source).is_dir():
        return (LIBRARY_ROOT / source).resolve()
    upload = UPLOAD_ROOT / source
    if upload.is_dir():
        return upload.resolve()
    candidate = (APP_ROOT / source).resolve()
    if candidate.is_dir() and candidate.is_relative_to(APP_ROOT.resolve()):
        return candidate
    raise HTTPException(404, f"Audio source not found: {source}")


def ensure_demo_library():
    import sys
    evaluation = APP_ROOT / "evaluation"
    if str(evaluation) not in sys.path:
        sys.path.insert(0, str(evaluation))
    from fixtures import make_fixture
    for fixture, kind in (
        ("clean", "clean"),
        ("quiet", "quiet"),
        ("hum50", "hum50"),
        ("clipped", "clipped"),
        ("rate48000", "rate48000"),
        ("hum_loud", "hum_loud"),
        ("clipped_heavy", "clipped_heavy"),
        ("silence_edges", "silence_edges"),
    ):
        folder = LIBRARY_ROOT / fixture
        if not (folder / "input.wav").exists():
            make_fixture(kind, folder)


def derive_flow(history: list[dict], pending_approval: bool, status: str | None) -> list[dict]:
    done_flags = {
        "inspect": any(h.get("action") == "inspect_audio" for h in history),
        "spectrum": any(h.get("action") == "analyze_spectrum" for h in history),
        "propose_repair": any(h.get("action") == "propose_repair" for h in history),
        "approval": pending_approval or any(
            h.get("action") == "propose_repair" and "result" in h for h in history
        ),
        "finish": status == "completed",
    }
    active = None
    terminal = status in ("completed", "error", "model_error", "limit_reached", "interrupted")
    if pending_approval:
        active = "approval"
    elif not terminal:
        for name in FLOW_STEPS:
            if not done_flags[name]:
                active = name
                break
    steps = []
    for name in FLOW_STEPS:
        if name == active:
            state = "active"
        elif done_flags[name]:
            state = "done"
        else:
            state = "pending"
        steps.append({"id": name, "state": state})
    return steps


def read_trace(run_dir: str | None, limit: int = 200) -> list[dict]:
    if not run_dir:
        return []
    path = Path(run_dir) / "trace.jsonl"
    if not path.is_file():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()[-limit:]
    events = []
    for line in lines:
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return events


app = create_app()


def main():
    import uvicorn
    load_dotenv(APP_ROOT / ".env")
    host = os.getenv("AUDIOQA_WEB_HOST", "127.0.0.1")
    port = int(os.getenv("AUDIOQA_WEB_PORT", "8765"))
    uvicorn.run("audioqa.web:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
