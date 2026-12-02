(() => {
  const state = {
    source: null,
    files: [],
    selectedFile: null,
    runId: null,
    pollTimer: null,
    wavesurfer: null,
    lastApprovalKey: null,
  };

  const $ = (id) => document.getElementById(id);

  async function api(path, options) {
    const res = await fetch(path, options);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.detail || data.message || res.statusText);
    }
    return data;
  }

  function setLog(obj) {
    $("logView").textContent = typeof obj === "string" ? obj : JSON.stringify(obj, null, 2);
  }

  function setFlow(steps) {
    const byId = Object.fromEntries((steps || []).map((s) => [s.id, s.state]));
    document.querySelectorAll(".flow-step").forEach((el) => {
      el.classList.remove("active", "done");
      const st = byId[el.dataset.step] || "pending";
      if (st === "active") el.classList.add("active");
      if (st === "done") el.classList.add("done");
    });
  }

  function renderFiles() {
    const list = $("fileList");
    list.innerHTML = "";
    state.files.forEach((name) => {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "file-chip" + (name === state.selectedFile ? " active" : "");
      chip.textContent = name;
      chip.onclick = () => {
        state.selectedFile = name;
        renderFiles();
        loadPreview();
      };
      list.appendChild(chip);
    });
  }

  function drawSpectrum(series) {
    const canvas = $("spectrum");
    const ctx = canvas.getContext("2d");
    const dpr = window.devicePixelRatio || 1;
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    canvas.width = Math.floor(width * dpr);
    canvas.height = Math.floor(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, width, height);

    const freq = series.freq_hz || [];
    const power = series.power_db || [];
    if (!freq.length) return;

    const minP = Math.min(...power);
    const maxP = Math.max(...power);
    const span = Math.max(maxP - minP, 1);

    ctx.strokeStyle = "rgba(20,32,51,0.08)";
    ctx.lineWidth = 1;
    for (let i = 1; i < 4; i++) {
      const y = (height * i) / 4;
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(width, y);
      ctx.stroke();
    }

    const grad = ctx.createLinearGradient(0, 0, 0, height);
    grad.addColorStop(0, "rgba(20,184,166,0.85)");
    grad.addColorStop(1, "rgba(15,118,110,0.25)");
    ctx.beginPath();
    freq.forEach((f, i) => {
      const x = (i / Math.max(freq.length - 1, 1)) * width;
      const y = height - ((power[i] - minP) / span) * (height - 12) - 6;
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.strokeStyle = "#0f766e";
    ctx.lineWidth = 2;
    ctx.stroke();
    ctx.lineTo(width, height);
    ctx.lineTo(0, height);
    ctx.closePath();
    ctx.fillStyle = grad;
    ctx.fill();

    (series.hum_candidates_hz || []).forEach((hz) => {
      const idx = freq.findIndex((f) => Math.abs(f - hz) < 1.5);
      if (idx < 0) return;
      const x = (idx / Math.max(freq.length - 1, 1)) * width;
      ctx.strokeStyle = "rgba(194,122,18,0.85)";
      ctx.setLineDash([4, 4]);
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, height);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = "#c27a12";
      ctx.font = "12px IBM Plex Mono, monospace";
      ctx.fillText(`${hz} Hz`, x + 4, 14);
    });
  }

  function drawWaveFallback(points) {
    const canvas = $("waveFallback");
    canvas.hidden = false;
    $("waveform").hidden = true;
    const ctx = canvas.getContext("2d");
    const dpr = window.devicePixelRatio || 1;
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    canvas.width = Math.floor(width * dpr);
    canvas.height = Math.floor(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, width, height);
    ctx.strokeStyle = "#0f766e";
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    points.forEach((v, i) => {
      const x = (i / Math.max(points.length - 1, 1)) * width;
      const y = height / 2 - v * (height * 0.42);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.stroke();
  }

  async function loadPreview() {
    if (!state.source || !state.selectedFile) return;
    const file = state.selectedFile;
    $("waveHint").textContent = file;
    try {
      const [wave, spec] = await Promise.all([
        api(`/api/preview/waveform/${encodeURIComponent(state.source)}/${encodeURIComponent(file)}`),
        api(`/api/preview/spectrum/${encodeURIComponent(state.source)}/${encodeURIComponent(file)}`),
      ]);
      $("waveHint").textContent = `${wave.sample_rate} Hz · ${wave.duration_s.toFixed(2)} s · peak ${wave.peak.toFixed(3)}`;
      const hum = (spec.hum_candidates_hz || []).join(", ") || "none";
      $("specHint").textContent = `hum candidates: ${hum}`;
      drawSpectrum(spec);

      const audioUrl = `/api/audio-file/${encodeURIComponent(state.source)}/${encodeURIComponent(file)}`;
      $("player").src = audioUrl;

      if (window.WaveSurfer) {
        $("waveFallback").hidden = true;
        $("waveform").hidden = false;
        if (state.wavesurfer) state.wavesurfer.destroy();
        state.wavesurfer = WaveSurfer.create({
          container: "#waveform",
          waveColor: "#99f6e4",
          progressColor: "#0f766e",
          cursorColor: "#c27a12",
          height: 150,
          normalize: true,
          url: audioUrl,
        });
      } else {
        drawWaveFallback(wave.points || []);
      }
    } catch (err) {
      setLog(`Preview failed: ${err.message}`);
    }
  }

  async function loadLibrary() {
    const data = await api("/api/library");
    const select = $("librarySelect");
    select.innerHTML = "";
    data.items.forEach((item) => {
      const opt = document.createElement("option");
      opt.value = item.id;
      opt.textContent = `${item.id} (${item.files.join(", ")})`;
      select.appendChild(opt);
    });
    if (data.items.length) {
      state.source = data.items[0].id;
      state.files = data.items[0].files;
      state.selectedFile = state.files[0];
      select.value = state.source;
      renderFiles();
      await loadPreview();
    }
  }

  async function loadHealth() {
    const health = await api("/api/health");
    $("pkgVersion").textContent = health.version;
    $("deepseekReady").textContent = health.providers.deepseek ? "key present" : "no key";
    if (!health.providers.deepseek) {
      const opt = [...$("modelSelect").options].find((o) => o.value === "deepseek");
      if (opt) opt.textContent = "deepseek (set DEEPSEEK_API_KEY)";
    }
  }

  async function onLibraryChange() {
    const id = $("librarySelect").value;
    const data = await api("/api/library");
    const item = data.items.find((x) => x.id === id);
    if (!item) return;
    state.source = item.id;
    state.files = item.files;
    state.selectedFile = item.files[0];
    renderFiles();
    await loadPreview();
  }

  async function onUpload(ev) {
    const files = [...ev.target.files];
    if (!files.length) return;
    const body = new FormData();
    files.forEach((f) => body.append("files", f));
    const data = await api("/api/upload", { method: "POST", body });
    state.source = data.upload_id;
    state.files = data.files;
    state.selectedFile = data.files[0];
    renderFiles();
    await loadPreview();
    setLog({ uploaded: data });
  }

  async function startRun() {
    if (!state.source) {
      setLog("Select a library fixture or upload WAVs first.");
      return;
    }
    $("runBtn").disabled = true;
    $("approvalBox").classList.remove("show");
    state.lastApprovalKey = null;
    setFlow([]);
    try {
      const target = $("targetRate").value;
      const payload = {
        source: state.source,
        model: $("modelSelect").value,
        transport: $("transportSelect").value,
        policy: $("policySelect").value,
        repair: $("repairToggle").checked,
        target_rate: target ? Number(target) : null,
        request: $("requestText").value,
      };
      const data = await api("/api/runs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      state.runId = data.run_id;
      $("runIdLabel").textContent = data.run_id;
      $("statusBadge").textContent = data.status;
      $("statusBadge").className = `badge ${data.status}`;
      if (state.pollTimer) clearInterval(state.pollTimer);
      state.pollTimer = setInterval(pollRun, 700);
      await pollRun();
    } catch (err) {
      setLog(`Run failed to start: ${err.message}`);
      $("runBtn").disabled = false;
    }
  }

  async function pollRun() {
    if (!state.runId) return;
    try {
      const data = await api(`/api/runs/${state.runId}`);
      const st = data.state || {};
      $("statusBadge").textContent = data.status || st.status || "…";
      $("statusBadge").className = `badge ${data.status || "queued"}`;
      $("mElapsed").textContent = st.elapsed_s != null ? `${Number(st.elapsed_s).toFixed(2)} s` : "…";
      $("mTokens").textContent = `${st.input_tokens ?? 0} / ${st.output_tokens ?? 0}`;
      $("mCost").textContent = st.api_cost_usd != null ? Number(st.api_cost_usd).toFixed(5) : "0";
      $("mSteps").textContent = st.steps ?? "—";
      setFlow(data.flow);

      if (data.pending_approval) {
        const key = JSON.stringify(data.pending_approval);
        if (key !== state.lastApprovalKey) {
          state.lastApprovalKey = key;
          $("approvalJson").textContent = JSON.stringify(data.pending_approval, null, 2);
          $("approvalBox").classList.add("show");
        }
      } else {
        $("approvalBox").classList.remove("show");
      }

      const view = {
        status: data.status,
        error: data.error,
        report: data.report || st.report,
        history: st.history,
        approvals: st.approvals,
        trace_tail: (data.trace || []).slice(-12),
        run_dir: st.run_dir,
      };
      setLog(view);

      const terminal = ["completed", "error", "model_error", "limit_reached", "interrupted"].includes(data.status);
      if (terminal) {
        clearInterval(state.pollTimer);
        state.pollTimer = null;
        $("runBtn").disabled = false;
      }
    } catch (err) {
      setLog(`Poll error: ${err.message}`);
    }
  }

  async function decide(approved) {
    if (!state.runId) return;
    try {
      await api(`/api/runs/${state.runId}/approval`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ approved }),
      });
      $("approvalBox").classList.remove("show");
      state.lastApprovalKey = null;
    } catch (err) {
      setLog(`Approval error: ${err.message}`);
    }
  }

  window.addEventListener("DOMContentLoaded", async () => {
    $("librarySelect").addEventListener("change", onLibraryChange);
    $("fileInput").addEventListener("change", onUpload);
    $("runBtn").addEventListener("click", startRun);
    $("refreshLibBtn").addEventListener("click", loadLibrary);
    $("approveBtn").addEventListener("click", () => decide(true));
    $("denyBtn").addEventListener("click", () => decide(false));
    try {
      await loadHealth();
      await loadLibrary();
    } catch (err) {
      setLog(`Boot error: ${err.message}`);
    }
  });
})();
