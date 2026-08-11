import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from PySide6.QtCore import QObject, Signal, Slot

from config import STAGE_2E_MANUAL_FLIGHT_CONFIG
from gui import AirSimManualControlWindow, AirSimYoloStreamWorker
from src.airsim_environment import AirSimEnvironmentSession, terminate_verified_airsim_process
from src.airsim_manual_control import (
    AirSimManualControlWorker,
    command_from_intent,
)
from src.gamepad_input import (
    GAMEPAD_SOURCE,
    NO_INPUT_SOURCE,
    GamepadInputWorker,
    GamepadSnapshot,
    ManualControlIntent,
    PygameGamepadBackend,
    apply_deadzone,
    intent_from_gamepad_snapshot,
)
from yolo import draw
from yolo.drawing import DrawingConfig


def run_case(name, fn):
    try:
        fn()
        print(f"[PASS] {name}")
        return True
    except Exception as error:
        print(f"[FAIL] {name}: {error}")
        return False


def test_gamepad_neutral_deadzone_mapping_and_scaling():
    cfg = STAGE_2E_MANUAL_FLIGHT_CONFIG
    neutral = intent_from_gamepad_snapshot(GamepadSnapshot(True, "Pad", 0.01, -0.01, 0.02, -0.02), cfg.gamepad_deadzone)
    if neutral.has_motion or neutral.input_source != NO_INPUT_SOURCE:
        raise RuntimeError(neutral)
    if apply_deadzone(0.5, 0.08) <= 0.0 or apply_deadzone(-0.5, 0.08) >= 0.0:
        raise RuntimeError("Deadzone sign changed")

    forward = command_from_intent(
        intent_from_gamepad_snapshot(GamepadSnapshot(True, "Pad", 0.0, 0.0, 0.0, 1.0), cfg.gamepad_deadzone),
        cfg,
    )
    backward = command_from_intent(
        intent_from_gamepad_snapshot(GamepadSnapshot(True, "Pad", 0.0, 0.0, 0.0, -1.0), cfg.gamepad_deadzone),
        cfg,
    )
    left = command_from_intent(
        intent_from_gamepad_snapshot(GamepadSnapshot(True, "Pad", 0.0, 0.0, -1.0, 0.0), cfg.gamepad_deadzone),
        cfg,
    )
    right = command_from_intent(
        intent_from_gamepad_snapshot(GamepadSnapshot(True, "Pad", 0.0, 0.0, 1.0, 0.0), cfg.gamepad_deadzone),
        cfg,
    )
    up = command_from_intent(
        intent_from_gamepad_snapshot(GamepadSnapshot(True, "Pad", 0.0, -1.0, 0.0, 0.0), cfg.gamepad_deadzone),
        cfg,
    )
    down = command_from_intent(
        intent_from_gamepad_snapshot(GamepadSnapshot(True, "Pad", 0.0, 1.0, 0.0, 0.0), cfg.gamepad_deadzone),
        cfg,
    )
    yaw_left = command_from_intent(
        intent_from_gamepad_snapshot(GamepadSnapshot(True, "Pad", -1.0, 0.0, 0.0, 0.0), cfg.gamepad_deadzone),
        cfg,
    )
    yaw_right = command_from_intent(
        intent_from_gamepad_snapshot(GamepadSnapshot(True, "Pad", 1.0, 0.0, 0.0, 0.0), cfg.gamepad_deadzone),
        cfg,
    )
    if not (forward.vx > 0 and backward.vx < 0 and left.vy < 0 and right.vy > 0):
        raise RuntimeError((forward, backward, left, right))
    if not (up.vz < 0 and down.vz > 0 and yaw_left.yaw_rate < 0 and yaw_right.yaw_rate > 0):
        raise RuntimeError((up, down, yaw_left, yaw_right))

    half = command_from_intent(ManualControlIntent(forward_back=0.5, input_source=GAMEPAD_SOURCE), cfg)
    if half.vx != cfg.horizontal_speed_mps * 0.5:
        raise RuntimeError(half)


def test_pygame_backend_axis_signs_and_no_rpc_or_queue():
    backend = PygameGamepadBackend(pygame_module=FakePygameModule())
    snapshot = backend.poll()
    if not (snapshot.right_y > 0 and snapshot.left_y < 0 and snapshot.left_x < 0 and snapshot.right_x > 0):
        raise RuntimeError(snapshot)
    worker = GamepadInputWorker(deadzone=0.08, poll_rate_hz=50.0, backend_factory=lambda: backend)
    if any(hasattr(worker, attr) for attr in ("queue", "frame_queue", "intent_queue")):
        raise RuntimeError("Gamepad worker must not own an unbounded queue")
    source = Path(project_root, "src", "gamepad_input.py").read_text(encoding="utf-8")
    if "airsim" in source.lower():
        raise RuntimeError("Gamepad backend must not call AirSim RPC")


