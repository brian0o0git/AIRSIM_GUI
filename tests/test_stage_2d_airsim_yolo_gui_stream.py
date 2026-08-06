import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from config import STAGE_2D_AIRSIM_YOLO_GUI_STREAM_CONFIG
from gui import AirSimYoloStreamWindow, AirSimYoloStreamWorker
from src import AirSimYoloStreamProcessor, StreamFrameResult, StreamTiming
from src.airsim_interface import CameraFrame, DroneState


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


def make_image(color=(20, 40, 60)):
    from PIL import Image

    return Image.new("RGB", (64, 48), color=color)


def make_result(frame_index=1, detections=None):
    image = make_image()
    frame = CameraFrame(
        camera_name="front_center",
        frame_index=frame_index,
        image=image,
        width=image.width,
        height=image.height,
    )
    return StreamFrameResult(
        camera_frame=frame,
        annotated_image=image.copy(),
        detections=tuple(detections or []),
        timing=StreamTiming(
            capture_ms=1.0,
            inference_ms=2.0,
            drawing_ms=3.0,
            total_ms=10.0,
            instant_fps=100.0,
            rolling_fps=90.0,
        ),
    )


def test_config_valid():
    config = STAGE_2D_AIRSIM_YOLO_GUI_STREAM_CONFIG
    if config.camera_name != "front_center":
        raise RuntimeError("Expected front_center camera")
    if config.model_source != "yolo26n.pt":
        raise RuntimeError("Expected yolo26n.pt")
    if config.device != 0:
        raise RuntimeError("Expected device=0")
    if config.target_fps <= 0 or config.warmup_frames < 1 or config.rolling_fps_window < 2:
        raise RuntimeError("Invalid timing config")
    if config.window_width <= 0 or config.window_height <= 0:
        raise RuntimeError("Invalid window dimensions")
    if not config.last_frame_filename.endswith(".png"):
        raise RuntimeError("Expected PNG last frame")


def test_processor_init_has_no_work():
    client = FakeClient(connected=False)
    pipeline = FakePipeline()
    processor = AirSimYoloStreamProcessor(client, pipeline, "front_center", 12.0, 30)
    if client.connect_count or pipeline.infer_count:
        raise RuntimeError("Processor __init__ should not connect or infer")
    if processor.is_running:
        raise RuntimeError("Processor should not be running after init")


def test_start_requires_connected_client():
    processor = AirSimYoloStreamProcessor(FakeClient(connected=False), FakePipeline(), "front_center", 12.0, 30)
    try:
        processor.start()
    except RuntimeError:
        return
    raise RuntimeError("Expected start() to require connected client")


def test_warmup_frame_count():
    processor = started_processor()
    timings = processor.warmup(3)
    if len(timings) != 3:
        raise RuntimeError(f"Expected 3 warmup frames, got {len(timings)}")


def test_warmup_not_in_rolling_fps():
    processor = started_processor()
    processor.warmup(2)
    if processor.processed_frame_count != 0:
        raise RuntimeError("Warm-up must not increase measured frame count")
    if processor._rolling_frame_seconds:
        raise RuntimeError("Warm-up must not affect rolling FPS")


def test_single_frame_returns_result():
    processor = started_processor()
    result = processor.process_next_frame()
    if not isinstance(result, StreamFrameResult):
        raise RuntimeError("Expected StreamFrameResult")


def test_detection_zero_is_legal():
    processor = started_processor(detections=[])
    result = processor.process_next_frame()
    if result.detections != ():
        raise RuntimeError("Expected empty detection tuple")


def test_timing_fields_non_negative():
    result = started_processor().process_next_frame()
    timing = result.timing
    if any(value < 0 for value in (timing.capture_ms, timing.inference_ms, timing.drawing_ms, timing.total_ms)):
        raise RuntimeError("Expected non-negative timing fields")


def test_rolling_fps_calculates():
    processor = started_processor()
    processor.process_next_frame()
    result = processor.process_next_frame()
    if result.timing.rolling_fps <= 0:
        raise RuntimeError("Expected rolling FPS")


def test_failure_returns_no_partial_success():
    processor = started_processor(fail=True)
    try:
        processor.process_next_frame()
    except RuntimeError:
        return
    raise RuntimeError("Expected failure")


def test_original_camera_image_is_not_modified():
    client = FakeClient()
    processor = started_processor(client=client, detections=[{"box": [1, 1, 20, 20], "label": "x", "confidence": 0.9}])
    original_bytes = client.last_image_bytes
    processor.process_next_frame()
    if client.last_image_bytes != original_bytes:
        raise RuntimeError("Original CameraFrame image was modified")


