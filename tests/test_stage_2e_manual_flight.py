import os
import socket
import sys
import time
from dataclasses import replace
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from config import STAGE_2E_MANUAL_FLIGHT_CONFIG
from src.airsim_manual_control import (
    AirSimManualControlWorker,
    RPC_HEALTHY,
    RPC_LISTENING_UNRESPONSIVE,
    RPC_NOT_LISTENING,
    compute_manual_command,
    probe_airsim_rpc,
    validate_manual_flight_config,
    wait_for_airsim_rpc_ready,
)


def run_case(name, fn):
    try:
        fn()
        print(f"[PASS] {name}")
        return True
    except Exception as error:
        print(f"[FAIL] {name}: {error}")
        return False


def test_config_valid():
    validate_manual_flight_config(STAGE_2E_MANUAL_FLIGHT_CONFIG)


def test_key_mapping_and_opposites():
    cfg = STAGE_2E_MANUAL_FLIGHT_CONFIG
    command = compute_manual_command({"W", "A", "R", "Q"}, cfg)
    if command.vx != cfg.horizontal_speed_mps or command.vy != -cfg.horizontal_speed_mps:
        raise RuntimeError(command)
    if command.vz != -cfg.vertical_speed_mps or command.yaw_rate != -cfg.yaw_rate_deg_s:
        raise RuntimeError(command)
    if compute_manual_command({"W", "S", "A", "D", "R", "F", "Q", "E"}, cfg).has_motion:
        raise RuntimeError("Opposite keys should cancel")


def test_rpc_health_states():
    port = get_unused_port()
    if probe_airsim_rpc("127.0.0.1", port, timeout_seconds=0.01, airsim_module=FakeAirSimModule()) != RPC_NOT_LISTENING:
        raise RuntimeError("Expected NOT_LISTENING")
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    sock.listen(1)
    try:
        state = probe_airsim_rpc(
            "127.0.0.1",
            sock.getsockname()[1],
            timeout_seconds=0.01,
            airsim_module=FailingAirSimModule(),
        )
    finally:
        sock.close()
    if state != RPC_LISTENING_UNRESPONSIVE:
        raise RuntimeError(state)


def test_wait_until_healthy_and_timeout():
    import src.airsim_manual_control as module

    states = iter([RPC_NOT_LISTENING, RPC_LISTENING_UNRESPONSIVE, RPC_HEALTHY])
    original_probe = module.probe_airsim_rpc
    module.probe_airsim_rpc = lambda *args, **kwargs: next(states)
    try:
        result = wait_for_airsim_rpc_ready(
            host="127.0.0.1",
            port=41451,
            process=None,
            launched_by_this_process=True,
            startup_timeout_seconds=10.0,
            existing_unresponsive_timeout_seconds=1.0,
            poll_interval_seconds=0.0,
            probe_timeout_seconds=0.01,
        )
    finally:
        module.probe_airsim_rpc = original_probe
    if result != RPC_HEALTHY:
        raise RuntimeError(result)

    now = [0.0]
    module.probe_airsim_rpc = lambda *args, **kwargs: RPC_LISTENING_UNRESPONSIVE
    try:
        try:
            wait_for_airsim_rpc_ready(
                host="127.0.0.1",
                port=41451,
                process=None,
                launched_by_this_process=False,
                startup_timeout_seconds=90.0,
                existing_unresponsive_timeout_seconds=1.0,
                poll_interval_seconds=0.5,
                probe_timeout_seconds=0.01,
                time_func=lambda: now[0],
                sleep_func=lambda seconds: now.__setitem__(0, now[0] + seconds),
            )
        except RuntimeError:
            return
    finally:
        module.probe_airsim_rpc = original_probe
    raise RuntimeError("Expected bounded timeout")


def test_no_move_before_ready():
    worker, client = make_worker()
    worker.set_key_state("W", True)
    worker._send_current_command_if_allowed()
    if client.calls_by_name("moveByVelocityBodyFrameAsync"):
        raise RuntimeError("Movement was sent before ready")


def test_release_enters_braking_not_hover():
    worker, client = make_flying_worker()
    worker.set_key_state("W", True)
    worker._send_current_command_if_allowed()
    worker.set_key_state("W", False)
    if worker.control_mode != "BRAKING":
        raise RuntimeError(worker.control_mode)
    if client.calls_by_name("hoverAsync"):
        raise RuntimeError("Normal release must not directly hover")


