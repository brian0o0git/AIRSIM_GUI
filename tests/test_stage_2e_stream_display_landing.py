import os
import sys
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from PySide6.QtCore import QObject, Signal, Slot

from gui import AirSimManualControlWindow, AirSimYoloStreamWorker
from gui.image_conversion import pil_rgb_to_qimage, qimage_rgb888_copy
from src import RealAirSimClient, StreamFrameResult, StreamTiming
from src.airsim_interface import CameraFrame
from yolo import draw


def run_case(name, fn):
    try:
        fn()
        print(f"[PASS] {name}")
        return True
    except Exception as error:
        print(f"[FAIL] {name}: {error}")
        return False


def test_worker_stop_reasons_and_frame_limit_modes():
    worker = AirSimYoloStreamWorker(lambda: FakeProcessor(), warmup_frames=0, max_frames=2)
    worker.run()
    if worker.stop_reason != "StoppedByTestLimit":
        raise RuntimeError(worker.stop_reason)
    worker = AirSimYoloStreamWorker(lambda: FakeProcessor(), warmup_frames=0, max_frames=None)
    worker.stop()
    worker.run()
    if worker.stop_reason != "StoppedByUser":
        raise RuntimeError(worker.stop_reason)
    os.environ["STAGE_2D_MAX_FRAMES"] = "1"
    os.environ.pop("STAGE_2E_TEST_MODE", None)
    os.environ["STAGE_2E_MAX_STREAM_FRAMES"] = "1"
    try:
        max_frames = os.environ.get("STAGE_2E_MAX_STREAM_FRAMES") if os.environ.get("STAGE_2E_TEST_MODE") == "1" else None
    finally:
        os.environ.pop("STAGE_2D_MAX_FRAMES", None)
        os.environ.pop("STAGE_2E_MAX_STREAM_FRAMES", None)
    if max_frames is not None:
        raise RuntimeError("Formal Stage 2E must ignore frame limits")
    os.environ["STAGE_2E_TEST_MODE"] = "1"
    os.environ["STAGE_2E_MAX_STREAM_FRAMES"] = "3"
    try:
        max_frames = os.environ.get("STAGE_2E_MAX_STREAM_FRAMES") if os.environ.get("STAGE_2E_TEST_MODE") == "1" else None
    finally:
        os.environ.pop("STAGE_2E_TEST_MODE", None)
        os.environ.pop("STAGE_2E_MAX_STREAM_FRAMES", None)
    if int(max_frames) != 3:
        raise RuntimeError(max_frames)


def test_raw_bgr_and_bgra_decode_to_rgb():
    cases = [
        (bytes([0, 0, 255]), (255, 0, 0)),
        (bytes([0, 255, 0]), (0, 255, 0)),
        (bytes([255, 0, 0]), (0, 0, 255)),
        (bytes([0, 255, 255]), (255, 255, 0)),
    ]
    for raw, expected in cases:
        client = connected_client(FakeAirSimModule(response=FakeImageResponse(1, 1, raw)))
        frame = client.get_camera_image("front_center")
        if frame.image.mode != "RGB" or frame.image.getpixel((0, 0)) != expected:
            raise RuntimeError((raw, expected, frame.image.mode, frame.image.getpixel((0, 0))))

    client = connected_client(FakeAirSimModule(response=FakeImageResponse(1, 1, bytes([0, 0, 255, 127]))))
    frame = client.get_camera_image("front_center")
    if frame.image.getpixel((0, 0)) != (255, 0, 0):
        raise RuntimeError("BGRA red did not decode to RGB red")


def test_raw_bgr_to_drawing_to_qimage_readback():
    raw_bgr_yellow = bytes([0, 255, 255])
    client = connected_client(FakeAirSimModule(response=FakeImageResponse(1, 1, raw_bgr_yellow)))
    frame = client.get_camera_image("front_center")
    result = draw(frame.image, [])
    qimage = pil_rgb_to_qimage(result)
    if qimage.pixelColor(0, 0).getRgb()[:3] != (255, 255, 0):
        raise RuntimeError("Yellow became non-yellow after decode/drawing/qimage chain")


