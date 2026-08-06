from __future__ import annotations

import os
import time

from config import (
    STAGE_2A_AIRSIM_CONNECTION_CONFIG,
    STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG,
    STAGE_2C_AIRSIM_YOLO_SINGLE_FRAME_CONFIG,
)
from src import RealAirSimClient, VisionPipeline, ensure_airsim_environment_running


def main() -> None:
    stage_2a = STAGE_2A_AIRSIM_CONNECTION_CONFIG
    stage_2b = STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG
    stage_2c = STAGE_2C_AIRSIM_YOLO_SINGLE_FRAME_CONFIG
    _validate_stage_2c_config(stage_2c)
    device_info = _require_cuda_device(stage_2c.device)

    print("[STAGE] Stage 2C AirSim YOLO Single Frame", flush=True)
    print(f"[DEVICE] requested={stage_2c.device}", flush=True)
    print(f"[DEVICE] CUDA available={device_info['cuda_available']}", flush=True)
    print(f"[DEVICE] GPU={device_info['gpu_name']}", flush=True)
    print(f"[DEVICE] PyTorch={device_info['torch_version']}", flush=True)
    print(f"[DEVICE] CUDA runtime={device_info['cuda_runtime']}", flush=True)
    print(f"[MODEL] source={stage_2c.model_source}", flush=True)
    print(f"[ENV] executable={stage_2a.environment_executable}", flush=True)
    print(f"[RPC] host={stage_2a.host}", flush=True)
    print(f"[RPC] port={stage_2a.port}", flush=True)
    print(f"[CAMERA] name={stage_2b.camera_name}", flush=True)
    print(f"[CAMERA] image_type={stage_2b.image_type_name}", flush=True)

    session = ensure_airsim_environment_running(
        stage_2a.environment_executable,
        host=stage_2a.host,
        port=stage_2a.port,
        auto_launch=stage_2a.auto_launch_environment,
        working_directory=stage_2a.environment_executable.parent,
    )
    print(f"[ENV] already_running={session.already_running}", flush=True)
    print(f"[ENV] launched_by_this_process={session.launched_by_this_process}", flush=True)

    real_client = RealAirSimClient(
        host=stage_2a.host,
        port=stage_2a.port,
        vehicle_name=stage_2a.vehicle_name,
        rpc_startup_timeout_seconds=stage_2a.rpc_startup_timeout_seconds,
        rpc_poll_interval_seconds=stage_2a.rpc_poll_interval_seconds,
        flip_vertical=stage_2b.flip_vertical,
    )
    pipeline = VisionPipeline(
        real_client,
        camera_name=stage_2b.camera_name,
        model_name=stage_2c.model_source,
        confidence_threshold=stage_2c.confidence_threshold,
        iou_threshold=stage_2c.iou_threshold,
        image_size=stage_2c.image_size,
        device=stage_2c.device,
    )

    output_path = stage_2c.output_dir / stage_2c.output_filename
    started_at = time.perf_counter()
    result = pipeline.run_once(output_path=output_path)
    elapsed_ms = (time.perf_counter() - started_at) * 1000

    if stage_2c.save_raw_frame:
        raw_output_path = stage_2c.output_dir / stage_2c.raw_output_filename
        raw_output_path.parent.mkdir(parents=True, exist_ok=True)
        result.camera_frame.image.save(raw_output_path)
        print(f"[OUTPUT] raw_path={raw_output_path}", flush=True)

    _verify_output(output_path, result)
    _print_result_summary(result, output_path, elapsed_ms)

    real_client.disconnect()
    if stage_2c.open_output_after_inference:
        os.startfile(output_path)


def _require_cuda_device(device: int) -> dict[str, object]:
    try:
        import torch
    except ModuleNotFoundError as error:
        raise RuntimeError("Stage 2C requires PyTorch with CUDA support.") from error

    cuda_available = torch.cuda.is_available()
    device_count = torch.cuda.device_count()
    if not cuda_available or device_count <= device:
        raise RuntimeError(f"Stage 2C requires CUDA GPU device {device}, but CUDA is unavailable.")

    return {
        "cuda_available": cuda_available,
        "gpu_name": torch.cuda.get_device_name(device),
        "torch_version": torch.__version__,
        "cuda_runtime": torch.version.cuda,
    }


def _validate_stage_2c_config(stage_2c) -> None:
    if stage_2c.model_source != "yolo26n.pt":
        raise RuntimeError(f"Stage 2C requires yolo26n.pt, got {stage_2c.model_source}")
    if stage_2c.device != 0:
        raise RuntimeError(f"Stage 2C requires device=0, got {stage_2c.device}")
    if not 0 <= stage_2c.confidence_threshold <= 1:
        raise RuntimeError("confidence_threshold must be between 0 and 1")
    if not 0 <= stage_2c.iou_threshold <= 1:
        raise RuntimeError("iou_threshold must be between 0 and 1")
    if stage_2c.image_size <= 0:
        raise RuntimeError("image_size must be positive")
    if not stage_2c.output_filename.lower().endswith(".png"):
        raise RuntimeError("Stage 2C output filename must be .png")
    if not stage_2c.raw_output_filename.lower().endswith(".png"):
        raise RuntimeError("Stage 2C raw output filename must be .png")


def _verify_output(output_path, result) -> None:
    from PIL import Image

    if not output_path.is_file():
        raise RuntimeError(f"Expected output image at {output_path}")

    with Image.open(output_path) as image:
        if image.mode not in ("RGB", "RGBA"):
            raise RuntimeError(f"Unexpected output image mode: {image.mode}")
        expected_size = (result.camera_frame.width, result.camera_frame.height)
        if image.size != expected_size:
            raise RuntimeError(f"Output size {image.size} does not match CameraFrame size {expected_size}")


def _print_result_summary(result, output_path, elapsed_ms: float) -> None:
    print(f"[CAPTURE] frame_index={result.camera_frame.frame_index}", flush=True)
    print(f"[CAPTURE] width={result.camera_frame.width}", flush=True)
    print(f"[CAPTURE] height={result.camera_frame.height}", flush=True)
    print(f"[INFERENCE] detection_count={len(result.detections)}", flush=True)
    print(f"[INFERENCE] elapsed_ms={elapsed_ms:.3f}", flush=True)
    for index, detection in enumerate(result.detections, start=1):
        print(
            f"[DETECTION {index}] label={detection['label']} "
            f"confidence={float(detection['confidence']):.4f} box={detection['box']}",
            flush=True,
        )
    print(f"[OUTPUT] path={output_path}", flush=True)
    print(f"[OUTPUT] exists={output_path.is_file()}", flush=True)
    print(f"[OUTPUT] bytes={output_path.stat().st_size}", flush=True)
    print("[SAFETY] api_control_enabled_by_stage_2c=False", flush=True)
    print("[SAFETY] arm_or_takeoff_command_sent=False", flush=True)


if __name__ == "__main__":
    main()
