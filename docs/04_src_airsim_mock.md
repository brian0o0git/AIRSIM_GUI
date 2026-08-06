# Src AirSim Mock

## 目的

先用物件模擬 AirSim，讓學生不開 UE 也能練習核心流程。

## 內部物件

- `AirSimCameraClient`：介面規格，定義 client 必須提供的方法。
- `MockAirSimClient`：模擬連線、無人機狀態、相機影像。
- `VisionPipeline`：串接 AirSim mock、YOLO mock、繪圖輸出。

## 開發規則

- `src/` 負責 AirSim 與流程控制。
- `VisionPipeline` 依賴 `AirSimCameraClient` 介面，不直接綁死真實 AirSim。
- `yolo/` 只負責 AI 模型 API。
- 本專案目前只做 mock，不接真實 AirSim。
- 入口檔只組裝流程，核心行為由 `src/` 和 `tests/` 驗證。

## 測試

```powershell
uv run python tests/test_airsim_mock_pipeline.py
```
