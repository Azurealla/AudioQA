import asyncio
import json
import os
from pathlib import Path
import sys

import numpy as np
import pytest
import soundfile as sf

from audioqa.audio import inspect, resolve_audio, sha256, spectrum, transform
from audioqa.engine import Runner
from audioqa.model import (
    DemoModel,
    DeepSeekModel,
    LMStudioModel,
    action_schema,
    local_url,
    remote_api_url,
)
from audioqa.transport import connect

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evaluation"))
from fixtures import make_fixture


@pytest.mark.parametrize("fixture,expected", [("clean", []), ("silence", ["silence"]),
    ("quiet", ["low_level"]), ("clipped", ["clipping"])])
def test_known_measurements(tmp_path, fixture, expected):
    file = make_fixture(fixture, tmp_path)
    assert inspect(tmp_path, file.name)["flags"] == expected


def test_stereo_antiphase_hum_does_not_cancel(tmp_path):
    rate = 16000
    t = np.arange(rate*2)/rate
    x = 0.2*np.sin(2*np.pi*50*t)
    sf.write(tmp_path / "input.wav", np.column_stack([x, -x]), rate)
    assert spectrum(tmp_path, "input.wav")["hum_candidates_hz"] == [50]


def test_escape_and_unsafe_gain_rejected(tmp_path):
    make_fixture("clean", tmp_path)
    with pytest.raises(ValueError):
        resolve_audio(tmp_path, "../outside.wav")
    with pytest.raises(ValueError):
        transform(tmp_path, "input.wav", "gain", 100)


def test_denied_approval_never_writes(tmp_path):
    file = make_fixture("hum50", tmp_path / "input")
    before = sha256(file)
    state = asyncio.run(Runner(file.parent, tmp_path / "runs", DemoModel(), transport="direct",
        repair_requested=True, approve=lambda proposal: False).run())
    assert state["status"] == "completed"
    assert state["approvals"] and not state["approvals"][0]["approved"]
    assert not list(Path(state["run_dir"]).rglob("*.wav"))
    assert sha256(file) == before


def test_approved_notch_reduces_hum_and_preserves_source(tmp_path):
    file = make_fixture("hum50", tmp_path / "input")
    before = sha256(file)
    original = spectrum(file.parent, file.name)["band_power_fractions"]["50"]
    state = asyncio.run(Runner(file.parent, tmp_path / "runs", DemoModel(), transport="direct",
        repair_requested=True, approve=lambda proposal: True).run())
    repairs = [x["result"] for x in state["history"] if x.get("result", {}).get("written")]
    assert len(repairs) == 1
    assert repairs[0]["spectrum_after"]["band_power_fractions"]["50"] < original*0.5
    assert sha256(file) == before


class MaliciousModel(DemoModel):
    def decide(self, context):
        return {"action": "delete_all", "arguments": {"file": "../outside.wav"}}, {"input_tokens": 0, "output_tokens": 0}


def test_invalid_actions_stop_at_limit_and_are_traced(tmp_path):
    file = make_fixture("clean", tmp_path / "input")
    state = asyncio.run(Runner(file.parent, tmp_path / "runs", MaliciousModel(),
        transport="direct", max_steps=2).run())
    assert state["status"] == "limit_reached"
    assert len(state["history"]) == 2
    assert "validation_error" in (Path(state["run_dir"]) / "trace.jsonl").read_text()
    assert not list(Path(state["run_dir"]).rglob("*.wav"))


def test_model_cannot_authorize_itself_in_report_only_mode(tmp_path):
    class UnauthorizedModel(DemoModel):
        def decide(self, context):
            if not context["history"]:
                return self._answer("inspect_audio", {"file": "input.wav"})
            return self._answer("propose_repair", {"file": "input.wav", "operation": "gain", "value": 6})
    file = make_fixture("quiet", tmp_path / "input")
    state = asyncio.run(Runner(file.parent, tmp_path / "runs", UnauthorizedModel(), transport="direct",
        repair_requested=False, approve=lambda proposal: True, max_steps=3).run())
    assert not state["approvals"]
    assert not list(Path(state["run_dir"]).rglob("*.wav"))
    assert any("report-only" in x.get("error", "") for x in state["history"])


def test_local_model_endpoint_boundary():
    assert local_url("http://localhost:1234/v1") == "http://localhost:1234/v1"
    with pytest.raises(ValueError):
        local_url("https://example.org/v1")


