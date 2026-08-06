# 開發流程

## 環境

```powershell
uv venv
uv pip install -r requirements.txt
uv run python main_cli.py
uv run python main_gui.py
uv run python tests/test_yolo_mock_api.py
uv run python tests/test_airsim_mock_pipeline.py
uv run python tests/test_mock_stream_display.py
```

## 每次開發順序

1. 選定待做功能。
2. 確認功能放在哪個資料夾。
3. 先寫 mock 或最小可跑版本。
4. 先從測試檔跑一次。
5. 補測試項目。
6. 更新 docs 中的狀態或下一步。

## 資料夾責任

- `src/`：AirSim client、影像取得、資料轉換、流程控制、自動飛行控制。
- `yolo/`：YOLO 權重、設定、類別檔、模型相關封裝。
- `gui/`：顯示畫面與操作介面，不放核心邏輯。
- `tests/`：測試流程與元件測試。
- `assets/`：教材與 mock 測試素材。
- root `config.py`：CLI / GUI 共用設定。
- root `main_cli.py`：CLI 串流入口。
- root `main_gui.py`：PySide6 GUI 串流入口。

## 第一階段開發流程

1. 在 `assets/` 放測試圖片。
2. 在 `yolo/` 建立 `load_model`、`infer`、`draw`。
3. 在 `src/` 建立 `AirSimCameraClient` 介面、`MockAirSimClient` 與 `VisionPipeline`。
4. 在 `gui/` 放 CLI 與 PySide6 顯示方式，不做 React。
5. 在 `tests/` 驗證「AirSim mock -> 影像 -> YOLO -> 畫圖 -> display」流程。
6. 等核心流程穩定後，再用 `main_cli.py` 或 `main_gui.py` 串正式入口。

## 第二階段開發流程

1. 定義 `pitch`、`roll`、`yaw` 指令格式。
2. 先用 mock AI 產生指令。
3. 加入安全限制。
4. 用 mock flight controller 測試。
5. 保持 mock 控制流程，不接真實 AirSim。

## 不做的事

- 不把所有程式寫進入口檔。
- 不讓 GUI 直接處理 AirSim 細節。
- 不先依賴真實 UE 環境才開始測試。
- 不把大型模型檔或輸出圖片 commit 進 git。
