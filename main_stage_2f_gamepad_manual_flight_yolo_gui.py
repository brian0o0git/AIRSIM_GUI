from __future__ import annotations

import os
import sys

from config import (
    STAGE_2A_AIRSIM_CONNECTION_CONFIG,
    STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG,
    STAGE_2D_AIRSIM_YOLO_GUI_STREAM_CONFIG,
    STAGE_2E_MANUAL_FLIGHT_CONFIG,
)
from gui import AirSimManualControlWindow, AirSimYoloStreamWorker
from main_stage_2d_airsim_yolo_gui_stream import _require_cuda_device, _validate_stage_2d_config
from src import (
    AirSimManualControlWorker,
    AirSimYoloStreamProcessor,
    GamepadInputWorker,
    RealAirSimClient,
    VisionPipeline,
    ensure_airsim_environment_running,
    terminate_verified_airsim_process,
    validate_manual_flight_config,
    wait_for_airsim_rpc_ready,
)


def main() -> None:
    stage_2a = STAGE_2A_AIRSIM_CONNECTION_CONFIG
    stage_2b = STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG
    stage_2d = STAGE_2D_AIRSIM_YOLO_GUI_STREAM_CONFIG
    stage_2e = STAGE_2E_MANUAL_FLIGHT_CONFIG
    _validate_stage_2d_config(stage_2d)
    validate_manual_flight_config(stage_2e)
    device_info = _require_cuda_device(stage_2d.device)

    print("[STAGE] Stage 2F Gamepad Manual Flight YOLO GUI", flush=True)
    print(f"[DEVICE] requested={stage_2d.device}", flush=True)
    print(f"[DEVICE] cuda_available={device_info['cuda_available']}", flush=True)
    print(f"[DEVICE] gpu={device_info['gpu_name']}", flush=True)
    print(f"[ENV] executable={stage_2a.environment_executable}", flush=True)
    print(f"[RPC] host={stage_2a.host}", flush=True)
    print(f"[RPC] port={stage_2a.port}", flush=True)
    print(f"[CAMERA] {stage_2d.camera_name}", flush=True)
    print(f"[MODEL] {stage_2d.model_source}", flush=True)
    print(f"[GAMEPAD] enabled={stage_2e.gamepad_enabled}", flush=True)
    print(f"[GAMEPAD] deadzone={stage_2e.gamepad_deadzone}", flush=True)
    print(f"[GAMEPAD] poll_rate_hz={stage_2e.gamepad_poll_rate_hz}", flush=True)

    session = ensure_airsim_environment_running(
        stage_2a.environment_executable,
        host=stage_2a.host,
        port=stage_2a.port,
        auto_launch=stage_2a.auto_launch_environment,
        working_directory=stage_2a.environment_executable.parent,
    )
    print(f"[ENV] already_running={session.already_running}", flush=True)
    print(f"[ENV] launched_by_this_process={session.launched_by_this_process}", flush=True)
    wait_for_airsim_rpc_ready(
        host=stage_2a.host,
        port=stage_2a.port,
        process=session.process,
        launched_by_this_process=session.launched_by_this_process,
        startup_timeout_seconds=stage_2a.rpc_startup_timeout_seconds,
        existing_unresponsive_timeout_seconds=stage_2e.existing_rpc_unresponsive_timeout_seconds,
        poll_interval_seconds=stage_2a.rpc_poll_interval_seconds,
        probe_timeout_seconds=stage_2e.rpc_probe_timeout_seconds,
        vehicle_name=stage_2a.vehicle_name,
    )

    def processor_factory():
        stream_client = RealAirSimClient(
            host=stage_2a.host,
            port=stage_2a.port,
            vehicle_name=stage_2a.vehicle_name,
            rpc_startup_timeout_seconds=stage_2a.rpc_startup_timeout_seconds,
            rpc_poll_interval_seconds=stage_2a.rpc_poll_interval_seconds,
            flip_vertical=stage_2b.flip_vertical,
            channel_order="BGR",
        )
        stream_client.connect()
        pipeline = VisionPipeline(
            stream_client,
            camera_name=stage_2d.camera_name,
            model_name=stage_2d.model_source,
            confidence_threshold=stage_2d.confidence_threshold,
            iou_threshold=stage_2d.iou_threshold,
            image_size=stage_2d.image_size,
            device=stage_2d.device,
        )
        return AirSimYoloStreamProcessor(
            client=stream_client,
            pipeline=pipeline,
            camera_name=stage_2d.camera_name,
            target_fps=stage_2d.target_fps,
            rolling_fps_window=stage_2d.rolling_fps_window,
        )

    def stream_worker_factory():
        test_mode = os.environ.get("STAGE_2E_TEST_MODE") == "1"
        max_frames = os.environ.get("STAGE_2E_MAX_STREAM_FRAMES") if test_mode else None
        return AirSimYoloStreamWorker(
            processor_factory=processor_factory,
            warmup_frames=stage_2d.warmup_frames,
            max_frames=int(max_frames) if max_frames else None,
        )

    def control_client_factory():
        import airsim

        return airsim.MultirotorClient(
            ip=stage_2a.host,
            port=stage_2a.port,
            timeout_value=stage_2e.rpc_timeout_seconds,
        )

    control_worker = AirSimManualControlWorker(
        host=stage_2a.host,
        port=stage_2a.port,
        vehicle_name=stage_2a.vehicle_name,
        config=stage_2e,
        client_factory=control_client_factory,
    )
    gamepad_worker = (
        GamepadInputWorker(
            deadzone=stage_2e.gamepad_deadzone,
            poll_rate_hz=stage_2e.gamepad_poll_rate_hz,
        )
        if stage_2e.gamepad_enabled
        else None
    )

    def close_all_handler() -> str:
        return terminate_verified_airsim_process(
            session=session,
            executable_path=stage_2a.environment_executable,
            host=stage_2a.host,
            port=stage_2a.port,
        )

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(sys.argv)
    window = AirSimManualControlWindow(
        stream_worker_factory=stream_worker_factory,
        control_worker=control_worker,
        window_title="Stage 2F Gamepad Manual Flight YOLO GUI",
        window_width=stage_2e.window_width,
        window_height=stage_2e.window_height,
        gpu_name=str(device_info["gpu_name"]),
        camera_name=stage_2d.camera_name,
        gamepad_worker=gamepad_worker,
        close_all_handler=close_all_handler,
    )
    window.control_thread.finished.connect(app.quit)
    window.show()
    QTimer.singleShot(0, window.start)
    raise SystemExit(app.exec())


if __name__ == "__main__":
    main()
