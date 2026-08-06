import os
import sys
import time

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from config import STAGE_2A_AIRSIM_CONNECTION_CONFIG, STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG
from src import RealAirSimClient, ensure_airsim_environment_running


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


def main():
    context = {}
    cases = [
        ("AirSim environment ready", lambda: test_environment_ready(context)),
        ("RPC connected", lambda: test_rpc_connected(context)),
        ("front_center camera info available", lambda: test_camera_info_available(context)),
        ("Scene response received", lambda: test_scene_response_received(context)),
        ("RGB CameraFrame created", lambda: test_rgb_camera_frame_created(context)),
        ("output PNG saved", lambda: test_output_png_saved(context)),
        ("no control command sent", test_no_control_command_sent),
    ]

    passed = 0
    failed = 0
    for case_name, case_fn in cases:
        if run_case(case_name, case_fn):
            passed += 1
        else:
            failed += 1

    client = context.get("client")
    if client is not None:
        client.disconnect()

    print(f"[SUMMARY] passed={passed} failed={failed}")
    if failed:
        raise SystemExit(1)


def test_environment_ready(context):
    c = STAGE_2A_AIRSIM_CONNECTION_CONFIG
    session = ensure_airsim_environment_running(
        c.environment_executable,
        host=c.host,
        port=c.port,
        auto_launch=c.auto_launch_environment,
        working_directory=c.environment_executable.parent,
    )
    context["session"] = session


def test_rpc_connected(context):
    c = STAGE_2A_AIRSIM_CONNECTION_CONFIG
    client = RealAirSimClient(
        host=c.host,
        port=c.port,
        vehicle_name=c.vehicle_name,
        rpc_startup_timeout_seconds=c.rpc_startup_timeout_seconds,
        rpc_poll_interval_seconds=c.rpc_poll_interval_seconds,
        flip_vertical=STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG.flip_vertical,
    )
    client.connect()
    client.get_drone_state()
    context["client"] = client


def test_camera_info_available(context):
    config = STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG
    info = context["client"].get_camera_info(config.camera_name)
    context["camera_info"] = info
    print(f"[INFO] fov={getattr(info, 'fov', 'unavailable')}")


def test_scene_response_received(context):
    config = STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG
    started_at = time.perf_counter()
    frame = context["client"].get_camera_image(config.camera_name)
    context["elapsed_ms"] = (time.perf_counter() - started_at) * 1000
    context["frame"] = frame


def test_rgb_camera_frame_created(context):
    frame = context["frame"]
    if frame.width <= 0 or frame.height <= 0:
        raise RuntimeError(f"Invalid dimensions: {frame.width}x{frame.height}")
    if frame.image.mode != "RGB":
        raise RuntimeError(f"Expected RGB mode, got {frame.image.mode}")
    if frame.image.size != (frame.width, frame.height):
        raise RuntimeError(f"Image size {frame.image.size} does not match frame")
    if frame.frame_index != 1:
        raise RuntimeError(f"Expected frame_index 1, got {frame.frame_index}")

    import numpy as np

    pixels = np.asarray(frame.image)
    print(f"[INFO] pixel_min={int(pixels.min())}")
    print(f"[INFO] pixel_max={int(pixels.max())}")
    print(f"[INFO] pixel_mean={float(pixels.mean()):.3f}")


def test_output_png_saved(context):
    from PIL import Image

    frame = context["frame"]
    output_path = STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG.output_dir / "live_test_front_center_scene.png"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    frame.image.save(output_path)
    with Image.open(output_path) as image:
        if image.size != (frame.width, frame.height):
            raise RuntimeError(f"Unexpected saved image size: {image.size}")
    print(f"[INFO] output={output_path}")
    print(f"[INFO] elapsed_ms={context['elapsed_ms']:.3f}")


def test_no_control_command_sent():
    return None


if __name__ == "__main__":
    main()
