from __future__ import annotations

import os
import time

from config import STAGE_2A_AIRSIM_CONNECTION_CONFIG, STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG
from src import RealAirSimClient, discover_airsim_executable, ensure_airsim_environment_running


def main() -> None:
    connection_config = STAGE_2A_AIRSIM_CONNECTION_CONFIG
    rgb_config = STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG
    _validate_config(connection_config, rgb_config)

    print("[STAGE] Stage 2B AirSim RGB Capture", flush=True)
    print(f"[ENV] executable={connection_config.environment_executable}", flush=True)
    print(f"[RPC] host={connection_config.host}", flush=True)
    print(f"[RPC] port={connection_config.port}", flush=True)
    print(f"[CAMERA] requested={rgb_config.camera_name}", flush=True)
    print(f"[CAMERA] image_type={rgb_config.image_type_name}", flush=True)
    print(f"[CAMERA] compress={rgb_config.compress}", flush=True)
    print(f"[CAMERA] pixels_as_float={rgb_config.pixels_as_float}", flush=True)

    session = ensure_airsim_environment_running(
        connection_config.environment_executable,
        host=connection_config.host,
        port=connection_config.port,
        auto_launch=connection_config.auto_launch_environment,
        working_directory=connection_config.environment_executable.parent,
    )
    print(f"[ENV] already_running={session.already_running}", flush=True)
    print(f"[ENV] launched_by_this_process={session.launched_by_this_process}", flush=True)

    client = RealAirSimClient(
        host=connection_config.host,
        port=connection_config.port,
        vehicle_name=connection_config.vehicle_name,
        rpc_startup_timeout_seconds=connection_config.rpc_startup_timeout_seconds,
        rpc_poll_interval_seconds=connection_config.rpc_poll_interval_seconds,
        flip_vertical=rgb_config.flip_vertical,
    )
    client.connect()
    client.get_drone_state()
    camera_info = client.get_camera_info(rgb_config.camera_name)
    print(f"[CAMERA] fov={getattr(camera_info, 'fov', 'unavailable')}", flush=True)

    started_at = time.perf_counter()
    frame = client.get_camera_image(rgb_config.camera_name)
    elapsed_ms = (time.perf_counter() - started_at) * 1000

    output_path = rgb_config.output_dir / rgb_config.output_filename
    output_path.parent.mkdir(parents=True, exist_ok=True)
    frame.image.save(output_path)
    _verify_saved_image(output_path, frame)

    print("[CAPTURE] success=True", flush=True)
    print(f"[CAPTURE] camera={frame.camera_name}", flush=True)
    print(f"[CAPTURE] frame_index={frame.frame_index}", flush=True)
    print(f"[CAPTURE] width={frame.width}", flush=True)
    print(f"[CAPTURE] height={frame.height}", flush=True)
    print(f"[CAPTURE] mode={frame.image.mode}", flush=True)
    print(f"[CAPTURE] elapsed_ms={elapsed_ms:.3f}", flush=True)
    print(f"[CAPTURE] flip_vertical={rgb_config.flip_vertical}", flush=True)
    print(f"[OUTPUT] path={output_path}", flush=True)
    print(f"[OUTPUT] exists={output_path.is_file()}", flush=True)
    print(f"[OUTPUT] bytes={output_path.stat().st_size}", flush=True)
    print("[SAFETY] api_control_enabled_by_stage_2b=False", flush=True)
    print("[SAFETY] arm_or_takeoff_command_sent=False", flush=True)
    print("[SAFETY] yolo_executed=False", flush=True)

    client.disconnect()
    if rgb_config.open_output_after_capture:
        os.startfile(output_path)


def _validate_config(connection_config, rgb_config) -> None:
    discovered = discover_airsim_executable(connection_config.environment_dir)
    if discovered.resolve() != connection_config.environment_executable.resolve():
        raise RuntimeError(
            f"Configured executable does not match discovered executable: {connection_config.environment_executable}"
        )
    if not rgb_config.camera_name:
        raise RuntimeError("Stage 2B camera_name must not be empty.")
    if rgb_config.image_type_name != "Scene":
        raise RuntimeError(f"Stage 2B only supports ImageType.Scene, got {rgb_config.image_type_name}")
    if rgb_config.pixels_as_float:
        raise RuntimeError("Stage 2B requires pixels_as_float=False.")
    if rgb_config.compress:
        raise RuntimeError("Stage 2B requires compress=False.")
    if rgb_config.external_camera:
        raise RuntimeError("Stage 2B requires external_camera=False.")
    if rgb_config.output_filename.lower().endswith(".png") is False:
        raise RuntimeError("Stage 2B output_filename must be .png.")


def _verify_saved_image(output_path, frame) -> None:
    from PIL import Image

    with Image.open(output_path) as image:
        if image.mode not in ("RGB", "RGBA"):
            raise RuntimeError(f"Unexpected saved image mode: {image.mode}")
        if image.size != (frame.width, frame.height):
            raise RuntimeError(f"Saved image size {image.size} does not match frame size {(frame.width, frame.height)}")


if __name__ == "__main__":
    main()
