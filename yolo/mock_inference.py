from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .model import MockModel
from .preprocessing import PreparedImage, prepare_image


Detection = dict[str, Any]


@dataclass(frozen=True)
class _RawPrediction:
    normalized_box: tuple[float, float, float, float]
    class_index: int
    score: float


def infer(model: MockModel, image) -> list[Detection]:
    prepared_image = prepare_image(image)
    raw_predictions = _run_mock_model(model, prepared_image)
    return _to_detections(model, prepared_image, raw_predictions)


def _run_mock_model(model: MockModel, prepared_image: PreparedImage) -> list[_RawPrediction]:
    _ = prepared_image
    return [
        _RawPrediction(
            normalized_box=model.normalized_box,
            class_index=0,
            score=model.confidence,
        )
    ]


def _to_detections(
    model: MockModel,
    prepared_image: PreparedImage,
    predictions: list[_RawPrediction],
) -> list[Detection]:
    detections: list[Detection] = []

    for prediction in predictions:
        detections.append(
            {
                "box": _scale_box(prediction.normalized_box, prepared_image.width, prepared_image.height),
                "label": model.labels[prediction.class_index],
                "confidence": prediction.score,
            }
        )

    return detections


def _scale_box(
    normalized_box: tuple[float, float, float, float],
    width: int,
    height: int,
) -> list[int]:
    x1, y1, x2, y2 = normalized_box
    return [
        _clamp(int(width * x1), 0, width),
        _clamp(int(height * y1), 0, height),
        _clamp(int(width * x2), 0, width),
        _clamp(int(height * y2), 0, height),
    ]


def _clamp(value: int, minimum: int, maximum: int) -> int:
    return max(minimum, min(value, maximum))

