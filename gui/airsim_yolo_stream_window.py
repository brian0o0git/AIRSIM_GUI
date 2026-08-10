from __future__ import annotations

import threading
import time
from typing import Callable

from PySide6.QtCore import QObject, Qt, QThread, Signal, Slot
from PySide6.QtGui import QImage, QKeyEvent, QPixmap
from PySide6.QtWidgets import QGridLayout, QLabel, QMainWindow, QSizePolicy, QVBoxLayout, QWidget

from .image_conversion import pil_rgb_to_qimage


class AirSimYoloStreamWorker(QObject):
    frame_ready = Signal(object)
    stats_ready = Signal(dict)
    status_changed = Signal(str)
    error_occurred = Signal(str)
    finished = Signal()

    def __init__(
        self,
        processor_factory: Callable[[], object],
        warmup_frames: int,
        max_frames: int | None = None,
    ):
        super().__init__()
        self.processor_factory = processor_factory
        self.warmup_frames = warmup_frames
        self.max_frames = max_frames
        self.stop_requested = threading.Event()
        self.processor = None
        self.warmup_times: list[float] = []
        self.processed_frames = 0
        self.stop_reason = "UnexpectedFinished"

    @Slot()
    def run(self) -> None:
        try:
            print("[WORKER] connecting", flush=True)
            self.status_changed.emit("Connecting")
            model_load_started = time.perf_counter()
            self.processor = self.processor_factory()
            model_load_ms = (time.perf_counter() - model_load_started) * 1000
            self.processor.start()
            print(f"[WORKER] model_load_ms={model_load_ms:.2f}", flush=True)

            print(f"[WORKER] warmup_frames={self.warmup_frames}", flush=True)
            self.status_changed.emit("Warming up")
            self.warmup_times = self.processor.warmup(self.warmup_frames)
            self.processor.reset_metrics()
            print(
                "[WORKER] warmup_ms="
                + ",".join(f"{value:.2f}" for value in self.warmup_times),
                flush=True,
            )
            self.status_changed.emit("Streaming")

            while not self.stop_requested.is_set():
                frame_started = time.perf_counter()
                result = self.processor.process_next_frame()
                self.processed_frames += 1
                print(
                    f"[WORKER] frame={result.camera_frame.frame_index} "
                    f"detections={len(result.detections)} total_ms={result.timing.total_ms:.2f}",
                    flush=True,
                )
                self.frame_ready.emit(_pil_to_qimage(result.annotated_image))
                self.stats_ready.emit(
                    {
                        "frame_index": result.camera_frame.frame_index,
                        "camera_name": result.camera_frame.camera_name,
                        "detection_count": len(result.detections),
                        "capture_ms": result.timing.capture_ms,
                        "inference_ms": result.timing.inference_ms,
                        "drawing_ms": result.timing.drawing_ms,
                        "total_ms": result.timing.total_ms,
                        "instant_fps": result.timing.instant_fps,
                        "rolling_fps": result.timing.rolling_fps,
                        "model_load_ms": model_load_ms,
                        "warmup_times": tuple(self.warmup_times),
                        "detections": result.detections,
                    }
                )
                if self.max_frames is not None and self.processed_frames >= self.max_frames:
                    self.stop_reason = "StoppedByTestLimit"
                    break
                elapsed = time.perf_counter() - frame_started
                sleep_seconds = self.processor.compute_sleep_seconds(elapsed)
                if sleep_seconds > 0:
                    self.stop_requested.wait(sleep_seconds)
        except Exception as error:
            print(f"[WORKER] error={error}", flush=True)
            self.stop_reason = "StoppedByError"
            self.error_occurred.emit(str(error))
        finally:
            if self.processor is not None:
                self.processor.stop()
            self.status_changed.emit("Stopped")
            print("[WORKER] finished", flush=True)
            self.finished.emit()

    @Slot()
    def stop(self) -> None:
        self.stop_reason = "StoppedByUser"
        self.stop_requested.set()


