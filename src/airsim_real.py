from __future__ import annotations

import math
import socket
import time
from types import ModuleType
from typing import Any

from .airsim_interface import CameraFrame, DroneState


class AirSimConnectionError(RuntimeError):
    pass


class AirSimImageCaptureError(RuntimeError):
    pass


class RealAirSimClient:
    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 41451,
        vehicle_name: str = "",
        rpc_startup_timeout_seconds: float = 90.0,
        rpc_poll_interval_seconds: float = 1.0,
        flip_vertical: bool = False,
        channel_order: str = "BGR",
        airsim_module: ModuleType | Any | None = None,
    ):
        self.host = host
        self.port = port
        self.vehicle_name = vehicle_name
        self.rpc_startup_timeout_seconds = rpc_startup_timeout_seconds
        self.rpc_poll_interval_seconds = rpc_poll_interval_seconds
        self.flip_vertical = flip_vertical
        self.channel_order = _normalize_channel_order(channel_order)
        self._airsim_module = airsim_module
        self._client = None
        self.is_connected = False
        self._frame_index = 0

    def connect(self) -> None:
        _wait_for_tcp_port(
            self.host,
            self.port,
            timeout_seconds=self.rpc_startup_timeout_seconds,
            poll_interval_seconds=self.rpc_poll_interval_seconds,
        )

        airsim = self._load_airsim_module()
        try:
            client = airsim.MultirotorClient(
                ip=self.host,
                port=self.port,
                timeout_value=max(5.0, self.rpc_poll_interval_seconds * 5),
            )
            if not client.ping():
                raise AirSimConnectionError("AirSim ping returned False")
            client.getMultirotorState(vehicle_name=self.vehicle_name)
        except Exception as error:
            raise AirSimConnectionError(
                f"Failed to connect to AirSim RPC at {self.host}:{self.port} "
                f"within {self.rpc_startup_timeout_seconds} seconds"
            ) from error

        self._client = client
        self.is_connected = True

    def disconnect(self) -> None:
        self._client = None
        self.is_connected = False

    def get_drone_state(self) -> DroneState:
        client = self._require_client()
        state = client.getMultirotorState(vehicle_name=self.vehicle_name)
        kinematics = state.kinematics_estimated
        position = kinematics.position
        _, _, yaw = self._load_airsim_module().to_eularian_angles(kinematics.orientation)

        return DroneState(
            vehicle_name=self.vehicle_name,
            is_connected=True,
            position_xyz=(float(position.x_val), float(position.y_val), float(position.z_val)),
            orientation_yaw=float(yaw) if math.isfinite(float(yaw)) else 0.0,
        )

    def get_camera_image(self, camera_name: str = "front_center") -> CameraFrame:
        client = self._require_client_for_image(camera_name)
        airsim = self._load_airsim_module()
        request = airsim.ImageRequest(
            camera_name,
            airsim.ImageType.Scene,
            False,
            False,
        )

        try:
            responses = client.simGetImages(
                [request],
                vehicle_name=self.vehicle_name,
                external=False,
            )
        except Exception as error:
            raise AirSimImageCaptureError(
                f"AirSim image RPC failed for camera_name={camera_name!r}, "
                f"vehicle_name={self.vehicle_name!r}"
            ) from error

        image, byte_count = _image_from_scene_response(
            responses,
            camera_name=camera_name,
            vehicle_name=self.vehicle_name,
            flip_vertical=self.flip_vertical,
            channel_order=self.channel_order,
        )
        self._frame_index += 1

        return CameraFrame(
            camera_name=camera_name,
            frame_index=self._frame_index,
            image=image,
            width=image.width,
            height=image.height,
        )

    def get_camera_info(self, camera_name: str):
        client = self._require_client_for_image(camera_name)
        return client.simGetCameraInfo(camera_name, vehicle_name=self.vehicle_name, external=False)

    def get_client_version(self) -> int | str:
        client = self._require_client()
        return client.getClientVersion()

    def get_server_version(self) -> int | str:
        client = self._require_client()
        return client.getServerVersion()

    def _load_airsim_module(self):
        if self._airsim_module is not None:
            return self._airsim_module

        try:
            import airsim
        except ModuleNotFoundError as error:
            raise AirSimConnectionError("The AirSim Python package is required for Stage 2A.") from error

        self._airsim_module = airsim
        return airsim

    def _require_client(self):
        if self._client is None or not self.is_connected:
            raise AirSimConnectionError("RealAirSimClient is not connected.")
        return self._client

    def _require_client_for_image(self, camera_name: str):
        if self._client is None or not self.is_connected:
            raise AirSimImageCaptureError(
                f"RealAirSimClient is not connected; cannot capture camera_name={camera_name!r}, "
                f"vehicle_name={self.vehicle_name!r}"
            )
        if not camera_name or not str(camera_name).strip():
            raise AirSimImageCaptureError(
                f"camera_name must not be empty for vehicle_name={self.vehicle_name!r}"
            )
        return self._client


