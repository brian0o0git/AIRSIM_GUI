# YOLO Mock API

## 目的

先建立固定輸出的 AI API，讓學生先學會「載入模型 -> 推論 -> 繪圖」流程，不需要真的接 YOLO。

## 對外 API

只讓外部使用這幾個入口：

- `load_model()`：回傳 mock model。
- `load_image(path)`：讀取測試圖片。
- `infer(model, image)`：回傳固定 detection。
- `draw(image, detections, output_path=None)`：把 detection 畫到圖片上，可選擇輸出檔案。

## 內部模組

- `model.py`：模型資料結構與 `load_model()`。
- `preprocessing.py`：讀取圖片與前處理。
- `mock_inference.py`：固定輸出的 mock 推論與 detection 格式轉換。
- `drawing.py`：把 detection 畫到圖片。

## 使用流程

1. 從 `assets/` 讀取測試圖片。
2. 呼叫 `load_model()`。
3. 呼叫 `infer(model, image)` 拿到固定結果。
4. 呼叫 `draw(image, detections)` 畫出結果。
5. 先由 `tests/test_yolo_mock_api.py` 驗證流程。
6. 之後真的接 YOLO 時，保持同樣 API。

## detection 格式

```text
{
  "box": [x1, y1, x2, y2],
  "label": "drone_target",
  "confidence": 0.92
}
```

## 開發規則

- `yolo/` 可以有內部檔案，但 `__init__.py` 只 export 必要 API。
- `src/` 使用 `yolo` 時，不應知道 mock model 的內部細節。
- 內部拆分只保留必要層次：模型載入、前處理、mock 推論、繪圖。
- 繪圖由 `yolo.draw()` 對外提供，內部實作放在 `drawing.py`。
- 真實 YOLO 接入後，外部呼叫方式盡量不變。
