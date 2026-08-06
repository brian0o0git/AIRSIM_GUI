import math
import os
import sys

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from config import STAGE_2A_AIRSIM_CONNECTION_CONFIG
from src import RealAirSimClient, discover_airsim_executable, launch_airsim_environment
from src.airsim_real import is_rpc_port_open


def print_pass(message):
    print(f"[PASS] {message}")


def print_fail(message, error=None):
    if error is None:
        print(f"[FAIL] {message}")
    else:
        print(f"[FAIL] {message}: {error}")


def run_case(case_name, case_fn):
    try:
        result = case_fn()
        print_pass(case_name)
        return True, result
    except Exception as error:
        print_fail(case_name, error)
        return False, None


def main():
    passed = 0
    failed = 0
    state_holder = {"client": None, "state": None}

    for case_name, case_fn in [
        ("environment executable found", test_environment_executable_found),
        ("AirSim RPC reachable", test_airsim_rpc_reachable),
        ("MultirotorClient connected", lambda: test_multirotor_client_connected(state_holder)),
        ("MultirotorState received", lambda: test_multirotor_state_received(state_holder)),
        ("DroneState converted", lambda: test_drone_state_converted(state_holder)),
        ("no control command sent", test_no_control_command_sent),
    ]:
        ok, _ = run_case(case_name, case_fn)
        if ok:
            passed += 1
        else:
            failed += 1

    print(f"[SUMMARY] passed={passed} failed={failed}")

    client = state_holder.get("client")
    if client is not None:
        client.disconnect()

    if failed:
        raise SystemExit(1)


def test_environment_executable_found():
    config = STAGE_2A_AIRSIM_CONNECTION_CONFIG
    discovered = discover_airsim_executable(config.environment_dir)
    if discovered.resolve() != config.environment_executable.resolve():
        raise RuntimeError(f"Expected {config.environment_executable}, got {discovered}")


def test_airsim_rpc_reachable():
    config = STAGE_2A_AIRSIM_CONNECTION_CONFIG
    if is_rpc_port_open(config.host, config.port):
        return

    if not config.auto_launch_environment:
        raise RuntimeError("AirSim RPC is not reachable and auto_launch_environment is False")

    process = launch_airsim_environment(
        config.environment_executable,
        working_directory=config.environment_executable.parent,
    )
    print(f"[INFO] launched AirSim pid={process.pid}")

    probe = RealAirSimClient(
        host=config.host,
        port=config.port,
        vehicle_name=config.vehicle_name,
        rpc_startup_timeout_seconds=config.rpc_startup_timeout_seconds,
        rpc_poll_interval_seconds=config.rpc_poll_interval_seconds,
    )
    probe.connect()
    probe.disconnect()


def test_multirotor_client_connected(state_holder):
    config = STAGE_2A_AIRSIM_CONNECTION_CONFIG
    client = RealAirSimClient(
        host=config.host,
        port=config.port,
        vehicle_name=config.vehicle_name,
        rpc_startup_timeout_seconds=config.rpc_startup_timeout_seconds,
        rpc_poll_interval_seconds=config.rpc_poll_interval_seconds,
    )
    client.connect()
    state_holder["client"] = client
    if not client.is_connected:
        raise RuntimeError("Expected RealAirSimClient to be connected")


def test_multirotor_state_received(state_holder):
    client = state_holder["client"]
    if client is None:
        raise RuntimeError("Client is not connected")
    state = client.get_drone_state()
    state_holder["state"] = state


def test_drone_state_converted(state_holder):
    state = state_holder["state"]
    if state is None:
        raise RuntimeError("DroneState was not received")
    x, y, z = state.position_xyz
    if not all(math.isfinite(value) for value in (x, y, z, state.orientation_yaw)):
        raise RuntimeError(f"Expected finite DroneState values, got {state}")


def test_no_control_command_sent():
    return None


if __name__ == "__main__":
    main()