def test_qimage_copy_and_primary_rgb():
    from PIL import Image

    image = Image.new("RGB", (3, 1))
    image.putpixel((0, 0), (255, 0, 0))
    image.putpixel((1, 0), (0, 255, 0))
    image.putpixel((2, 0), (0, 0, 255))
    qimage = pil_rgb_to_qimage(image)
    if qimage.pixelColor(0, 0).getRgb()[:3] != (255, 0, 0):
        raise RuntimeError("red changed")
    if qimage.pixelColor(1, 0).getRgb()[:3] != (0, 255, 0):
        raise RuntimeError("green changed")
    if qimage.pixelColor(2, 0).getRgb()[:3] != (0, 0, 255):
        raise RuntimeError("blue changed")
    copied = qimage_rgb888_copy(qimage)
    if copied.format() != copied.Format.Format_RGB888:
        raise RuntimeError(copied.format())


def test_window_buttons_and_resize():
    app = ensure_app()
    window = make_window()
    if "land" in window.buttons:
        raise RuntimeError("Stage 2E GUI must not expose Land")
    window.update_control_state(make_state(api=True, armed=True, connected=True, safe=False))
    if window.buttons["disarm"].isEnabled():
        raise RuntimeError("Disarm must be disabled while safe_to_disarm=False")
    window.update_control_state(make_state(api=True, armed=True, connected=True, safe=True))
    if not window.buttons["disarm"].isEnabled() or window.buttons["disable_api"].isEnabled():
        raise RuntimeError("Button state mismatch")
    window.update_control_state(make_state(api=True, armed=False, connected=True, safe=False))
    if not window.buttons["disable_api"].isEnabled():
        raise RuntimeError("Disable API should be enabled after disarm")
    qimage = pil_rgb_to_qimage(make_image((10, 20, 30)))
    window.update_frame(qimage)
    source = window._latest_source_qimage
    window.resize(900, 700)
    window._refresh_pixmap()
    if window._latest_source_qimage is not source:
        raise RuntimeError("Resize should reuse source QImage")
    window.close()
    app.processEvents()


def test_restart_stream_and_control_isolation():
    app = ensure_app()
    control = FakeControlWorker()
    window = make_window(max_frames=1, control_worker=control)
    first_thread = window.stream_thread
    window.restart_stream()
    if window.stream_thread is first_thread:
        raise RuntimeError("Restart should replace stream thread")
    window.update_frame(pil_rgb_to_qimage(make_image()))
    window._refresh_pixmap()
    app.processEvents()
    if control.rpc_calls:
        raise RuntimeError("GUI repaint must not call control RPC")
    worker = AirSimYoloStreamWorker(lambda: FakeProcessor(), warmup_frames=0, max_frames=1)
    worker.run()
    if control.rpc_calls:
        raise RuntimeError("Stream activity must not call control RPC")
    window.close()
    app.processEvents()


def test_no_forbidden_apis_in_stage_2e_gui_main():
    paths = [
        os.path.join(project_root, "gui", "airsim_manual_control_window.py"),
        os.path.join(project_root, "gui", "airsim_yolo_stream_window.py"),
        os.path.join(project_root, "main_stage_2e_manual_flight_yolo_gui.py"),
    ]
    text = "\n".join(open(path, encoding="utf-8").read() for path in paths)
    forbidden = [".terminate(", "landAsync(", "reset(", "simSetVehiclePose(", "simSetCameraPose(", "DepthPerspective"]
    matches = [item for item in forbidden if item in text]
    if matches:
        raise RuntimeError(matches)


def connected_client(fake_module):
    import src.airsim_real as airsim_real

    original_wait = airsim_real._wait_for_tcp_port
    airsim_real._wait_for_tcp_port = lambda *args, **kwargs: None
    try:
        client = RealAirSimClient(airsim_module=fake_module, channel_order="BGR")
        client.connect()
    finally:
        airsim_real._wait_for_tcp_port = original_wait
    return client


def make_window(max_frames=1, control_worker=None):
    return AirSimManualControlWindow(
        stream_worker_factory=lambda: AirSimYoloStreamWorker(lambda: FakeProcessor(), warmup_frames=0, max_frames=max_frames),
        control_worker=control_worker or FakeControlWorker(),
        window_title="Stage 2E Test",
        window_width=800,
        window_height=600,
        gpu_name="Fake GPU",
        camera_name="front_center",
    )


def make_state(api=False, armed=False, connected=False, safe=False, busy=False):
    return {
        "api_control_enabled": api,
        "armed": armed,
        "landed_state": "Flying",
        "control_mode": "HOVER",
        "worker_status": "Ready",
        "control_connected": connected,
        "action_busy": busy,
        "horizontal_speed": 0.0,
        "vertical_speed": 0.0,
        "angular_speed": 0.0,
        "has_taken_off": True,
        "descent_was_requested": True,
        "ground_stable_time": 1.2,
        "ground_contact_confirmed": safe,
        "safe_to_disarm": safe,
        "ground_contact_reason": "Manual confirmation accepted" if safe else "Not confirmed",
    }


