from __future__ import annotations

from config import GUI_STREAM_CONFIG, StreamConfig
from gui import PySideDisplay
from src import MockAirSimClient, VisionPipeline


def run_gui_stream(stream_config: StreamConfig = GUI_STREAM_CONFIG) -> int:
    output_dir = stream_config.output_dir if stream_config.save_frames else None
    pipeline = VisionPipeline(
        MockAirSimClient(),
        camera_name=stream_config.camera_name,
        model_name=stream_config.model_name,
    )
    display = PySideDisplay(window_title=stream_config.window_name, fps=stream_config.fps)

    return display.show_stream(
        pipeline.run_stream(
            frame_count=stream_config.frame_count,
            output_dir=output_dir,
            output_name_prefix=stream_config.output_name_prefix,
        )
    )


def main() -> None:
    run_gui_stream()


if __name__ == "__main__":
    main()
