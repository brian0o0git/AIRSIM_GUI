from __future__ import annotations

import math
import os
import socket
import threading
import time
from dataclasses import dataclass
from types import ModuleType
from typing import Any, Callable

from PySide6.QtCore import QObject, QTimer, Signal, Slot

from .gamepad_input import GAMEPAD_SOURCE, KEYBOARD_SOURCE, NO_INPUT_SOURCE, ManualControlIntent


MOVEMENT_KEYS = frozenset({"W", "A", "S", "D", "R", "F", "Q", "E"})
HOVER_KEY = "SPACE"
CONTROL_DIAGNOSTICS_ENV_VAR = "STAGE_2E_CONTROL_DIAGNOSTICS"

RPC_NOT_LISTENING = "NOT_LISTENING"
RPC_LISTENING_UNRESPONSIVE = "LISTENING_UNRESPONSIVE"
RPC_HEALTHY = "HEALTHY"

CONTROL_MODE_IDLE = "IDLE"
CONTROL_MODE_MOVE = "MOVE"
CONTROL_MODE_BRAKING = "BRAKING"
CONTROL_MODE_HOVER = "HOVER"
CONTROL_MODE_DESCENDING = "DESCENDING"
CONTROL_MODE_GROUND = "GROUND"

BRAKING_PHASE_RAMP = "RAMP"
BRAKING_PHASE_SETTLE = "SETTLE"


@dataclass(frozen=True)
class ManualControlCommand:
    vx: float
    vy: float
    vz: float
    yaw_rate: float

    @property
    def has_motion(self) -> bool:
        return any(value != 0.0 for value in (self.vx, self.vy, self.vz, self.yaw_rate))


@dataclass(frozen=True)
class ManualBrakingState:
    generation: int
    source: str
    started_at: float
    phase: str
    phase_started_at: float
    start_command: ManualControlCommand
    uses_horizontal: bool
    uses_vertical: bool
    uses_yaw: bool
    stable_ticks: int = 0


def validate_manual_flight_config(config) -> None:
    positive_fields = (
        "horizontal_speed_mps",
        "vertical_speed_mps",
        "yaw_rate_deg_s",
        "control_rate_hz",
        "command_duration_s",
        "braking_duration_s",
        "braking_max_duration_s",
        "braking_horizontal_speed_threshold_mps",
        "braking_vertical_speed_threshold_mps",
        "braking_angular_speed_threshold",
        "braking_stable_ticks_required",
        "ground_speed_xy_threshold_mps",
        "ground_speed_z_threshold_mps",
        "ground_angular_speed_threshold",
        "ground_confirmation_seconds",
        "rpc_timeout_seconds",
        "rpc_probe_timeout_seconds",
        "existing_rpc_unresponsive_timeout_seconds",
        "gamepad_deadzone",
        "gamepad_poll_rate_hz",
    )
    for field in positive_fields:
        if getattr(config, field) <= 0:
            raise RuntimeError(f"{field} must be positive.")
    if config.command_duration_s <= 1.0 / config.control_rate_hz:
        raise RuntimeError("command_duration_s should be greater than one control period.")
    if config.braking_max_duration_s < config.braking_duration_s:
        raise RuntimeError("braking_max_duration_s must be greater than or equal to braking_duration_s.")
    if int(config.braking_stable_ticks_required) < 1:
        raise RuntimeError("braking_stable_ticks_required must be at least 1.")
    if config.auto_land_on_close:
        raise RuntimeError("Stage 2E must not auto-land on close.")


def compute_manual_command(pressed_keys: set[str], config) -> ManualControlCommand:
    return command_from_intent(keyboard_intent_from_keys(pressed_keys), config)


def keyboard_intent_from_keys(pressed_keys: set[str]) -> ManualControlIntent:
    return ManualControlIntent(
        forward_back=_axis_value(pressed_keys, positive="W", negative="S"),
        left_right=_axis_value(pressed_keys, positive="D", negative="A"),
        vertical=_axis_value(pressed_keys, positive="F", negative="R"),
        yaw=_axis_value(pressed_keys, positive="E", negative="Q"),
        input_source=KEYBOARD_SOURCE if any(key in pressed_keys for key in MOVEMENT_KEYS) else NO_INPUT_SOURCE,
    )


def command_from_intent(intent: ManualControlIntent, config) -> ManualControlCommand:
    vx = intent.forward_back * config.horizontal_speed_mps
    vy = intent.left_right * config.horizontal_speed_mps
    vz = intent.vertical * config.vertical_speed_mps
    yaw_rate = intent.yaw * config.yaw_rate_deg_s
    return ManualControlCommand(vx=vx, vy=vy, vz=vz, yaw_rate=yaw_rate)


