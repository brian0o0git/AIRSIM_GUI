from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class DroneState:
    vehicle_name: str
    is_connected: bool
    position_xyz: tuple[float, float, float]
    orientation_yaw: float


@dataclass(frozen=True)
class CameraFrame:
    camera_name: str
    frame_index: int
    image: object
    width: int
    height: int


class AirSimCameraClient(Protocol):
    is_connected: bool

    def connect(self) -> None:
        print("AirSimCameraClient.connect(): connect to the simulator or enable mock connection state.")

    def get_drone_state(self) -> DroneState:
        print("AirSimCameraClient.get_drone_state(): return current drone state.")

    def get_camera_image(self, camera_name: str = "front_center") -> CameraFrame:
        print(f"AirSimCameraClient.get_camera_image(): return image from camera '{camera_name}'.")
