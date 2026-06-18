from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import cv2

from app.models import CaptureProfile, RecordingConfig, RecordingSession


class RecordingService:
    def __init__(self, config: RecordingConfig) -> None:
        self.config = config
        self.writer: cv2.VideoWriter | None = None
        self.session: RecordingSession | None = None
        self.state = "idle"
        self.last_error = ""

    def start_recording(self, label: str, output_path: Path, profile: CaptureProfile) -> RecordingSession:
        if self.state == "recording":
            return self.session  # type: ignore[return-value]

        self.stop_recording()
        self.last_error = ""
        width, height = profile.width, profile.height
        fps = profile.fps if profile.fps > 0 else 30.0

        for codec in self.config.preferred_codecs:
            writer = cv2.VideoWriter(
                str(output_path),
                cv2.VideoWriter_fourcc(*codec[:4]),
                fps,
                (width, height),
            )
            if writer.isOpened():
                self.writer = writer
                self.session = RecordingSession(
                    label=label,
                    output_path=output_path,
                    codec=codec,
                    fps=fps,
                    frame_size=(width, height),
                    started_at=time.time(),
                    status="recording",
                )
                self.state = "recording"
                return self.session
            writer.release()

        self.state = "error"
        self.last_error = f"Unable to create video writer for {output_path.name}."
        raise RuntimeError(self.last_error)

    def write_frame(self, frame: Any) -> None:
        if self.state != "recording" or not self.writer or not self.session:
            return

        self.writer.write(frame)
        self.session.frame_count += 1

    def stop_recording(self) -> RecordingSession | None:
        session = self.session
        if self.writer:
            self.writer.release()
        self.writer = None

        if self.session:
            self.session.status = "stopped"

        self.session = None
        self.state = "idle"
        return session

    def set_previewing(self) -> None:
        if self.state != "recording":
            self.state = "previewing"

    def get_elapsed_seconds(self) -> float:
        if not self.session or self.session.started_at <= 0:
            return 0.0
        return max(0.0, time.time() - self.session.started_at)

    def update_config(self, config: RecordingConfig) -> None:
        self.config = config