def probe_airsim_rpc(
    host: str,
    port: int,
    *,
    timeout_seconds: float,
    airsim_module: ModuleType | Any | None = None,
    vehicle_name: str = "",
) -> str:
    try:
        with socket.create_connection((host, port), timeout=timeout_seconds):
            pass
    except OSError:
        return RPC_NOT_LISTENING
    try:
        airsim = airsim_module or _load_airsim_module()
        client = airsim.MultirotorClient(ip=host, port=port, timeout_value=timeout_seconds)
        if not client.ping():
            return RPC_LISTENING_UNRESPONSIVE
        client.getMultirotorState(vehicle_name=vehicle_name)
    except Exception:
        return RPC_LISTENING_UNRESPONSIVE
    return RPC_HEALTHY


def wait_for_airsim_rpc_ready(
    *,
    host: str,
    port: int,
    process,
    launched_by_this_process: bool,
    startup_timeout_seconds: float,
    existing_unresponsive_timeout_seconds: float,
    poll_interval_seconds: float,
    probe_timeout_seconds: float,
    airsim_module: ModuleType | Any | None = None,
    vehicle_name: str = "",
    time_func: Callable[[], float] = time.monotonic,
    sleep_func: Callable[[float], None] = time.sleep,
) -> str:
    deadline_seconds = startup_timeout_seconds if launched_by_this_process else existing_unresponsive_timeout_seconds
    started_at = time_func()
    while True:
        elapsed = time_func() - started_at
        process_alive = process is None or process.poll() is None
        rpc_state = probe_airsim_rpc(
            host,
            port,
            timeout_seconds=probe_timeout_seconds,
            airsim_module=airsim_module,
            vehicle_name=vehicle_name,
        )
        print(f"[ENV-WAIT] elapsed={elapsed:.1f}", flush=True)
        print(f"[ENV-WAIT] process_alive={process_alive}", flush=True)
        print(f"[ENV-WAIT] rpc_state={rpc_state}", flush=True)
        if rpc_state == RPC_HEALTHY:
            return rpc_state
        if not process_alive:
            raise RuntimeError("CityEnviron process exited before AirSim RPC became healthy.")
        if elapsed >= deadline_seconds:
            raise RuntimeError(
                f"AirSim RPC did not become healthy within {deadline_seconds:.1f}s; last_state={rpc_state}"
            )
        sleep_func(poll_interval_seconds)


