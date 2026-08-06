from __future__ import annotations

import time

from config import STAGE_1_5_RECORDED_STREAM_CONFIG, Stage15RecordedStreamConfig
from gui import PySideDisplay
from src import RecordedFrameClient, VisionPipeline


def main() -> None:
    config = STAGE_1_5_RECORDED_STREAM_CONFIG
    gpu_info = _require_cuda_device(config.device)
    _print_device_info(config.device, gpu_info)

    client = RecordedFrameClient(
        source_dir=config.source_dir,
        image_patterns=config.image_patterns,
        loop=config.loop,
    )
    client.connect()

    available_frames = client.available_frame_count
    frame_count = _frame_count_for_run(config, available_frames)
    output_dir = config.output_dir if config.save_frames else None

    print(f"[STREAM] source_dir={config.source_dir}", flush=True)
    print(f"[STREAM] available_frames={available_frames}", flush=True)
    print(f"[STREAM] frame_count={frame_count}", flush=True)
    print(f"[STREAM] save_frames={config.save_frames}", flush=True)

    pipeline = VisionPipeline(
        client,
        camera_name=config.camera_name,
        model_name=config.model_source,
        confidence_threshold=config.confidence_threshold,
        iou_threshold=config.iou_threshold,
        image_size=config.image_size,
        device=config.device,
    )
    display = PySideDisplay(window_title=config.window_name, fps=config.fps)

    started_at = time.perf_counter()
    processed_frames = display.show_stream(
        pipeline.run_stream(
            frame_count=frame_count,
            output_dir=output_dir,
            output_name_prefix=config.output_name_prefix,
        )
    )
    elapsed_seconds = time.perf_counter() - started_at
    average_fps = processed_frames / elapsed_seconds if elapsed_seconds > 0 else 0.0

    print(f"[SUMMARY] available_frames={available_frames}", flush=True)
    print(f"[SUMMARY] processed_frames={processed_frames}", flush=True)
    print(f"[SUMMARY] elapsed_seconds={elapsed_seconds:.3f}", flush=True)
    print(f"[SUMMARY] average_fps={average_fps:.3f}", flush=True)
    print(f"[SUMMARY] model={config.model_source}", flush=True)
    print(f"[SUMMARY] device={config.device}", flush=True)


def _require_cuda_device(device: int) -> dict[str, object]:
    try:
        import torch
    except ModuleNotFoundError as error:
        raise RuntimeError("Stage 1.5 requires PyTorch with CUDA support.") from error

    cuda_available = torch.cuda.is_available()
    device_count = torch.cuda.device_count()
    if not cuda_available or device_count <= device:
        raise RuntimeError(f"Stage 1.5 requires CUDA GPU device {device}, but CUDA is unavailable.")

    return {
        "cuda_available": cuda_available,
        "device_count": device_count,
        "gpu_name": torch.cuda.get_device_name(device),
        "torch_version": torch.__version__,
        "cuda_runtime": torch.version.cuda,
    }


def _print_device_info(device: int, gpu_info: dict[str, object]) -> None:
    print(f"[DEVICE] requested={device}", flush=True)
    print(f"[DEVICE] CUDA available={gpu_info['cuda_available']}", flush=True)
    print(f"[DEVICE] GPU={gpu_info['gpu_name']}", flush=True)
    print(f"[DEVICE] PyTorch={gpu_info['torch_version']}", flush=True)
    print(f"[DEVICE] CUDA runtime={gpu_info['cuda_runtime']}", flush=True)


def _frame_count_for_run(config: Stage15RecordedStreamConfig, available_frames: int) -> int:
    if available_frames <= 0:
        raise RuntimeError(f"No recorded frames available in: {config.source_dir}")

    if config.frame_limit is None:
        if config.loop:
            raise RuntimeError("loop=True requires a positive frame_limit to avoid an endless stream.")
        return available_frames

    if config.frame_limit <= 0:
        raise RuntimeError(f"frame_limit must be a positive integer or None, got {config.frame_limit}")

    return min(config.frame_limit, available_frames)


if __name__ == "__main__":
    main()
