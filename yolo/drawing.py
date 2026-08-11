from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

Detection = dict[str, Any]


@dataclass(frozen=True)
class DrawingConfig:
    box_line_width: int = 3
    label_font_size: int = 24
    label_padding: int = 4
    box_color: tuple[int, int, int] = (255, 0, 0)
    label_background_color: tuple[int, int, int] = (255, 0, 0)
    label_text_color: tuple[int, int, int] = (255, 255, 255)


DEFAULT_DRAWING_CONFIG = DrawingConfig()


def draw(
    image,
    detections: list[Detection],
    output_path: str | Path | None = None,
    config: DrawingConfig = DEFAULT_DRAWING_CONFIG,
):
    ImageDraw, _ = _load_pillow_modules()
    result = image.copy()
    drawer = ImageDraw.Draw(result)
    font = _load_font(config.label_font_size)

    for detection in detections:
        x1, y1, x2, y2 = _clamp_box(detection["box"], result.size)
        label = detection["label"]
        confidence = detection["confidence"]
        caption = f"{label} {confidence:.2f}"

        drawer.rectangle((x1, y1, x2, y2), outline=config.box_color, width=config.box_line_width)
        _draw_label(drawer, result.size, caption, (x1, y1, x2, y2), font, config)

    if output_path is not None:
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        result.save(output)

    return result


def _draw_label(drawer, image_size, caption: str, box, font, config: DrawingConfig) -> None:
    width, height = image_size
    x1, y1, _, _ = box
    text_bbox = drawer.textbbox((0, 0), caption, font=font)
    text_width = text_bbox[2] - text_bbox[0]
    text_height = text_bbox[3] - text_bbox[1]
    label_width = min(width, text_width + config.label_padding * 2)
    label_height = min(height, text_height + config.label_padding * 2)

    label_x1 = min(max(0, x1), max(0, width - label_width))
    above_y = y1 - label_height
    label_y1 = above_y if above_y >= 0 else min(max(0, y1), max(0, height - label_height))
    label_x2 = min(width, label_x1 + label_width)
    label_y2 = min(height, label_y1 + label_height)

    drawer.rectangle((label_x1, label_y1, label_x2, label_y2), fill=config.label_background_color)
    text_x = label_x1 + config.label_padding
    text_y = label_y1 + config.label_padding - text_bbox[1]
    drawer.text((text_x, text_y), caption, fill=config.label_text_color, font=font)


def _clamp_box(box, image_size) -> tuple[int, int, int, int]:
    width, height = image_size
    x1, y1, x2, y2 = (int(round(value)) for value in box)
    x1 = min(max(0, x1), max(0, width - 1))
    y1 = min(max(0, y1), max(0, height - 1))
    x2 = min(max(0, x2), max(0, width - 1))
    y2 = min(max(0, y2), max(0, height - 1))
    if x2 < x1:
        x1, x2 = x2, x1
    if y2 < y1:
        y1, y2 = y2, y1
    return x1, y1, x2, y2


def _load_font(size: int):
    _, ImageFont = _load_pillow_modules()
    font_candidates = [
        Path(r"C:\Windows\Fonts\segoeui.ttf"),
        Path(r"C:\Windows\Fonts\arial.ttf"),
        "segoeui.ttf",
        "arial.ttf",
    ]
    for candidate in font_candidates:
        try:
            return ImageFont.truetype(str(candidate), size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def _load_pillow_modules():
    try:
        from PIL import ImageDraw, ImageFont
    except ModuleNotFoundError as error:
        raise RuntimeError(
            "Pillow is required for the mock YOLO API. Run `uv pip install -r requirements.txt`."
        ) from error

    return ImageDraw, ImageFont
