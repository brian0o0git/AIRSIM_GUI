from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class MockModel:
    model_name: str
    labels: tuple[str, ...]
    confidence: float
    normalized_box: tuple[float, float, float, float]


def load_model(model_source: str = "mock-yolo") -> Any:
    if model_source == "mock-yolo":
        return MockModel(
            model_name=model_source,
            labels=("drone_target",),
            confidence=0.92,
            normalized_box=(0.32, 0.28, 0.68, 0.72),
        )

    try:
        from ultralytics import YOLO
    except ImportError as error:
        raise RuntimeError(
            "Ultralytics is required to load a real YOLO model. "
            "Install the missing dependency into the existing uv .venv before retrying."
        ) from error

    try:
        return YOLO(model_source)
    except Exception as error:
        raise RuntimeError(f"Failed to load YOLO model from {model_source!r}") from error
