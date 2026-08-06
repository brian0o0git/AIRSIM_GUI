from __future__ import annotations

from .display_interface import DisplayFrameSummary


class PySideDisplay:
    def __init__(self, window_title: str = "AirSim Mock Stream", fps: float = 12.0):
        self.window_title = window_title
        self.fps = fps

    def show_result(self, result) -> DisplayFrameSummary:
        QApplication, QLabel, QPixmap, _, QImage = _load_pyside_runtime()

        app = QApplication.instance() or QApplication([])
        image_qt = _pil_to_qimage(result.result_image, QImage)
        label = QLabel()
        label.setWindowTitle(self.window_title)
        label.setPixmap(QPixmap.fromImage(image_qt))
        label.resize(image_qt.width(), image_qt.height())
        label.show()
        app.exec()

        return DisplayFrameSummary(
            frame_index=result.camera_frame.frame_index,
            detection_count=len(result.detections),
            output_path=result.output_path,
        )

    def show_stream(self, results) -> int:
        QApplication, QLabel, QPixmap, QTimer, QImage = _load_pyside_runtime()

        app = QApplication.instance() or QApplication([])
        label = QLabel()
        label.setWindowTitle(self.window_title)
        result_iterator = iter(results)
        state = {"displayed_count": 0}
        timer = QTimer()

        def show_next_frame():
            try:
                result = next(result_iterator)
            except StopIteration:
                timer.stop()
                label.close()
                app.quit()
                return

            image_qt = _pil_to_qimage(result.result_image, QImage)
            label.setPixmap(QPixmap.fromImage(image_qt))
            label.resize(image_qt.width(), image_qt.height())
            label.show()
            state["displayed_count"] += 1

        show_next_frame()

        if state["displayed_count"] == 0:
            return 0

        timer.timeout.connect(show_next_frame)
        timer.start(_fps_to_interval_ms(self.fps))
        app.exec()

        return state["displayed_count"]


def _load_pyside_runtime():
    try:
        from PySide6.QtCore import QTimer
        from PySide6.QtGui import QImage, QPixmap
        from PySide6.QtWidgets import QApplication, QLabel
    except (ImportError, ModuleNotFoundError) as error:
        raise RuntimeError(
            "PySide6 display requires PySide6. Run `uv pip install PySide6` before using PySideDisplay."
        ) from error

    return QApplication, QLabel, QPixmap, QTimer, QImage


def _pil_to_qimage(image, QImage):
    rgb_image = image.convert("RGB")
    width, height = rgb_image.size
    image_bytes = rgb_image.tobytes("raw", "RGB")
    bytes_per_line = width * 3
    qimage = QImage(image_bytes, width, height, bytes_per_line, QImage.Format.Format_RGB888)
    return qimage.copy()


def _fps_to_interval_ms(fps: float) -> int:
    if fps <= 0:
        return 1

    return max(1, int(1000 / fps))
