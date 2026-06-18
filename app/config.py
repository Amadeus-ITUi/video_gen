from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

import yaml

from app.models import AppConfig, CameraConfig, RecordingConfig, RuntimeConfig, UiConfig


class ConfigError(ValueError):
    """Raised when the YAML config is missing required fields."""


def load_config(path: str | Path = "config.yaml") -> RuntimeConfig:
    config_path = Path(path)
    if not config_path.exists():
        raise ConfigError(f"Config file not found: {config_path}")

    with config_path.open("r", encoding="utf-8") as handle:
        raw = yaml.safe_load(handle) or {}

    app = raw.get("app", {})
    camera = raw.get("camera", {})
    recording = raw.get("recording", {})
    ui = raw.get("ui", {})

    classes = app.get("classes", [])
    if not isinstance(classes, list) or not classes:
        raise ConfigError("`app.classes` must be a non-empty list.")

    app_config = AppConfig(
        title=str(app.get("title", "Video Collector")),
        output_root=Path(str(app.get("output_root", "video"))),
        classes=[str(item) for item in classes],
    )

    camera_config = CameraConfig(
        default_index=int(camera.get("default_index", 0)),
        scan_max_index=int(camera.get("scan_max_index", 5)),
        backend=str(camera.get("backend", "DSHOW")),
        fourcc=str(camera.get("fourcc", "MJPG")),
        width=int(camera.get("width", 320)),
        height=int(camera.get("height", 240)),
        fps=int(camera.get("fps", 30)),
    )

    recording_config = RecordingConfig(
        preferred_codecs=_as_str_list(recording.get("preferred_codecs", ["mp4v", "avc1", "XVID", "MJPG"])),
        extension=str(recording.get("extension", ".mp4")),
        preview_interval_ms=int(recording.get("preview_interval_ms", 30)),
    )

    ui_config = UiConfig(
        theme_name=str(ui.get("theme_name", "industrial")),
        accent_color=str(ui.get("accent_color", "#ff8f3d")),
        preview_min_width=int(ui.get("preview_min_width", 960)),
        preview_min_height=int(ui.get("preview_min_height", 540)),
    )

    return RuntimeConfig(
        app=app_config,
        camera=camera_config,
        recording=recording_config,
        ui=ui_config,
    )


def save_config(config: RuntimeConfig, path: str | Path = "config.yaml") -> None:
    config_path = Path(path)
    payload = serialize_config(config)
    with config_path.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(payload, handle, sort_keys=False, allow_unicode=True)


def serialize_config(config: RuntimeConfig) -> dict[str, Any]:
    return {
        "app": {
            "title": config.app.title,
            "output_root": str(config.app.output_root),
            "classes": config.app.classes,
        },
        "camera": {
            "default_index": config.camera.default_index,
            "scan_max_index": config.camera.scan_max_index,
            "backend": config.camera.backend,
            "fourcc": config.camera.fourcc,
            "width": config.camera.width,
            "height": config.camera.height,
            "fps": config.camera.fps,
        },
        "recording": {
            "preferred_codecs": config.recording.preferred_codecs,
            "extension": config.recording.extension,
            "preview_interval_ms": config.recording.preview_interval_ms,
        },
        "ui": {
            "theme_name": config.ui.theme_name,
            "accent_color": config.ui.accent_color,
            "preview_min_width": config.ui.preview_min_width,
            "preview_min_height": config.ui.preview_min_height,
        },
    }


def apply_config_patch(config: RuntimeConfig, patch: dict[str, Any]) -> RuntimeConfig:
    app_patch = patch.get("app", {})
    camera_patch = patch.get("camera", {})
    recording_patch = patch.get("recording", {})
    ui_patch = patch.get("ui", {})

    app = replace(
        config.app,
        title=str(app_patch.get("title", config.app.title)),
        output_root=Path(str(app_patch.get("output_root", config.app.output_root))),
        classes=[str(item) for item in app_patch.get("classes", config.app.classes)],
    )

    camera = replace(
        config.camera,
        default_index=int(camera_patch.get("default_index", config.camera.default_index)),
        scan_max_index=int(camera_patch.get("scan_max_index", config.camera.scan_max_index)),
        backend=str(camera_patch.get("backend", config.camera.backend)),
        fourcc=str(camera_patch.get("fourcc", config.camera.fourcc)),
        width=int(camera_patch.get("width", config.camera.width)),
        height=int(camera_patch.get("height", config.camera.height)),
        fps=int(camera_patch.get("fps", config.camera.fps)),
    )

    recording = replace(
        config.recording,
        preferred_codecs=_as_str_list(recording_patch.get("preferred_codecs", config.recording.preferred_codecs)),
        extension=str(recording_patch.get("extension", config.recording.extension)),
        preview_interval_ms=int(recording_patch.get("preview_interval_ms", config.recording.preview_interval_ms)),
    )

    ui = replace(
        config.ui,
        theme_name=str(ui_patch.get("theme_name", config.ui.theme_name)),
        accent_color=str(ui_patch.get("accent_color", config.ui.accent_color)),
        preview_min_width=int(ui_patch.get("preview_min_width", config.ui.preview_min_width)),
        preview_min_height=int(ui_patch.get("preview_min_height", config.ui.preview_min_height)),
    )

    if not app.classes:
        raise ConfigError("`app.classes` must be a non-empty list.")

    return RuntimeConfig(app=app, camera=camera, recording=recording, ui=ui)


def _as_str_list(value: Any) -> list[str]:
    if not isinstance(value, list) or not value:
        raise ConfigError("Expected a non-empty list of strings.")
    return [str(item) for item in value]


def _as_int_list(value: Any) -> list[int]:
    if not isinstance(value, list) or not value:
        raise ConfigError("Expected a non-empty list of integers.")
    return [int(item) for item in value]
