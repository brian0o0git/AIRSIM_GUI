import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from config import STAGE_2C_AIRSIM_YOLO_SINGLE_FRAME_CONFIG
from src.airsim_interface import CameraFrame, DroneState
from src.vision_pipeline import VisionPipeline
from yolo.model import load_model
from yolo.inference import infer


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


def make_image(size=(64, 48), color=(40, 80, 120)):
    from PIL import Image

    return Image.new("RGB", size, color=color)


def test_stage_2c_config_is_valid():
    config = STAGE_2C_AIRSIM_YOLO_SINGLE_FRAME_CONFIG
    if config.model_source != "yolo26n.pt":
        raise RuntimeError("Expected yolo26n.pt")
    if config.device != 0:
        raise RuntimeError("Expected device=0")
    if not 0 <= config.confidence_threshold <= 1 or not 0 <= config.iou_threshold <= 1:
        raise RuntimeError("Expected confidence and IoU thresholds between 0 and 1")
    if config.image_size <= 0:
        raise RuntimeError("Expected positive image_size")
    if not config.output_filename.endswith(".png"):
        raise RuntimeError("Expected PNG output")


def test_gpu_guard_fails_without_cuda():
    import main_stage_2c_airsim_yolo_single_frame as main_stage_2c

    original_torch = sys.modules.get("torch")
    sys.modules["torch"] = FakeTorch(cuda_available=False)
    try:
        try:
            main_stage_2c._require_cuda_device(0)
        except RuntimeError as error:
            if "CUDA" not in str(error):
                raise RuntimeError("Expected CUDA error")
            return
        raise RuntimeError("Expected GPU guard to fail")
    finally:
        if original_torch is None:
            sys.modules.pop("torch", None)
        else:
            sys.modules["torch"] = original_torch


def test_airsim_camera_and_pipeline_compose():
    client = FakeAirSimClient()
    pipeline = VisionPipeline(client)
    result = pipeline.run_once()
    if result.camera_frame.camera_name != "front_center":
        raise RuntimeError("Expected front_center CameraFrame")


def test_detection_format_is_unified():
    detections = run_pipeline_with_detections([sample_detection()])
    detection = detections[0]
    for key in ("box", "label", "confidence"):
        if key not in detection:
            raise RuntimeError(f"Missing key {key}")


def test_zero_detection_is_legal_and_saves_output():
    with TemporaryDirectory() as temp_dir:
        output_path = Path(temp_dir) / "nested" / "result.png"
        result = run_pipeline_with_patched_detections([], output_path)
        if result.detections != []:
            raise RuntimeError("Expected zero detections")
        if not output_path.is_file():
            raise RuntimeError("Expected output file")
        if result.result_image.size != result.camera_frame.image.size:
            raise RuntimeError("Expected output size to match input")


def test_single_detection_draws_box():
    with TemporaryDirectory() as temp_dir:
        output_path = Path(temp_dir) / "result.png"
        result = run_pipeline_with_patched_detections([sample_detection()], output_path)
        if not output_path.is_file():
            raise RuntimeError("Expected output file")
        if result.result_image.tobytes() == result.camera_frame.image.tobytes():
            raise RuntimeError("Expected annotated image to differ from original")


def test_multiple_detections_are_preserved():
    detections = [
        sample_detection(label="person"),
        sample_detection(label="car", box=[20, 20, 50, 40], confidence=0.8),
    ]
    result_detections = run_pipeline_with_detections(detections)
    if len(result_detections) != 2:
        raise RuntimeError("Expected two detections")


def test_output_size_and_mode_are_rgb():
    with TemporaryDirectory() as temp_dir:
        output_path = Path(temp_dir) / "result.png"
        result = run_pipeline_with_patched_detections([sample_detection()], output_path)
        if result.result_image.mode != "RGB":
            raise RuntimeError("Expected RGB output")
        if result.result_image.size != result.camera_frame.image.size:
            raise RuntimeError("Expected output size to match input")


def test_output_directory_is_created():
    with TemporaryDirectory() as temp_dir:
        output_path = Path(temp_dir) / "new" / "folder" / "result.png"
        run_pipeline_with_patched_detections([], output_path)
        if not output_path.is_file():
            raise RuntimeError("Expected output directory to be created")


def test_detection_box_coordinates_are_int_compatible():
    detection = sample_detection()
    box = detection["box"]
    if len(box) != 4:
        raise RuntimeError("Expected box length 4")
    [int(value) for value in box]


def test_vision_pipeline_passes_device_zero():
    import src.vision_pipeline as vision_pipeline

    calls = {}
    original_infer = vision_pipeline.infer

    def fake_infer(model, image, **kwargs):
        calls["kwargs"] = kwargs
        return []

    vision_pipeline.infer = fake_infer
    try:
        pipeline = VisionPipeline(FakeAirSimClient(), device=0)
        pipeline.run_once()
    finally:
        vision_pipeline.infer = original_infer

    if calls["kwargs"]["device"] != 0:
        raise RuntimeError(f"Expected device=0, got {calls['kwargs']['device']}")