class AirSimManualControlWorker(QObject):
    state_changed = Signal(dict)
    command_changed = Signal(dict)
    status_changed = Signal(str)
    error_occurred = Signal(str)
    finished = Signal()

    def __init__(
        self,
        *,
        host: str,
        port: int,
        vehicle_name: str,
        config,
        airsim_module: ModuleType | Any | None = None,
        client_factory: Callable[[], Any] | None = None,
        time_func: Callable[[], float] = time.monotonic,
    ):
        super().__init__()
        validate_manual_flight_config(config)
        self.host = host
        self.port = port
        self.vehicle_name = vehicle_name
        self.config = config
        self._airsim_module = airsim_module
        self._client_factory = client_factory
        self._time_func = time_func
        self._client = None
        self._timer: QTimer | None = None
        self._stop_requested = threading.Event()
        self._lock = threading.RLock()
        self.pressed_keys: set[str] = set()
        self._gamepad_intent = ManualControlIntent()
        self._active_input_source = NO_INPUT_SOURCE
        self._pending_action: str | None = None
        self.control_connected = False
        self.api_control_enabled = False
        self.armed = False
        self.landed_state = "Unknown"
        self.action_busy = False
        self.control_mode = CONTROL_MODE_IDLE
        self.position_xyz = (0.0, 0.0, 0.0)
        self.velocity_xyz = (0.0, 0.0, 0.0)
        self.angular_velocity_xyz = (0.0, 0.0, 0.0)
        self.horizontal_speed = 0.0
        self.vertical_speed_abs = 0.0
        self.angular_speed = 0.0
        self.has_taken_off = False
        self.descent_was_requested = False
        self.ground_contact_confirmed = False
        self.safe_to_disarm = False
        self.ground_stable_since: float | None = None
        self.ground_stable_time = 0.0
        self.ground_contact_reason = "Not confirmed"
        self.collision_has_collided = False
        self.collision_object_name = ""
        self.collision_timestamp = 0
        self.worker_status = "Idle"
        self._last_command = ManualControlCommand(0.0, 0.0, 0.0, 0.0)
        self._last_motion_command = ManualControlCommand(0.0, 0.0, 0.0, 0.0)
        self._last_sent_motion = False
        self._async_commands: dict[int, tuple[str, float | None]] = {}
        self._braking_state: ManualBrakingState | None = None
        self._braking_generation = 0
        self._tick_index = 0
        self._flight_command_sequence = 0
        self._hover_command_count = 0
        self._move_command_count = 0
        self._diagnostics_enabled = _env_flag_enabled(CONTROL_DIAGNOSTICS_ENV_VAR)

    @Slot()
    def start(self) -> None:
        if self._timer is not None:
            return
        self._connect_client()
        self._timer = QTimer(self)
        self._timer.setInterval(int(1000 / self.config.control_rate_hz))
        self._timer.timeout.connect(self._tick)
        self._timer.start()
        self._set_status("Control connected")
        self._emit_state()

    @Slot()
    def stop(self) -> None:
        self._stop_requested.set()
        if self._timer is not None:
            self._timer.stop()
        if (
            self.config.auto_hover_on_close
            and self.api_control_enabled
            and self.armed
            and self.has_taken_off
            and self.control_mode != CONTROL_MODE_GROUND
        ):
            try:
                self._execute_hover(source="shutdown")
            except Exception as error:
                self._handle_rpc_error(error, context="shutdown_hover")
        with self._lock:
            self.pressed_keys.clear()
            self._gamepad_intent = ManualControlIntent()
            self._active_input_source = NO_INPUT_SOURCE
            self._pending_action = None
            self._braking_state = None
        self.control_connected = False
        self._emit_state()
        self.finished.emit()

    @Slot(str, bool)
    def set_key_state(self, key: str, is_pressed: bool) -> None:
        normalized = _normalize_key(key)
        if normalized not in MOVEMENT_KEYS and normalized != HOVER_KEY:
            return
        with self._lock:
            had_movement = self._movement_keys_pressed_locked()
            if is_pressed:
                if normalized == HOVER_KEY:
                    self.pressed_keys.clear()
                    self._gamepad_intent = ManualControlIntent()
                    self._active_input_source = KEYBOARD_SOURCE
                    self._cancel_braking_locked("space")
                    self._queue_hover_once_locked()
                else:
                    if self._braking_state is not None:
                        self._cancel_braking_locked(f"new_input:{normalized}")
                    self.pressed_keys.add(normalized)
                    if normalized == "F":
                        self.descent_was_requested = True
            else:
                self.pressed_keys.discard(normalized)
            has_movement = self._movement_keys_pressed_locked()
            if not self._gamepad_intent.has_motion:
                self._active_input_source = KEYBOARD_SOURCE if has_movement else NO_INPUT_SOURCE
            if (
                not is_pressed
                and normalized in MOVEMENT_KEYS
                and had_movement
                and not has_movement
                and self.config.auto_hover_on_key_release
                and not self._gamepad_intent.has_motion
            ):
                self._start_braking_locked(f"key_release:{normalized}")
        self._emit_command()

    @Slot(dict)
    def update_gamepad_intent(self, intent: dict) -> None:
        gamepad_intent = ManualControlIntent(
            forward_back=float(intent.get("forward_back", 0.0)),
            left_right=float(intent.get("left_right", 0.0)),
            vertical=float(intent.get("vertical", 0.0)),
            yaw=float(intent.get("yaw", 0.0)),
            emergency_hover=bool(intent.get("emergency_hover", False)),
            input_source=str(intent.get("input_source", GAMEPAD_SOURCE)),
        )
        with self._lock:
            was_active = self._gamepad_intent.has_motion
            self._gamepad_intent = gamepad_intent
            if gamepad_intent.emergency_hover:
                self.pressed_keys.clear()
                self._active_input_source = GAMEPAD_SOURCE
                self._cancel_braking_locked("gamepad_emergency_hover")
                self._queue_hover_once_locked()
            elif gamepad_intent.has_motion:
                self._active_input_source = GAMEPAD_SOURCE
                if self._braking_state is not None:
                    self._cancel_braking_locked("gamepad_new_input")
                if gamepad_intent.vertical > 0.0:
                    self.descent_was_requested = True
            else:
                self._active_input_source = KEYBOARD_SOURCE if self._movement_keys_pressed_locked() else NO_INPUT_SOURCE
                if was_active and self.config.auto_hover_on_key_release:
                    self._start_braking_locked("gamepad_release")
        self._emit_command()

    @Slot(str)
    def clear_gamepad_intent(self, reason: str = "gamepad_disconnected") -> None:
        with self._lock:
            was_active = self._gamepad_intent.has_motion
            self._gamepad_intent = ManualControlIntent()
            self._active_input_source = KEYBOARD_SOURCE if self._movement_keys_pressed_locked() else NO_INPUT_SOURCE
            if was_active and self.config.auto_hover_on_key_release:
                started = self._start_braking_locked(reason)
                if not started:
                    self._queue_hover_once_locked()
        self._emit_command()

    @Slot()
    def clear_movement_keys(self) -> None:
        with self._lock:
            had_keys = bool(self.pressed_keys)
            had_gamepad = self._gamepad_intent.has_motion
            had_braking = self._braking_state is not None
            self.pressed_keys.clear()
            self._gamepad_intent = ManualControlIntent()
            self._active_input_source = NO_INPUT_SOURCE
            if (had_keys or had_gamepad or had_braking) and self.config.auto_hover_on_key_release:
                self._cancel_braking_locked("clear_movement_keys")
                self._queue_hover_once_locked()
        self._emit_command()

    @Slot()
    def enable_api_control(self) -> None:
        self._queue_action("enable_api", "Enable API requested")

    @Slot()
    def disable_api_control(self) -> None:
        if self.armed:
            self._reject("Disarm before disabling API Control")
            return
        self._queue_action("disable_api", "Disable API requested")

    @Slot()
    def arm(self) -> None:
        self._queue_action("arm", "Arm requested")

    @Slot()
    def disarm(self) -> None:
        if not self.safe_to_disarm:
            self._reject("Disarm rejected: Safe To Disarm is False")
            return
        self._queue_action("disarm", "Disarm requested")

    @Slot()
    def takeoff(self) -> None:
        self._queue_action("takeoff", "Takeoff requested")

    @Slot()
    def request_hover(self) -> None:
        with self._lock:
            self.pressed_keys.clear()
            self._gamepad_intent = ManualControlIntent()
            self._active_input_source = NO_INPUT_SOURCE
            self._cancel_braking_locked("button")
            queued = self._queue_hover_once_locked()
        if queued:
            self._set_status("Hover requested")

    @Slot()
    def land(self) -> None:
        self._reject("Land command is disabled; descend with F and use Confirm Grounded")

    @Slot()
    def confirm_grounded(self) -> None:
        ok, reason = self._manual_ground_conditions_ok()
        if not ok:
            self.ground_contact_confirmed = False
            self.safe_to_disarm = False
            self.ground_contact_reason = reason
            self._set_status(f"Confirm Grounded rejected: {reason}")
            self._emit_state()
            return
        self.ground_contact_confirmed = True
        self.safe_to_disarm = True
        self.ground_contact_reason = "Manual confirmation accepted: motion stable"
        self.control_mode = CONTROL_MODE_GROUND
        self._set_status("Ground confirmed")
        self._emit_state()

    @Slot()
    def reconnect_rpc(self) -> None:
        try:
            self._connect_client()
            self._refresh_state()
            self._set_status("RPC reconnected")
            self._emit_state()
        except Exception as error:
            self._handle_rpc_error(error, context="reconnect")

    def _tick(self) -> None:
        if self._stop_requested.is_set():
            self.stop()
            return
        self._tick_index += 1
        try:
            self._purge_expired_async_commands()
            self._refresh_state()
            action = self._execute_pending_action()
            if action is None:
                action = self._send_current_command_if_allowed() or "NONE"
            if self._diagnostics_enabled:
                self._log_control_state(action)
            self._emit_state()
        except Exception as error:
            self._handle_rpc_error(error, context="control")

    def _connect_client(self) -> None:
        if self._client is None:
            if self._client_factory is not None:
                self._client = self._client_factory()
            else:
                airsim = self._load_airsim_module()
                self._client = airsim.MultirotorClient(
                    ip=self.host,
                    port=self.port,
                    timeout_value=self.config.rpc_timeout_seconds,
                )
        if not self._client.ping():
            raise RuntimeError("AirSim ping returned False")
        self.control_connected = True

    def _refresh_state(self) -> None:
        client = self._require_client()
        state = client.getMultirotorState(vehicle_name=self.vehicle_name)
        kinematics = state.kinematics_estimated
        position = kinematics.position
        linear = kinematics.linear_velocity
        angular = kinematics.angular_velocity
        self.position_xyz = (float(position.x_val), float(position.y_val), float(position.z_val))
        self.velocity_xyz = (float(linear.x_val), float(linear.y_val), float(linear.z_val))
        self.angular_velocity_xyz = (float(angular.x_val), float(angular.y_val), float(angular.z_val))
        self.horizontal_speed = math.hypot(self.velocity_xyz[0], self.velocity_xyz[1])
        self.vertical_speed_abs = abs(self.velocity_xyz[2])
        self.angular_speed = math.sqrt(sum(value * value for value in self.angular_velocity_xyz))
        self.landed_state = _landed_state_name(getattr(state, "landed_state", "Unknown"), self._airsim_module)
        self.api_control_enabled = bool(client.isApiControlEnabled(vehicle_name=self.vehicle_name))
        self.armed = bool(getattr(state, "armed", self.armed))
        self._refresh_collision_diagnostics()
        self._update_motion_stability()
        self._update_safe_to_disarm()

    def _refresh_collision_diagnostics(self) -> None:
        client = self._client
        if client is None or not hasattr(client, "simGetCollisionInfo"):
            return
        try:
            collision = client.simGetCollisionInfo(vehicle_name=self.vehicle_name)
        except Exception:
            return
        self.collision_has_collided = bool(getattr(collision, "has_collided", False))
        self.collision_object_name = str(getattr(collision, "object_name", ""))
        self.collision_timestamp = int(getattr(collision, "time_stamp", getattr(collision, "timestamp", 0)))

    def _update_motion_stability(self) -> None:
        stable = (
            self.horizontal_speed <= self.config.ground_speed_xy_threshold_mps
            and self.vertical_speed_abs <= self.config.ground_speed_z_threshold_mps
            and self.angular_speed <= self.config.ground_angular_speed_threshold
        )
        now = self._time_func()
        if stable:
            if self.ground_stable_since is None:
                self.ground_stable_since = now
            self.ground_stable_time = max(0.0, now - self.ground_stable_since)
        else:
            self.ground_stable_since = None
            self.ground_stable_time = 0.0
        if not self.ground_contact_confirmed:
            if self.has_taken_off and self.descent_was_requested and stable:
                self.ground_contact_reason = "Motion stable; press Confirm Grounded"
            else:
                self.ground_contact_reason = "Not confirmed"

    def _manual_ground_conditions_ok(self) -> tuple[bool, str]:
        if not self.has_taken_off:
            return False, "Takeoff session has not completed"
        if not self.descent_was_requested:
            return False, "Manual F descent was not requested"
        if self.horizontal_speed > self.config.ground_speed_xy_threshold_mps:
            return False, "Horizontal speed is too high"
        if self.vertical_speed_abs > self.config.ground_speed_z_threshold_mps:
            return False, "Vertical speed is too high"
        if self.angular_speed > self.config.ground_angular_speed_threshold:
            return False, "Angular speed is too high"
        if self.ground_stable_time < self.config.ground_confirmation_seconds:
            return False, "Motion has not been stable long enough"
        return True, "Motion stable"

    def _update_safe_to_disarm(self) -> None:
        self.safe_to_disarm = (
            self.api_control_enabled
            and self.armed
            and self.control_connected
            and not self.action_busy
            and self.ground_contact_confirmed
        )

    def _execute_pending_action(self) -> str | None:
        with self._lock:
            action = self._pending_action
            self._pending_action = None
        if action is None:
            return None
        self.action_busy = True
        try:
            if action == "enable_api":
                self._require_client().enableApiControl(True, vehicle_name=self.vehicle_name)
                self.api_control_enabled = True
                self._set_status("API Control enabled")
            elif action == "disable_api":
                self._require_client().enableApiControl(False, vehicle_name=self.vehicle_name)
                self.api_control_enabled = False
                self._set_status("API Control disabled")
            elif action == "arm":
                if not self.api_control_enabled:
                    self._reject("Enable API Control before Arm")
                    return action
                self._require_client().armDisarm(True, vehicle_name=self.vehicle_name)
                self.armed = True
                self._reset_ground_session()
                self._set_status("Armed")
            elif action == "disarm":
                self._require_client().armDisarm(False, vehicle_name=self.vehicle_name)
                self.armed = False
                self._reset_ground_session()
                self.control_mode = CONTROL_MODE_GROUND
                self._set_status("Disarmed")
            elif action == "takeoff":
                self._execute_takeoff()
            elif action == "hover":
                self._execute_hover(source="pending_action")
            else:
                self._reject(f"Unknown action: {action}")
        finally:
            self.action_busy = False
            self._update_safe_to_disarm()
            self._emit_state()
        return action

    def _execute_takeoff(self) -> None:
        if not self.api_control_enabled or not self.armed:
            self._reject("Enable API Control and Arm before Takeoff")
            return
        future = self._require_client().takeoffAsync(vehicle_name=self.vehicle_name)
        if hasattr(future, "join"):
            future.join()
        self.has_taken_off = True
        self.descent_was_requested = False
        self.ground_contact_confirmed = False
        self.safe_to_disarm = False
        self.control_mode = CONTROL_MODE_HOVER
        self._set_status("Takeoff complete")

    def _send_current_command_if_allowed(self) -> str | None:
        with self._lock:
            pressed = set(self.pressed_keys)
            intent = self._effective_intent_locked(pressed)
        command = command_from_intent(intent, self.config)
        self._last_command = command
        self._emit_command()
        if not command.has_motion:
            if self.control_mode == CONTROL_MODE_BRAKING:
                return self._send_braking_command_or_hover()
            return None
        if not self._movement_allowed():
            return None
        with self._lock:
            if self._braking_state is not None:
                self._cancel_braking_locked("movement_command")
        mode = CONTROL_MODE_DESCENDING if command.vz > 0.0 else CONTROL_MODE_MOVE
        self.control_mode = mode
        if mode == CONTROL_MODE_DESCENDING:
            self.descent_was_requested = True
        self._send_velocity_command(command, source="move", command_label="move")
        self._last_motion_command = command
        return "move"

    def _effective_intent_locked(self, pressed_keys: set[str] | None = None) -> ManualControlIntent:
        if self._gamepad_intent.has_motion or self._gamepad_intent.emergency_hover:
            self._active_input_source = GAMEPAD_SOURCE
            return self._gamepad_intent
        keyboard_intent = keyboard_intent_from_keys(pressed_keys if pressed_keys is not None else set(self.pressed_keys))
        self._active_input_source = KEYBOARD_SOURCE if keyboard_intent.has_motion else NO_INPUT_SOURCE
        return keyboard_intent

    def _movement_allowed(self) -> bool:
        return self.control_connected and self.api_control_enabled and self.armed and self.has_taken_off

    def _send_velocity_command(self, command: ManualControlCommand, *, source: str, command_label: str) -> None:
        airsim = self._load_airsim_module()
        yaw_mode = airsim.YawMode(is_rate=True, yaw_or_rate=command.yaw_rate)
        self._record_async_command(
            "moveByVelocityBodyFrameAsync",
            self._require_client().moveByVelocityBodyFrameAsync(
                command.vx,
                command.vy,
                command.vz,
                self.config.command_duration_s,
                yaw_mode=yaw_mode,
                vehicle_name=self.vehicle_name,
            ),
            expires_after_seconds=self.config.command_duration_s + 1.0,
        )
        self._flight_command_sequence += 1
        self._move_command_count += 1
        self._last_sent_motion = True
        print(
            f"[CONTROL] command={command_label} sequence={self._flight_command_sequence} "
            f"source={source} vx={command.vx:.2f} vy={command.vy:.2f} vz={command.vz:.2f} "
            f"yaw={command.yaw_rate:.2f}",
            flush=True,
        )

    def _execute_hover(self, *, source: str) -> bool:
        if not self.api_control_enabled or not self.armed:
            return False
        with self._lock:
            has_movement = self._movement_keys_pressed_locked()
        if self.control_mode == CONTROL_MODE_HOVER and not self._last_sent_motion and not has_movement:
            return False
        future = self._require_client().hoverAsync(vehicle_name=self.vehicle_name)
        if hasattr(future, "join"):
            future.join()
        with self._lock:
            self._braking_state = None
        self._flight_command_sequence += 1
        self._hover_command_count += 1
        self._last_sent_motion = False
        self.control_mode = CONTROL_MODE_HOVER
        self._set_status("Hover")
        print(
            f"[CONTROL] command=hoverAsync sequence={self._flight_command_sequence} "
            f"source={source} hover_count={self._hover_command_count}",
            flush=True,
        )
        return True

    def _start_braking_locked(self, source: str) -> bool:
        if self._braking_state is not None or not self._last_motion_command.has_motion:
            return False
        if not self._movement_allowed():
            return False
        now = self._time_func()
        self._braking_generation += 1
        command = self._last_motion_command
        self._braking_state = ManualBrakingState(
            generation=self._braking_generation,
            source=source,
            started_at=now,
            phase=BRAKING_PHASE_RAMP,
            phase_started_at=now,
            start_command=command,
            uses_horizontal=command.vx != 0.0 or command.vy != 0.0,
            uses_vertical=command.vz != 0.0,
            uses_yaw=command.yaw_rate != 0.0,
        )
        self.control_mode = CONTROL_MODE_BRAKING
        self._last_sent_motion = False
        self._set_status("Braking")
        return True

    def _cancel_braking_locked(self, source: str) -> None:
        if self._braking_state is None:
            return
        self._braking_state = None
        self._braking_generation += 1
        print(f"[CONTROL] braking_cancel source={source}", flush=True)

    def _send_braking_command_or_hover(self) -> str | None:
        with self._lock:
            braking = self._braking_state
        if braking is None:
            return None
        if not self._movement_allowed():
            with self._lock:
                self._cancel_braking_locked("movement_not_allowed")
            return None
        elapsed = max(0.0, self._time_func() - braking.started_at)
        if elapsed >= self.config.braking_max_duration_s:
            self._log_braking_exit(braking, elapsed, "timeout")
            return "hoverAsync" if self._execute_hover(source="braking:timeout") else "NONE"
        if braking.phase == BRAKING_PHASE_RAMP:
            alpha = max(0.0, 1.0 - elapsed / self.config.braking_duration_s)
            if alpha <= 0.0:
                braking = self._transition_braking_to_settle(braking)
                target = ManualControlCommand(0.0, 0.0, 0.0, 0.0)
            else:
                target = ManualControlCommand(
                    braking.start_command.vx * alpha,
                    braking.start_command.vy * alpha,
                    braking.start_command.vz * alpha,
                    braking.start_command.yaw_rate * alpha,
                )
            self._log_braking_tick(braking, elapsed, alpha, target)
            self._send_velocity_command(target, source="braking", command_label="brake")
            return "brake"
        stable, details = self._braking_measured_motion_below_threshold(braking)
        stable_ticks = braking.stable_ticks + 1 if stable else 0
        braking = self._replace_braking_state(braking, stable_ticks=stable_ticks)
        target = ManualControlCommand(0.0, 0.0, 0.0, 0.0)
        self._log_braking_tick(braking, elapsed, 0.0, target, details=details)
        if stable_ticks >= self.config.braking_stable_ticks_required:
            self._log_braking_exit(braking, elapsed, "stable_motion")
            return "hoverAsync" if self._execute_hover(source="braking:stable_motion") else "NONE"
        self._send_velocity_command(target, source="braking", command_label="brake")
        return "brake"

    def _transition_braking_to_settle(self, braking: ManualBrakingState) -> ManualBrakingState:
        updated = self._replace_braking_state(
            braking,
            phase=BRAKING_PHASE_SETTLE,
            phase_started_at=self._time_func(),
            stable_ticks=0,
        )
        if self._diagnostics_enabled:
            print(
                f"[CONTROL-BRAKE] phase_transition=RAMP->SETTLE "
                f"tick={self._tick_index} generation={braking.generation}",
                flush=True,
            )
        return updated

    def _replace_braking_state(self, braking: ManualBrakingState, **changes) -> ManualBrakingState:
        updated = ManualBrakingState(
            generation=changes.get("generation", braking.generation),
            source=changes.get("source", braking.source),
            started_at=changes.get("started_at", braking.started_at),
            phase=changes.get("phase", braking.phase),
            phase_started_at=changes.get("phase_started_at", braking.phase_started_at),
            start_command=changes.get("start_command", braking.start_command),
            uses_horizontal=changes.get("uses_horizontal", braking.uses_horizontal),
            uses_vertical=changes.get("uses_vertical", braking.uses_vertical),
            uses_yaw=changes.get("uses_yaw", braking.uses_yaw),
            stable_ticks=changes.get("stable_ticks", braking.stable_ticks),
        )
        with self._lock:
            if self._braking_state is not None and self._braking_state.generation == braking.generation:
                self._braking_state = updated
        return updated

    def _braking_measured_motion_below_threshold(self, braking: ManualBrakingState) -> tuple[bool, dict[str, bool]]:
        details = {"horizontal_ok": True, "vertical_ok": True, "yaw_ok": True}
        if braking.uses_horizontal:
            details["horizontal_ok"] = self.horizontal_speed <= self.config.braking_horizontal_speed_threshold_mps
        if braking.uses_vertical:
            details["vertical_ok"] = self.vertical_speed_abs <= self.config.braking_vertical_speed_threshold_mps
        if braking.uses_yaw:
            details["yaw_ok"] = abs(self.angular_velocity_xyz[2]) <= self.config.braking_angular_speed_threshold
        return all(details.values()), details

    def _queue_action(self, action: str, status: str) -> None:
        with self._lock:
            self._pending_action = action
        self._set_status(status)

    def _queue_hover_once_locked(self) -> bool:
        if self.control_mode == CONTROL_MODE_HOVER and not self._last_sent_motion:
            return False
        if self._pending_action == "hover":
            return False
        self._pending_action = "hover"
        return True

    def _movement_keys_pressed_locked(self) -> bool:
        return any(key in self.pressed_keys for key in MOVEMENT_KEYS)

    def _record_async_command(self, name: str, future, expires_after_seconds: float | None) -> None:
        self._async_commands[id(future)] = (
            name,
            self._time_func() + expires_after_seconds if expires_after_seconds is not None else None,
        )

    def _purge_expired_async_commands(self) -> None:
        now = self._time_func()
        expired = [key for key, (_, deadline) in self._async_commands.items() if deadline is not None and deadline <= now]
        for key in expired:
            self._async_commands.pop(key, None)

    def _reset_ground_session(self) -> None:
        self.has_taken_off = False
        self.descent_was_requested = False
        self.ground_contact_confirmed = False
        self.safe_to_disarm = False
        self.ground_stable_since = None
        self.ground_stable_time = 0.0
        self.ground_contact_reason = "Not confirmed"

    def _handle_rpc_error(self, error: Exception, *, context: str) -> None:
        with self._lock:
            self.pressed_keys.clear()
            self._gamepad_intent = ManualControlIntent()
            self._active_input_source = NO_INPUT_SOURCE
            self._pending_action = None
            self._braking_state = None
        self.control_connected = False
        self._last_sent_motion = False
        message = f"{context} RPC error: {error}"
        self._set_status(message)
        self.error_occurred.emit(message)
        self._emit_state()

    def _reject(self, message: str) -> None:
        self._set_status(message)
        self.error_occurred.emit(message)
        self._emit_state()

    def _set_status(self, status: str) -> None:
        self.worker_status = status
        self.status_changed.emit(status)

    def _emit_command(self) -> None:
        self.command_changed.emit(
            {
                "vx": self._last_command.vx,
                "vy": self._last_command.vy,
                "vz": self._last_command.vz,
                "yaw_rate": self._last_command.yaw_rate,
                "pressed_keys": tuple(sorted(self.pressed_keys)),
                "control_mode": self.control_mode,
                "input_source": self._active_input_source,
            }
        )

    def _emit_state(self) -> None:
        self._update_safe_to_disarm()
        self.state_changed.emit(self.state_dict())

    def state_dict(self) -> dict[str, object]:
        return {
            "api_control_enabled": self.api_control_enabled,
            "armed": self.armed,
            "landed_state": self.landed_state,
            "control_mode": self.control_mode,
            "worker_status": self.worker_status,
            "control_connected": self.control_connected,
            "action_busy": self.action_busy,
            "position_xyz": self.position_xyz,
            "velocity_xyz": self.velocity_xyz,
            "angular_velocity_xyz": self.angular_velocity_xyz,
            "horizontal_speed": self.horizontal_speed,
            "vertical_speed": self.velocity_xyz[2],
            "angular_speed": self.angular_speed,
            "has_taken_off": self.has_taken_off,
            "descent_was_requested": self.descent_was_requested,
            "ground_stable_time": self.ground_stable_time,
            "ground_contact_confirmed": self.ground_contact_confirmed,
            "safe_to_disarm": self.safe_to_disarm,
            "ground_contact_reason": self.ground_contact_reason,
            "collision_has_collided": self.collision_has_collided,
            "collision_object_name": self.collision_object_name,
            "collision_timestamp": self.collision_timestamp,
            "input_source": self._active_input_source,
        }

    def _log_control_state(self, flight_command: str) -> None:
        print(
            f"[CONTROL-STATE] tick={self._tick_index} mode={self.control_mode} "
            f"keys={sorted(self.pressed_keys)} pos={self.position_xyz} vel={self.velocity_xyz} "
            f"horizontal_speed={self.horizontal_speed:.3f} angular_speed={self.angular_speed:.3f} "
            f"flight_command={flight_command}",
            flush=True,
        )

    def _log_braking_tick(
        self,
        braking: ManualBrakingState,
        elapsed: float,
        alpha: float,
        target: ManualControlCommand,
        *,
        details: dict[str, bool] | None = None,
    ) -> None:
        if not self._diagnostics_enabled:
            return
        details = details or {"horizontal_ok": True, "vertical_ok": True, "yaw_ok": True}
        print(
            f"[CONTROL-BRAKE] tick={self._tick_index} generation={braking.generation} "
            f"phase={braking.phase} elapsed_total={elapsed:.2f} "
            f"elapsed_phase={self._time_func() - braking.phase_started_at:.2f} alpha={alpha:.2f} "
            f"start=({braking.start_command.vx:.2f},{braking.start_command.vy:.2f},"
            f"{braking.start_command.vz:.2f},{braking.start_command.yaw_rate:.2f}) "
            f"target=({target.vx:.2f},{target.vy:.2f},{target.vz:.2f},{target.yaw_rate:.2f}) "
            f"horizontal_speed={self.horizontal_speed:.3f} vz={self.velocity_xyz[2]:.3f} "
            f"angular_speed={self.angular_speed:.3f} wz={self.angular_velocity_xyz[2]:.3f} "
            f"horizontal_ok={details['horizontal_ok']} vertical_ok={details['vertical_ok']} "
            f"yaw_ok={details['yaw_ok']} stable_count={braking.stable_ticks}/"
            f"{self.config.braking_stable_ticks_required}",
            flush=True,
        )

    def _log_braking_exit(self, braking: ManualBrakingState, elapsed: float, reason: str) -> None:
        if self._diagnostics_enabled:
            print(
                f"[CONTROL-BRAKE] generation={braking.generation} phase={braking.phase} "
                f"elapsed={elapsed:.2f} exit_reason={reason}",
                flush=True,
            )

    def _require_client(self):
        if self._client is None:
            raise RuntimeError("AirSim control client is not connected.")
        return self._client

    def _load_airsim_module(self):
        return self._airsim_module or _load_airsim_module()


def _axis_value(pressed_keys: set[str], *, positive: str, negative: str) -> float:
    positive_pressed = positive in pressed_keys
    negative_pressed = negative in pressed_keys
    if positive_pressed == negative_pressed:
        return 0.0
    return 1.0 if positive_pressed else -1.0


def _normalize_key(key: str) -> str:
    if key == " ":
        return HOVER_KEY
    return str(key).upper()


def _env_flag_enabled(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes", "on"}


def _load_airsim_module():
    try:
        import airsim
    except ModuleNotFoundError as error:
        raise RuntimeError("The AirSim Python package is required for Stage 2E.") from error
    return airsim


def _landed_state_name(value, airsim_module) -> str:
    if isinstance(value, str):
        return value
    try:
        airsim = airsim_module or _load_airsim_module()
        landed = getattr(getattr(airsim, "LandedState", object), "Landed", None)
        flying = getattr(getattr(airsim, "LandedState", object), "Flying", None)
        if value == landed:
            return "Landed"
        if value == flying:
            return "Flying"
    except Exception:
        pass
    if value == 0:
        return "Landed"
    if value == 1:
        return "Flying"
    return str(value)
