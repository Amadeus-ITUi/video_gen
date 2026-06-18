from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any

import cv2

from app.capture import CaptureService
from app.config import apply_config_patch, save_config, serialize_config
from app.models import CameraInfo, RuntimeConfig
from app.recording import RecordingService
from app.storage import StorageService


class AppController:
    def __init__(
        self,
        config: RuntimeConfig,
        config_path: str | Path,
        capture_service: CaptureService,
        recording_service: RecordingService,
        storage_service: StorageService,
    ) -> None:
        self.config = config
        self.config_path = Path(config_path)
        self.capture_service = capture_service
        self.recording_service = recording_service
        self.storage_service = storage_service

        self.latest_jpeg: bytes | None = None
        self.last_message = "系统已启动，等待扫描摄像头。"
        self.message_level = "info"
        self.current_output_path = ""
        self.selected_label = config.app.classes[0]
        self.cameras = self.capture_service.scan_cameras()

        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._frame_thread = threading.Thread(target=self._frame_loop, daemon=True)
        self._frame_thread.start()

    def shutdown(self) -> None:
        self._stop_event.set()
        self.recording_service.stop_recording()
        self.capture_service.close_camera()

    def list_cameras(self) -> list[dict[str, Any]]:
        with self._lock:
            self.cameras = self.capture_service.scan_cameras()
            return [self._camera_to_dict(camera) for camera in self.cameras]

    def select_label(self, label: str) -> dict[str, Any]:
        with self._lock:
            normalized = str(label).strip()
            if normalized not in self.config.app.classes:
                raise RuntimeError("Selected label does not exist.")

            self.selected_label = normalized
            self.last_message = f"Selected label: {normalized}"
            self.message_level = "info"
            return self.get_state()

    def get_config_payload(self) -> dict[str, Any]:
        with self._lock:
            payload = serialize_config(self.config)
            payload["locked"] = self.capture_service.is_open()
            return payload

    def update_config(self, patch: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            if self.capture_service.is_open():
                raise RuntimeError("摄像头已启动，当前不能修改参数，请先关闭摄像头。")

            updated = apply_config_patch(self.config, patch)
            self.config = updated
            self.capture_service.update_config(updated.camera)
            self.recording_service.update_config(updated.recording)
            self.storage_service = StorageService(
                output_root=updated.app.output_root,
                labels=updated.app.classes,
                extension=updated.recording.extension,
            )
            self.storage_service.prepare_directories()
            save_config(updated, self.config_path)

            if self.selected_label not in updated.app.classes:
                self.selected_label = updated.app.classes[0]

            self.last_message = "配置已保存，下次启动仍会保留。"
            self.message_level = "success"
            return self.get_config_payload()

    def open_camera(self, index: int | None = None) -> dict[str, Any]:
        with self._lock:
            if self.recording_service.state == "recording":
                raise RuntimeError("录制进行中，不能切换摄像头。")

            camera_index = self.config.camera.default_index if index is None else int(index)
            self.capture_service.open_camera(camera_index)
            self.latest_jpeg = None
            self.current_output_path = ""
            self.recording_service.set_previewing()
            self.last_message = f"摄像头 {camera_index} 已启动，参数区域已锁定。"
            self.message_level = "success"
            return self.get_state()

    def close_camera(self) -> dict[str, Any]:
        with self._lock:
            self.recording_service.stop_recording()
            self.capture_service.close_camera()
            self.latest_jpeg = None
            self.current_output_path = ""
            self.last_message = "摄像头已关闭，参数区域重新可编辑。"
            self.message_level = "info"
            return self.get_state()

    def start_recording(self, label: str | None = None) -> dict[str, Any]:
        with self._lock:
            if not self.capture_service.active_profile:
                raise RuntimeError("请先启动摄像头。")

            target_label = label or self.selected_label
            if target_label not in self.config.app.classes:
                raise RuntimeError("所选采集类别不存在。")

            self.selected_label = target_label
            output_path = self.storage_service.build_output_path(target_label)
            session = self.recording_service.start_recording(
                target_label,
                output_path,
                self.capture_service.active_profile,
            )
            self.current_output_path = str(output_path)
            self.last_message = f"开始录制：{output_path.name}"
            self.message_level = "success"
            return {
                "session": {
                    "label": session.label,
                    "output_path": str(session.output_path),
                    "codec": session.codec,
                },
                "state": self.get_state(),
            }

    def stop_recording(self) -> dict[str, Any]:
        with self._lock:
            session = self.recording_service.stop_recording()
            if session:
                self.last_message = f"录制完成：{session.output_path.name}，共 {session.frame_count} 帧。"
                self.message_level = "success"
            else:
                self.last_message = "当前没有正在进行的录制。"
                self.message_level = "info"
            return self.get_state()

    def get_state(self) -> dict[str, Any]:
        with self._lock:
            profile = self.capture_service.active_profile
            session = self.recording_service.session
            return {
                "locked": self.capture_service.is_open(),
                "camera_open": self.capture_service.is_open(),
                "active_index": self.capture_service.active_index,
                "selected_label": self.selected_label,
                "classes": self.config.app.classes,
                "cameras": [self._camera_to_dict(camera) for camera in self.cameras],
                "capture_profile": {
                    "backend_name": profile.backend_name,
                    "fourcc": profile.fourcc,
                    "width": profile.width,
                    "height": profile.height,
                    "fps": profile.fps,
                }
                if profile
                else None,
                "recording": {
                    "state": self.recording_service.state,
                    "elapsed_seconds": self.recording_service.get_elapsed_seconds(),
                    "frame_count": session.frame_count if session else 0,
                    "output_path": str(session.output_path) if session else self.current_output_path,
                    "codec": session.codec if session else "",
                },
                "message": {
                    "text": self.last_message,
                    "level": self.message_level,
                },
            }

    def get_latest_jpeg(self) -> bytes | None:
        with self._lock:
            return self.latest_jpeg

    def _frame_loop(self) -> None:
        while not self._stop_event.is_set():
            with self._lock:
                camera_open = self.capture_service.is_open()
                interval_ms = max(self.config.recording.preview_interval_ms, 15)

            if not camera_open:
                time.sleep(0.1)
                continue

            ok, frame = self.capture_service.read_frame()
            if not ok or frame is None:
                with self._lock:
                    if self.recording_service.state == "recording":
                        self.recording_service.stop_recording()
                        self.last_message = "录制中断：摄像头没有继续返回画面。"
                        self.message_level = "error"
                time.sleep(0.05)
                continue

            with self._lock:
                if self.recording_service.state == "recording":
                    session = self.recording_service.session
                    record_frame = frame
                    if session:
                        width, height = session.frame_size
                        if frame.shape[1] != width or frame.shape[0] != height:
                            record_frame = cv2.resize(frame, (width, height))
                    self.recording_service.write_frame(record_frame)

                ok_jpg, encoded = cv2.imencode(".jpg", frame)
                if ok_jpg:
                    self.latest_jpeg = encoded.tobytes()

            time.sleep(interval_ms / 1000.0)

    def _camera_to_dict(self, camera: CameraInfo) -> dict[str, Any]:
        return {
            "index": camera.index,
            "available": camera.available,
            "display_name": camera.display_name,
        }