def test_stage_2c_uses_drawing_not_result_plot():
    import src.vision_pipeline as vision_pipeline

    calls = {"draw": 0}
    original_draw = vision_pipeline.draw
    vision_pipeline.draw = lambda image, detections, output_path=None: calls.__setitem__("draw", calls["draw"] + 1) or image.copy()
    try:
        pipeline = VisionPipeline(FakeAirSimClient())
        pipeline.run_once()
    finally:
        vision_pipeline.draw = original_draw

    if calls["draw"] != 1:
        raise RuntimeError("Expected VisionPipeline to call existing drawing function")


def test_no_flight_control_side_effects():
    client = FakeAirSimClient()
    pipeline = VisionPipeline(client)
    pipeline.run_once()
    if client.control_calls:
        raise RuntimeError(f"Unexpected control calls: {client.control_calls}")


def test_stage_2b_camera_contract_still_works():
    client = FakeAirSimClient()
    frame = client.get_camera_image("front_center")
    if frame.image.mode != "RGB" or frame.width <= 0 or frame.height <= 0:
        raise RuntimeError("Expected valid CameraFrame")


def test_stage_1_yolo_api_still_exists():
    model = load_model()
    detections = infer(model, make_image())
    if not isinstance(detections, list):
        raise RuntimeError("Expected unified infer() to return a list")


def run_pipeline_with_detections(detections):
    return run_pipeline_with_patched_detections(detections).detections


def run_pipeline_with_patched_detections(detections, output_path=None):
    import src.vision_pipeline as vision_pipeline

    original_infer = vision_pipeline.infer
    vision_pipeline.infer = lambda *args, **kwargs: list(detections)
    try:
        pipeline = VisionPipeline(FakeAirSimClient())
        return pipeline.run_once(output_path=output_path)
    finally:
        vision_pipeline.infer = original_infer


def sample_detection(label="person", box=None, confidence=0.91):
    return {
        "box": box or [5, 5, 30, 25],
        "label": label,
        "confidence": confidence,
    }


class FakeTorch:
    def __init__(self, cuda_available=True):
        self.__version__ = "fake"
        self.version = type("Version", (), {"cuda": "fake"})()
        self.cuda = FakeCuda(cuda_available)


class FakeCuda:
    def __init__(self, available):
        self.available = available

    def is_available(self):
        return self.available

    def device_count(self):
        return 1 if self.available else 0

    def get_device_name(self, device):
        return f"Fake GPU {device}"


class FakeAirSimClient:
    def __init__(self):
        self.is_connected = False
        self.control_calls = []
        self.frame_index = 0

    def connect(self):
        self.is_connected = True

    def get_drone_state(self):
        return DroneState(
            vehicle_name="FakeDrone",
            is_connected=True,
            position_xyz=(0.0, 0.0, 0.0),
            orientation_yaw=0.0,
        )

    def get_camera_image(self, camera_name="front_center"):
        self.frame_index += 1
        image = make_image()
        return CameraFrame(
            camera_name=camera_name,
            frame_index=self.frame_index,
            image=image,
            width=image.width,
            height=image.height,
        )

    def enableApiControl(self, *args, **kwargs):
        self.control_calls.append(("enableApiControl", args, kwargs))

    def armDisarm(self, *args, **kwargs):
        self.control_calls.append(("armDisarm", args, kwargs))

    def takeoffAsync(self, *args, **kwargs):
        self.control_calls.append(("takeoffAsync", args, kwargs))

    def moveByVelocityAsync(self, *args, **kwargs):
        self.control_calls.append(("moveByVelocityAsync", args, kwargs))

    def reset(self):
        self.control_calls.append(("reset", (), {}))


def main():
    cases = [
        ("Stage 2C config is valid", test_stage_2c_config_is_valid),
        ("GPU guard fails without CUDA", test_gpu_guard_fails_without_cuda),
        ("AirSim camera and pipeline compose", test_airsim_camera_and_pipeline_compose),
        ("Detection format is unified", test_detection_format_is_unified),
        ("zero Detection is legal and saves output", test_zero_detection_is_legal_and_saves_output),
        ("single Detection draws box", test_single_detection_draws_box),
        ("multiple Detections are preserved", test_multiple_detections_are_preserved),
        ("output size and mode are RGB", test_output_size_and_mode_are_rgb),
        ("output directory is created", test_output_directory_is_created),
        ("Detection box coordinates are int compatible", test_detection_box_coordinates_are_int_compatible),
        ("VisionPipeline passes device zero", test_vision_pipeline_passes_device_zero),
        ("Stage 2C uses drawing not result.plot", test_stage_2c_uses_drawing_not_result_plot),
        ("no flight control side effects", test_no_flight_control_side_effects),
        ("Stage 2B camera contract still works", test_stage_2b_camera_contract_still_works),
        ("Stage 1 YOLO API still exists", test_stage_1_yolo_api_still_exists),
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
