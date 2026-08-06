import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from config import STAGE_1_5_RECORDED_STREAM_CONFIG
from src import RecordedFrameClient, RecordedStreamExhaustedError, VisionPipeline


def print_pass(message):
    print(f"[PASS] {message}")


def print_fail(message, error=None):
    if error is None:
        print(f"[FAIL] {message}")
    else:
        print(f"[FAIL] {message}: {error}")


def run_case(case_name, case_fn):
    try:
        case_fn()
        print_pass(case_name)
        return True
    except Exception as error:
        print_fail(case_name, error)
        return False


def create_image(path: Path, size=(32, 24), color=(32, 96, 160)) -> None:
    from PIL import Image

    image = Image.new("RGB", size, color=color)
    image.save(path)


def create_three_images(root: Path) -> None:
    create_image(root / "frame_1.jpg")
    create_image(root / "frame_2.jpg")
    create_image(root / "frame_10.jpg")


def test_cuda_available():
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError("Expected CUDA to be available")

    if torch.cuda.device_count() < 1:
        raise RuntimeError("Expected at least one CUDA GPU")


def test_stage_1_5_config_uses_gpu():
    config = STAGE_1_5_RECORDED_STREAM_CONFIG

    if config.device != 0:
        raise RuntimeError(f"Expected device 0, got {config.device}")

    if config.model_source != "yolo26n.pt":
        raise RuntimeError(f"Expected yolo26n.pt, got {config.model_source}")


def test_missing_directory_raises_file_not_found():
    with TemporaryDirectory() as temp_dir:
        missing_dir = Path(temp_dir) / "missing"
        client = RecordedFrameClient(missing_dir, ("*.jpg",))

        try:
            client.connect()
        except FileNotFoundError as error:
            if str(missing_dir) not in str(error):
                raise RuntimeError("Expected error message to include full missing path")
            return

    raise RuntimeError("Expected FileNotFoundError")


def test_empty_directory_raises_file_not_found():
    with TemporaryDirectory() as temp_dir:
        source_dir = Path(temp_dir)
        client = RecordedFrameClient(source_dir, ("*.jpg", "*.png"))

        try:
            client.connect()
        except FileNotFoundError:
            return

    raise RuntimeError("Expected FileNotFoundError for empty directory")


def test_natural_sort_order():
    with TemporaryDirectory() as temp_dir:
        source_dir = Path(temp_dir)
        create_three_images(source_dir)
        client = RecordedFrameClient(source_dir, ("*.jpg",))
        client.connect()
        names = [path.name for path in client.image_paths]

    if names != ["frame_1.jpg", "frame_2.jpg", "frame_10.jpg"]:
        raise RuntimeError(f"Unexpected natural sort order: {names}")


def test_frame_index_sequence():
    with TemporaryDirectory() as temp_dir:
        source_dir = Path(temp_dir)
        create_three_images(source_dir)
        client = RecordedFrameClient(source_dir, ("*.jpg",))
        client.connect()
        frame_indexes = [client.get_camera_image().frame_index for _ in range(3)]

    if frame_indexes != [1, 2, 3]:
        raise RuntimeError(f"Unexpected frame indexes: {frame_indexes}")


def test_rgb_and_dimensions():
    with TemporaryDirectory() as temp_dir:
        source_dir = Path(temp_dir)
        create_image(source_dir / "frame_1.png", size=(40, 30))
        client = RecordedFrameClient(source_dir, ("*.png",))
        client.connect()
        frame = client.get_camera_image()

    if frame.image.mode != "RGB":
        raise RuntimeError(f"Expected RGB image, got {frame.image.mode}")

    if frame.width <= 0 or frame.height <= 0:
        raise RuntimeError(f"Expected positive frame dimensions, got {frame.width}x{frame.height}")


def test_non_looping_stream_exhaustion():
    with TemporaryDirectory() as temp_dir:
        source_dir = Path(temp_dir)
        create_image(source_dir / "frame_1.jpg")
        client = RecordedFrameClient(source_dir, ("*.jpg",), loop=False)
        client.connect()
        client.get_camera_image()

        try:
            client.get_camera_image()
        except RecordedStreamExhaustedError:
            return

    raise RuntimeError("Expected RecordedStreamExhaustedError")


