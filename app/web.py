from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse

from app.capture import CaptureService
from app.config import ConfigError
from app.controller import AppController
from app.models import RuntimeConfig
from app.recording import RecordingService
from app.storage import StorageService


def create_app(
    config: RuntimeConfig,
    config_path: str | Path,
    capture_service: CaptureService,
    recording_service: RecordingService,
    storage_service: StorageService,
) -> FastAPI:
    controller = AppController(
        config=config,
        config_path=config_path,
        capture_service=capture_service,
        recording_service=recording_service,
        storage_service=storage_service,
    )
    app = FastAPI(title=config.app.title)

    @app.on_event("shutdown")
    async def _shutdown() -> None:
        controller.shutdown()

    @app.get("/", response_class=HTMLResponse)
    async def index() -> str:
        return build_index_html(config.app.title)

    @app.get("/api/state")
    async def get_state() -> JSONResponse:
        return JSONResponse(controller.get_state())

    @app.get("/api/config")
    async def get_config() -> JSONResponse:
        return JSONResponse(controller.get_config_payload())

    @app.post("/api/config")
    async def update_config(request: Request) -> JSONResponse:
        try:
            payload = await request.json()
            normalized = normalize_config_payload(payload)
            return JSONResponse(controller.update_config(normalized))
        except (RuntimeError, ConfigError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/cameras/scan")
    async def scan_cameras() -> JSONResponse:
        return JSONResponse({"cameras": controller.list_cameras()})

    @app.post("/api/cameras/open")
    async def open_camera(request: Request) -> JSONResponse:
        try:
            payload = await request.json()
            return JSONResponse(controller.open_camera(payload.get("index")))
        except RuntimeError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/cameras/close")
    async def close_camera() -> JSONResponse:
        return JSONResponse(controller.close_camera())

    @app.post("/api/recordings/start")
    async def start_recording(request: Request) -> JSONResponse:
        try:
            payload = await request.json()
            return JSONResponse(controller.start_recording(payload.get("label")))
        except RuntimeError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/labels/select")
    async def select_label(request: Request) -> JSONResponse:
        try:
            payload = await request.json()
            return JSONResponse(controller.select_label(payload.get("label", "")))
        except RuntimeError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/recordings/stop")
    async def stop_recording() -> JSONResponse:
        return JSONResponse(controller.stop_recording())

    @app.get("/api/preview")
    async def preview_stream() -> StreamingResponse:
        boundary = "frame"

        async def generate():
            while True:
                frame = controller.get_latest_jpeg()
                if frame:
                    yield (
                        b"--" + boundary.encode("utf-8") + b"\r\n"
                        b"Content-Type: image/jpeg\r\n\r\n" + frame + b"\r\n"
                    )
                await asyncio.sleep(0.08)

        return StreamingResponse(
            generate(),
            media_type=f"multipart/x-mixed-replace; boundary={boundary}",
        )

    return app


def normalize_config_payload(payload: dict[str, Any]) -> dict[str, Any]:
    camera = payload.get("camera", {})
    app = payload.get("app", {})
    recording = payload.get("recording", {})

    normalized: dict[str, Any] = {
        "app": {},
        "camera": {},
        "recording": {},
    }

    if "classes" in app:
        normalized["app"]["classes"] = [item.strip() for item in app["classes"] if str(item).strip()]
    if "default_index" in camera:
        normalized["camera"]["default_index"] = int(camera["default_index"])
    if "scan_max_index" in camera:
        normalized["camera"]["scan_max_index"] = int(camera["scan_max_index"])
    if "backend" in camera:
        normalized["camera"]["backend"] = str(camera["backend"]).strip()
    if "fourcc" in camera:
        normalized["camera"]["fourcc"] = str(camera["fourcc"]).strip()
    if "width" in camera:
        normalized["camera"]["width"] = int(camera["width"])
    if "height" in camera:
        normalized["camera"]["height"] = int(camera["height"])
    if "fps" in camera:
        normalized["camera"]["fps"] = int(camera["fps"])
    if "preferred_codecs" in recording:
        normalized["recording"]["preferred_codecs"] = split_lines(recording["preferred_codecs"])
    if "extension" in recording:
        normalized["recording"]["extension"] = str(recording["extension"]).strip()
    if "preview_interval_ms" in recording:
        normalized["recording"]["preview_interval_ms"] = int(recording["preview_interval_ms"])

    return normalized


def split_lines(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return [line.strip() for line in str(value).splitlines() if line.strip()]


def build_index_html(title: str) -> str:
    initial_title = json.dumps(title)
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title}</title>
  <style>
    :root {{
      --panel: rgba(15, 23, 33, 0.86);
      --line: rgba(255, 255, 255, 0.08);
      --text: #eef3f8;
      --muted: #92a0af;
      --accent: #ff9340;
      --shadow: 0 20px 60px rgba(0, 0, 0, 0.35);
      --radius: 24px;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
      color: var(--text);
      background:
        radial-gradient(circle at top left, rgba(255, 147, 64, 0.08), transparent 26%),
        radial-gradient(circle at 85% 10%, rgba(79, 209, 139, 0.08), transparent 18%),
        linear-gradient(135deg, #081018 0%, #101924 48%, #0c1219 100%);
      min-height: 100vh;
      overflow: hidden;
    }}
    .page {{
      padding: 18px;
      display: grid;
      grid-template-columns: minmax(560px, 1.3fr) minmax(700px, 1fr);
      gap: 18px;
      height: 100vh;
    }}
    .hero {{
      margin-bottom: 14px;
    }}
    .hero h1 {{
      margin: 0;
      font-size: clamp(36px, 4vw, 56px);
      line-height: 1.05;
    }}
    .hero p {{
      margin: 14px 0 0;
      color: var(--muted);
      font-size: 16px;
    }}
    .panel {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: var(--radius);
      box-shadow: var(--shadow);
      backdrop-filter: blur(20px);
    }}
    .preview-shell {{
      padding: 16px;
      height: calc(100vh - 128px);
    }}
    .preview-frame {{
      border-radius: 28px;
      overflow: hidden;
      border: 1px solid var(--line);
      background: #04070b;
      height: 100%;
      min-height: 420px;
      position: relative;
    }}
    .preview-frame img {{
      width: 100%;
      height: 100%;
      object-fit: contain;
      display: block;
    }}
    .preview-overlay {{
      position: absolute;
      left: 18px;
      right: 18px;
      bottom: 18px;
      display: flex;
      justify-content: space-between;
      gap: 12px;
      pointer-events: none;
    }}
    .badge {{
      background: rgba(9, 16, 24, 0.76);
      border: 1px solid rgba(255, 255, 255, 0.1);
      border-radius: 999px;
      padding: 10px 14px;
      color: #dfe8f1;
      font-size: 13px;
    }}
    .side {{
      display: grid;
      gap: 14px;
      align-content: start;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      grid-auto-rows: min-content;
      overflow: hidden;
    }}
    .card {{
      padding: 16px;
    }}
    .card h2 {{
      margin: 0 0 12px;
      font-size: 22px;
    }}
    .section-title {{
      margin: 0 0 8px;
      font-size: 16px;
    }}
    .grid {{
      display: grid;
      gap: 10px;
    }}
    .grid.two {{
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }}
    .grid.three {{
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }}
    label {{
      display: grid;
      gap: 6px;
      color: var(--muted);
      font-size: 12px;
      letter-spacing: 0.02em;
    }}
    input, select, textarea, button {{
      font: inherit;
    }}
    input, select, textarea {{
      width: 100%;
      border-radius: 12px;
      border: 1px solid var(--line);
      background: rgba(12, 20, 29, 0.96);
      color: var(--text);
      padding: 10px 12px;
      outline: none;
    }}
    select option {{
      background: #101924;
      color: #eef3f8;
    }}
    textarea {{
      min-height: 64px;
      resize: vertical;
      line-height: 1.45;
    }}
    input:disabled, select:disabled, textarea:disabled {{
      opacity: 0.62;
      cursor: not-allowed;
    }}
    .row {{
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
    }}
    .row > * {{
      flex: 1;
    }}
    button {{
      border: none;
      border-radius: 12px;
      padding: 11px 14px;
      font-weight: 700;
      cursor: pointer;
      transition: transform 120ms ease, opacity 120ms ease;
    }}
    button:hover {{
      transform: translateY(-1px);
    }}
    button:disabled {{
      cursor: not-allowed;
      opacity: 0.45;
      transform: none;
    }}
    .primary {{
      background: linear-gradient(135deg, #ff9d53, var(--accent));
      color: #15110d;
    }}
    .secondary {{
      background: #273241;
      color: #ecf2f9;
    }}
    .ghost {{
      background: rgba(255, 255, 255, 0.06);
      color: #dce6ef;
      border: 1px solid var(--line);
    }}
    .message {{
      padding: 16px 18px;
      border-radius: 18px;
      background: rgba(255, 255, 255, 0.04);
      border: 1px solid var(--line);
      color: #dfe7ef;
      line-height: 1.5;
    }}
    .message.success {{ border-color: rgba(79, 209, 139, 0.4); background: rgba(79, 209, 139, 0.1); }}
    .message.error {{ border-color: rgba(255, 107, 107, 0.4); background: rgba(255, 107, 107, 0.1); }}
    .status-list {{
      display: grid;
      gap: 8px;
    }}
    .status-item {{
      display: flex;
      justify-content: space-between;
      gap: 14px;
      padding: 10px 12px;
      border-radius: 12px;
      background: rgba(255, 255, 255, 0.03);
      border: 1px solid rgba(255, 255, 255, 0.04);
      font-size: 13px;
    }}
    .status-item span:first-child {{
      color: var(--muted);
    }}
    .hint {{
      font-size: 12px;
      color: var(--muted);
      line-height: 1.5;
    }}
    .span-two {{
      grid-column: 1 / -1;
    }}
    .side > :nth-child(2),
    .side > :last-child {{
      grid-column: 1 / -1;
    }}
    .side > :nth-child(2) .grid > div:nth-child(2) .grid.two {{
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }}
    @media (max-width: 1180px) {{
      body {{
        overflow: auto;
      }}
      .page {{
        grid-template-columns: 1fr;
        height: auto;
      }}
      .preview-frame {{
        min-height: 360px;
      }}
      .preview-shell {{
        height: auto;
      }}
      .side {{
        grid-template-columns: 1fr;
        overflow: visible;
      }}
      .side > :nth-child(2) .grid > div:nth-child(2) .grid.two {{
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }}
      .grid.three {{
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }}
    }}
    @media (max-width: 720px) {{
      .page {{
        padding: 14px;
      }}
      .grid.two,
      .grid.three {{
        grid-template-columns: 1fr;
      }}
      .side > :nth-child(2) .grid > div:nth-child(2) .grid.two {{
        grid-template-columns: 1fr;
      }}
    }}
  </style>
</head>
<body>
  <div class="page">
    <section>
      <div class="hero">
        <h1 id="appTitle"></h1>
        <p>网页化采集控制台。摄像头启动前可编辑参数，启动后自动锁定，避免运行中漂移。</p>
      </div>
      <div class="panel preview-shell">
        <div class="preview-frame">
          <img id="previewImage" src="/api/preview" alt="camera preview" />
          <div class="preview-overlay">
            <div class="badge" id="previewBadge">等待摄像头启动</div>
            <div class="badge" id="recordBadge">Idle</div>
          </div>
        </div>
      </div>
    </section>
    <aside class="side">
      <section class="panel card">
        <h2>设备与采集</h2>
        <div class="grid">
          <label>摄像头<select id="cameraSelect"></select></label>
          <div class="row">
            <button class="primary" id="openCameraBtn">启动摄像头</button>
            <button class="secondary" id="closeCameraBtn">关闭摄像头</button>
            <button class="ghost" id="scanCameraBtn">刷新列表</button>
          </div>
          <label>采集类别<select id="labelSelect"></select></label>
        </div>
      </section>
      <section class="panel card">
        <h2>参数配置</h2>
        <div class="grid">
          <div>
            <h3 class="section-title">基础参数</h3>
            <div class="grid two">
              <label>默认设备索引<input id="defaultIndex" type="number" min="0" /></label>
              <label>扫描最大索引<input id="scanMaxIndex" type="number" min="0" /></label>
            </div>
          </div>
          <div>
            <h3 class="section-title">摄像头参数</h3>
            <div class="grid two">
              <label>采集后端
                <select id="backend">
                  <option value="DSHOW">DSHOW</option>
                  <option value="MSMF">MSMF</option>
                  <option value="ANY">ANY</option>
                  <option value="V4L2">V4L2</option>
                  <option value="FFMPEG">FFMPEG</option>
                </select>
              </label>
              <label>FourCC
                <input id="fourcc" type="text" list="fourccList" />
                <datalist id="fourccList">
                  <option value="MJPG"></option>
                  <option value="YUY2"></option>
                  <option value="H264"></option>
                  <option value="XVID"></option>
                  <option value="ANY"></option>
                </datalist>
              </label>
              <label>宽度<input id="width" type="number" min="1" step="1" /></label>
              <label>高度<input id="height" type="number" min="1" step="1" /></label>
              <label>FPS<input id="fps" type="number" min="1" step="1" /></label>
            </div>
          </div>
          <div>
            <h3 class="section-title">录制输出</h3>
            <label>编码器优先级<textarea id="codecs"></textarea></label>
            <div class="grid two">
              <label>文件扩展名<input id="extension" type="text" /></label>
              <label>预览刷新间隔(ms)<input id="previewInterval" type="number" min="15" /></label>
            </div>
          </div>
          <div class="row">
            <button class="primary" id="saveConfigBtn">保存参数</button>
          </div>
          <div class="hint">先选择摄像头，再填写一组要应用的参数。摄像头启动后本区会锁定，关闭后才能继续修改。</div>
        </div>
      </section>
      <section class="panel card">
        <h2>录制控制</h2>
        <div class="row">
          <button class="primary" id="startRecordBtn">开始录制</button>
          <button class="secondary" id="stopRecordBtn">停止录制</button>
        </div>
      </section>
      <section class="panel card">
        <h2>运行状态</h2>
        <div class="status-list" id="statusList"></div>
      </section>
      <section class="message" id="messageBox">系统初始化中...</section>
    </aside>
  </div>
  <script>
    const initialTitle = {initial_title};
    document.getElementById("appTitle").textContent = initialTitle;

    const elements = {{
      cameraSelect: document.getElementById("cameraSelect"),
      labelSelect: document.getElementById("labelSelect"),
      openCameraBtn: document.getElementById("openCameraBtn"),
      closeCameraBtn: document.getElementById("closeCameraBtn"),
      scanCameraBtn: document.getElementById("scanCameraBtn"),
      saveConfigBtn: document.getElementById("saveConfigBtn"),
      startRecordBtn: document.getElementById("startRecordBtn"),
      stopRecordBtn: document.getElementById("stopRecordBtn"),
      previewBadge: document.getElementById("previewBadge"),
      recordBadge: document.getElementById("recordBadge"),
      statusList: document.getElementById("statusList"),
      messageBox: document.getElementById("messageBox"),
      defaultIndex: document.getElementById("defaultIndex"),
      scanMaxIndex: document.getElementById("scanMaxIndex"),
      backend: document.getElementById("backend"),
      fourcc: document.getElementById("fourcc"),
      width: document.getElementById("width"),
      height: document.getElementById("height"),
      fps: document.getElementById("fps"),
      codecs: document.getElementById("codecs"),
      extension: document.getElementById("extension"),
      previewInterval: document.getElementById("previewInterval"),
    }};

    let currentState = null;

    function multiline(values, mapper = (value) => value) {{
      return (values || []).map(mapper).join("\\n");
    }}

    function setMessage(text, level = "info") {{
      elements.messageBox.textContent = text;
      elements.messageBox.className = `message ${{level}}`;
    }}

    function populateConfig(config) {{
      elements.defaultIndex.value = config.camera.default_index;
      elements.scanMaxIndex.value = config.camera.scan_max_index;
      elements.backend.value = config.camera.backend;
      elements.fourcc.value = config.camera.fourcc;
      elements.width.value = config.camera.width;
      elements.height.value = config.camera.height;
      elements.fps.value = config.camera.fps;
      elements.codecs.value = multiline(config.recording.preferred_codecs);
      elements.extension.value = config.recording.extension;
      elements.previewInterval.value = config.recording.preview_interval_ms;
      setConfigLocked(Boolean(config.locked));
    }}

    function populateState(state) {{
      currentState = state;
      populateCameraOptions(state.cameras || [], state.active_index);
      populateLabels(state.classes || [], state.selected_label);
      elements.previewBadge.textContent = state.camera_open
        ? `Camera ${{state.active_index}} / ${{state.capture_profile?.width || "--"}}x${{state.capture_profile?.height || "--"}}`
        : "等待摄像头启动";
      elements.recordBadge.textContent = state.recording.state || "idle";

      const statusItems = [
        ["设备编号", state.active_index ?? "--"],
        ["采集后端", state.capture_profile?.backend_name || "--"],
        ["FourCC", state.capture_profile?.fourcc || "--"],
        ["分辨率", state.capture_profile ? `${{state.capture_profile.width}} x ${{state.capture_profile.height}}` : "--"],
        ["FPS", state.capture_profile?.fps ? state.capture_profile.fps.toFixed(1) : "--"],
        ["录制状态", state.recording.state || "--"],
        ["录制时长", formatSeconds(state.recording.elapsed_seconds || 0)],
        ["已写入帧数", state.recording.frame_count ?? 0],
        ["输出文件", state.recording.output_path || "--"],
      ];
      elements.statusList.innerHTML = statusItems.map(([key, value]) => `
        <div class="status-item">
          <span>${{key}}</span>
          <span>${{value}}</span>
        </div>
      `).join("");

      setMessage(state.message.text, state.message.level);
      const locked = Boolean(state.locked);
      setConfigLocked(locked);
      elements.openCameraBtn.disabled = locked;
      elements.closeCameraBtn.disabled = !locked;
      elements.startRecordBtn.disabled = !locked || state.recording.state === "recording";
      elements.stopRecordBtn.disabled = state.recording.state !== "recording";
      elements.cameraSelect.disabled = locked;
      elements.labelSelect.disabled = state.recording.state === "recording";
    }}

    function populateCameraOptions(cameras, activeIndex) {{
      const previous = elements.cameraSelect.value;
      const html = cameras.length
        ? cameras.map((camera) => `<option value="${{camera.index}}">${{camera.display_name}}</option>`).join("")
        : `<option value="-1">未发现可用摄像头</option>`;
      elements.cameraSelect.innerHTML = html;
      if (cameras.some((item) => String(item.index) === String(activeIndex))) {{
        elements.cameraSelect.value = String(activeIndex);
      }} else if (cameras.some((item) => String(item.index) === previous)) {{
        elements.cameraSelect.value = previous;
      }}
    }}

    function populateLabels(labels, selected) {{
      const previous = elements.labelSelect.value;
      elements.labelSelect.innerHTML = labels.map((label) => `<option value="${{label}}">${{label}}</option>`).join("");
      if (previous && labels.includes(previous) && currentState?.recording?.state !== "recording") {{
        elements.labelSelect.value = previous;
      }} else if (selected && labels.includes(selected)) {{
        elements.labelSelect.value = selected;
      }}
    }}

    function setConfigLocked(locked) {{
      [
        elements.defaultIndex,
        elements.scanMaxIndex,
        elements.backend,
        elements.fourcc,
        elements.width,
        elements.height,
        elements.fps,
        elements.codecs,
        elements.extension,
        elements.previewInterval,
        elements.saveConfigBtn,
      ].forEach((element) => {{
        element.disabled = locked;
      }});
    }}

    function formatSeconds(total) {{
      const seconds = Math.max(0, Math.floor(total));
      const minutes = String(Math.floor(seconds / 60)).padStart(2, "0");
      const remain = String(seconds % 60).padStart(2, "0");
      return `${{minutes}}:${{remain}}`;
    }}

    async function api(path, options = {{}}) {{
      const response = await fetch(path, {{
        headers: {{ "Content-Type": "application/json" }},
        ...options,
      }});
      if (!response.ok) {{
        const error = await response.json().catch(() => ({{ detail: "请求失败" }}));
        throw new Error(error.detail || "请求失败");
      }}
      return response.json();
    }}

    async function refreshConfig() {{
      const config = await api("/api/config");
      populateConfig(config);
    }}

    async function refreshState() {{
      const state = await api("/api/state");
      populateState(state);
    }}

    async function refreshCameras() {{
      const result = await api("/api/cameras/scan", {{ method: "POST", body: "{{}}" }});
      populateCameraOptions(result.cameras || [], currentState?.active_index);
      setMessage("摄像头列表已刷新。", "success");
      await refreshState();
    }}

    async function saveConfig() {{
      const payload = {{
        camera: {{
          default_index: Number(elements.defaultIndex.value),
          scan_max_index: Number(elements.scanMaxIndex.value),
          backend: elements.backend.value,
          fourcc: elements.fourcc.value,
          width: Number(elements.width.value),
          height: Number(elements.height.value),
          fps: Number(elements.fps.value),
        }},
        recording: {{
          preferred_codecs: elements.codecs.value,
          extension: elements.extension.value,
          preview_interval_ms: Number(elements.previewInterval.value),
        }},
      }};
      const config = await api("/api/config", {{
        method: "POST",
        body: JSON.stringify(payload),
      }});
      populateConfig(config);
      await refreshState();
    }}

    async function openCamera() {{
      await api("/api/cameras/open", {{
        method: "POST",
        body: JSON.stringify({{ index: Number(elements.cameraSelect.value) }}),
      }});
      await refreshState();
    }}

    async function closeCamera() {{
      await api("/api/cameras/close", {{
        method: "POST",
        body: "{{}}",
      }});
      await refreshState();
    }}

    async function startRecording() {{
      await api("/api/recordings/start", {{
        method: "POST",
        body: JSON.stringify({{ label: elements.labelSelect.value }}),
      }});
      await refreshState();
    }}

    async function selectLabel() {{
      await api("/api/labels/select", {{
        method: "POST",
        body: JSON.stringify({{ label: elements.labelSelect.value }}),
      }});
      await refreshState();
    }}

    async function stopRecording() {{
      await api("/api/recordings/stop", {{
        method: "POST",
        body: "{{}}",
      }});
      await refreshState();
    }}

    async function wrapAction(fn) {{
      try {{
        await fn();
      }} catch (error) {{
        setMessage(error.message || "操作失败", "error");
      }}
    }}

    elements.scanCameraBtn.addEventListener("click", () => wrapAction(refreshCameras));
    elements.saveConfigBtn.addEventListener("click", () => wrapAction(saveConfig));
    elements.openCameraBtn.addEventListener("click", () => wrapAction(openCamera));
    elements.closeCameraBtn.addEventListener("click", () => wrapAction(closeCamera));
    elements.labelSelect.addEventListener("change", () => wrapAction(selectLabel));
    elements.startRecordBtn.addEventListener("click", () => wrapAction(startRecording));
    elements.stopRecordBtn.addEventListener("click", () => wrapAction(stopRecording));

    async function boot() {{
      try {{
        await refreshConfig();
        await refreshState();
      }} catch (error) {{
        setMessage(error.message || "初始化失败", "error");
      }}
      setInterval(() => {{
        refreshState().catch((error) => setMessage(error.message || "状态更新失败", "error"));
      }}, 1000);
    }}

    boot();
  </script>
</body>
</html>"""
