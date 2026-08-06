from __future__ import annotations

from config import YOLO_IMAGE_CONFIG
from gui import PySideDisplay
from src import MockAirSimClient, VisionPipeline


def main() -> None:
    config = YOLO_IMAGE_CONFIG

    if not config.sample_image_path.is_file():
        raise FileNotFoundError(f"Sample image not found: {config.sample_image_path}")

    client = MockAirSimClient(image_path=config.sample_image_path)
    pipeline = VisionPipeline(
        client,
        model_name=config.model_source,
        confidence_threshold=config.confidence_threshold,
        iou_threshold=config.iou_threshold,
        image_size=config.image_size,
        device=config.device,
    )

    result = pipeline.run_once(output_path=config.output_path)
    print(f"model_source={config.model_source}", flush=True)
    print(f"detection_count={len(result.detections)}", flush=True)
    print(f"output_path={result.output_path}", flush=True)

    display = PySideDisplay(window_title=config.window_name)
    display.show_result(result)


if __name__ == "__main__":
    main()
