from __future__ import annotations

from typing import Any

import cv2

from app.models import CameraConfig, CameraInfo, CaptureProfile


BACKEND_MAP = {
    "ANY": cv2.CAP_ANY,
    "DSHOW": getattr(cv2, "CAP_DSHOW", cv2.CAP_ANY),
    "MSMF": getattr(cv2, "CAP_MSMF", cv2.CAP_ANY),
    "V4L2": getattr(cv2, "CAP_V4L2", cv2.CAP_ANY),
    "FFMPEG": getattr(cv2, "CAP_FFMPEG", cv2.CAP_ANY),
}


class CaptureService:
    def __init__(self, config: CameraConfig) -> None:
        self.config = config
        self.cap: cv2.VideoCapture | None = None
        self.active_index: int | None = None
        self.active_profile: CaptureProfile | None = None
        self.last_error = ""
        self.locked = False

    def scan_cameras(self) -> list[CameraInfo]:
        cameras: list[CameraInfo] = []

        for index in range(self.config.scan_max_index + 1):
            backend = BACKEND_MAP.get(self.config.backend.upper(), cv2.CAP_ANY)
            probe = cv2.VideoCapture(index, backend)
            available = probe.isOpened()
            probe.release()
            cameras.append(
                CameraInfo(
                    index=index,
                    available=available,
                    display_name=f"Camera {index}" if available else f"Camera {index} (Unavailable)",
                )
            )

        return [camera for camera in cameras if camera.available]

    def open_camera(self, index: int) -> CaptureProfile:
        self.close_camera()
        self.last_error = ""
        profile = self._try_open(
            index=index,
            backend_name=self.config.backend,
            fourcc_name=self.config.fourcc,
            resolution=(self.config.width, self.config.height),
            fps=self.config.fps,
        )
        if profile:
            self.active_index = index
            self.active_profile = profile
            self.locked = True
            return profile

        raise RuntimeError(self.last_error or f"Unable to open camera {index} with the selected settings.")

    def read_frame(self) -> tuple[bool, Any | None]:
        if not self.cap or not self.cap.isOpened():
            return False, None
        return self.cap.read()

    def close_camera(self) -> None:
        if self.cap:
            self.cap.release()
        self.cap = None
        self.active_index = None
        self.active_profile = None
        self.locked = False

    def update_config(self, config: CameraConfig) -> None:
        self.config = config

    def is_open(self) -> bool:
        return self.cap is not None and self.cap.isOpened()

    def _try_open(
        self,
        index: int,
        backend_name: str,
        fourcc_name: str,
        resolution: tuple[int, int],
        fps: int,
    ) -> CaptureProfile | None:
        backend_value = BACKEND_MAP.get(backend_name.upper(), cv2.CAP_ANY)
        cap = cv2.VideoCapture(index, backend_value)
        if not cap.isOpened():
            self.last_error = f"Camera {index} did not open with backend {backend_name}."
            cap.release()
            return None

        width, height = resolution
        if fourcc_name.upper() != "ANY":
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*fourcc_name[:4]))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        cap.set(cv2.CAP_PROP_FPS, fps)

        ok, frame = cap.read()
        if not ok or frame is None:
            self.last_error = (
                f"Camera {index} opened with backend {backend_name}, but no frame was returned "
                f"for {width}x{height}@{fps}."
            )
            cap.release()
            return None

        actual_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or frame.shape[1])
        actual_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or frame.shape[0])
        actual_fps = float(cap.get(cv2.CAP_PROP_FPS) or fps)

        self.cap = cap
        return CaptureProfile(
            backend_name=backend_name.upper(),
            fourcc=fourcc_name.upper(),
            width=actual_width,
            height=actual_height,
            fps=actual_fps if actual_fps > 0 else float(fps),
        )