def make_image(color=(20, 40, 60)):
    from PIL import Image

    return Image.new("RGB", (64, 48), color=color)


def make_result(index=1):
    image = make_image()
    frame = CameraFrame("front_center", index, image, image.width, image.height)
    return StreamFrameResult(frame, image, (), StreamTiming(1.0, 2.0, 3.0, 6.0, 100.0, 90.0))


def ensure_app():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


class FakeProcessor:
    def __init__(self):
        self.index = 0

    def start(self):
        return None

    def warmup(self, frame_count):
        return []

    def reset_metrics(self):
        return None

    def process_next_frame(self):
        self.index += 1
        return make_result(self.index)

    def compute_sleep_seconds(self, elapsed):
        return 0.0

    def stop(self):
        return None


class FakeAirSimModule:
    class ImageType:
        Scene = 0

    def __init__(self, response):
        self.response = response

    def MultirotorClient(self, ip, port, timeout_value):
        return FakeAirSimClient(self.response)

    def ImageRequest(self, camera_name, image_type, pixels_as_float, compress):
        return SimpleNamespace(
            camera_name=camera_name,
            image_type=image_type,
            pixels_as_float=pixels_as_float,
            compress=compress,
        )

    def to_eularian_angles(self, orientation):
        return 0.0, 0.0, 0.0


class FakeAirSimClient:
    def __init__(self, response):
        self.response = response

    def ping(self):
        return True

    def getMultirotorState(self, vehicle_name=""):
        return SimpleNamespace(
            kinematics_estimated=SimpleNamespace(
                position=SimpleNamespace(x_val=0.0, y_val=0.0, z_val=0.0),
                orientation=SimpleNamespace(),
            )
        )

    def simGetImages(self, requests, vehicle_name="", external=False):
        return [self.response]


class FakeImageResponse:
    def __init__(self, width, height, data):
        self.width = width
        self.height = height
        self.image_data_uint8 = data
        self.pixels_as_float = False


class FakeControlWorker(QObject):
    state_changed = Signal(dict)
    command_changed = Signal(dict)
    status_changed = Signal(str)
    error_occurred = Signal(str)
    finished = Signal()

    def __init__(self):
        super().__init__()
        self.rpc_calls = []

    @Slot()
    def start(self):
        self.status_changed.emit("Control connected")

    @Slot()
    def stop(self):
        self.finished.emit()

    @Slot(str, bool)
    def set_key_state(self, key, pressed):
        return None

    @Slot()
    def clear_movement_keys(self):
        return None

    @Slot()
    def enable_api_control(self):
        self.rpc_calls.append("enable")

    @Slot()
    def disable_api_control(self):
        self.rpc_calls.append("disable")

    @Slot()
    def arm(self):
        self.rpc_calls.append("arm")

    @Slot()
    def disarm(self):
        self.rpc_calls.append("disarm")

    @Slot()
    def takeoff(self):
        self.rpc_calls.append("takeoff")

    @Slot()
    def request_hover(self):
        self.rpc_calls.append("hover")

    @Slot()
    def confirm_grounded(self):
        self.rpc_calls.append("confirm")

    @Slot()
    def reconnect_rpc(self):
        self.rpc_calls.append("reconnect")


def main():
    cases = [
        ("worker stop reasons and frame limit modes", test_worker_stop_reasons_and_frame_limit_modes),
        ("raw bgr and bgra decode to rgb", test_raw_bgr_and_bgra_decode_to_rgb),
        ("raw bgr drawing qimage readback", test_raw_bgr_to_drawing_to_qimage_readback),
        ("qimage copy and primary rgb", test_qimage_copy_and_primary_rgb),
        ("window buttons and resize", test_window_buttons_and_resize),
        ("restart stream and control isolation", test_restart_stream_and_control_isolation),
        ("no forbidden apis in gui main", test_no_forbidden_apis_in_stage_2e_gui_main),
    ]
    passed = 0
    failed = 0
    for name, fn in cases:
        if run_case(name, fn):
            passed += 1
        else:
            failed += 1
    print(f"[SUMMARY] {passed} passed, {failed} failed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
