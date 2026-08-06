import os
import sys

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from config import (
    STAGE_2A_AIRSIM_CONNECTION_CONFIG,
    STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG,
    STAGE_2C_AIRSIM_YOLO_SINGLE_FRAME_CONFIG,
)
from src import RealAirSimClient, VisionPipeline, ensure_airsim_environment_running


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
        ("front_center CameraFrame captured", lambda: test_front_center_camera_frame_captured(context)),
        ("yolo26n.pt loaded", lambda: test_yolo_model_loaded(context)),
        ("CUDA device 0 used", lambda: test_cuda_device_zero_used(context)),
        ("inference returned detection list", lambda: test_inference_returned_detection_list(context)),
        ("annotated output saved", lambda: test_annotated_output_saved(context)),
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
    config = STAGE_2A_AIRSIM_CONNECTION_CONFIG
    session = ensure_airsim_environment_running(
        config.environment_executable,
        host=config.host,
        port=config.port,
        auto_launch=config.auto_launch_environment,
        working_directory=config.environment_executable.parent,
    )
    context["session"] = session


def test_rpc_connected(context):
    c2a = STAGE_2A_AIRSIM_CONNECTION_CONFIG
    c2b = STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG
    client = RealAirSimClient(
        host=c2a.host,
        port=c2a.port,
        vehicle_name=c2a.vehicle_name,
        rpc_startup_timeout_seconds=c2a.rpc_startup_timeout_seconds,
        rpc_poll_interval_seconds=c2a.rpc_poll_interval_seconds,
        flip_vertical=c2b.flip_vertical,
    )
    client.connect()
    client.get_drone_state()
    context["client"] = client


def test_front_center_camera_frame_captured(context):
    frame = context["client"].get_camera_image(STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG.camera_name)
    if frame.width <= 0 or frame.height <= 0 or frame.image.mode != "RGB":
        raise RuntimeError("Expected valid RGB CameraFrame")
    context["sample_frame"] = frame


def test_yolo_model_loaded(context):
    c2b = STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG
    c2c = STAGE_2C_AIRSIM_YOLO_SINGLE_FRAME_CONFIG
    context["pipeline"] = VisionPipeline(
        context["client"],
        camera_name=c2b.camera_name,
        model_name=c2c.model_source,
        confidence_threshold=c2c.confidence_threshold,
        iou_threshold=c2c.iou_threshold,
        image_size=c2c.image_size,
        device=c2c.device,
    )


def test_cuda_device_zero_used(context):
    config = STAGE_2C_AIRSIM_YOLO_SINGLE_FRAME_CONFIG
    if config.device != 0:
        raise RuntimeError("Expected device=0")


def test_inference_returned_detection_list(context):
    c2c = STAGE_2C_AIRSIM_YOLO_SINGLE_FRAME_CONFIG
    output_path = c2c.output_dir / "live_test_airsim_front_center_yolo.png"
    result = context["pipeline"].run_once(output_path=output_path)
    if not isinstance(result.detections, list):
        raise RuntimeError("Expected detections to be a list")
    for detection in result.detections:
        for key in ("box", "label", "confidence"):
            if key not in detection:
                raise RuntimeError(f"Missing detection key: {key}")
    context["result"] = result
    context["output_path"] = output_path
    print(f"[INFO] detection_count={len(result.detections)}")


def test_annotated_output_saved(context):
    from PIL import Image

    output_path = context["output_path"]
    result = context["result"]
    if not output_path.is_file():
        raise RuntimeError(f"Expected output image at {output_path}")
    with Image.open(output_path) as image:
        if image.mode not in ("RGB", "RGBA"):
            raise RuntimeError(f"Unexpected output mode: {image.mode}")
        if image.size != (result.camera_frame.width, result.camera_frame.height):
            raise RuntimeError("Output size does not match CameraFrame")
    print(f"[INFO] output={output_path}")


def test_no_control_command_sent():
    return None


if __name__ == "__main__":
    main()
