from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QObject, Qt, QThread, Signal, Slot
from PySide6.QtGui import QImage, QKeyEvent, QPixmap
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QMainWindow, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from .airsim_yolo_stream_window import AirSimYoloStreamWorker


KEY_MAP = {
    Qt.Key.Key_W: "W",
    Qt.Key.Key_A: "A",
    Qt.Key.Key_S: "S",
    Qt.Key.Key_D: "D",
    Qt.Key.Key_R: "R",
    Qt.Key.Key_F: "F",
    Qt.Key.Key_Q: "Q",
    Qt.Key.Key_E: "E",
    Qt.Key.Key_Space: "SPACE",
}


class AirSimManualControlWindow(QMainWindow):
    key_state_changed = Signal(str, bool)
    clear_movement_requested = Signal()
    enable_api_requested = Signal()
    disable_api_requested = Signal()
    arm_requested = Signal()
    disarm_requested = Signal()
    takeoff_requested = Signal()
    hover_requested = Signal()
    confirm_grounded_requested = Signal()
    reconnect_requested = Signal()

    def __init__(
        self,
        *,
        stream_worker_factory: Callable[[], AirSimYoloStreamWorker],
        control_worker: QObject,
        window_title: str,
        window_width: int,
        window_height: int,
        gpu_name: str,
        camera_name: str,
        gamepad_worker: QObject | None = None,
        close_all_handler: Callable[[], str] | None = None,
    ):
        super().__init__()
        self.stream_worker_factory = stream_worker_factory
        self.stream_worker: AirSimYoloStreamWorker | None = None
        self.stream_thread: QThread | None = None
        self.control_worker = control_worker
        self.control_thread = QThread(self)
        self.gamepad_worker = gamepad_worker
        self.gamepad_thread: QThread | None = None
        self.close_all_handler = close_all_handler
        self.gpu_name = gpu_name
        self.camera_name = camera_name
        self._latest_source_qimage: QImage | None = None
        self._closing = False
        self._close_all_requested = False
        self._control_state: dict[str, object] = {}
        self._pressed_keys: set[str] = set()

        self.setWindowTitle(window_title)
        self.resize(window_width, window_height)
        self._build_ui()
        self._connect_control_worker()
        self._connect_gamepad_worker()
        self._create_stream_worker()

    def start(self) -> None:
        self.control_worker.moveToThread(self.control_thread)
        self.control_thread.started.connect(self.control_worker.start)
        self.control_thread.start()
        if self.gamepad_worker is not None:
            if self.gamepad_thread is None:
                raise RuntimeError("Gamepad thread was not initialized.")
            self.gamepad_worker.moveToThread(self.gamepad_thread)
            self.gamepad_thread.started.connect(self.gamepad_worker.start)
            self.gamepad_thread.start()
        self._start_stream_thread()

    def request_stop(self) -> None:
        self.clear_movement_requested.emit()
        if self.stream_worker is not None:
            self.stream_worker.stop()
        if self.gamepad_worker is not None and hasattr(self.gamepad_worker, "stop"):
            self.gamepad_worker.stop()
        if hasattr(self.control_worker, "stop"):
            self.control_worker.stop()

    def _build_ui(self) -> None:
        root = QWidget()
        root_layout = QVBoxLayout(root)
        self.image_label = QLabel("Connecting / Warming up")
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setMinimumSize(640, 360)
        self.image_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        root_layout.addWidget(self.image_label, stretch=1)

        button_row = QHBoxLayout()
        self.buttons: dict[str, QPushButton] = {}
        button_specs = [
            ("enable_api", "Enable API Control", self.enable_api_requested),
            ("arm", "Arm", self.arm_requested),
            ("takeoff", "Takeoff", self.takeoff_requested),
            ("hover", "Hover / Emergency Hover", self.hover_requested),
            ("confirm_grounded", "Confirm Grounded", self.confirm_grounded_requested),
            ("disarm", "Disarm", self.disarm_requested),
            ("disable_api", "Disable API Control", self.disable_api_requested),
            ("reconnect", "Reconnect RPC", self.reconnect_requested),
        ]
        for key, title, signal in button_specs:
            button = QPushButton(title)
            button.clicked.connect(signal.emit)
            self.buttons[key] = button
            button_row.addWidget(button)
        restart_button = QPushButton("Restart Stream")
        restart_button.clicked.connect(self.restart_stream)
        self.buttons["restart_stream"] = restart_button
        button_row.addWidget(restart_button)
        close_all_button = QPushButton("Close All")
        close_all_button.clicked.connect(self.close_all)
        self.buttons["close_all"] = close_all_button
        button_row.addWidget(close_all_button)
        root_layout.addLayout(button_row)

        stats_widget = QWidget()
        stats_layout = QGridLayout(stats_widget)
        self.labels: dict[str, QLabel] = {}
        fields = [
            ("status", "Status"),
            ("camera", "Camera"),
            ("frame", "Frame Index"),
            ("detections", "Detection Count"),
            ("capture", "Capture ms"),
            ("inference", "Inference ms"),
            ("drawing", "Drawing ms"),
            ("total", "Total ms"),
            ("instant_fps", "Instant FPS"),
            ("rolling_fps", "Rolling FPS"),
            ("gpu", "GPU"),
            ("api", "API Control"),
            ("armed", "Armed"),
            ("landed", "AirSim Landed State"),
            ("mode", "Control Mode"),
            ("connected", "Control Connected"),
            ("action_busy", "Action Busy"),
            ("horizontal_speed", "Horizontal Speed"),
            ("vertical_speed", "Vertical Speed"),
            ("angular_speed", "Angular Speed"),
            ("has_taken_off", "Has Taken Off"),
            ("descent_requested", "Descent Requested"),
            ("ground_stable_time", "Ground Stable Time"),
            ("ground_contact", "Ground Contact"),
            ("safe_to_disarm", "Safe To Disarm"),
            ("ground_reason", "Ground Contact Reason"),
            ("collision", "Collision Diagnostic"),
            ("gamepad_connected", "Gamepad Connected"),
            ("gamepad_device", "Gamepad Device"),
            ("input_source", "Input Source"),
            ("gamepad_left_x", "Left Stick X"),
            ("gamepad_left_y", "Left Stick Y"),
            ("gamepad_right_x", "Right Stick X"),
            ("gamepad_right_y", "Right Stick Y"),
        ]
        for index, (key, title) in enumerate(fields):
            row = index // 2
            col = (index % 2) * 2
            stats_layout.addWidget(QLabel(title), row, col)
            value = QLabel("-")
            self.labels[key] = value
            stats_layout.addWidget(value, row, col + 1)
        self.labels["gpu"].setText(self.gpu_name)
        self.labels["camera"].setText(self.camera_name)
        root_layout.addWidget(stats_widget)
        self.setCentralWidget(root)
        self._refresh_buttons()

    def _connect_control_worker(self) -> None:
        self.key_state_changed.connect(self.control_worker.set_key_state)
        self.clear_movement_requested.connect(self.control_worker.clear_movement_keys)
        self.enable_api_requested.connect(self.control_worker.enable_api_control)
        self.disable_api_requested.connect(self.control_worker.disable_api_control)
        self.arm_requested.connect(self.control_worker.arm)
        self.disarm_requested.connect(self.control_worker.disarm)
        self.takeoff_requested.connect(self.control_worker.takeoff)
        self.hover_requested.connect(self.control_worker.request_hover)
        self.confirm_grounded_requested.connect(self.control_worker.confirm_grounded)
        self.reconnect_requested.connect(self.control_worker.reconnect_rpc)
        self.control_worker.state_changed.connect(self.update_control_state)
        self.control_worker.status_changed.connect(self.update_control_status)
        self.control_worker.error_occurred.connect(self.show_error)
        self.control_worker.finished.connect(self.control_thread.quit)

    def _connect_gamepad_worker(self) -> None:
        if self.gamepad_worker is None:
            return
        self.gamepad_thread = QThread(self)
        self.gamepad_worker.state_changed.connect(self.update_gamepad_state)
        self.gamepad_worker.intent_changed.connect(self.control_worker.update_gamepad_intent)
        self.gamepad_worker.disconnected.connect(self.control_worker.clear_gamepad_intent)
        self.gamepad_worker.disconnected.connect(self.update_gamepad_status)
        self.gamepad_worker.error_occurred.connect(self.show_error)
        self.gamepad_worker.finished.connect(self.gamepad_thread.quit)

    def _create_stream_worker(self) -> None:
        self.stream_worker = self.stream_worker_factory()
        self.stream_thread = QThread(self)
        self.stream_worker.moveToThread(self.stream_thread)
        self.stream_thread.started.connect(self.stream_worker.run)
        self.stream_worker.frame_ready.connect(self.update_frame)
        self.stream_worker.stats_ready.connect(self.update_stats)
        self.stream_worker.status_changed.connect(self.update_stream_status)
        self.stream_worker.error_occurred.connect(self.show_error)
        self.stream_worker.finished.connect(self.stream_thread.quit)
        self.stream_thread.finished.connect(self._stream_thread_finished)

    def _start_stream_thread(self) -> None:
        if self.stream_thread is not None and not self.stream_thread.isRunning():
            self.stream_thread.start()

    @Slot()
    def restart_stream(self) -> None:
        if self.stream_thread is not None and self.stream_thread.isRunning():
            self.stream_worker.stop()
            if not self.stream_thread.wait(5000):
                self.show_error("Stream worker stop timeout")
                return
        self._create_stream_worker()
        self._start_stream_thread()

    @Slot()
    def close_all(self) -> None:
        api = bool(self._control_state.get("api_control_enabled", False))
        armed = bool(self._control_state.get("armed", False))
        busy = bool(self._control_state.get("action_busy", False))
        if api or armed or busy:
            self.show_error("Please Disarm and Disable API Control before Close All")
            return
        self._close_all_requested = True
        self.close()

    @Slot(object)
    def update_frame(self, qimage: QImage) -> None:
        self._latest_source_qimage = qimage.copy()
        self._refresh_pixmap()

    @Slot(dict)
    def update_stats(self, stats: dict) -> None:
        self.labels["camera"].setText(str(stats["camera_name"]))
        self.labels["frame"].setText(str(stats["frame_index"]))
        self.labels["detections"].setText(str(stats["detection_count"]))
        self.labels["capture"].setText(f"{stats['capture_ms']:.2f}")
        self.labels["inference"].setText(f"{stats['inference_ms']:.2f}")
        self.labels["drawing"].setText(f"{stats['drawing_ms']:.2f}")
        self.labels["total"].setText(f"{stats['total_ms']:.2f}")
        self.labels["instant_fps"].setText(f"{stats['instant_fps']:.2f}")
        self.labels["rolling_fps"].setText(f"{stats['rolling_fps']:.2f}")

    @Slot(str)
    def update_stream_status(self, status: str) -> None:
        self.labels["status"].setText(f"Stream: {status}")

    @Slot(str)
    def update_control_status(self, status: str) -> None:
        self.labels["status"].setText(status)

    @Slot(str)
    def show_error(self, message: str) -> None:
        self.labels["status"].setText(f"Error: {message}")

    @Slot(dict)
    def update_control_state(self, state: dict) -> None:
        self._control_state = dict(state)
        self.labels["api"].setText(str(state.get("api_control_enabled", False)))
        self.labels["armed"].setText(str(state.get("armed", False)))
        self.labels["landed"].setText(str(state.get("landed_state", "Unknown")))
        self.labels["mode"].setText(str(state.get("control_mode", "-")))
        self.labels["connected"].setText(str(state.get("control_connected", False)))
        self.labels["action_busy"].setText(str(state.get("action_busy", False)))
        self.labels["horizontal_speed"].setText(f"{float(state.get('horizontal_speed', 0.0)):.2f} m/s")
        self.labels["vertical_speed"].setText(f"{float(state.get('vertical_speed', 0.0)):.2f} m/s")
        self.labels["angular_speed"].setText(f"{float(state.get('angular_speed', 0.0)):.2f}")
        self.labels["has_taken_off"].setText(str(state.get("has_taken_off", False)))
        self.labels["descent_requested"].setText(str(state.get("descent_was_requested", False)))
        self.labels["ground_stable_time"].setText(f"{float(state.get('ground_stable_time', 0.0)):.1f} s")
        self.labels["ground_contact"].setText(str(state.get("ground_contact_confirmed", False)))
        self.labels["safe_to_disarm"].setText(str(state.get("safe_to_disarm", False)))
        self.labels["ground_reason"].setText(str(state.get("ground_contact_reason", "-")))
        collision = (
            f"{state.get('collision_has_collided', False)} "
            f"{state.get('collision_object_name', '')} {state.get('collision_timestamp', '')}"
        )
        self.labels["collision"].setText(collision.strip())
        self.labels["input_source"].setText(str(state.get("input_source", "None")))
        self._refresh_buttons()

    @Slot(dict)
    def update_gamepad_state(self, state: dict) -> None:
        self.labels["gamepad_connected"].setText(str(state.get("gamepad_connected", False)))
        self.labels["gamepad_device"].setText(str(state.get("gamepad_device", "")))
        self.labels["input_source"].setText(str(state.get("input_source", "None")))
        self.labels["gamepad_left_x"].setText(f"{float(state.get('gamepad_left_x', 0.0)):.2f}")
        self.labels["gamepad_left_y"].setText(f"{float(state.get('gamepad_left_y', 0.0)):.2f}")
        self.labels["gamepad_right_x"].setText(f"{float(state.get('gamepad_right_x', 0.0)):.2f}")
        self.labels["gamepad_right_y"].setText(f"{float(state.get('gamepad_right_y', 0.0)):.2f}")

    @Slot(str)
    def update_gamepad_status(self, message: str) -> None:
        self.labels["gamepad_connected"].setText("False")
        self.labels["input_source"].setText("None")
        self.labels["status"].setText(message)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._refresh_pixmap()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.isAutoRepeat():
            event.ignore()
            return
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            return
        mapped = KEY_MAP.get(event.key())
        if mapped:
            self._pressed_keys.add(mapped)
            self.key_state_changed.emit(mapped, True)
            event.accept()
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:
        if event.isAutoRepeat():
            event.ignore()
            return
        mapped = KEY_MAP.get(event.key())
        if mapped:
            self._pressed_keys.discard(mapped)
            self.key_state_changed.emit(mapped, False)
            event.accept()
            return
        super().keyReleaseEvent(event)

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        if self._pressed_keys:
            self._pressed_keys.clear()
            self.clear_movement_requested.emit()

    def closeEvent(self, event) -> None:
        self._closing = True
        self.request_stop()
        if self.stream_thread is not None and self.stream_thread.isRunning() and not self.stream_thread.wait(5000):
            self.show_error("Stream worker stop timeout")
            event.ignore()
            return
        if self.control_thread.isRunning() and not self.control_thread.wait(5000):
            self.show_error("Control worker stop timeout")
            event.ignore()
            return
        if self.gamepad_thread is not None and self.gamepad_thread.isRunning() and not self.gamepad_thread.wait(5000):
            self.show_error("Gamepad worker stop timeout")
            event.ignore()
            return
        if self._close_all_requested and self.close_all_handler is not None:
            try:
                message = self.close_all_handler()
                if message:
                    print(f"[CLOSE-ALL] {message}", flush=True)
            except Exception as error:
                self.show_error(str(error))
                event.ignore()
                self._close_all_requested = False
                return
        event.accept()

    def _refresh_pixmap(self) -> None:
        if self._latest_source_qimage is None:
            return
        pixmap = QPixmap.fromImage(self._latest_source_qimage)
        scaled = pixmap.scaled(
            self.image_label.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.image_label.setPixmap(scaled)

    def _refresh_buttons(self) -> None:
        state = self._control_state
        connected = bool(state.get("control_connected", False))
        api = bool(state.get("api_control_enabled", False))
        armed = bool(state.get("armed", False))
        busy = bool(state.get("action_busy", False))
        taken_off = bool(state.get("has_taken_off", False))
        safe_to_disarm = bool(state.get("safe_to_disarm", False))
        self.buttons["enable_api"].setEnabled(connected and not api and not busy)
        self.buttons["arm"].setEnabled(connected and api and not armed and not busy)
        self.buttons["takeoff"].setEnabled(connected and api and armed and not taken_off and not busy)
        self.buttons["hover"].setEnabled(connected and api and armed and taken_off and not busy)
        self.buttons["confirm_grounded"].setEnabled(connected and api and armed and taken_off and not busy)
        self.buttons["disarm"].setEnabled(connected and api and armed and safe_to_disarm and not busy)
        self.buttons["disable_api"].setEnabled(connected and api and not armed and not busy)
        self.buttons["reconnect"].setEnabled(not busy)
        self.buttons["restart_stream"].setEnabled(True)
        self.buttons["close_all"].setEnabled(not api and not armed and not busy)

    def _stream_thread_finished(self) -> None:
        if self._closing:
            return
        reason = getattr(self.stream_worker, "stop_reason", "UnexpectedFinished")
        self.labels["status"].setText(f"Stream finished: {reason}")
