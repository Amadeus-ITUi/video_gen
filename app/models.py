from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True)
class AppConfig:
    title: str
    output_root: Path
    classes: list[str]


@dataclass(slots=True)
class CameraConfig:
    default_index: int
    scan_max_index: int
    backend: str
    fourcc: str
    width: int
    height: int
    fps: int


@dataclass(slots=True)
class RecordingConfig:
    preferred_codecs: list[str]
    extension: str
    preview_interval_ms: int


@dataclass(slots=True)
class UiConfig:
    theme_name: str
    accent_color: str
    preview_min_width: int
    preview_min_height: int


@dataclass(slots=True)
class RuntimeConfig:
    app: AppConfig
    camera: CameraConfig
    recording: RecordingConfig
    ui: UiConfig


@dataclass(slots=True)
class CameraInfo:
    index: int
    available: bool
    display_name: str


@dataclass(slots=True)
class CaptureProfile:
    backend_name: str
    fourcc: str
    width: int
    height: int
    fps: float


@dataclass(slots=True)
class RecordingSession:
    label: str
    output_path: Path
    codec: str
    fps: float
    frame_size: tuple[int, int]
    frame_count: int = 0
    started_at: float = 0.0
    status: str = "idle"
    notes: list[str] = field(default_factory=list)
