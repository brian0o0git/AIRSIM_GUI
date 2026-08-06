import os
import sys

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from yolo import draw, infer, load_image, load_model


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


def test_load_model():
    model = load_model()
    if model is None:
        raise RuntimeError("Expected load_model() to return a model object")


def test_infer_returns_fixed_detection():
    image = load_image(os.path.join(project_root, "assets", "sample_drone_view.jpg"))
    model = load_model()
    detections = infer(model, image)

    if len(detections) != 1:
        raise RuntimeError(f"Expected 1 detection, got {len(detections)}")

    detection = detections[0]
    for key in ("box", "label", "confidence"):
        if key not in detection:
            raise RuntimeError(f"Missing detection key: {key}")


def test_draw_returns_same_size_image_and_saves_output():
    image = load_image(os.path.join(project_root, "assets", "sample_drone_view.jpg"))
    model = load_model()
    detections = infer(model, image)
    output_path = os.path.join(project_root, "outputs", "mock_yolo_result.jpg")

    result = draw(image, detections, output_path=output_path)

    if result.size != image.size:
        raise RuntimeError(f"Expected output size {image.size}, got {result.size}")

    if not os.path.exists(output_path):
        raise RuntimeError("Expected draw() to save the output image")


def main():
    cases = [
        ("load_model returns a model object", test_load_model),
        ("infer returns the fixed detection format", test_infer_returns_fixed_detection),
        ("draw returns and saves the result image", test_draw_returns_same_size_image_and_saves_output),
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

