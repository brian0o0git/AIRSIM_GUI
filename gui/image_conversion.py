from __future__ import annotations

from PySide6.QtGui import QImage


def pil_rgb_to_qimage(image) -> QImage:
    rgb_image = image.convert("RGB")
    width, height = rgb_image.size
    image_bytes = rgb_image.tobytes("raw", "RGB")
    bytes_per_line = width * 3
    qimage = QImage(image_bytes, width, height, bytes_per_line, QImage.Format.Format_RGB888)
    return qimage.copy()


def qimage_rgb888_copy(qimage: QImage) -> QImage:
    return qimage.convertToFormat(QImage.Format.Format_RGB888).copy()
