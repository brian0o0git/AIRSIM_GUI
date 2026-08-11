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
class Stage15RecordedStreamConfig:
    source_dir: Path
    image_patterns: tuple[str, ...]
    camera_name: str
    fps: float
    frame_limit: int | None
    loop: bool
    model_source: str
    confidence_threshold: float
    iou_threshold: float
    image_size: int
    device: int
    save_frames: bool
    output_dir: Path
    output_name_prefix: str
    window_name: str


@dataclass(frozen=True)
class Stage2AAirSimConnectionConfig:
    environment_dir: Path
    environment_executable: Path
    auto_launch_environment: bool
    host: str
    port: int
    rpc_startup_timeout_seconds: float
    rpc_poll_interval_seconds: float
    vehicle_name: str
    close_environment_on_exit: bool


@dataclass(frozen=True)
class Stage2BAirSimRgbCaptureConfig:
    camera_name: str
    image_type_name: str
    pixels_as_float: bool
    compress: bool
    external_camera: bool
    flip_vertical: bool
    output_dir: Path
    output_filename: str
    open_output_after_capture: bool


@dataclass(frozen=True)
class Stage2CAirSimYoloSingleFrameConfig:
    model_source: str
    confidence_threshold: float
    iou_threshold: float
    image_size: int
    device: int
    output_dir: Path
    output_filename: str
    open_output_after_inference: bool
    save_raw_frame: bool
    raw_output_filename: str


@dataclass(frozen=True)
class Stage2DAirSimYoloGuiStreamConfig:
    camera_name: str
    model_source: str
    confidence_threshold: float
    iou_threshold: float
    image_size: int
    device: int
    target_fps: float
    warmup_frames: int
    rolling_fps_window: int
    window_name: str
    window_width: int
    window_height: int
    close_environment_on_exit: bool
    save_last_frame_on_exit: bool
    output_dir: Path
    last_frame_filename: str


@dataclass(frozen=True)
class Stage2EManualFlightConfig:
    horizontal_speed_mps: float
    vertical_speed_mps: float
    yaw_rate_deg_s: float
    control_rate_hz: float
    command_duration_s: float
    braking_duration_s: float
    braking_max_duration_s: float
    braking_horizontal_speed_threshold_mps: float
    braking_vertical_speed_threshold_mps: float
    braking_angular_speed_threshold: float
    braking_stable_ticks_required: int
    ground_speed_xy_threshold_mps: float
    ground_speed_z_threshold_mps: float
    ground_angular_speed_threshold: float
    ground_confirmation_seconds: float
    auto_hover_on_key_release: bool
    auto_hover_on_close: bool
    auto_land_on_close: bool
    require_window_focus: bool
    rpc_timeout_seconds: float
    rpc_probe_timeout_seconds: float
    existing_rpc_unresponsive_timeout_seconds: float
    gamepad_enabled: bool
    gamepad_deadzone: float
    gamepad_poll_rate_hz: float
    window_name: str
    window_width: int
    window_height: int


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
    device=0,
    output_path=PROJECT_ROOT / "outputs" / "real_yolo_2.png",
    window_name="Real YOLO Sample Image",
)


STAGE_1_5_RECORDED_STREAM_CONFIG = Stage15RecordedStreamConfig(
    source_dir=PROJECT_ROOT / "assets" / "recorded_flight"/"images",
    image_patterns=("*.jpg", "*.jpeg", "*.png"),
    camera_name="recorded_front_center",
    fps=12.0,
    frame_limit=None,
    loop=False,
    model_source="yolo26n.pt",
    confidence_threshold=0.25,
    iou_threshold=0.45,
    image_size=640,
    device=0,
    save_frames=False,
    output_dir=PROJECT_ROOT / "outputs" / "stage_1_5_recorded_stream",
    output_name_prefix="stage_1_5_frame",
    window_name="Stage 1.5 Recorded Flight YOLO",
)


STAGE_2A_AIRSIM_CONNECTION_CONFIG = Stage2AAirSimConnectionConfig(
    environment_dir=Path(r"C:\Users\a5201\Desktop\CityEnviron-portable-SimpleFlight-v1"),
    environment_executable=Path(
        r"C:\Users\a5201\Desktop\CityEnviron-portable-SimpleFlight-v1\WindowsNoEditor\CityEnviron.exe"
    ),
    auto_launch_environment=True,
    host="127.0.0.1",
    port=41451,
    rpc_startup_timeout_seconds=90.0,
    rpc_poll_interval_seconds=1.0,
    vehicle_name="",
    close_environment_on_exit=False,
)


STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG = Stage2BAirSimRgbCaptureConfig(
    camera_name="front_center",
    image_type_name="Scene",
    pixels_as_float=False,
    compress=False,
    external_camera=False,
    flip_vertical=False,
    output_dir=PROJECT_ROOT / "outputs" / "stage_2b_airsim_rgb",
    output_filename="airsim_front_center_scene.png",
    open_output_after_capture=False,
)


STAGE_2C_AIRSIM_YOLO_SINGLE_FRAME_CONFIG = Stage2CAirSimYoloSingleFrameConfig(
    model_source="yolo26n.pt",
    confidence_threshold=0.25,
    iou_threshold=0.45,
    image_size=640,
    device=0,
    output_dir=PROJECT_ROOT / "outputs" / "stage_2c_airsim_yolo",
    output_filename="airsim_front_center_yolo.png",
    open_output_after_inference=False,
    save_raw_frame=False,
    raw_output_filename="airsim_front_center_raw.png",
)


STAGE_2D_AIRSIM_YOLO_GUI_STREAM_CONFIG = Stage2DAirSimYoloGuiStreamConfig(
    camera_name="front_center",
    model_source="yolo26n.pt",
    confidence_threshold=0.25,
    iou_threshold=0.45,
    image_size=640,
    device=0,
    target_fps=12.0,
    warmup_frames=2,
    rolling_fps_window=30,
    window_name="Stage 2D AirSim YOLO Stream",
    window_width=1280,
    window_height=820,
    close_environment_on_exit=False,
    save_last_frame_on_exit=False,
    output_dir=PROJECT_ROOT / "outputs" / "stage_2d_airsim_yolo_stream",
    last_frame_filename="last_annotated_frame.png",
)


STAGE_2E_MANUAL_FLIGHT_CONFIG = Stage2EManualFlightConfig(
    horizontal_speed_mps=1.5,
    vertical_speed_mps=1.0,
    yaw_rate_deg_s=30.0,
    control_rate_hz=10.0,
    command_duration_s=0.15,
    braking_duration_s=0.8,
    braking_max_duration_s=3.0,
    braking_horizontal_speed_threshold_mps=0.20,
    braking_vertical_speed_threshold_mps=0.08,
    braking_angular_speed_threshold=0.08,
    braking_stable_ticks_required=4,
    ground_speed_xy_threshold_mps=0.10,
    ground_speed_z_threshold_mps=0.05,
    ground_angular_speed_threshold=0.05,
    ground_confirmation_seconds=1.0,
    auto_hover_on_key_release=True,
    auto_hover_on_close=True,
    auto_land_on_close=False,
    require_window_focus=True,
    rpc_timeout_seconds=2.0,
    rpc_probe_timeout_seconds=1.0,
    existing_rpc_unresponsive_timeout_seconds=15.0,
    gamepad_enabled=True,
    gamepad_deadzone=0.08,
    gamepad_poll_rate_hz=50.0,
    window_name="Stage 2E Manual Flight YOLO GUI",
    window_width=1280,
    window_height=900,
)