def test_keyboard_gamepad_arbitration_release_disconnect_and_hover():
    worker, client = make_flying_worker()
    worker.set_key_state("W", True)
    worker.update_gamepad_intent(
        {
            "forward_back": 0.5,
            "left_right": 0.0,
            "vertical": 0.0,
            "yaw": 0.0,
            "emergency_hover": False,
            "input_source": GAMEPAD_SOURCE,
        }
    )
    worker._send_current_command_if_allowed()
    move = client.calls_by_name("moveByVelocityBodyFrameAsync")[-1]
    if move[1][0] != STAGE_2E_MANUAL_FLIGHT_CONFIG.horizontal_speed_mps * 0.5:
        raise RuntimeError(move)
    if worker.state_dict()["input_source"] != GAMEPAD_SOURCE:
        raise RuntimeError(worker.state_dict())

    worker.update_gamepad_intent(
        {
            "forward_back": 0.0,
            "left_right": 0.0,
            "vertical": 0.0,
            "yaw": 0.0,
            "emergency_hover": False,
            "input_source": NO_INPUT_SOURCE,
        }
    )
    if worker.control_mode != "BRAKING":
        raise RuntimeError("Neutral gamepad should enter BRAKING, not direct hover")
    worker.update_gamepad_intent(
        {
            "forward_back": 0.0,
            "left_right": 1.0,
            "vertical": 0.0,
            "yaw": 0.0,
            "emergency_hover": False,
            "input_source": GAMEPAD_SOURCE,
        }
    )
    if worker._braking_state is not None:
        raise RuntimeError("New gamepad movement should cancel braking")

    worker.clear_gamepad_intent("disconnect")
    if worker._gamepad_intent.has_motion:
        raise RuntimeError("Disconnect replayed stale gamepad movement")

    worker.update_gamepad_intent(
        {
            "forward_back": 0.0,
            "left_right": 0.0,
            "vertical": 0.0,
            "yaw": 0.0,
            "emergency_hover": True,
            "input_source": GAMEPAD_SOURCE,
        }
    )
    worker._execute_pending_action()
    if len(client.calls_by_name("hoverAsync")) != 1:
        raise RuntimeError("A/South emergency hover should match Space hover behavior")


def test_drawing_readability_contract_and_rgb_preservation():
    from PIL import Image
    import yolo.drawing as drawing_module

    image = Image.new("RGB", (96, 64), color=(10, 200, 30))
    captured = {}
    original = drawing_module._draw_label

    def capture_label(drawer, image_size, caption, box, font, config):
        captured["caption"] = caption
        return original(drawer, image_size, caption, box, font, config)

    drawing_module._draw_label = capture_label
    try:
        result = draw(
            image,
            [{"box": (80, 2, 120, 30), "label": "car", "confidence": 0.923}],
            config=DrawingConfig(box_line_width=5, label_font_size=24, label_padding=4),
        )
    finally:
        drawing_module._draw_label = original
    if captured.get("caption") != "car 0.92":
        raise RuntimeError(captured)
    if result.getpixel((0, 63)) != (10, 200, 30):
        raise RuntimeError("Drawing changed unrelated RGB background")
    if result.getpixel((80, 2)) != (255, 0, 0):
        raise RuntimeError("Bounding box red/width did not render")
    source = Path(project_root, "yolo", "drawing.py").read_text(encoding="utf-8")
    if "result.plot" in source or "[2, 1, 0]" in source:
        raise RuntimeError("Drawing layer must not use Ultralytics plot or RGB/BGR swap")