def test_stop_has_no_control_calls():
    client = FakeClient()
    processor = started_processor(client=client)
    processor.stop()
    if client.control_calls:
        raise RuntimeError(f"Unexpected control calls: {client.control_calls}")


def test_no_frame_queue_exists():
    processor = started_processor()
    if hasattr(processor, "queue") or hasattr(processor, "frame_queue"):
        raise RuntimeError("Processor must not create a frame queue")


def test_pipeline_not_rebuilt_per_frame():
    pipeline = FakePipeline()
    processor = started_processor(pipeline=pipeline)
    processor.process_next_frame()
    processor.process_next_frame()
    if pipeline.created_count != 1:
        raise RuntimeError("Pipeline should be constructed once")


def test_window_can_be_created_offscreen():
    app = ensure_app()
    window = make_window()
    if window.windowTitle() == "":
        raise RuntimeError("Expected window title")
    window.close()
    app.processEvents()


def test_qimage_updates_image_label():
    app = ensure_app()
    window = make_window()
    window.update_frame(qimage_from_image(make_image()))
    if window.image_label.pixmap() is None:
        raise RuntimeError("Expected pixmap update")
    window.close()
    app.processEvents()


def test_stats_label_updates():
    app = ensure_app()
    window = make_window()
    window.update_stats(stats_dict())
    if window.labels["frame"].text() != "7" or window.labels["detections"].text() != "0":
        raise RuntimeError("Expected stats labels to update")
    window.close()
    app.processEvents()


def test_detection_zero_still_updates_stats():
    app = ensure_app()
    window = make_window()
    stats = stats_dict()
    stats["detection_count"] = 0
    window.update_stats(stats)
    if window.labels["detections"].text() != "0":
        raise RuntimeError("Expected zero detections label")
    window.close()
    app.processEvents()


def test_error_signal_displays_message():
    app = ensure_app()
    window = make_window()
    window.show_error("boom")
    if "boom" not in window.labels["status"].text():
        raise RuntimeError("Expected error display")
    window.close()
    app.processEvents()


def test_close_requests_worker_stop():
    app = ensure_app()
    worker = AirSimYoloStreamWorker(lambda: FakeProcessor(), warmup_frames=1, max_frames=1)
    window = AirSimYoloStreamWindow(worker, "x", 640, 480, "gpu", "front_center")
    window.close()
    app.processEvents()
    if not worker.stop_requested.is_set():
        raise RuntimeError("Expected close to request worker stop")


def test_qthread_terminate_not_used():
    source = open(os.path.join(project_root, "gui", "airsim_yolo_stream_window.py"), encoding="utf-8").read()
    if ".terminate(" in source:
        raise RuntimeError("QThread.terminate must not be used")


def test_worker_finished_thread_ends():
    app = ensure_app()
    worker = AirSimYoloStreamWorker(lambda: FakeProcessor(), warmup_frames=1, max_frames=2)
    window = AirSimYoloStreamWindow(worker, "x", 640, 480, "gpu", "front_center")
    window.start()
    wait_until(lambda: not window.thread.isRunning(), app, timeout_seconds=5)
    if window.thread.isRunning():
        raise RuntimeError("Expected worker thread to finish")
    window.close()


def test_qpixmap_only_in_gui_module():
    source = open(os.path.join(project_root, "gui", "airsim_yolo_stream_window.py"), encoding="utf-8").read()
    worker_section = source.split("class AirSimYoloStreamWorker", 1)[1].split("class AirSimYoloStreamWindow", 1)[0]
    if "QPixmap" in worker_section:
        raise RuntimeError("Worker section must not create QPixmap")


def test_no_control_calls_from_worker():
    processor = FakeProcessor()
    worker = AirSimYoloStreamWorker(lambda: processor, warmup_frames=1, max_frames=1)
    worker.run()
    if processor.control_calls:
        raise RuntimeError("Unexpected control call")


def started_processor(client=None, pipeline=None, detections=None, fail=False):
    client = client or FakeClient()
    pipeline = pipeline or FakePipeline(detections=detections, fail=fail)
    processor = AirSimYoloStreamProcessor(client, pipeline, "front_center", 12.0, 30)
    processor.start()
    return processor


class FakeClient:
    def __init__(self, connected=True):
        self.is_connected = connected
        self.connect_count = 0
        self.frame_index = 0
        self.control_calls = []
        self.last_image_bytes = make_image().tobytes()

    def connect(self):
        self.connect_count += 1
        self.is_connected = True

    def disconnect(self):
        self.is_connected = False

    def get_drone_state(self):
        return DroneState("Fake", True, (0.0, 0.0, 0.0), 0.0)

    def get_camera_image(self, camera_name="front_center"):
        self.frame_index += 1
        image = make_image()
        self.last_image_bytes = image.tobytes()
        return CameraFrame(camera_name, self.frame_index, image, image.width, image.height)