class AirSimYoloStreamWindow(QMainWindow):
    def __init__(
        self,
        worker: AirSimYoloStreamWorker,
        window_title: str,
        window_width: int,
        window_height: int,
        gpu_name: str,
        camera_name: str,
    ):
        super().__init__()
        self.worker = worker
        self.thread = QThread(self)
        self.latest_qimage: QImage | None = None
        self.close_requested = False
        self.gpu_name = gpu_name
        self.camera_name = camera_name

        self.setWindowTitle(window_title)
        self.resize(window_width, window_height)
        self._build_ui()
        self._connect_worker()

    def start(self) -> None:
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.thread.start()

    def request_stop(self) -> None:
        self.worker.stop()

    def _build_ui(self) -> None:
        root = QWidget()
        layout = QVBoxLayout(root)
        self.image_label = QLabel("Connecting / Warming up")
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setMinimumSize(640, 360)
        self.image_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout.addWidget(self.image_label, stretch=1)

        stats_widget = QWidget()
        stats_layout = QGridLayout(stats_widget)
        self.labels: dict[str, QLabel] = {}
        fields = [
            ("status", "Status"),
            ("camera", "Camera"),
            ("frame", "Frame Index"),
            ("detections", "Detection Count"),
            ("capture", "Capture ms"),
            ("inference", "Inference ms"),
            ("drawing", "Drawing ms"),
            ("total", "Total ms"),
            ("instant_fps", "Instant FPS"),
            ("rolling_fps", "Rolling FPS"),
            ("gpu", "GPU"),
        ]
        for row, (key, title) in enumerate(fields):
            stats_layout.addWidget(QLabel(title), row, 0)
            value = QLabel("-")
            self.labels[key] = value
            stats_layout.addWidget(value, row, 1)
        self.labels["gpu"].setText(self.gpu_name)
        self.labels["camera"].setText(self.camera_name)
        layout.addWidget(stats_widget)
        self.setCentralWidget(root)

    def _connect_worker(self) -> None:
        self.worker.frame_ready.connect(self.update_frame)
        self.worker.stats_ready.connect(self.update_stats)
        self.worker.status_changed.connect(self.update_status)
        self.worker.error_occurred.connect(self.show_error)
        self.worker.finished.connect(self.thread.quit)
        self.thread.finished.connect(self._thread_finished)

    @Slot(object)
    def update_frame(self, qimage: QImage) -> None:
        self.latest_qimage = qimage
        self._refresh_pixmap()

    @Slot(dict)
    def update_stats(self, stats: dict) -> None:
        self.labels["camera"].setText(str(stats["camera_name"]))
        self.labels["frame"].setText(str(stats["frame_index"]))
        self.labels["detections"].setText(str(stats["detection_count"]))
        self.labels["capture"].setText(f"{stats['capture_ms']:.2f}")
        self.labels["inference"].setText(f"{stats['inference_ms']:.2f}")
        self.labels["drawing"].setText(f"{stats['drawing_ms']:.2f}")
        self.labels["total"].setText(f"{stats['total_ms']:.2f}")
        self.labels["instant_fps"].setText(f"{stats['instant_fps']:.2f}")
        self.labels["rolling_fps"].setText(f"{stats['rolling_fps']:.2f}")

    @Slot(str)
    def update_status(self, status: str) -> None:
        self.labels["status"].setText(status)

    @Slot(str)
    def show_error(self, message: str) -> None:
        self.labels["status"].setText(f"Error: {message}")

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._refresh_pixmap()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event) -> None:
        self.close_requested = True
        self.request_stop()
        if self.thread.isRunning() and not self.thread.wait(5000):
            self.labels["status"].setText("Error: worker stop timeout")
            event.ignore()
            return
        event.accept()

    def _refresh_pixmap(self) -> None:
        if self.latest_qimage is None:
            return
        pixmap = QPixmap.fromImage(self.latest_qimage)
        scaled = pixmap.scaled(
            self.image_label.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.image_label.setPixmap(scaled)

    def _thread_finished(self) -> None:
        if self.close_requested:
            return
        self.labels["status"].setText("Finished")


def _pil_to_qimage(image) -> QImage:
    return pil_rgb_to_qimage(image)
