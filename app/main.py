from __future__ import annotations

import threading
import webbrowser

import uvicorn

from app.capture import CaptureService
from app.config import ConfigError, load_config
from app.recording import RecordingService
from app.storage import StorageService
from app.web import create_app


def main() -> int:
    try:
        config = load_config("config.yaml")
    except ConfigError as exc:
        print(f"[CONFIG ERROR] {exc}")
        return 1

    storage_service = StorageService(
        output_root=config.app.output_root,
        labels=config.app.classes,
        extension=config.recording.extension,
    )
    storage_service.prepare_directories()

    capture_service = CaptureService(config.camera)
    recording_service = RecordingService(config.recording)
    app = create_app(
        config=config,
        config_path="config.yaml",
        capture_service=capture_service,
        recording_service=recording_service,
        storage_service=storage_service,
    )
    url = "http://127.0.0.1:8000"
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")
    return 0