def _image_from_scene_response(
    responses,
    camera_name: str,
    vehicle_name: str,
    flip_vertical: bool = False,
    channel_order: str = "BGR",
):
    if not responses:
        raise AirSimImageCaptureError(
            f"AirSim image response list is empty for camera_name={camera_name!r}, "
            f"vehicle_name={vehicle_name!r}"
        )

    response = responses[0]
    width = int(getattr(response, "width", 0))
    height = int(getattr(response, "height", 0))
    image_data = getattr(response, "image_data_uint8", b"")
    pixels_as_float = bool(getattr(response, "pixels_as_float", False))
    byte_count = len(image_data) if image_data is not None else 0

    if width <= 0 or height <= 0:
        raise AirSimImageCaptureError(
            f"Invalid AirSim image dimensions for camera_name={camera_name!r}, "
            f"vehicle_name={vehicle_name!r}, width={width}, height={height}, bytes={byte_count}"
        )

    if pixels_as_float:
        raise AirSimImageCaptureError(
            f"Expected uint8 Scene image but got pixels_as_float=True for camera_name={camera_name!r}, "
            f"vehicle_name={vehicle_name!r}, width={width}, height={height}, bytes={byte_count}"
        )

    if byte_count <= 0:
        raise AirSimImageCaptureError(
            f"AirSim image data is empty for camera_name={camera_name!r}, "
            f"vehicle_name={vehicle_name!r}, width={width}, height={height}, bytes={byte_count}"
        )

    expected_rgb = width * height * 3
    expected_rgba = width * height * 4
    if byte_count == expected_rgb:
        channels = 3
    elif byte_count == expected_rgba:
        channels = 4
    else:
        raise AirSimImageCaptureError(
            f"Unexpected AirSim image byte count for camera_name={camera_name!r}, "
            f"vehicle_name={vehicle_name!r}, width={width}, height={height}, "
            f"bytes={byte_count}, expected_rgb={expected_rgb}, expected_rgba={expected_rgba}"
        )

    try:
        import numpy as np
        from PIL import Image

        normalized_channel_order = _normalize_channel_order(channel_order)
        image_array = np.frombuffer(image_data, dtype=np.uint8).reshape(height, width, channels)
        if channels == 4:
            image_array = image_array[:, :, :3]
        if normalized_channel_order == "BGR":
            image_array = image_array[:, :, [2, 1, 0]]
        if flip_vertical:
            image_array = np.flipud(image_array)
        image_array = np.ascontiguousarray(image_array, dtype=np.uint8)
        image = Image.fromarray(image_array, mode="RGB")
    except Exception as error:
        raise AirSimImageCaptureError(
            f"Failed to convert AirSim image for camera_name={camera_name!r}, "
            f"vehicle_name={vehicle_name!r}, width={width}, height={height}, bytes={byte_count}"
        ) from error

    return image, byte_count


def _normalize_channel_order(channel_order: str) -> str:
    normalized = str(channel_order).strip().upper()
    if normalized in {"BGR", "BGRA"}:
        return "BGR"
    if normalized in {"RGB", "RGBA"}:
        return "RGB"
    raise AirSimImageCaptureError(
        f"Unsupported AirSim image channel_order={channel_order!r}; expected BGR, BGRA, RGB, or RGBA"
    )


def is_rpc_port_open(host: str, port: int, timeout_seconds: float = 1.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout_seconds):
            return True
    except OSError:
        return False


def _wait_for_tcp_port(
    host: str,
    port: int,
    timeout_seconds: float,
    poll_interval_seconds: float,
) -> None:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() <= deadline:
        if is_rpc_port_open(host, port, timeout_seconds=min(1.0, poll_interval_seconds)):
            return
        time.sleep(poll_interval_seconds)

    raise AirSimConnectionError(
        f"Timed out waiting for AirSim RPC at {host}:{port} after {timeout_seconds} seconds"
    )
