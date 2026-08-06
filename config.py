from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class YoloImageConfig:
    sample_image_path: Path
    model_source: str
    confidence_threshold: float
    iou_threshold: float
    image_size: int
    device: str | int | None
    output_path: Path
    window_name: str


@dataclass(frozen=True)
class StreamConfig:
    frame_count: int
    fps: float
    save_frames: bool
    show_window: bool
    output_dir: Path
    output_name_prefix: str
    window_name: str
    camera_name: str = "front_center"
    model_name: str = "mock-yolo"


CLI_STREAM_CONFIG = StreamConfig(
    frame_count=10,
    fps=5.0,
    save_frames=False,
    show_window=True,
    output_dir=PROJECT_ROOT / "outputs" / "cli_stream",
    output_name_prefix="cli_frame",
    window_name="AirSim Mock CLI Stream",
)


GUI_STREAM_CONFIG = StreamConfig(
    frame_count=60,
    fps=12.0,
    save_frames=False,
    show_window=True,
    output_dir=PROJECT_ROOT / "outputs" / "gui_stream",
    output_name_prefix="gui_frame",
    window_name="AirSim Mock GUI Stream",
)


YOLO_IMAGE_CONFIG = YoloImageConfig(
    sample_image_path=PROJECT_ROOT / "assets" / "2.png",
    model_source="yolo26n.pt",
    confidence_threshold=0.25,
    iou_threshold=0.45,
    image_size=640,
    device=None,
    output_path=PROJECT_ROOT / "outputs" / "real_yolo_2.png",
    window_name="Real YOLO Sample Image",
)
