from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from yolo import draw, infer, load_model

from .airsim_interface import AirSimCameraClient, CameraFrame, DroneState


@dataclass(frozen=True)
class VisionPipelineResult:
    drone_state: DroneState
    camera_frame: CameraFrame
    detections: list[dict[str, Any]]
    result_image: object
    output_path: Path | None


class VisionPipeline:
    def __init__(
        self,
        airsim_client: AirSimCameraClient,
        camera_name: str = "front_center",
        model_name: str = "mock-yolo",
        confidence_threshold: float = 0.25,
        iou_threshold: float = 0.45,
        image_size: int = 640,
        device: str | int | None = None,
    ):
        self.airsim_client = airsim_client
        self.camera_name = camera_name
        self.confidence_threshold = confidence_threshold
        self.iou_threshold = iou_threshold
        self.image_size = image_size
        self.device = device
        self.model = load_model(model_name)

    def run_once(self, output_path: str | Path | None = None) -> VisionPipelineResult:
        if not self.airsim_client.is_connected:
            self.airsim_client.connect()

        drone_state = self.airsim_client.get_drone_state()
        camera_frame = self.airsim_client.get_camera_image(camera_name=self.camera_name)
        detections = infer(
            self.model,
            camera_frame.image,
            confidence_threshold=self.confidence_threshold,
            iou_threshold=self.iou_threshold,
            image_size=self.image_size,
            device=self.device,
        )
        result_image = draw(camera_frame.image, detections, output_path=output_path)

        return VisionPipelineResult(
            drone_state=drone_state,
            camera_frame=camera_frame,
            detections=detections,
            result_image=result_image,
            output_path=Path(output_path) if output_path is not None else None,
        )

    def run_stream(
        self,
        frame_count: int,
        output_dir: str | Path | None = None,
        output_name_prefix: str = "mock_stream_frame",
    ):
        if frame_count <= 0:
            raise RuntimeError(f"frame_count must be greater than 0, got {frame_count}")

        for stream_index in range(1, frame_count + 1):
            output_path = None
            if output_dir is not None:
                output_path = Path(output_dir) / f"{output_name_prefix}_{stream_index:04d}.jpg"

            yield self.run_once(output_path=output_path)
