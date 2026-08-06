# 專案總控

## 目標

建立一個給學生使用的 AirSim Python AI 教學框架。重點是開發流程、資料夾責任、測試項目與逐步實作方式。

## 兩個階段

1. 影像辨識：AirSim 取得無人機影像，YOLO 判斷，畫出結果圖片，透過視窗或介面顯示。
2. 自動飛行：AI 依判斷結果產生 `pitch`、`roll`、`yaw` 指令，送回 AirSim 控制無人機。

## 專案架構

```text
main_cli.py
main_gui.py
config.py
src/
yolo/
gui/
tests/
assets/
docs/
```

- `main_cli.py`：CLI 串流入口。
- `main_gui.py`：PySide6 GUI 串流入口。
- `config.py`：學生調整 frame 數量、FPS、輸出路徑的共用設定。
- `src/`：核心 Python 邏輯，例如 AirSim 連線、影像處理、流程控制、自動飛行控制。
- `yolo/`：YOLO 模型、權重、設定或 YOLO 封裝。
- `gui/`：介面層，先支援 CLI 與 PySide6，不做 React。
- `tests/`：測試檔，先以 mock 測試為主。
- `assets/`：教材與 mock 測試素材。
- `docs/`：只寫開發流程、架構決策與待測項目。

## 開發規則

1. 每次新增功能前，先確認它屬於哪個階段與哪個資料夾。
2. 先做 mock，跑通流程；本教學框架目前不接真實 AirSim。
3. 核心邏輯放 `src/`，不要塞進 GUI。
4. 介面層只能呼叫核心邏輯，不直接控制 AirSim 細節。
5. 測試放 `tests/`，用直接執行的 Python 檔。

## 目前完成

1. `yolo/` 已提供 `load_model`、`infer`、`draw` mock API。
2. `src/` 已提供 `MockAirSimClient`、`AirSimCameraClient` 介面與 `VisionPipeline`。
3. `gui/` 已提供 CLI/OpenCV 與 PySide6 顯示入口。
4. `main_cli.py` 與 `main_gui.py` 已分開作為啟動入口。
5. `tests/` 已可驗證 YOLO mock、AirSim mock pipeline、模擬串流 display。
