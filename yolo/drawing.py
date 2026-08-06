from __future__ import annotations

from pathlib import Path
from typing import Any

Detection = dict[str, Any]


def draw(image, detections: list[Detection], output_path: str | Path | None = None):
    ImageDraw = _load_image_draw()
    result = image.copy()
    drawer = ImageDraw.Draw(result)

    for detection in detections:
        x1, y1, x2, y2 = detection["box"]
        label = detection["label"]
        confidence = detection["confidence"]
        caption = f"{label} {confidence:.2f}"

        drawer.rectangle((x1, y1, x2, y2), outline="red", width=4)
        drawer.text((x1, max(0, y1 - 14)), caption, fill="red")

    if output_path is not None:
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        result.save(output)

    return result


def _load_image_draw():
    try:
        from PIL import ImageDraw
    except ModuleNotFoundError as error:
        raise RuntimeError(
            "Pillow is required for the mock YOLO API. Run `uv pip install -r requirements.txt`."
        ) from error

    return ImageDraw