def test_close_all_safety_gate_and_x_close_behavior():
    app = ensure_app()
    handler_calls = []
    window = make_window(close_all_handler=lambda: handler_calls.append("closed") or "closed")
    window.update_control_state(make_state(api=True, armed=False, connected=True, busy=False))
    window.close_all()
    app.processEvents()
    if handler_calls:
        raise RuntimeError("Close All should reject API Control=True")
    window.update_control_state(make_state(api=False, armed=True, connected=True, busy=False))
    window.close_all()
    app.processEvents()
    if handler_calls:
        raise RuntimeError("Close All should reject Armed=True")

    window = make_window(close_all_handler=lambda: handler_calls.append("closed") or "closed")
    window.update_control_state(make_state(api=False, armed=False, connected=True, busy=False))
    window.close()
    app.processEvents()
    if handler_calls:
        raise RuntimeError("X/ESC close must not close CityEnviron")

    window = make_window(close_all_handler=lambda: handler_calls.append("closed") or "closed")
    window.update_control_state(make_state(api=False, armed=False, connected=True, busy=False))
    window.close_all()
    app.processEvents()
    if handler_calls.count("closed") != 1:
        raise RuntimeError(handler_calls)


def test_close_all_verified_session_process_and_no_broad_kill():
    process = FakeProcess(pid=1234)
    message = terminate_verified_airsim_process(
        session=AirSimEnvironmentSession(False, True, process),
        executable_path=Path(r"C:\City\CityEnviron.exe"),
        host="127.0.0.1",
        port=41451,
        timeout_seconds=1.0,
    )
    if process.signal_sent is None or "1234" not in message:
        raise RuntimeError((message, process.signal_sent))
    sources = "\n".join(
        Path(project_root, path).read_text(encoding="utf-8")
        for path in (
            "src/airsim_environment.py",
            "gui/airsim_manual_control_window.py",
            "main_stage_2f_gamepad_manual_flight_yolo_gui.py",
        )
    )
    forbidden = ["taskkill /IM", "QThread.terminate()", "landAsync(", "reset(", "DepthPerspective", "result.plot"]
    matches = [item for item in forbidden if item in sources]
    if matches:
        raise RuntimeError(matches)


def make_worker(config=None, time_func=None):
    client = FakeMultirotorClient()
    worker = AirSimManualControlWorker(
        host="127.0.0.1",
        port=41451,
        vehicle_name="",
        config=config or STAGE_2E_MANUAL_FLIGHT_CONFIG,
        airsim_module=FakeAirSimModule(),
        client_factory=lambda: client,
        time_func=time_func or time.monotonic,
    )
    worker._client = client
    return worker, client


def make_flying_worker(config=None, time_func=None):
    worker, client = make_worker(config=config, time_func=time_func)
    worker.control_connected = True
    worker.api_control_enabled = True
    worker.armed = True
    worker.has_taken_off = True
    client.api_enabled = True
    client.armed = True
    return worker, client


def make_window(close_all_handler=None):
    return AirSimManualControlWindow(
        stream_worker_factory=lambda: AirSimYoloStreamWorker(lambda: FakeProcessor(), warmup_frames=0, max_frames=1),
        control_worker=FakeControlWorker(),
        gamepad_worker=FakeGamepadWorker(),
        close_all_handler=close_all_handler,
        window_title="Stage 2F Test",
        window_width=800,
        window_height=600,
        gpu_name="Fake GPU",
        camera_name="front_center",
    )


def make_state(api=False, armed=False, connected=False, busy=False):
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
        "ground_contact_confirmed": False,
        "safe_to_disarm": False,
        "ground_contact_reason": "Not confirmed",
        "input_source": "None",
    }


def ensure_app():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


class FakeAirSimModule:
    class LandedState:
        Landed = 0
        Flying = 1

    def MultirotorClient(self, ip, port, timeout_value):
        return FakeMultirotorClient()

    def YawMode(self, is_rate, yaw_or_rate):
        return SimpleNamespace(is_rate=is_rate, yaw_or_rate=yaw_or_rate)


