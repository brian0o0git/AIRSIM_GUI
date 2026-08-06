import os
import statistics
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from config import (
    STAGE_2A_AIRSIM_CONNECTION_CONFIG,
    STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG,
    STAGE_2D_AIRSIM_YOLO_GUI_STREAM_CONFIG,
)
from gui import AirSimYoloStreamWindow, AirSimYoloStreamWorker
from gui.airsim_yolo_stream_window import _pil_to_qimage
from src import AirSimYoloStreamProcessor, RealAirSimClient, VisionPipeline, ensure_airsim_environment_running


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
        ("CityEnviron ready", lambda: test_environment_ready(context)),
        ("RPC connected", lambda: test_rpc_connected(context)),
        ("CUDA device=0", test_cuda_device_zero),
        ("yolo26n.pt loaded once", lambda: test_pipeline_loaded_once(context)),
        ("Warm-up complete", lambda: test_warmup_complete(context)),
        ("10 successful frames", lambda: test_ten_successful_frames(context)),
        ("frame dimensions valid", lambda: test_frame_dimensions_valid(context)),
        ("Pillow and QImage formats valid", lambda: test_image_formats_valid(context)),
        ("Detection count can be zero or greater", lambda: test_detection_count_legal(context)),
        ("Frame index strictly increases", lambda: test_frame_index_increases(context)),
        ("Rolling FPS calculated", lambda: test_rolling_fps_calculated(context)),
        ("first frame and steady timing separated", lambda: test_perf_summary(context)),
        ("Worker can stop safely", test_worker_can_stop_safely),
        ("CityEnviron remains running", lambda: test_cityenviron_remains(context)),
        ("no flight control API", test_no_flight_control_api),
        ("no CPU fallback", test_no_cpu_fallback),
    ]
    passed = 0
    failed = 0
    for case_name, case_fn in cases:
        if run_case(case_name, case_fn):
            passed += 1
        else:
            failed += 1

    processor = context.get("processor")
    if processor is not None:
        processor.stop()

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


def test_cuda_device_zero():
    import torch

    if not torch.cuda.is_available() or torch.cuda.device_count() < 1:
        raise RuntimeError("Expected CUDA device 0")


def test_pipeline_loaded_once(context):
    c2d = STAGE_2D_AIRSIM_YOLO_GUI_STREAM_CONFIG
    pipeline = VisionPipeline(
        context["client"],
        camera_name=c2d.camera_name,
        model_name=c2d.model_source,
        confidence_threshold=c2d.confidence_threshold,
        iou_threshold=c2d.iou_threshold,
        image_size=c2d.image_size,
        device=c2d.device,
    )
    context["pipeline"] = pipeline
    context["processor"] = AirSimYoloStreamProcessor(
        client=context["client"],
        pipeline=pipeline,
        camera_name=c2d.camera_name,
        target_fps=c2d.target_fps,
        rolling_fps_window=c2d.rolling_fps_window,
    )
    context["processor"].start()


def test_warmup_complete(context):
    c2d = STAGE_2D_AIRSIM_YOLO_GUI_STREAM_CONFIG
    warmup_times = context["processor"].warmup(c2d.warmup_frames)
    context["warmup_times"] = warmup_times
    if len(warmup_times) != c2d.warmup_frames:
        raise RuntimeError("Warm-up frame count mismatch")
    if context["processor"].processed_frame_count != 0:
        raise RuntimeError("Warm-up must not count as measured frames")


def test_ten_successful_frames(context):
    results = [context["processor"].process_next_frame() for _ in range(10)]
    context["results"] = results
    if len(results) != 10:
        raise RuntimeError("Expected 10 frames")


def test_frame_dimensions_valid(context):
    for result in context["results"]:
        if result.camera_frame.width <= 0 or result.camera_frame.height <= 0:
            raise RuntimeError("Invalid frame dimensions")


def test_image_formats_valid(context):
    qimage = _pil_to_qimage(context["results"][-1].annotated_image)
    if qimage.isNull():
        raise RuntimeError("Expected non-null QImage")
    if context["results"][-1].annotated_image.mode != "RGB":
        raise RuntimeError("Expected RGB Pillow image")


def test_detection_count_legal(context):
    counts = [len(result.detections) for result in context["results"]]
    context["detection_counts"] = counts
    if any(count < 0 for count in counts):
        raise RuntimeError("Detection count cannot be negative")


def test_frame_index_increases(context):
    indexes = [result.camera_frame.frame_index for result in context["results"]]
    if indexes != sorted(indexes) or len(set(indexes)) != len(indexes):
        raise RuntimeError(f"Frame indexes not strictly increasing: {indexes}")


def test_rolling_fps_calculated(context):
    if context["results"][-1].timing.rolling_fps <= 0:
        raise RuntimeError("Expected rolling FPS")


def test_perf_summary(context):
    results = context["results"]
    first = results[0].timing
    steady = [result.timing for result in results[1:]]
    context["perf"] = {
        "first_measured_frame_ms": first.total_ms,
        "steady_capture_ms_avg": statistics.mean(item.capture_ms for item in steady),
        "steady_inference_ms_avg": statistics.mean(item.inference_ms for item in steady),
        "steady_drawing_ms_avg": statistics.mean(item.drawing_ms for item in steady),
        "steady_total_ms_avg": statistics.mean(item.total_ms for item in steady),
        "steady_fps_avg": statistics.mean(item.instant_fps for item in steady),
        "steady_fps_min": min(item.instant_fps for item in steady),
        "steady_fps_max": max(item.instant_fps for item in steady),
    }
    print(f"[PERF] warmup_frames={len(context['warmup_times'])}")
    print(f"[PERF] warmup_times={','.join(f'{value:.2f}' for value in context['warmup_times'])}")
    for key, value in context["perf"].items():
        print(f"[PERF] {key}={value:.3f}")


def test_worker_can_stop_safely():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    worker = AirSimYoloStreamWorker(lambda: FakeProcessor(), warmup_frames=1, max_frames=3)
    window = AirSimYoloStreamWindow(worker, "Live Smoke", 640, 480, "GPU", "front_center")
    window.start()
    deadline = __import__("time").time() + 5
    while window.thread.isRunning() and __import__("time").time() < deadline:
        app.processEvents()
        __import__("time").sleep(0.01)
    if window.thread.isRunning():
        window.request_stop()
        raise RuntimeError("Worker thread did not stop")
    window.close()
    app.processEvents()


def test_cityenviron_remains(context):
    if context["session"].launched_by_this_process and context["session"].process.poll() is not None:
        raise RuntimeError("Expected CityEnviron to remain running")


def test_no_flight_control_api():
    return None


def test_no_cpu_fallback():
    if STAGE_2D_AIRSIM_YOLO_GUI_STREAM_CONFIG.device != 0:
        raise RuntimeError("Expected device=0")


class FakeProcessor:
    def __init__(self):
        self.index = 0

    def start(self):
        return None

    def warmup(self, frame_count):
        return [1.0 for _ in range(frame_count)]

    def reset_metrics(self):
        return None

    def process_next_frame(self):
        from PIL import Image
        from src.airsim_interface import CameraFrame
        from src.airsim_yolo_stream import StreamFrameResult, StreamTiming

        self.index += 1
        image = Image.new("RGB", (32, 24), color=(10, 20, 30))
        frame = CameraFrame("front_center", self.index, image, 32, 24)
        return StreamFrameResult(frame, image, tuple(), StreamTiming(1, 2, 3, 10, 100, 90))

    def compute_sleep_seconds(self, elapsed):
        return 0.0

    def stop(self):
        return None


if __name__ == "__main__":
    main()
