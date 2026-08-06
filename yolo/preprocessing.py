from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class PreparedImage:
    image: Any
    width: int
    height: int


def load_image(image_path: str | Path):
    Image, _ = _load_pillow()
    return Image.open(image_path).convert("RGB")


def prepare_image(image) -> PreparedImage:
    if not hasattr(image, "size"):
        raise RuntimeError("Expected image object to have a size attribute")

    width, height = image.size
    if width <= 0 or height <= 0:
        raise RuntimeError(f"Invalid image size: {image.size}")

    return PreparedImage(image=image, width=width, height=height)


def _load_pillow():
    try:
        from PIL import Image, ImageDraw
    except ModuleNotFoundError as error:
        raise RuntimeError(
            "Pillow is required for the mock YOLO API. Run `uv pip install -r requirements.txt`."
        ) from error

    return Image, ImageDraw

