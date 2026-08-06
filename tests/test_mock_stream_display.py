import os
import sys

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from gui import CliDisplay
from main_cli import run_cli_stream
from config import PROJECT_ROOT, StreamConfig
from src import MockAirSimClient, VisionPipeline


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


def test_stream_returns_requested_frame_count():
    pipeline = VisionPipeline(MockAirSimClient())
    results = list(pipeline.run_stream(frame_count=3))

    if len(results) != 3:
        raise RuntimeError(f"Expected 3 stream results, got {len(results)}")

    frame_indexes = [result.camera_frame.frame_index for result in results]
    if frame_indexes != [1, 2, 3]:
        raise RuntimeError(f"Expected frame indexes [1, 2, 3], got {frame_indexes}")


def test_stream_saves_each_drawn_frame():
    pipeline = VisionPipeline(MockAirSimClient())
    output_dir = os.path.join(project_root, "outputs", "mock_stream")
    results = list(pipeline.run_stream(frame_count=2, output_dir=output_dir))

    for result in results:
        if result.output_path is None:
            raise RuntimeError("Expected stream result to include an output path")

        if not os.path.exists(result.output_path):
            raise RuntimeError(f"Expected output frame to exist: {result.output_path}")


def test_cli_display_consumes_stream_results():
    pipeline = VisionPipeline(MockAirSimClient())
    display = CliDisplay(fps=0)
    displayed_count = display.show_stream(pipeline.run_stream(frame_count=2))

    if displayed_count != 2:
        raise RuntimeError(f"Expected CLI display to consume 2 frames, got {displayed_count}")


def test_main_cli_runs_stream_mode():
    stream_config = StreamConfig(
        frame_count=2,
        fps=0,
        save_frames=False,
        show_window=False,
        output_dir=PROJECT_ROOT / "outputs" / "test_cli_stream",
        output_name_prefix="test_cli_frame",
        window_name="Test CLI Stream",
    )
    displayed_count = run_cli_stream(stream_config)

    if displayed_count != 2:
        raise RuntimeError(f"Expected main_cli stream mode to display 2 frames, got {displayed_count}")


def main():
    cases = [
        ("stream returns the requested frame count", test_stream_returns_requested_frame_count),
        ("stream saves each drawn frame", test_stream_saves_each_drawn_frame),
        ("CLI display consumes stream results", test_cli_display_consumes_stream_results),
        ("main_cli runs stream mode", test_main_cli_runs_stream_mode),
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