class FakePipeline:
    def __init__(self, detections=None, fail=False):
        self.created_count = 1
        self.model = self
        self.confidence_threshold = 0.25
        self.iou_threshold = 0.45
        self.image_size = 640
        self.device = 0
        self.detections = detections if detections is not None else []
        self.fail = fail
        self.infer_count = 0


class FakeProcessor:
    def __init__(self):
        self.started = False
        self.stopped = False
        self.frame_index = 0
        self.control_calls = []

    def start(self):
        self.started = True

    def warmup(self, frame_count):
        return [1.0 for _ in range(frame_count)]

    def reset_metrics(self):
        return None

    def process_next_frame(self):
        self.frame_index += 1
        return make_result(frame_index=self.frame_index)

    def compute_sleep_seconds(self, elapsed):
        return 0.0

    def stop(self):
        self.stopped = True


def ensure_app():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def make_window():
    worker = AirSimYoloStreamWorker(lambda: FakeProcessor(), warmup_frames=1, max_frames=1)
    return AirSimYoloStreamWindow(worker, "Stage 2D Test", 640, 480, "Fake GPU", "front_center")


def qimage_from_image(image):
    from gui.airsim_yolo_stream_window import _pil_to_qimage

    return _pil_to_qimage(image)


def stats_dict():
    return {
        "frame_index": 7,
        "camera_name": "front_center",
        "detection_count": 0,
        "capture_ms": 1.1,
        "inference_ms": 2.2,
        "drawing_ms": 3.3,
        "total_ms": 6.6,
        "instant_fps": 10.0,
        "rolling_fps": 9.0,
    }


def wait_until(predicate, app, timeout_seconds=5):
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        app.processEvents()
        if predicate():
            return
        time.sleep(0.01)


def main():
    import src.airsim_yolo_stream as stream_module

    original_infer = stream_module.infer
    original_draw = stream_module.draw

    def fake_infer(model, image, **kwargs):
        if getattr(model, "fail", False):
            raise RuntimeError("fake inference failure")
        return getattr(model, "detections", [])

    def fake_draw(image, detections, output_path=None):
        result = image.copy()
        if detections:
            from PIL import ImageDraw

            drawer = ImageDraw.Draw(result)
            drawer.rectangle((1, 1, 20, 20), outline="red", width=2)
        return result

    stream_module.infer = fake_infer
    stream_module.draw = fake_draw
    try:
        cases = [
            ("Stage 2D Config合法", test_config_valid),
            ("Processor init不連線推理", test_processor_init_has_no_work),
            ("start驗證client已連線", test_start_requires_connected_client),
            ("Warm-up幀數正確", test_warmup_frame_count),
            ("Warm-up不納入rolling FPS", test_warmup_not_in_rolling_fps),
            ("單幀回傳StreamFrameResult", test_single_frame_returns_result),
            ("Detection=0合法", test_detection_zero_is_legal),
            ("Timing非負", test_timing_fields_non_negative),
            ("Rolling FPS可計算", test_rolling_fps_calculates),
            ("Failure不回傳部分成功", test_failure_returns_no_partial_success),
            ("原始CameraFrame未修改", test_original_camera_image_is_not_modified),
            ("Stop不呼叫控制API", test_stop_has_no_control_calls),
            ("不建立Frame Queue", test_no_frame_queue_exists),
            ("Pipeline不逐幀重建", test_pipeline_not_rebuilt_per_frame),
            ("Window offscreen可建立", test_window_can_be_created_offscreen),
            ("QImage更新畫面", test_qimage_updates_image_label),
            ("Stats label更新", test_stats_label_updates),
            ("Detection=0仍更新", test_detection_zero_still_updates_stats),
            ("Error signal顯示錯誤", test_error_signal_displays_message),
            ("Close要求Worker stop", test_close_requests_worker_stop),
            ("不使用QThread.terminate", test_qthread_terminate_not_used),
            ("Worker finished後thread結束", test_worker_finished_thread_ends),
            ("QPixmap只在GUI module建立", test_qpixmap_only_in_gui_module),
            ("Worker不呼叫控制API", test_no_control_calls_from_worker),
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
    finally:
        stream_module.infer = original_infer
        stream_module.draw = original_draw


if __name__ == "__main__":
    main()