def test_reset_restarts_from_first_frame():
    with TemporaryDirectory() as temp_dir:
        source_dir = Path(temp_dir)
        create_image(source_dir / "frame_1.jpg", color=(255, 0, 0))
        create_image(source_dir / "frame_2.jpg", color=(0, 255, 0))
        client = RecordedFrameClient(source_dir, ("*.jpg",))
        client.connect()
        first = client.get_camera_image()
        client.get_camera_image()
        client.reset()
        restarted = client.get_camera_image()

    if first.frame_index != 1 or restarted.frame_index != 1:
        raise RuntimeError("Expected reset to restart frame_index at 1")

    if first.image.getpixel((0, 0)) != restarted.image.getpixel((0, 0)):
        raise RuntimeError("Expected reset to return to the first image")


def test_real_yolo_gpu_single_frame_integration():
    config = STAGE_1_5_RECORDED_STREAM_CONFIG

    with TemporaryDirectory() as temp_dir:
        source_dir = Path(temp_dir)
        create_image(source_dir / "frame_1.jpg", size=(96, 64))
        client = RecordedFrameClient(source_dir, ("*.jpg",))
        pipeline = VisionPipeline(
            client,
            camera_name=config.camera_name,
            model_name=config.model_source,
            confidence_threshold=config.confidence_threshold,
            iou_threshold=config.iou_threshold,
            image_size=config.image_size,
            device=config.device,
        )
        result = pipeline.run_once()

    if not isinstance(result.detections, list):
        raise RuntimeError("Expected detections to be a list")


def test_stream_result_count_for_three_images():
    with TemporaryDirectory() as temp_dir:
        source_dir = Path(temp_dir)
        create_three_images(source_dir)
        client = RecordedFrameClient(source_dir, ("*.jpg",))
        pipeline = VisionPipeline(client)
        results = list(pipeline.run_stream(frame_count=3))

    if len(results) != 3:
        raise RuntimeError(f"Expected 3 stream results, got {len(results)}")


def test_stream_saves_three_outputs():
    with TemporaryDirectory() as temp_dir:
        source_dir = Path(temp_dir) / "frames"
        output_dir = Path(temp_dir) / "outputs"
        source_dir.mkdir()
        create_three_images(source_dir)
        client = RecordedFrameClient(source_dir, ("*.jpg",))
        pipeline = VisionPipeline(client)
        list(
            pipeline.run_stream(
                frame_count=3,
                output_dir=output_dir,
                output_name_prefix="stage_1_5_frame",
            )
        )
        output_count = len(list(output_dir.glob("stage_1_5_frame_*.jpg")))

    if output_count != 3:
        raise RuntimeError(f"Expected 3 saved output images, got {output_count}")


def main():
    cases = [
        ("CUDA is available", test_cuda_available),
        ("Stage 1.5 config uses GPU", test_stage_1_5_config_uses_gpu),
        ("missing directory raises FileNotFoundError", test_missing_directory_raises_file_not_found),
        ("empty directory raises FileNotFoundError", test_empty_directory_raises_file_not_found),
        ("natural sort order is correct", test_natural_sort_order),
        ("frame index sequence is correct", test_frame_index_sequence),
        ("RGB mode and dimensions are correct", test_rgb_and_dimensions),
        ("non-looping stream exhaustion is explicit", test_non_looping_stream_exhaustion),
        ("reset restarts from first frame", test_reset_restarts_from_first_frame),
        ("real YOLO GPU single frame integration", test_real_yolo_gpu_single_frame_integration),
        ("stream result count for three images", test_stream_result_count_for_three_images),
        ("stream saves three outputs", test_stream_saves_three_outputs),
    ]

    passed = 0
    failed = 0

    for case_name, case_fn in cases:
        if run_case(case_name, case_fn):
            passed += 1
        else:
            failed += 1

    print(f"[SUMMARY] {passed} passed, {failed} failed")

    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
