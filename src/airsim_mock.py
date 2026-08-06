from __future__ import annotations

from pathlib import Path

from .airsim_interface import CameraFrame, DroneState


class MockAirSimClient:
    def __init__(
        self,
        image_path: str | Path | None = None,
        vehicle_name: str = "Drone1",
    ):
        self.image_path = Path(image_path) if image_path is not None else _default_image_path()
        self.vehicle_name = vehicle_name
        self.is_connected = False
        self._frame_index = 0

    def connect(self) -> None:
        self.is_connected = True

    def get_drone_state(self) -> DroneState:
        self._require_connection()
        return DroneState(
            vehicle_name=self.vehicle_name,
            is_connected=self.is_connected,
            position_xyz=(0.0, 0.0, -3.0),
            orientation_yaw=0.0,
        )

    def get_camera_image(self, camera_name: str = "front_center") -> CameraFrame:
        self._require_connection()
        image = _load_rgb_image(self.image_path)
        width, height = image.size
        self._frame_index += 1

        return CameraFrame(
            camera_name=camera_name,
            frame_index=self._frame_index,
            image=image,
            width=width,
            height=height,
        )

    def _require_connection(self) -> None:
        if not self.is_connected:
            raise RuntimeError("MockAirSimClient must connect before reading state or images")


def _default_image_path() -> Path:
    return Path(__file__).resolve().parents[1] / "assets" / "sample_drone_view.jpg"


def _load_rgb_image(image_path: Path):
    try:
        from PIL import Image
    except ModuleNotFoundError as error:
        raise RuntimeError(
            "Pillow is required for the AirSim mock. Run `uv pip install -r requirements.txt`."
        ) from error

    return Image.open(image_path).convert("RGB")