class FakeMultirotorClient:
    def __init__(self):
        self.calls = []
        self.api_enabled = False
        self.armed = False
        self.velocity = (0.0, 0.0, 0.0)
        self.angular_velocity = (0.0, 0.0, 0.0)
        self.position = (0.0, 0.0, -1.0)
        self.landed_state = 1

    def calls_by_name(self, name):
        return [call for call in self.calls if call[0] == name]

    def ping(self):
        self.calls.append(("ping", (), {}))
        return True

    def isApiControlEnabled(self, vehicle_name=""):
        return self.api_enabled

    def enableApiControl(self, enabled, vehicle_name=""):
        self.calls.append(("enableApiControl", (enabled,), {"vehicle_name": vehicle_name}))
        self.api_enabled = enabled

    def armDisarm(self, armed, vehicle_name=""):
        self.calls.append(("armDisarm", (armed,), {"vehicle_name": vehicle_name}))
        self.armed = armed

    def takeoffAsync(self, vehicle_name=""):
        self.calls.append(("takeoffAsync", (), {"vehicle_name": vehicle_name}))
        return FakeFuture()

    def hoverAsync(self, vehicle_name=""):
        self.calls.append(("hoverAsync", (), {"vehicle_name": vehicle_name}))
        return FakeFuture()

    def moveByVelocityBodyFrameAsync(self, *args, **kwargs):
        self.calls.append(("moveByVelocityBodyFrameAsync", args, kwargs))
        return FakeFuture()

    def getMultirotorState(self, vehicle_name=""):
        return SimpleNamespace(
            armed=self.armed,
            landed_state=self.landed_state,
            kinematics_estimated=SimpleNamespace(
                position=SimpleNamespace(x_val=self.position[0], y_val=self.position[1], z_val=self.position[2]),
                linear_velocity=SimpleNamespace(
                    x_val=self.velocity[0], y_val=self.velocity[1], z_val=self.velocity[2]
                ),
                angular_velocity=SimpleNamespace(
                    x_val=self.angular_velocity[0], y_val=self.angular_velocity[1], z_val=self.angular_velocity[2]
                ),
            ),
        )

    def simGetCollisionInfo(self, vehicle_name=""):
        return SimpleNamespace(has_collided=False, object_name="", time_stamp=0)


class FakeFuture:
    def join(self):
        return None


class FakeProcessor:
    def start(self):
        return None

    def warmup(self, frame_count):
        return []

    def reset_metrics(self):
        return None

    def process_next_frame(self):
        raise RuntimeError("Stream should not run in Close All unit tests")

    def stop(self):
        return None


class FakeControlWorker(QObject):
    state_changed = Signal(dict)
    command_changed = Signal(dict)
    status_changed = Signal(str)
    error_occurred = Signal(str)
    finished = Signal()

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
        return None

    @Slot()
    def disable_api_control(self):
        return None

    @Slot()
    def arm(self):
        return None

    @Slot()
    def disarm(self):
        return None

    @Slot()
    def takeoff(self):
        return None

    @Slot()
    def request_hover(self):
        return None

    @Slot()
    def confirm_grounded(self):
        return None

    @Slot()
    def reconnect_rpc(self):
        return None

    @Slot(dict)
    def update_gamepad_intent(self, intent):
        return None

    @Slot(str)
    def clear_gamepad_intent(self, reason=""):
        return None


class FakeGamepadWorker(QObject):
    state_changed = Signal(dict)
    intent_changed = Signal(dict)
    disconnected = Signal(str)
    error_occurred = Signal(str)
    finished = Signal()

    @Slot()
    def start(self):
        return None

    @Slot()
    def stop(self):
        self.finished.emit()


class FakeProcess:
    def __init__(self, pid):
        self.pid = pid
        self.signal_sent = None
        self.waited = False

    def poll(self):
        return None

    def send_signal(self, signal_number):
        self.signal_sent = signal_number

    def wait(self, timeout):
        self.waited = True
        return 0


class FakePygameModule:
    def __init__(self):
        self.joystick = FakeJoystickModule()
        self.event = SimpleNamespace(pump=lambda: None)

    def init(self):
        return None


class FakeJoystickModule:
    def __init__(self):
        self._joystick = FakeJoystick()

    def init(self):
        return None

    def quit(self):
        return None

    def get_count(self):
        return 1

    def Joystick(self, index):
        return self._joystick


class FakeJoystick:
    def __init__(self):
        self.axes = {
            0: -1.0,
            1: -1.0,
            2: 1.0,
            3: -1.0,
        }

    def init(self):
        return None

    def quit(self):
        return None

    def get_numaxes(self):
        return 4

    def get_axis(self, index):
        return self.axes[index]

    def get_numbuttons(self):
        return 1

    def get_button(self, index):
        return 0

    def get_name(self):
        return "Fake Gamepad"


def main():
    cases = [
        ("gamepad neutral deadzone mapping scaling", test_gamepad_neutral_deadzone_mapping_and_scaling),
        ("pygame backend axis signs and no rpc queue", test_pygame_backend_axis_signs_and_no_rpc_or_queue),
        ("keyboard gamepad arbitration release disconnect hover", test_keyboard_gamepad_arbitration_release_disconnect_and_hover),
        ("drawing readability contract and rgb preservation", test_drawing_readability_contract_and_rgb_preservation),
        ("close all safety gate and x close behavior", test_close_all_safety_gate_and_x_close_behavior),
        ("close all verified session process and no broad kill", test_close_all_verified_session_process_and_no_broad_kill),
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
