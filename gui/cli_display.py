from __future__ import annotations

import time

from .display_interface import DisplayFrameSummary


class CliDisplay:
    def __init__(
        self,
        fps: float = 0.0,
        show_window: bool = False,
        window_name: str = "AirSim Mock CLI Stream",
    ):
        self.fps = fps
        self.show_window = show_window
        self.window_name = window_name

    def show_result(self, result) -> DisplayFrameSummary:
        summary = DisplayFrameSummary(
            frame_index=result.camera_frame.frame_index,
            detection_count=len(result.detections),
            output_path=result.output_path,
        )

        print(
            "[FRAME] "
            f"index={summary.frame_index} "
            f"camera={result.camera_frame.camera_name} "
            f"size={result.camera_frame.width}x{result.camera_frame.height} "
            f"detections={summary.detection_count} "
            f"output={summary.output_path}"
        )

        if self.show_window:
            cv2, np = _load_opencv_runtime()
            rgb_image = np.array(result.result_image.convert("RGB"))
            bgr_image = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2BGR)
            cv2.imshow(self.window_name, bgr_image)

        return summary

    def show_stream(self, results) -> int:
        displayed_count = 0

        for result in results:
            self.show_result(result)
            displayed_count += 1
            if not self._wait_for_next_frame():
                break

        if displayed_count > 0:
            self._close_window()

        print(f"[STREAM] displayed_frames={displayed_count}")
        return displayed_count

    def _wait_for_next_frame(self) -> bool:
        if self.show_window:
            cv2, _ = _load_opencv_runtime()
            key = cv2.waitKey(_fps_to_delay_ms(self.fps)) & 0xFF
            return key not in (27, ord("q"))

        if self.fps <= 0:
            return True

        time.sleep(1.0 / self.fps)
        return True

    def _close_window(self) -> None:
        if not self.show_window:
            return

        cv2, _ = _load_opencv_runtime()
        cv2.destroyWindow(self.window_name)


def _load_opencv_runtime():
    try:
        import cv2
        import numpy as np
    except ModuleNotFoundError as error:
        raise RuntimeError(
            "OpenCV CLI display requires opencv-python and numpy. Run `uv pip install -r requirements.txt`."
        ) from error

    return cv2, np


def _fps_to_delay_ms(fps: float) -> int:
    if fps <= 0:
        return 1

    return max(1, int(1000 / fps))
