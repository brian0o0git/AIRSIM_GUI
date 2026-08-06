from __future__ import annotations

import os
import sys

from config import (
    STAGE_2A_AIRSIM_CONNECTION_CONFIG,
    STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG,
    STAGE_2D_AIRSIM_YOLO_GUI_STREAM_CONFIG,
)
from gui import AirSimYoloStreamWindow, AirSimYoloStreamWorker
from src import AirSimYoloStreamProcessor, RealAirSimClient, VisionPipeline, ensure_airsim_environment_running


def main() -> None:
    stage_2a = STAGE_2A_AIRSIM_CONNECTION_CONFIG
    stage_2b = STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG
    stage_2d = STAGE_2D_AIRSIM_YOLO_GUI_STREAM_CONFIG
    _validate_stage_2d_config(stage_2d)
    device_info = _require_cuda_device(stage_2d.device)

    print("[STAGE] Stage 2D AirSim YOLO GUI Stream", flush=True)
    print(f"[DEVICE] requested={stage_2d.device}", flush=True)
    print(f"[DEVICE] cuda_available={device_info['cuda_available']}", flush=True)
    print(f"[DEVICE] torch={device_info['torch_version']}", flush=True)
    print(f"[DEVICE] cuda_runtime={device_info['cuda_runtime']}", flush=True)
    print(f"[DEVICE] gpu={device_info['gpu_name']}", flush=True)
    print(f"[ENV] executable={stage_2a.environment_executable}", flush=True)
    print(f"[RPC] host={stage_2a.host}", flush=True)
    print(f"[RPC] port={stage_2a.port}", flush=True)
    print(f"[CAMERA] {stage_2d.camera_name}", flush=True)
    print(f"[MODEL] {stage_2d.model_source}", flush=True)
    print(f"[MODEL] device={stage_2d.device}", flush=True)
    print(f"[TARGET] fps={stage_2d.target_fps}", flush=True)

    session = ensure_airsim_environment_running(
        stage_2a.environment_executable,
        host=stage_2a.host,
        port=stage_2a.port,
        auto_launch=stage_2a.auto_launch_environment,
        working_directory=stage_2a.environment_executable.parent,
    )
    print(f"[ENV] already_running={session.already_running}", flush=True)
    print(f"[ENV] launched_by_this_process={session.launched_by_this_process}", flush=True)

    def processor_factory():
        client = RealAirSimClient(
            host=stage_2a.host,
            port=stage_2a.port,
            vehicle_name=stage_2a.vehicle_name,
            rpc_startup_timeout_seconds=stage_2a.rpc_startup_timeout_seconds,
            rpc_poll_interval_seconds=stage_2a.rpc_poll_interval_seconds,
            flip_vertical=stage_2b.flip_vertical,
        )
        client.connect()
        pipeline = VisionPipeline(
            client,
            camera_name=stage_2d.camera_name,
            model_name=stage_2d.model_source,
            confidence_threshold=stage_2d.confidence_threshold,
            iou_threshold=stage_2d.iou_threshold,
            image_size=stage_2d.image_size,
            device=stage_2d.device,
        )
        return AirSimYoloStreamProcessor(
            client=client,
            pipeline=pipeline,
            camera_name=stage_2d.camera_name,
            target_fps=stage_2d.target_fps,
            rolling_fps_window=stage_2d.rolling_fps_window,
        )

    max_frames = os.environ.get("STAGE_2D_MAX_FRAMES")
    worker = AirSimYoloStreamWorker(
        processor_factory=processor_factory,
        warmup_frames=stage_2d.warmup_frames,
        max_frames=int(max_frames) if max_frames else None,
    )

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(sys.argv)
    window = AirSimYoloStreamWindow(
        worker=worker,
        window_title=stage_2d.window_name,
        window_width=stage_2d.window_width,
        window_height=stage_2d.window_height,
        gpu_name=str(device_info["gpu_name"]),
        camera_name=stage_2d.camera_name,
    )
    window.thread.finished.connect(app.quit)
    window.show()
    QTimer.singleShot(0, window.start)
    exit_code = app.exec()
    if session.process is not None and stage_2d.close_environment_on_exit:
        session.process.terminate()
    raise SystemExit(exit_code)


def _require_cuda_device(device: int) -> dict[str, object]:
    try:
        import torch
    except ModuleNotFoundError as error:
        raise RuntimeError("Stage 2D requires PyTorch with CUDA support.") from error

    cuda_available = torch.cuda.is_available()
    device_count = torch.cuda.device_count()
    if not cuda_available or device_count <= device:
        raise RuntimeError(f"Stage 2D requires CUDA GPU device {device}, but CUDA is unavailable.")

    return {
        "cuda_available": cuda_available,
        "gpu_name": torch.cuda.get_device_name(device),
        "torch_version": torch.__version__,
        "cuda_runtime": torch.version.cuda,
    }


def _validate_stage_2d_config(stage_2d) -> None:
    if not stage_2d.camera_name:
        raise RuntimeError("Stage 2D camera_name must not be empty.")
    if stage_2d.model_source != "yolo26n.pt":
        raise RuntimeError(f"Stage 2D requires yolo26n.pt, got {stage_2d.model_source}")
    if stage_2d.device != 0:
        raise RuntimeError(f"Stage 2D requires device=0, got {stage_2d.device}")
    if stage_2d.target_fps <= 0:
        raise RuntimeError("target_fps must be greater than 0.")
    if stage_2d.warmup_frames < 1:
        raise RuntimeError("warmup_frames must be at least 1.")
    if stage_2d.rolling_fps_window < 2:
        raise RuntimeError("rolling_fps_window must be at least 2.")
    if stage_2d.window_width <= 0 or stage_2d.window_height <= 0:
        raise RuntimeError("window dimensions must be positive.")
    if not stage_2d.last_frame_filename.lower().endswith(".png"):
        raise RuntimeError("last_frame_filename must be .png.")


if __name__ == "__main__":
    main()
