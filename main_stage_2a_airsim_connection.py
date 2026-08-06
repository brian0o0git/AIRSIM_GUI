from __future__ import annotations

from config import STAGE_2A_AIRSIM_CONNECTION_CONFIG
from src import RealAirSimClient, discover_airsim_executable, launch_airsim_environment
from src.airsim_real import is_rpc_port_open


def main() -> None:
    config = STAGE_2A_AIRSIM_CONNECTION_CONFIG
    print("[STAGE] Stage 2A AirSim Connection", flush=True)
    print(f"[ENV] directory={config.environment_dir}", flush=True)
    print(f"[ENV] executable={config.environment_executable}", flush=True)
    print(f"[ENV] auto_launch={config.auto_launch_environment}", flush=True)
    print(f"[RPC] host={config.host}", flush=True)
    print(f"[RPC] port={config.port}", flush=True)

    _validate_environment(config)

    already_running = is_rpc_port_open(config.host, config.port)
    launched_by_this_process = False
    process = None
    print(f"[RPC] already_running={already_running}", flush=True)

    if not already_running and config.auto_launch_environment:
        process = launch_airsim_environment(
            config.environment_executable,
            working_directory=config.environment_executable.parent,
        )
        launched_by_this_process = True
        print(f"[ENV] launched_pid={process.pid}", flush=True)
    elif not already_running:
        raise RuntimeError("AirSim RPC is not running and auto_launch_environment is False.")

    print(f"[RPC] launched_by_this_process={launched_by_this_process}", flush=True)

    client = RealAirSimClient(
        host=config.host,
        port=config.port,
        vehicle_name=config.vehicle_name,
        rpc_startup_timeout_seconds=config.rpc_startup_timeout_seconds,
        rpc_poll_interval_seconds=config.rpc_poll_interval_seconds,
    )
    client.connect()
    state = client.get_drone_state()

    print(f"[CONNECTED] {client.is_connected}", flush=True)
    print(f"[CLIENT] version={client.get_client_version()}", flush=True)
    print(f"[SERVER] version={client.get_server_version()}", flush=True)
    print(f"[VEHICLE] name={state.vehicle_name}", flush=True)
    print(f"[STATE] position_x={state.position_xyz[0]}", flush=True)
    print(f"[STATE] position_y={state.position_xyz[1]}", flush=True)
    print(f"[STATE] position_z={state.position_xyz[2]}", flush=True)
    print(f"[STATE] yaw={state.orientation_yaw}", flush=True)
    print("[SAFETY] api_control_enabled_by_stage_2a=False", flush=True)
    print("[SAFETY] arm_or_takeoff_command_sent=False", flush=True)

    client.disconnect()
    if process is not None and config.close_environment_on_exit:
        process.terminate()


def _validate_environment(config) -> None:
    if not config.environment_dir.is_dir():
        raise FileNotFoundError(f"AirSim environment directory not found: {config.environment_dir}")

    discovered = discover_airsim_executable(config.environment_dir)
    if discovered.resolve() != config.environment_executable.resolve():
        raise RuntimeError(
            "Configured AirSim executable does not match discovered executable: "
            f"configured={config.environment_executable}, discovered={discovered}"
        )

    if not config.environment_executable.is_file():
        raise FileNotFoundError(f"AirSim executable not found: {config.environment_executable}")

    if config.environment_executable.suffix.lower() != ".exe":
        raise RuntimeError(f"AirSim executable must be an .exe: {config.environment_executable}")

    if not config.host:
        raise RuntimeError("AirSim RPC host must not be empty")

    if not 1 <= config.port <= 65535:
        raise RuntimeError(f"AirSim RPC port out of range: {config.port}")

    if config.rpc_startup_timeout_seconds <= 0:
        raise RuntimeError("AirSim RPC timeout must be greater than 0")

    if config.rpc_poll_interval_seconds <= 0:
        raise RuntimeError("AirSim RPC poll interval must be greater than 0")

    if config.rpc_poll_interval_seconds > config.rpc_startup_timeout_seconds:
        raise RuntimeError("AirSim RPC poll interval must not exceed timeout")


if __name__ == "__main__":
    main()
