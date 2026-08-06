from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass
from typing import Any

from yolo import draw, infer

from .airsim_interface import CameraFrame
from .vision_pipeline import VisionPipelineResult


@dataclass(frozen=True)
class StreamTiming:
    capture_ms: float
    inference_ms: float
    drawing_ms: float
    total_ms: float
    instant_fps: float
    rolling_fps: float


@dataclass(frozen=True)
class StreamFrameResult:
    camera_frame: CameraFrame
    annotated_image: object
    detections: tuple[dict[str, Any], ...]
    timing: StreamTiming


class AirSimYoloStreamProcessor:
    def __init__(
        self,
        client,
        pipeline,
        camera_name: str,
        target_fps: float,
        rolling_fps_window: int,
    ):
        self.client = client
        self.pipeline = pipeline
        self.camera_name = camera_name
        self.target_fps = target_fps
        self.rolling_fps_window = rolling_fps_window
        self.is_running = False
        self.processed_frame_count = 0
        self._rolling_frame_seconds: deque[float] = deque(maxlen=rolling_fps_window)

    def start(self) -> None:
        if not self.client.is_connected:
            raise RuntimeError("AirSimYoloStreamProcessor requires a connected AirSim client.")
        if self.pipeline is None:
            raise RuntimeError("AirSimYoloStreamProcessor requires a VisionPipeline.")
        if not self.camera_name:
            raise RuntimeError("camera_name must not be empty.")
        if self.target_fps <= 0:
            raise RuntimeError("target_fps must be greater than 0.")
        if self.rolling_fps_window < 2:
            raise RuntimeError("rolling_fps_window must be at least 2.")
        self.reset_metrics()
        self.is_running = True

    def reset_metrics(self) -> None:
        self.processed_frame_count = 0
        self._rolling_frame_seconds.clear()

    def warmup(self, frame_count: int) -> list[float]:
        if frame_count < 0:
            raise RuntimeError("warmup frame count must not be negative.")
        timings: list[float] = []
        was_running = self.is_running
        self.is_running = True
        for _ in range(frame_count):
            started_at = time.perf_counter()
            self._run_pipeline_once()
            timings.append((time.perf_counter() - started_at) * 1000)
        self.reset_metrics()
        self.is_running = was_running
        return timings

    def process_next_frame(self) -> StreamFrameResult:
        if not self.is_running:
            raise RuntimeError("AirSimYoloStreamProcessor must be started before processing frames.")
        started_at = time.perf_counter()
        result, capture_ms, inference_ms, drawing_ms = self._run_pipeline_once()
        total_ms = (time.perf_counter() - started_at) * 1000
        total_seconds = max(total_ms / 1000, 1e-9)
        instant_fps = 1.0 / total_seconds
        self._rolling_frame_seconds.append(total_seconds)
        rolling_fps = len(self._rolling_frame_seconds) / sum(self._rolling_frame_seconds)
        self.processed_frame_count += 1

        return StreamFrameResult(
            camera_frame=result.camera_frame,
            annotated_image=result.result_image.copy(),
            detections=tuple(dict(detection) for detection in result.detections),
            timing=StreamTiming(
                capture_ms=capture_ms,
                inference_ms=inference_ms,
                drawing_ms=drawing_ms,
                total_ms=total_ms,
                instant_fps=instant_fps,
                rolling_fps=rolling_fps,
            ),
        )

    def stop(self, disconnect: bool = True) -> None:
        self.is_running = False
        if disconnect and hasattr(self.client, "disconnect"):
            self.client.disconnect()

    def compute_sleep_seconds(self, frame_elapsed_seconds: float) -> float:
        target_seconds = 1.0 / self.target_fps
        return max(0.0, target_seconds - frame_elapsed_seconds)

    def _run_pipeline_once(self):
        capture_started = time.perf_counter()
        if not self.client.is_connected:
            self.client.connect()
        drone_state = self.client.get_drone_state()
        camera_frame = self.client.get_camera_image(camera_name=self.camera_name)
        capture_ms = (time.perf_counter() - capture_started) * 1000

        inference_started = time.perf_counter()
        detections = infer(
            self.pipeline.model,
            camera_frame.image,
            confidence_threshold=self.pipeline.confidence_threshold,
            iou_threshold=self.pipeline.iou_threshold,
            image_size=self.pipeline.image_size,
            device=self.pipeline.device,
        )
        inference_ms = (time.perf_counter() - inference_started) * 1000

        drawing_started = time.perf_counter()
        result_image = draw(camera_frame.image, detections)
        drawing_ms = (time.perf_counter() - drawing_started) * 1000

        result = VisionPipelineResult(
            drone_state=drone_state,
            camera_frame=camera_frame,
            detections=detections,
            result_image=result_image,
            output_path=None,
        )
        return result, capture_ms, inference_ms, drawing_ms
