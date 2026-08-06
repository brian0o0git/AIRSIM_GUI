import math
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from config import STAGE_2A_AIRSIM_CONNECTION_CONFIG
from src import (
    AirSimExecutableAmbiguousError,
    AirSimExecutableNotFoundError,
    RealAirSimClient,
    discover_airsim_executable,
)
import src.airsim_real as airsim_real


def print_pass(message):
    print(f"[PASS] {message}")


def print_fail(message, error=None):
    if error is None:
        print(f"[FAIL] {message}")
    else:
        print(f"[FAIL] {message}: {error}")


def run_case(case_name, case_fn):
    try:
        case_fn()
        print_pass(case_name)
        return True
    except Exception as error:
        print_fail(case_name, error)
        return False


def touch(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("", encoding="utf-8")


def test_stage_2a_config_fields_are_valid():
    config = STAGE_2A_AIRSIM_CONNECTION_CONFIG
    if not config.environment_dir.is_dir():
        raise RuntimeError(f"environment_dir is invalid: {config.environment_dir}")
    if not config.environment_executable.is_file():
        raise RuntimeError(f"environment_executable is invalid: {config.environment_executable}")
    if config.environment_executable.suffix.lower() != ".exe":
        raise RuntimeError("environment_executable must be .exe")
    if not config.host:
        raise RuntimeError("host must not be empty")
    if not 1 <= config.port <= 65535:
        raise RuntimeError(f"port out of range: {config.port}")
    if config.rpc_startup_timeout_seconds <= 0:
        raise RuntimeError("timeout must be greater than 0")
    if not 0 < config.rpc_poll_interval_seconds <= config.rpc_startup_timeout_seconds:
        raise RuntimeError("poll interval must be positive and not exceed timeout")


def test_missing_directory_fails_clearly():
    with TemporaryDirectory() as temp_dir:
        missing = Path(temp_dir) / "missing"
        try:
            discover_airsim_executable(missing)
        except AirSimExecutableNotFoundError as error:
            if str(missing) not in str(error):
                raise RuntimeError("Expected missing directory path in error")
            return
    raise RuntimeError("Expected AirSimExecutableNotFoundError")


def test_empty_directory_raises_not_found():
    with TemporaryDirectory() as temp_dir:
        try:
            discover_airsim_executable(Path(temp_dir))
        except AirSimExecutableNotFoundError:
            return
    raise RuntimeError("Expected AirSimExecutableNotFoundError")


def test_helper_exes_are_not_selected():
    with TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        touch(root / "CrashReportClient.exe")
        touch(root / "UE4PrereqSetup_x64.exe")
        touch(root / "Redist" / "vc_redist.x64.exe")
        try:
            discover_airsim_executable(root)
        except AirSimExecutableNotFoundError:
            return
    raise RuntimeError("Expected helper executables to be excluded")


def test_unique_valid_exe_is_found():
    with TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        expected = root / "WindowsNoEditor" / "CityEnviron.exe"
        touch(expected)
        touch(root / "Redist" / "DXSETUP.exe")
        actual = discover_airsim_executable(root)
    if actual != expected:
        raise RuntimeError(f"Expected {expected}, got {actual}")


def test_ambiguous_candidates_raise_error():
    with TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        first = root / "WindowsNoEditor" / "CityOne.exe"
        second = root / "WindowsNoEditor" / "CityTwo.exe"
        touch(first)
        touch(second)
        try:
            discover_airsim_executable(root)
        except AirSimExecutableAmbiguousError as error:
            message = str(error)
            if str(first) not in message or str(second) not in message:
                raise RuntimeError("Expected all ambiguous candidates in error")
            return
    raise RuntimeError("Expected AirSimExecutableAmbiguousError")


def test_real_client_initializes_without_connecting():
    client = RealAirSimClient()
    if client.is_connected:
        raise RuntimeError("RealAirSimClient should not connect during initialization")


def test_fake_airsim_client_connects_and_reads_state():
    fake_module = FakeAirSimModule()
    original_wait = airsim_real._wait_for_tcp_port
    airsim_real._wait_for_tcp_port = lambda *args, **kwargs: None
    try:
        client = RealAirSimClient(airsim_module=fake_module, vehicle_name="Drone1")
        client.connect()
        state = client.get_drone_state()
    finally:
        airsim_real._wait_for_tcp_port = original_wait

    fake_client = fake_module.last_client
    if not client.is_connected:
        raise RuntimeError("Expected client to be connected")
    if fake_client.ping_count != 1:
        raise RuntimeError("Expected ping() to be called once")
    if fake_client.state_count < 2:
        raise RuntimeError("Expected getMultirotorState() during connect and state read")
    if state.vehicle_name != "Drone1":
        raise RuntimeError(f"Unexpected vehicle name: {state.vehicle_name}")


def test_drone_state_mapping_is_correct():
    fake_module = FakeAirSimModule()
    original_wait = airsim_real._wait_for_tcp_port
    airsim_real._wait_for_tcp_port = lambda *args, **kwargs: None
    try:
        client = RealAirSimClient(airsim_module=fake_module, vehicle_name="Drone1")
        client.connect()
        state = client.get_drone_state()
    finally:
        airsim_real._wait_for_tcp_port = original_wait

    if state.position_xyz != (1.5, -2.5, -3.25):
        raise RuntimeError(f"Unexpected position mapping: {state.position_xyz}")
    if not math.isclose(state.orientation_yaw, 1.25):
        raise RuntimeError(f"Unexpected yaw mapping: {state.orientation_yaw}")


def test_connection_failure_mentions_host_port_timeout():
    client = RealAirSimClient(
        host="127.0.0.1",
        port=9,
        rpc_startup_timeout_seconds=0.01,
        rpc_poll_interval_seconds=0.01,
    )
    try:
        client.connect()
    except Exception as error:
        message = str(error)
        if "127.0.0.1" not in message or "9" not in message or "0.01" not in message:
            raise RuntimeError(f"Expected host, port, and timeout in error, got: {message}")
        return
    raise RuntimeError("Expected connection failure")


def test_get_camera_image_requires_connection():
    client = RealAirSimClient()
    try:
        client.get_camera_image()
    except Exception as error:
        if "not connected" not in str(error):
            raise RuntimeError("Expected not connected message")
        return
    raise RuntimeError("Expected get_camera_image() to fail before connection")


def test_disconnect_does_not_control_or_close_environment():
    fake_module = FakeAirSimModule()
    original_wait = airsim_real._wait_for_tcp_port
    airsim_real._wait_for_tcp_port = lambda *args, **kwargs: None
    try:
        client = RealAirSimClient(airsim_module=fake_module)
        client.connect()
        client.disconnect()
    finally:
        airsim_real._wait_for_tcp_port = original_wait

    fake_client = fake_module.last_client
    if fake_client.control_calls:
        raise RuntimeError(f"Unexpected control calls: {fake_client.control_calls}")
    if client.is_connected:
        raise RuntimeError("Expected client to be disconnected")


class FakeAirSimModule:
    def __init__(self):
        self.last_client = None

    def MultirotorClient(self, ip, port, timeout_value):
        self.last_client = FakeMultirotorClient(ip, port, timeout_value)
        return self.last_client

    def to_eularian_angles(self, orientation):
        return 0.0, 0.0, orientation.yaw


class FakeMultirotorClient:
    def __init__(self, ip, port, timeout_value):
        self.ip = ip
        self.port = port
        self.timeout_value = timeout_value
        self.ping_count = 0
        self.state_count = 0
        self.control_calls = []

    def ping(self):
        self.ping_count += 1
        return True

    def getMultirotorState(self, vehicle_name=""):
        self.state_count += 1
        return FakeState()

    def getClientVersion(self):
        return 1

    def getServerVersion(self):
        return 1

    def enableApiControl(self, *args, **kwargs):
        self.control_calls.append(("enableApiControl", args, kwargs))

    def armDisarm(self, *args, **kwargs):
        self.control_calls.append(("armDisarm", args, kwargs))

    def reset(self):
        self.control_calls.append(("reset", (), {}))


class FakeState:
    def __init__(self):
        self.kinematics_estimated = FakeKinematics()


class FakeKinematics:
    def __init__(self):
        self.position = FakePosition()
        self.orientation = FakeOrientation()


class FakePosition:
    x_val = 1.5
    y_val = -2.5
    z_val = -3.25


class FakeOrientation:
    yaw = 1.25


def main():
    cases = [
        ("Stage 2A config fields are valid", test_stage_2a_config_fields_are_valid),
        ("missing directory fails clearly", test_missing_directory_fails_clearly),
        ("empty directory raises NotFound", test_empty_directory_raises_not_found),
        ("helper executables are not selected", test_helper_exes_are_not_selected),
        ("unique valid exe is found", test_unique_valid_exe_is_found),
        ("ambiguous candidates raise error", test_ambiguous_candidates_raise_error),
        ("RealAirSimClient initializes without connecting", test_real_client_initializes_without_connecting),
        ("Fake AirSim client connects and reads state", test_fake_airsim_client_connects_and_reads_state),
        ("DroneState mapping is correct", test_drone_state_mapping_is_correct),
        ("connection failure mentions host port timeout", test_connection_failure_mentions_host_port_timeout),
        ("get_camera_image requires connection", test_get_camera_image_requires_connection),
        ("disconnect does not control or close environment", test_disconnect_does_not_control_or_close_environment),
    ]

    passed = 0
    failed = 0

    for case_name, case_fn in cases:
        if run_case(case_name, case_fn):
            passed += 1
        else:
            failed += 1

    print(f"[SUMMARY] {passed} passed, {failed} failed")

    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