def test_ramp_reduces_command_and_enters_settle():
    now = [0.0]
    worker, client = make_flying_worker(time_func=lambda: now[0])
    client.velocity = (1.0, 0.0, 0.0)
    worker.set_key_state("W", True)
    worker._send_current_command_if_allowed()
    worker.set_key_state("W", False)
    now[0] = 0.2
    worker._tick()
    now[0] = 0.4
    worker._tick()
    moves = client.calls_by_name("moveByVelocityBodyFrameAsync")
    if not (moves[-2][1][0] > moves[-1][1][0] > 0):
        raise RuntimeError(moves[-2:])
    now[0] = STAGE_2E_MANUAL_FLIGHT_CONFIG.braking_duration_s + 0.01
    worker._tick()
    if worker._braking_state.phase != "SETTLE" or client.calls_by_name("hoverAsync"):
        raise RuntimeError((worker._braking_state, client.calls_by_name("hoverAsync")))


def test_settle_hovers_after_consecutive_stability_and_resets():
    now = [0.0]
    worker, client = make_flying_worker(time_func=lambda: now[0])
    enter_settle(worker, client, now, "W")
    for speed in (0.05, 0.05, 0.30, 0.05, 0.05, 0.05):
        client.velocity = (speed, 0.0, 0.0)
        now[0] += 0.1
        worker._tick()
    if client.calls_by_name("hoverAsync"):
        raise RuntimeError("Unstable sample should reset stable counter")
    client.velocity = (0.05, 0.0, 0.0)
    now[0] += 0.1
    worker._tick()
    if len(client.calls_by_name("hoverAsync")) != 1 or worker.control_mode != "HOVER":
        raise RuntimeError((client.calls_by_name("hoverAsync"), worker.control_mode))


def test_settle_fast_keeps_zero_velocity_without_hover():
    now = [0.0]
    worker, client = make_flying_worker(time_func=lambda: now[0])
    enter_settle(worker, client, now, "W")
    for _ in range(3):
        client.velocity = (0.8, 0.0, 0.0)
        now[0] += 0.1
        worker._tick()
    if client.calls_by_name("hoverAsync"):
        raise RuntimeError("Fast SETTLE must not hover")
    if client.calls_by_name("moveByVelocityBodyFrameAsync")[-1][1][0:4] != (
        0.0,
        0.0,
        0.0,
        STAGE_2E_MANUAL_FLIGHT_CONFIG.command_duration_s,
    ):
        raise RuntimeError("Expected zero velocity settle command")


def test_timeout_new_input_space_and_hover_invariant():
    cfg = replace(STAGE_2E_MANUAL_FLIGHT_CONFIG, braking_duration_s=0.2, braking_max_duration_s=0.3)
    now = [0.0]
    worker, client = make_flying_worker(config=cfg, time_func=lambda: now[0])
    worker.set_key_state("W", True)
    worker._send_current_command_if_allowed()
    worker.set_key_state("W", False)
    now[0] = 0.31
    worker._tick()
    if len(client.calls_by_name("hoverAsync")) != 1:
        raise RuntimeError("Timeout should hover once")
    move_count = len(client.calls_by_name("moveByVelocityBodyFrameAsync"))
    worker._tick()
    if len(client.calls_by_name("moveByVelocityBodyFrameAsync")) != move_count:
        raise RuntimeError("HOVER replayed stale movement")

    worker, client = make_flying_worker()
    worker.set_key_state("W", True)
    worker._send_current_command_if_allowed()
    worker.set_key_state("W", False)
    worker.set_key_state("D", True)
    worker._send_current_command_if_allowed()
    if worker.control_mode != "MOVE" or client.calls_by_name("hoverAsync"):
        raise RuntimeError("New input during braking should resume MOVE without hover")

    worker, client = make_flying_worker()
    worker.set_key_state("W", True)
    worker._send_current_command_if_allowed()
    worker.set_key_state("W", False)
    worker.set_key_state("SPACE", True)
    worker._execute_pending_action()
    if worker.control_mode != "HOVER" or len(client.calls_by_name("hoverAsync")) != 1:
        raise RuntimeError("Space should emergency hover")


def test_vertical_and_yaw_relevant_axes():
    now = [0.0]
    worker, client = make_flying_worker(time_func=lambda: now[0])
    enter_settle(worker, client, now, "F")
    for _ in range(STAGE_2E_MANUAL_FLIGHT_CONFIG.braking_stable_ticks_required):
        client.velocity = (0.0, 0.0, 0.01)
        now[0] += 0.1
        worker._tick()
    if len(client.calls_by_name("hoverAsync")) != 1:
        raise RuntimeError("Expected vertical stable handoff")

    now = [0.0]
    worker, client = make_flying_worker(time_func=lambda: now[0])
    client.angular_velocity = (2.0, 0.0, 0.01)
    enter_settle(worker, client, now, "E")
    for _ in range(STAGE_2E_MANUAL_FLIGHT_CONFIG.braking_stable_ticks_required):
        now[0] += 0.1
        worker._tick()
    if len(client.calls_by_name("hoverAsync")) != 1:
        raise RuntimeError("Yaw braking should use wz, not full angular speed")


