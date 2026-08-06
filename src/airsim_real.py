from __future__ import annotations

import math
import socket
import time
from types import ModuleType
from typing import Any

from .airsim_interface import CameraFrame, DroneState


class AirSimConnectionError(RuntimeError):
    pass


class RealAirSimClient:
    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 41451,
        vehicle_name: str = "",
        rpc_startup_timeout_seconds: float = 90.0,
        rpc_poll_interval_seconds: float = 1.0,
        airsim_module: ModuleType | Any | None = None,
    ):
        self.host = host
        self.port = port
        self.vehicle_name = vehicle_name
        self.rpc_startup_timeout_seconds = rpc_startup_timeout_seconds
        self.rpc_poll_interval_seconds = rpc_poll_interval_seconds
        self._airsim_module = airsim_module
        self._client = None
        self.is_connected = False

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
        _ = camera_name
        raise NotImplementedError("AirSim RGB capture is implemented in Stage 2B.")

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
