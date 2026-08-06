import os
import sys

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from config import YOLO_IMAGE_CONFIG
from yolo import draw, infer, load_image, load_model
from yolo.model import MockModel


_REAL_MODEL = None
_REAL_DETECTIONS = None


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


def get_real_model():
    global _REAL_MODEL

    if _REAL_MODEL is None:
        _REAL_MODEL = load_model(YOLO_IMAGE_CONFIG.model_source)

    return _REAL_MODEL


def get_real_detections():
    global _REAL_DETECTIONS

    if _REAL_DETECTIONS is None:
        image = load_image(YOLO_IMAGE_CONFIG.sample_image_path)
        _REAL_DETECTIONS = infer(
            get_real_model(),
            image,
            confidence_threshold=YOLO_IMAGE_CONFIG.confidence_threshold,
            iou_threshold=YOLO_IMAGE_CONFIG.iou_threshold,
            image_size=YOLO_IMAGE_CONFIG.image_size,
            device=YOLO_IMAGE_CONFIG.device,
        )

    return _REAL_DETECTIONS


def test_real_model_loads():
    model = get_real_model()

    if model is None:
        raise RuntimeError("Expected load_model() to return a real YOLO model")

    if isinstance(model, MockModel):
        raise RuntimeError("Expected real YOLO model, got MockModel")


def test_real_inference_returns_detection_list():
    if not YOLO_IMAGE_CONFIG.sample_image_path.is_file():
        raise RuntimeError(f"Sample image not found: {YOLO_IMAGE_CONFIG.sample_image_path}")

    detections = get_real_detections()

    if not isinstance(detections, list):
        raise RuntimeError(f"Expected list, got {type(detections).__name__}")

    for index, detection in enumerate(detections):
        for key in ("box", "label", "confidence"):
            if key not in detection:
                raise RuntimeError(f"Detection {index} missing key: {key}")


def test_real_detection_values_are_valid():
    detections = get_real_detections()

    if not detections:
        print("[INFO] Sample image has no objects matching model classes")
        return

    for index, detection in enumerate(detections):
        box = detection["box"]
        label = detection["label"]
        confidence = float(detection["confidence"])

        if len(box) != 4:
            raise RuntimeError(f"Detection {index} expected 4 box values, got {len(box)}")

        if not all(isinstance(coordinate, int) for coordinate in box):
            raise RuntimeError(f"Detection {index} box coordinates must be int")

        if not isinstance(label, str):
            raise RuntimeError(f"Detection {index} label must be str")

        if confidence < 0 or confidence > 1:
            raise RuntimeError(f"Detection {index} confidence out of range: {confidence}")


def test_real_draw_saves_output():
    image = load_image(YOLO_IMAGE_CONFIG.sample_image_path)
    detections = get_real_detections()
    result = draw(image, detections, output_path=YOLO_IMAGE_CONFIG.output_path)

    if result.size != image.size:
        raise RuntimeError(f"Expected output size {image.size}, got {result.size}")

    if not YOLO_IMAGE_CONFIG.output_path.is_file():
        raise RuntimeError(f"Expected output image at {YOLO_IMAGE_CONFIG.output_path}")


def test_draw_accepts_empty_detection_list():
    image = load_image(YOLO_IMAGE_CONFIG.sample_image_path)
    result = draw(image, [])

    if result.size != image.size:
        raise RuntimeError(f"Expected output size {image.size}, got {result.size}")


def main():
    cases = [
        ("test_real_model_loads", test_real_model_loads),
        ("test_real_inference_returns_detection_list", test_real_inference_returns_detection_list),
        ("test_real_detection_values_are_valid", test_real_detection_values_are_valid),
        ("test_real_draw_saves_output", test_real_draw_saves_output),
        ("test_draw_accepts_empty_detection_list", test_draw_accepts_empty_detection_list),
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
