# GUI 與模擬串流

## 目的

用 mock frame 做出接近即時無人機影像的開發感，不接真實 AirSim，也不做 React。

## 顯示方式

- `CliDisplay`：印出每一幀資訊，也可用 OpenCV 視窗顯示影像。
- `PySideDisplay`：用 PySide6 視窗顯示同一串 frame。

## 啟動入口

- `main_cli.py`：CLI 串流版本。
- `main_gui.py`：PySide6 GUI 串流版本。
- `config.py`：統一調整 frame 數量、FPS、是否輸出圖片、是否開視窗。

## 串流流程

1. `MockAirSimClient` 每次取圖都遞增 `frame_index`。
2. `VisionPipeline.run_stream(frame_count=...)` 連續產生多個 `VisionPipelineResult`。
3. display 物件依 FPS 消費 stream result。
4. CLI 可用 OpenCV `imshow()` 顯示影像，並用 FPS 控制每幀間隔。
5. PySide6 用 `QTimer` 逐幀更新同一個視窗。
6. 測試關閉 OpenCV 視窗，只驗證 CLI 流程，不要求 GUI 環境。

## 影片感的來源

目前不是讀取真正 video，也不是接真實 AirSim stream。影片感來自三件事：

- 每次取圖都產生新的 `frame_index`。
- pipeline 用 generator 逐幀吐出結果。
- display 用 FPS 控制每幀顯示間隔。

之後若要更像真實畫面，可以讓 mock client 讀取多張圖片、裁切不同位置，或在同一張圖上做平移。

## 指令

```powershell
uv run python main_cli.py
uv run python main_gui.py
```

要改 frame 數量、FPS、是否輸出圖片或是否開 OpenCV 視窗，直接修改 `config.py`。

## 測試

```powershell
uv run python tests/test_mock_stream_display.py
```
