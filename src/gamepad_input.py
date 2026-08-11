from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Any, Callable

from PySide6.QtCore import QObject, QTimer, Signal, Slot


GAMEPAD_SOURCE = "Gamepad"
KEYBOARD_SOURCE = "Keyboard"
NO_INPUT_SOURCE = "None"


@dataclass(frozen=True)
class ManualControlIntent:
    forward_back: float = 0.0
    left_right: float = 0.0
    vertical: float = 0.0
    yaw: float = 0.0
    emergency_hover: bool = False
    input_source: str = NO_INPUT_SOURCE

    @property
    def has_motion(self) -> bool:
        return any(value != 0.0 for value in (self.forward_back, self.left_right, self.vertical, self.yaw))


@dataclass(frozen=True)
class GamepadSnapshot:
    connected: bool
    device_name: str
    left_x: float
    left_y: float
    right_x: float
    right_y: float
    emergency_hover: bool = False


def apply_deadzone(value: float, deadzone: float) -> float:
    clipped = max(-1.0, min(1.0, float(value)))
    if abs(clipped) < deadzone:
        return 0.0
    sign = 1.0 if clipped > 0 else -1.0
    return sign * ((abs(clipped) - deadzone) / (1.0 - deadzone))


def intent_from_gamepad_snapshot(snapshot: GamepadSnapshot, deadzone: float) -> ManualControlIntent:
    if not snapshot.connected:
        return ManualControlIntent(input_source=NO_INPUT_SOURCE)
    left_x = apply_deadzone(snapshot.left_x, deadzone)
    left_y = apply_deadzone(snapshot.left_y, deadzone)
    right_x = apply_deadzone(snapshot.right_x, deadzone)
    right_y = apply_deadzone(snapshot.right_y, deadzone)
    source = GAMEPAD_SOURCE if any(value != 0.0 for value in (left_x, left_y, right_x, right_y)) else NO_INPUT_SOURCE
    return ManualControlIntent(
        forward_back=right_y,
        left_right=right_x,
        vertical=left_y,
        yaw=left_x,
        emergency_hover=snapshot.emergency_hover,
        input_source=GAMEPAD_SOURCE if snapshot.emergency_hover else source,
    )


class PygameGamepadBackend:
    def __init__(self, pygame_module: Any | None = None):
        self._pygame = pygame_module
        self._joystick = None
        self._initialized = False

    def poll(self) -> GamepadSnapshot:
        pygame = self._load_pygame()
        pygame.event.pump()
        if pygame.joystick.get_count() <= 0:
            self._joystick = None
            return GamepadSnapshot(False, "", 0.0, 0.0, 0.0, 0.0)
        if self._joystick is None:
            self._joystick = pygame.joystick.Joystick(0)
            self._joystick.init()
        joystick = self._joystick
        left_x = _axis_or_zero(joystick, 0)
        left_y = _axis_or_zero(joystick, 1)
        right_x = _axis_or_zero(joystick, 2)
        right_y = -_axis_or_zero(joystick, 3)
        emergency_hover = _button_or_false(joystick, 0)
        return GamepadSnapshot(
            connected=True,
            device_name=joystick.get_name(),
            left_x=left_x,
            left_y=left_y,
            right_x=right_x,
            right_y=right_y,
            emergency_hover=emergency_hover,
        )

    def close(self) -> None:
        if self._joystick is not None:
            try:
                self._joystick.quit()
            except Exception:
                pass
        if self._initialized and self._pygame is not None:
            try:
                self._pygame.joystick.quit()
            except Exception:
                pass

    def _load_pygame(self):
        if self._pygame is None:
            import pygame

            self._pygame = pygame
        if not self._initialized:
            self._pygame.init()
            self._pygame.joystick.init()
            self._initialized = True
        return self._pygame


class GamepadInputWorker(QObject):
    state_changed = Signal(dict)
    intent_changed = Signal(dict)
    disconnected = Signal(str)
    error_occurred = Signal(str)
    finished = Signal()

    def __init__(
        self,
        *,
        deadzone: float,
        poll_rate_hz: float,
        backend_factory: Callable[[], Any] | None = None,
    ):
        super().__init__()
        self.deadzone = deadzone
        self.poll_rate_hz = poll_rate_hz
        self.backend_factory = backend_factory or PygameGamepadBackend
        self.backend = None
        self.timer: QTimer | None = None
        self.stop_requested = threading.Event()
        self.latest_snapshot = GamepadSnapshot(False, "", 0.0, 0.0, 0.0, 0.0)
        self.latest_intent = ManualControlIntent()
        self.was_connected = False
        self.was_active = False

    @Slot()
    def start(self) -> None:
        if self.timer is not None:
            return
        self.backend = self.backend_factory()
        self.timer = QTimer(self)
        self.timer.setInterval(max(1, int(1000 / self.poll_rate_hz)))
        self.timer.timeout.connect(self.poll_once)
        self.timer.start()
        self.poll_once()

    @Slot()
    def stop(self) -> None:
        self.stop_requested.set()
        if self.timer is not None:
            self.timer.stop()
        if self.backend is not None and hasattr(self.backend, "close"):
            self.backend.close()
        self.finished.emit()

    @Slot()
    def poll_once(self) -> None:
        if self.stop_requested.is_set():
            self.stop()
            return
        try:
            snapshot = self.backend.poll()
            intent = intent_from_gamepad_snapshot(snapshot, self.deadzone)
            self.latest_snapshot = snapshot
            self.latest_intent = intent
            self.state_changed.emit(_snapshot_to_state(snapshot, intent))
            self.intent_changed.emit(_intent_to_dict(intent))
            if self.was_connected and not snapshot.connected:
                self.disconnected.emit("Gamepad disconnected")
            self.was_connected = snapshot.connected
            self.was_active = intent.has_motion
        except Exception as error:
            self.latest_snapshot = GamepadSnapshot(False, "", 0.0, 0.0, 0.0, 0.0)
            self.latest_intent = ManualControlIntent()
            self.error_occurred.emit(str(error))
            self.disconnected.emit("Gamepad polling error")


def _axis_or_zero(joystick, index: int) -> float:
    return float(joystick.get_axis(index)) if joystick.get_numaxes() > index else 0.0


def _button_or_false(joystick, index: int) -> bool:
    return bool(joystick.get_button(index)) if joystick.get_numbuttons() > index else False


def _snapshot_to_state(snapshot: GamepadSnapshot, intent: ManualControlIntent) -> dict[str, object]:
    return {
        "gamepad_connected": snapshot.connected,
        "gamepad_device": snapshot.device_name,
        "gamepad_left_x": snapshot.left_x,
        "gamepad_left_y": snapshot.left_y,
        "gamepad_right_x": snapshot.right_x,
        "gamepad_right_y": snapshot.right_y,
        "input_source": intent.input_source,
    }


def _intent_to_dict(intent: ManualControlIntent) -> dict[str, object]:
    return {
        "forward_back": intent.forward_back,
        "left_right": intent.left_right,
        "vertical": intent.vertical,
        "yaw": intent.yaw,
        "emergency_hover": intent.emergency_hover,
        "input_source": intent.input_source,
    }