def test_confirm_grounded_and_disarm_safety():
    now = [0.0]
    worker, _ = make_flying_worker(time_func=lambda: now[0])
    worker.has_taken_off = True
    worker.descent_was_requested = False
    worker.horizontal_speed = 0.0
    worker.vertical_speed_abs = 0.0
    worker.angular_speed = 0.0
    worker.ground_stable_time = 2.0
    worker.confirm_grounded()
    if worker.safe_to_disarm:
        raise RuntimeError("Confirm Grounded should require F descent")
    worker.descent_was_requested = True
    worker.confirm_grounded()
    if not worker.safe_to_disarm or worker.control_mode != "GROUND":
        raise RuntimeError(worker.state_dict())
    if worker.armed is False:
        raise RuntimeError("Confirm Grounded must not disarm")

    worker, client = make_flying_worker()
    worker.has_taken_off = True
    worker.descent_was_requested = True
    worker.ground_contact_confirmed = True
    worker.safe_to_disarm = True
    worker.disarm()
    worker._execute_pending_action()
    if worker.armed or worker.has_taken_off or worker.safe_to_disarm:
        raise RuntimeError(worker.state_dict())
    worker.disable_api_control()
    worker._execute_pending_action()
    if worker.api_control_enabled:
        raise RuntimeError("Disable API failed")
    if not client.calls_by_name("armDisarm") or not client.calls_by_name("enableApiControl"):
        raise RuntimeError(client.calls)


def test_diagnostics_do_not_confirm_grounded():
    worker, _ = make_flying_worker()
    worker.has_taken_off = True
    worker.descent_was_requested = True
    worker.position_xyz = (0.0, 0.0, 0.0)
    worker.landed_state = "Landed"
    worker.collision_has_collided = True
    worker.ground_contact_confirmed = False
    worker._update_safe_to_disarm()
    if worker.safe_to_disarm:
        raise RuntimeError("World Z / collision / LandedState alone must not enable disarm")


def test_shutdown_hover_and_no_forbidden_apis():
    worker, client = make_flying_worker()
    worker.control_mode = "MOVE"
    worker.stop()
    if len(client.calls_by_name("hoverAsync")) != 1:
        raise RuntimeError("Airborne close should hover once")
    if client.calls_by_name("armDisarm") or client.calls_by_name("takeoffAsync"):
        raise RuntimeError("Shutdown must not auto disarm or takeoff")
    source = open(os.path.join(project_root, "src", "airsim_manual_control.py"), encoding="utf-8").read()
    forbidden = [
        "landAsync(",
        "reset(",
        "simSetVehiclePose(",
        "simSetCameraPose(",
        "setVelocityControllerGains",
        "setPositionControllerGains",
        ".terminate(",
        "DepthPerspective",
    ]
    matches = [item for item in forbidden if item in source]
    if matches:
        raise RuntimeError(matches)


def enter_settle(worker, client, now, key):
    client.velocity = (1.0, 0.0, 0.0) if key == "W" else (0.0, 0.0, 1.0)
    worker.set_key_state(key, True)
    worker._send_current_command_if_allowed()
    worker.set_key_state(key, False)
    now[0] = STAGE_2E_MANUAL_FLIGHT_CONFIG.braking_duration_s + 0.01
    worker._tick()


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


def get_unused_port():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


class FakeAirSimModule:
    class LandedState:
        Landed = 0
        Flying = 1

    def MultirotorClient(self, ip, port, timeout_value):
        return FakeMultirotorClient()

    def YawMode(self, is_rate, yaw_or_rate):
        return SimpleNamespace(is_rate=is_rate, yaw_or_rate=yaw_or_rate)


class FailingAirSimModule(FakeAirSimModule):
    def MultirotorClient(self, ip, port, timeout_value):
        raise RuntimeError("unresponsive")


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


def main():
    cases = [
        ("config valid", test_config_valid),
        ("key mapping and opposites", test_key_mapping_and_opposites),
        ("rpc health states", test_rpc_health_states),
        ("wait until healthy and timeout", test_wait_until_healthy_and_timeout),
        ("no move before ready", test_no_move_before_ready),
        ("release enters braking not hover", test_release_enters_braking_not_hover),
        ("ramp reduces and enters settle", test_ramp_reduces_command_and_enters_settle),
        ("settle hovers after stability and resets", test_settle_hovers_after_consecutive_stability_and_resets),
        ("settle fast keeps zero velocity", test_settle_fast_keeps_zero_velocity_without_hover),
        ("timeout new input space hover invariant", test_timeout_new_input_space_and_hover_invariant),
        ("vertical and yaw relevant axes", test_vertical_and_yaw_relevant_axes),
        ("confirm grounded and disarm safety", test_confirm_grounded_and_disarm_safety),
        ("diagnostics do not confirm grounded", test_diagnostics_do_not_confirm_grounded),
        ("shutdown hover and no forbidden apis", test_shutdown_hover_and_no_forbidden_apis),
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