def test_remote_api_url_allows_https_deepseek():
    assert remote_api_url("https://api.deepseek.com") == "https://api.deepseek.com"
    with pytest.raises(ValueError):
        remote_api_url("http://api.deepseek.com")
    with pytest.raises(ValueError):
        remote_api_url("https://user:pass@api.deepseek.com")


def test_lmstudio_response_and_usage(monkeypatch):
    monkeypatch.setenv("AUDIOQA_MODEL", "test-llama")
    def fake(url, payload, timeout):
        assert url.endswith("/v1/chat/completions")
        assert payload["response_format"]["type"] == "json_schema"
        return {"model": "test-llama", "choices": [{"message": {"content": json.dumps({"action": "inspect_audio", "arguments": {"file": "input.wav"}})}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 90, "completion_tokens": 12}}
    monkeypatch.setattr("audioqa.model.post_local", fake)
    action, usage = LMStudioModel().decide({"files": ["input.wav"]})
    assert action["action"] == "inspect_audio"
    assert usage["input_tokens"] == 90 and usage["output_tokens"] == 12


def test_resolve_deepseek_model_ignores_local_audioqa_model(monkeypatch):
    from audioqa.model import resolve_deepseek_model

    monkeypatch.delenv("DEEPSEEK_MODEL", raising=False)
    monkeypatch.setenv("AUDIOQA_MODEL", "meta-llama-3.1-8b-instruct")
    assert resolve_deepseek_model() == "deepseek-flash"
    monkeypatch.setenv("DEEPSEEK_MODEL", "deepseek-v4-pro")
    assert resolve_deepseek_model() == "deepseek-v4-pro"
    monkeypatch.delenv("DEEPSEEK_MODEL", raising=False)
    monkeypatch.setenv("AUDIOQA_MODEL", "deepseek-flash")
    assert resolve_deepseek_model() == "deepseek-flash"


def test_deepseek_mocked_http_json_schema_then_cost(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-not-real")
    monkeypatch.delenv("DEEPSEEK_MODEL", raising=False)
    monkeypatch.setenv("AUDIOQA_MODEL", "meta-llama-3.1-8b-instruct")
    monkeypatch.setenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    monkeypatch.setenv("DEEPSEEK_INPUT_USD_PER_MTOK", "1.0")
    monkeypatch.setenv("DEEPSEEK_OUTPUT_USD_PER_MTOK", "2.0")

    def fake(url, payload, timeout, *, headers=None):
        assert url == "https://api.deepseek.com/chat/completions"
        assert headers and headers.get("Authorization") == "Bearer sk-test-not-real"
        assert payload["model"] == "deepseek-flash"
        assert payload.get("thinking") == {"type": "disabled"}
        assert payload["response_format"]["type"] == "json_schema"
        return {
            "model": "deepseek-flash",
            "choices": [{
                "message": {"content": json.dumps({"action": "inspect_audio", "arguments": {"file": "input.wav"}})},
                "finish_reason": "stop",
            }],
            "usage": {"prompt_tokens": 1000, "completion_tokens": 500},
        }

    monkeypatch.setattr("audioqa.model.post_json", fake)
    action, usage = DeepSeekModel().decide({"files": ["input.wav"], "history": [], "repair_requested": False})
    assert action["action"] == "inspect_audio"
    assert usage["provider"] == "deepseek" and usage["remote"] is True
    assert usage["response_format"] == "json_schema"
    assert usage["input_tokens"] == 1000 and usage["output_tokens"] == 500
    # (1000*1 + 500*2) / 1e6 = 0.002
    assert usage["api_cost_usd"] == 0.002


def test_deepseek_falls_back_to_json_object(monkeypatch):
    import io
    import urllib.error

    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-not-real")
    monkeypatch.setenv("DEEPSEEK_MODEL", "deepseek-flash")
    attempts = []

    def fake(url, payload, timeout, *, headers=None):
        fmt = (payload.get("response_format") or {}).get("type")
        attempts.append(fmt)
        assert payload["model"] == "deepseek-flash"
        if fmt == "json_schema":
            raise urllib.error.HTTPError(
                url, 400, "Bad Request", hdrs=None, fp=io.BytesIO(b'{"error":"unsupported json_schema"}')
            )
        assert fmt == "json_object"
        return {
            "model": "deepseek-flash",
            "choices": [{
                "message": {"content": json.dumps({"action": "finish", "arguments": {"findings": [], "summary": "ok"}})},
                "finish_reason": "stop",
            }],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5},
        }

    monkeypatch.setattr("audioqa.model.post_json", fake)
    action, usage = DeepSeekModel().decide({
        "files": ["input.wav"], "history": [], "repair_requested": False, "policy": "baseline",
    })
    assert attempts == ["json_schema", "json_object"]
    assert action["action"] == "finish"
    assert usage["response_format"] == "json_object"


@pytest.mark.skipif(not os.getenv("DEEPSEEK_API_KEY"), reason="No DEEPSEEK_API_KEY; skip live call")
def test_deepseek_live_optional_smoke():
    """Live smoke only when a real key is present; never fails CI without secrets."""
    action, usage = DeepSeekModel().decide({
        "files": ["input.wav"], "request": "Check", "history": [],
        "repair_requested": False, "target_rate": None,
    })
    assert "action" in action
    assert usage.get("provider") == "deepseek"


def test_real_mcp_roundtrip(tmp_path):
    make_fixture("hum50", tmp_path)
    async def execute():
        async with connect(tmp_path, "mcp") as tools:
            metadata = await tools.call("inspect_audio", {"file": "input.wav"})
            spectral = await tools.call("analyze_spectrum", {"file": "input.wav"})
            assert metadata["sample_rate"] == 16000
            assert spectral["hum_candidates_hz"] == [50]
            with pytest.raises(RuntimeError):
                await tools.call("inspect_audio", {"file": "../escape.wav"})
    asyncio.run(execute())


def test_baseline_report_schema_forbids_another_measurement():
    schema = action_schema(report_only=True)
    assert schema["properties"]["action"]["enum"] == ["finish"]
    assert set(schema["properties"]["arguments"]["required"]) == {"findings", "summary"}
    branches = action_schema()["anyOf"]
    repair = next(x for x in branches if x["properties"]["action"]["enum"] == ["propose_repair"])
    assert set(repair["properties"]["arguments"]["required"]) == {"file", "operation", "value"}


def test_state_schema_removes_completed_tools_and_report_only_repairs():
    context = {"files": ["input.wav"], "repair_requested": False, "history": [
        {"action": "inspect_audio", "arguments": {"file": "input.wav"}, "result": {"flags": ["low_level"]}},
        {"action": "analyze_spectrum", "arguments": {"file": "input.wav"}, "result": {"hum_candidates_hz": []}}]}
    assert action_schema(context=context)["properties"]["action"]["enum"] == ["finish"]
    context["repair_requested"] = True
    branches = action_schema(context=context)["anyOf"]
    actions = [x["properties"]["action"]["enum"][0] for x in branches]
    assert "propose_repair" in actions and actions[-1] == "finish"


def test_host_binds_omitted_target_rate(tmp_path):
    class OmitTargetModel(DemoModel):
        def decide(self, context):
            history = context["history"]
            if not any(x["action"] == "inspect_audio" for x in history):
                return self._answer("inspect_audio", {"file": "input.wav"})  # omit target_rate
            return super().decide(context)

    file = make_fixture("rate48000", tmp_path / "input")
    state = asyncio.run(Runner(
        file.parent, tmp_path / "runs", OmitTargetModel(), transport="direct",
        target_rate=16000, repair_requested=True, approve=lambda proposal: True,
        target_rate_source="cli").run())
    inspects = [x for x in state["history"] if x["action"] == "inspect_audio" and "result" in x]
    assert inspects and inspects[0]["arguments"]["target_rate"] == 16000
    assert "sample_rate" in inspects[0]["result"]["flags"]
    assert any(x.get("result", {}).get("written") for x in state["history"])


def test_evidence_reconcile_strips_unsupported_low_level(tmp_path):
    class InflateModel(DemoModel):
        def decide(self, context):
            history = context["history"]
            if not any(x["action"] == "inspect_audio" and "result" in x for x in history):
                return self._answer("inspect_audio", {"file": "input.wav"})
            if not any(x["action"] == "analyze_spectrum" for x in history):
                return self._answer("analyze_spectrum", {"file": "input.wav"})
            return self._answer("finish", {
                "findings": [{"file": "input.wav", "issues": ["low_level"],
                              "explanation": "RMS looks quiet to me"}],
                "summary": "Invented low_level without flags",
            })

    file = make_fixture("clean", tmp_path / "input")
    state = asyncio.run(Runner(file.parent, tmp_path / "runs", InflateModel(), transport="direct").run())
    assert state["status"] == "completed"
    assert state["report"]["findings"][0]["issues"] == []
    assert any(x["action"] == "evidence_reconcile" for x in state["history"])


def test_resume_skips_completed_inspect(tmp_path):
    file = make_fixture("clean", tmp_path / "input")
    first = asyncio.run(Runner(
        file.parent, tmp_path / "runs", DemoModel(), transport="direct",
        interrupt_after=1).run())
    assert first["status"] == "interrupted"
    assert sum(1 for x in first["history"] if x["action"] == "inspect_audio" and "result" in x) == 1
    resumed = asyncio.run(Runner.from_saved(
        Path(first["run_dir"]), DemoModel(), approve=lambda proposal: False).run())
    assert resumed["status"] == "completed"
    assert resumed["resumed"] is True
    assert sum(1 for x in resumed["history"] if x["action"] == "inspect_audio" and "result" in x) == 1


def test_post_write_interrupt_resume_completes_one_repair(tmp_path):
    """WAV written + approval persisted, then crash before completion checkpoint."""
    file = make_fixture("quiet", tmp_path / "input")
    before = sha256(file)
    first = asyncio.run(Runner(
        file.parent, tmp_path / "runs", DemoModel(), transport="direct",
        repair_requested=True, approve=lambda proposal: True,
        interrupt_after_write=True).run())
    assert first["status"] == "interrupted"
    assert first["approvals"] and first["approvals"][0]["approved"] is True
    outputs = list((Path(first["run_dir"]) / "repaired").glob("*.wav"))
    assert len(outputs) == 1
    assert any(op.get("status") == "written_pending_complete" for op in first.get("recoverable_ops", []))
    assert not any(x.get("result", {}).get("written") for x in first["history"])

    resumed = asyncio.run(Runner.from_saved(
        Path(first["run_dir"]), DemoModel(), approve=lambda proposal: True).run())
    assert resumed["status"] == "completed"
    assert resumed["resumed"] is True
    written = [x for x in resumed["history"] if x.get("result", {}).get("written")]
    assert len(written) == 1
    assert written[0]["result"].get("recovered") is True
    assert len(list((Path(resumed["run_dir"]) / "repaired").glob("*.wav"))) == 1
    assert sha256(file) == before
    assert any(x["approved"] and x["output"] == written[0]["result"]["output"] for x in resumed["approvals"])


def test_deny_then_resume_still_writes_no_output(tmp_path):
    file = make_fixture("hum50", tmp_path / "input")
    before = sha256(file)
    first = asyncio.run(Runner(
        file.parent, tmp_path / "runs", DemoModel(), transport="direct",
        repair_requested=True, approve=lambda proposal: False,
        interrupt_after=2).run())
    assert first["status"] == "interrupted"
    resumed = asyncio.run(Runner.from_saved(
        Path(first["run_dir"]), DemoModel(), approve=lambda proposal: False).run())
    assert resumed["status"] == "completed"
    assert not list(Path(resumed["run_dir"]).rglob("repaired/*.wav"))
    assert sha256(file) == before
    assert resumed["approvals"] and all(not x["approved"] for x in resumed["approvals"])


def test_memory_roundtrip_and_clear(tmp_path, monkeypatch):
    from audioqa import memory as memory_store
    path = tmp_path / "memory.json"
    monkeypatch.setenv("AUDIOQA_MEMORY_PATH", str(path))
    saved = memory_store.save(16000, path)
    assert saved["preferred_target_rate"] == 16000
    assert memory_store.load(path)["preferred_target_rate"] == 16000
    memory_store.clear(path)
    assert memory_store.load(path)["preferred_target_rate"] is None


def test_schema_requires_target_rate_when_present():
    context = {"files": ["input.wav"], "target_rate": 16000, "repair_requested": False, "history": []}
    schema = action_schema(context=context)
    branch = schema if "properties" in schema else schema["anyOf"][0]
    assert "target_rate" in branch["properties"]["arguments"]["required"]


def test_waveform_and_spectrum_preview(tmp_path):
    from audioqa.audio import spectrum_preview, waveform_preview
    make_fixture("hum50", tmp_path)
    wave = waveform_preview(tmp_path, "input.wav", max_points=128)
    spec = spectrum_preview(tmp_path, "input.wav", max_points=64)
    assert len(wave["points"]) <= 128
    assert wave["duration_s"] > 0
    assert len(spec["freq_hz"]) == len(spec["power_db"])
    assert 50 in spec["hum_candidates_hz"]


def test_web_console_demo_run_with_approval(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from audioqa import web as webmod

    fixture_dir = tmp_path / "hum50"
    make_fixture("hum50", fixture_dir)
    monkeypatch.setattr(webmod, "LIBRARY_ROOT", tmp_path)
    monkeypatch.setattr(webmod, "UPLOAD_ROOT", tmp_path / "uploads")
    monkeypatch.setattr(webmod, "RUN_ROOT", tmp_path / "runs")
    webmod.UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
    webmod.RUN_ROOT.mkdir(parents=True, exist_ok=True)
    webmod.SESSIONS.clear()

    client = TestClient(webmod.create_app())
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["ok"] is True

    started = client.post("/api/runs", json={
        "source": "hum50",
        "model": "demo",
        "transport": "direct",
        "policy": "agent",
        "repair": True,
        "request": "Check hum and repair",
    })
    assert started.status_code == 200, started.text
    run_id = started.json()["run_id"]

    import time
    approved = False
    final = None
    for _ in range(300):
        status = client.get(f"/api/runs/{run_id}")
        assert status.status_code == 200
        body = status.json()
        if body.get("pending_approval") and not approved:
            decision = client.post(f"/api/runs/{run_id}/approval", json={"approved": True})
            assert decision.status_code == 200
            approved = True
        if body["status"] in ("completed", "error", "model_error", "limit_reached"):
            final = body
            break
        time.sleep(0.05)
    assert final is not None, "run did not finish in time"
    assert final["status"] == "completed", final.get("error")
    assert approved is True
    assert final["state"]["approvals"]
    assert final["state"]["approvals"][0]["approved"] is True
    assert final["state"]["approvals"][0].get("change_summary")


def test_memory_target_rate_reaches_inspect_and_proposal(tmp_path):
    """Saved 16 kHz preference must survive until inspection and appear on the proposal."""
    folder = tmp_path / "input"
    folder.mkdir()
    # Dedicated 48 kHz fixture for the memory regression.
    make_fixture("rate48000", folder)
    seen = []

    def approve(proposal):
        seen.append(dict(proposal))
        assert proposal.get("target_rate") == 16000
        assert "16000" in proposal.get("change_summary", "")
        return True

    state = asyncio.run(Runner(
        folder, tmp_path / "runs", DemoModel(), transport="direct",
        target_rate=None, repair_requested=True, approve=approve,
        memory={"preferred_target_rate": 16000},
        request="Resample this 48 kHz recording to the remembered target",
    ).run())
    assert state["target_rate"] == 16000
    assert state["target_rate_source"] == "memory"
    inspects = [x for x in state["history"] if x["action"] == "inspect_audio" and "result" in x]
    assert inspects and inspects[0]["arguments"].get("target_rate") == 16000
    assert "sample_rate" in inspects[0]["result"]["flags"]
    assert seen and seen[0]["operation"] == "resample" and seen[0]["value"] == 16000
    written = [x for x in state["history"] if x.get("result", {}).get("written")]
    assert written
    assert written[0]["result"]["after"]["sample_rate"] == 16000


def test_normalize_and_silence_trim_write_only_after_approval(tmp_path):
    quiet = make_fixture("quiet", tmp_path / "quiet")
    before = sha256(quiet)
    denied = asyncio.run(Runner(
        quiet.parent, tmp_path / "runs-deny", DemoModel(), transport="direct",
        repair_requested=True, approve=lambda proposal: False,
        request="Normalize volume to a target level",
    ).run())
    assert denied["approvals"]
    assert not list(Path(denied["run_dir"]).rglob("*.wav"))
    assert sha256(quiet) == before

    samples, rate = transform(quiet.parent, quiet.name, "normalize", 0.89)
    assert abs(float(np.max(np.abs(samples))) - 0.89) < 0.02

    edges = make_fixture("silence_edges", tmp_path / "edges")
    trimmed, _ = transform(edges.parent, edges.name, "trim_silence", 1)
    original, src_rate = sf.read(edges, always_2d=True)
    assert len(trimmed) < len(original)
    assert src_rate == 16000

    gained, _ = transform(quiet.parent, quiet.name, "gain", 6)
    assert float(np.sqrt(np.mean(gained ** 2))) > float(np.sqrt(np.mean(sf.read(quiet, always_2d=True)[0] ** 2)))


def test_declip_softens_clipped_peaks(tmp_path):
    file = make_fixture("clipped_heavy", tmp_path)
    before = inspect(tmp_path, file.name)
    assert "clipping" in before["flags"]
    softened, rate = transform(tmp_path, file.name, "declip", 1)
    assert rate == 16000
    assert float(np.mean(np.abs(softened) >= 0.999)) < before["clipped_fraction"]
    assert float(np.max(np.abs(softened))) <= 0.99


def test_web_memory_proposal_shows_target_rate(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from audioqa import web as webmod
    from audioqa import memory as memory_store

    fixture_dir = tmp_path / "rate48000"
    make_fixture("rate48000", fixture_dir)
    monkeypatch.setattr(webmod, "LIBRARY_ROOT", tmp_path)
    monkeypatch.setattr(webmod, "UPLOAD_ROOT", tmp_path / "uploads")
    monkeypatch.setattr(webmod, "RUN_ROOT", tmp_path / "runs")
    webmod.UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
    webmod.RUN_ROOT.mkdir(parents=True, exist_ok=True)
    webmod.SESSIONS.clear()
    mem_path = tmp_path / "memory.json"
    monkeypatch.setenv("AUDIOQA_MEMORY_PATH", str(mem_path))
    memory_store.save(16000, mem_path)

    client = TestClient(webmod.create_app())
    started = client.post("/api/runs", json={
        "source": "rate48000",
        "model": "demo",
        "transport": "direct",
        "policy": "agent",
        "repair": True,
        "target_rate": None,
        "request": "Resample to the remembered target rate",
    })
    assert started.status_code == 200, started.text
    run_id = started.json()["run_id"]

    import time
    pending = None
    final = None
    approved = False
    for _ in range(400):
        body = client.get(f"/api/runs/{run_id}").json()
        if body.get("pending_approval") and not approved:
            pending = body["pending_approval"]
            assert pending["target_rate"] == 16000
            assert pending["change_summary"]
            assert body["state"]["target_rate"] == 16000
            preview = client.get(f"/api/runs/{run_id}/preview-audio/{pending['preview_name']}")
            assert preview.status_code == 200
            wave = client.get(f"/api/runs/{run_id}/preview/waveform/{pending['preview_name']}")
            assert wave.status_code == 200
            assert client.post(f"/api/runs/{run_id}/approval", json={"approved": True}).status_code == 200
            approved = True
        if body["status"] in ("completed", "error", "model_error", "limit_reached"):
            final = body
            break
        time.sleep(0.05)
    assert pending is not None
    assert final is not None and final["status"] == "completed", final
    assert approved
    written = [x for x in final["state"]["history"] if x.get("result", {}).get("written")]
    assert written and written[0]["result"]["after"]["sample_rate"] == 16000


def test_web_edit_normalize_requires_approval(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from audioqa import web as webmod

    fixture_dir = tmp_path / "quiet"
    make_fixture("quiet", fixture_dir)
    monkeypatch.setattr(webmod, "LIBRARY_ROOT", tmp_path)
    monkeypatch.setattr(webmod, "UPLOAD_ROOT", tmp_path / "uploads")
    monkeypatch.setattr(webmod, "RUN_ROOT", tmp_path / "runs")
    webmod.UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
    webmod.RUN_ROOT.mkdir(parents=True, exist_ok=True)
    webmod.SESSIONS.clear()
    client = TestClient(webmod.create_app())
    started = client.post("/api/edits", json={
        "source": "quiet", "file": "input.wav", "operation": "normalize", "value": 0.89,
    })
    assert started.status_code == 200, started.text
    run_id = started.json()["run_id"]
    import time
    saw = False
    for _ in range(200):
        body = client.get(f"/api/runs/{run_id}").json()
        if body.get("pending_approval"):
            assert body["pending_approval"]["operation"] == "normalize"
            assert "Normalize" in body["pending_approval"]["change_summary"]
            client.post(f"/api/runs/{run_id}/approval", json={"approved": False})
            saw = True
        if body["status"] in ("completed", "error"):
            break
        time.sleep(0.05)
    assert saw
    run_dir = Path(client.get(f"/api/runs/{run_id}").json()["state"]["run_dir"])
    assert not list(run_dir.rglob("repaired/*.wav"))
