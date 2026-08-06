from __future__ import annotations

from typing import Any

from .mock_inference import Detection
from .mock_inference import infer as infer_mock
from .model import MockModel


def infer(
    model,
    image,
    confidence_threshold: float = 0.25,
    iou_threshold: float = 0.45,
    image_size: int = 640,
    device: str | int | None = None,
) -> list[Detection]:
    if isinstance(model, MockModel):
        return infer_mock(model, image)

    predict_args: dict[str, Any] = {
        "source": image,
        "conf": confidence_threshold,
        "iou": iou_threshold,
        "imgsz": image_size,
        "verbose": False,
    }
    if device is not None:
        predict_args["device"] = device

    results = model.predict(**predict_args)
    if not results:
        return []

    result = results[0]
    boxes = getattr(result, "boxes", None)
    if boxes is None:
        return []

    xyxy_values = _to_python(getattr(boxes, "xyxy", []))
    confidence_values = _to_python(getattr(boxes, "conf", []))
    class_values = _to_python(getattr(boxes, "cls", []))
    if not xyxy_values:
        return []

    names = getattr(result, "names", {})
    detections: list[Detection] = []

    for box, confidence, class_index in zip(xyxy_values, confidence_values, class_values):
        class_id = int(float(class_index))
        detections.append(
            {
                "box": [int(float(coordinate)) for coordinate in box],
                "label": _label_for_class(names, class_id),
                "confidence": float(confidence),
            }
        )

    return detections


def _to_python(value):
    if hasattr(value, "detach"):
        value = value.detach()
    if hasattr(value, "cpu"):
        value = value.cpu()
    if hasattr(value, "tolist"):
        return value.tolist()
    return value


def _label_for_class(names, class_id: int) -> str:
    if isinstance(names, dict):
        return str(names.get(class_id, class_id))

    try:
        return str(names[class_id])
    except (IndexError, TypeError):
        return str(class_id)
