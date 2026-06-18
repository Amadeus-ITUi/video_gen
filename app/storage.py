from __future__ import annotations

import re
from pathlib import Path


class StorageService:
    def __init__(self, output_root: Path, labels: list[str], extension: str) -> None:
        self.output_root = output_root
        self.labels = labels
        self.extension = extension if extension.startswith(".") else f".{extension}"

    def prepare_directories(self) -> None:
        self.output_root.mkdir(parents=True, exist_ok=True)
        for label in self.labels:
            self.get_class_dir(label).mkdir(parents=True, exist_ok=True)

    def get_class_dir(self, label: str) -> Path:
        return self.output_root / label

    def get_next_index(self, label: str) -> int:
        class_dir = self.get_class_dir(label)
        pattern = re.compile(rf"^{re.escape(label)}_(\d+){re.escape(self.extension)}$")
        indexes: list[int] = []
        for path in class_dir.glob(f"*{self.extension}"):
            match = pattern.match(path.name)
            if match:
                indexes.append(int(match.group(1)))
        return max(indexes, default=0) + 1

    def build_output_path(self, label: str) -> Path:
        class_dir = self.get_class_dir(label)
        class_dir.mkdir(parents=True, exist_ok=True)
        next_index = self.get_next_index(label)
        filename = f"{label}_{next_index:03d}{self.extension}"
        return class_dir / filename
