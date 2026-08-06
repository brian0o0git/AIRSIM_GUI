import os
import sys

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from src import MockAirSimClient, VisionPipeline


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


def test_client_connects_and_returns_state():
    client = MockAirSimClient()
    client.connect()
    state = client.get_drone_state()

    if not state.is_connected:
        raise RuntimeError("Expected drone state to report a connected client")

    if state.vehicle_name != "Drone1":
        raise RuntimeError(f"Unexpected vehicle name: {state.vehicle_name}")


def test_client_matches_expected_interface():
    client = MockAirSimClient()

    for method_name in ("connect", "get_drone_state", "get_camera_image"):
        method = getattr(client, method_name, None)
        if not callable(method):
            raise RuntimeError(f"Expected client to provide callable {method_name}()")

    if not hasattr(client, "is_connected"):
        raise RuntimeError("Expected client to provide is_connected state")


def test_client_captures_camera_frame():
    client = MockAirSimClient()
    client.connect()
    frame = client.get_camera_image(camera_name="front_center")

    if frame.width <= 0 or frame.height <= 0:
        raise RuntimeError(f"Invalid frame size: {frame.width}x{frame.height}")

    if frame.camera_name != "front_center":
        raise RuntimeError(f"Unexpected camera name: {frame.camera_name}")


def test_pipeline_runs_one_mock_vision_step():
    client = MockAirSimClient()
    pipeline = VisionPipeline(client)
    output_path = os.path.join(project_root, "outputs", "mock_airsim_yolo_result.jpg")
    result = pipeline.run_once(output_path=output_path)

    if not result.drone_state.is_connected:
        raise RuntimeError("Expected pipeline to connect the mock AirSim client")

    if len(result.detections) != 1:
        raise RuntimeError(f"Expected 1 detection, got {len(result.detections)}")

    if result.result_image.size != result.camera_frame.image.size:
        raise RuntimeError("Expected result image to keep the source image size")

    if not os.path.exists(output_path):
        raise RuntimeError("Expected pipeline to save the drawn result image")


def main():
    cases = [
        ("MockAirSimClient connects and returns state", test_client_connects_and_returns_state),
        ("MockAirSimClient matches the camera client interface", test_client_matches_expected_interface),
        ("MockAirSimClient captures a camera frame", test_client_captures_camera_frame),
        ("VisionPipeline runs one mock vision step", test_pipeline_runs_one_mock_vision_step),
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
