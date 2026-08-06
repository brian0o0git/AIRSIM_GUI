from __future__ import annotations

import re
from pathlib import Path

from .airsim_interface import CameraFrame, DroneState


class RecordedStreamExhaustedError(RuntimeError):
    pass


class RecordedFrameClient:
    def __init__(
        self,
        source_dir: Path,
        image_patterns: tuple[str, ...],
        vehicle_name: str = "RecordedFlight",
        loop: bool = False,
    ):
        self.source_dir = Path(source_dir)
        self.image_patterns = image_patterns
        self.vehicle_name = vehicle_name
        self.loop = loop
        self.is_connected = False
        self._image_paths: list[Path] = []
        self._next_index = 0
        self._frame_index = 0

    @property
    def image_paths(self) -> tuple[Path, ...]:
        return tuple(self._image_paths)

    @property
    def available_frame_count(self) -> int:
        return len(self._image_paths)

    def connect(self) -> None:
        if not self.source_dir.exists():
            raise FileNotFoundError(f"Recorded frame source directory not found: {self.source_dir}")

        if not self.source_dir.is_dir():
            raise FileNotFoundError(f"Recorded frame source path is not a directory: {self.source_dir}")

        image_paths: set[Path] = set()
        for pattern in self.image_patterns:
            image_paths.update(path.resolve() for path in self.source_dir.glob(pattern) if path.is_file())

        if not image_paths:
            raise FileNotFoundError(f"No recorded frame images found in: {self.source_dir}")

        self._image_paths = sorted(image_paths, key=_natural_sort_key)
        self._next_index = 0
        self._frame_index = 0
        self.is_connected = True

    def disconnect(self) -> None:
        self.is_connected = False

    def reset(self) -> None:
        self._next_index = 0
        self._frame_index = 0

    def get_drone_state(self) -> DroneState:
        self._require_connection()
        return DroneState(
            vehicle_name=self.vehicle_name,
            is_connected=True,
            position_xyz=(0.0, 0.0, 0.0),
            orientation_yaw=0.0,
        )

    def get_camera_image(self, camera_name: str = "front_center") -> CameraFrame:
        self._require_connection()
        image_path = self._next_image_path()
        image = _load_rgb_image(image_path)
        width, height = image.size
        self._frame_index += 1

        return CameraFrame(
            camera_name=camera_name,
            frame_index=self._frame_index,
            image=image,
            width=width,
            height=height,
        )

    def _next_image_path(self) -> Path:
        if self._next_index >= len(self._image_paths):
            if not self.loop:
                raise RecordedStreamExhaustedError("Recorded frame stream is exhausted.")
            self._next_index = 0

        image_path = self._image_paths[self._next_index]
        self._next_index += 1
        return image_path

    def _require_connection(self) -> None:
        if not self.is_connected:
            raise RuntimeError("RecordedFrameClient must connect before reading state or images")


def _natural_sort_key(path: Path) -> tuple[object, ...]:
    parts = re.split(r"(\d+)", path.name.lower())
    return tuple(int(part) if part.isdigit() else part for part in parts)


def _load_rgb_image(image_path: Path):
    try:
        from PIL import Image
    except ModuleNotFoundError as error:
        raise RuntimeError("Pillow is required to read recorded frame images.") from error

    return Image.open(image_path).convert("RGB")
