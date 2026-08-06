# 待測功能項目

## 測試規則

- 測試放在 `tests/`。
- 檔名使用 `test_xxxx.py`。
- 直接執行，不使用 `pytest`。
- 輸出格式使用 `[PASS]`、`[FAIL]`、`[SUMMARY]`。

## 第一階段：影像辨識

| 編號 | 功能 | 驗收標準 |
| --- | --- | --- |
| V1 | `MockAirSimClient.connect` | 可建立 mock 連線狀態 |
| V2 | `MockAirSimClient.get_camera_image` | 回傳可處理的圖片資料 |
| V3 | `load_model` | 回傳 mock model |
| V4 | `infer` | 回傳 box、label、confidence |
| V5 | `draw` | 可在圖片上畫出框與標籤 |
| V6 | `VisionPipeline.run_once` | 能跑完 AirSim mock 到 YOLO draw 的流程 |
| V7 | `VisionPipeline.run_stream` | 能連續產生多個 frame result |
| V8 | `CliDisplay` | 能消費 stream result、印出每幀資訊，並可用 OpenCV 顯示影像 |
| V9 | `PySideDisplay` | 提供 PySide6 顯示入口，測試不依賴 GUI 環境 |
| V10 | `main_cli.py` | 能啟動 CLI 模擬串流 |
| V11 | `main_gui.py` | 能啟動 PySide6 模擬串流 |

## 第二階段：自動飛行

| 編號 | 功能 | 驗收標準 |
| --- | --- | --- |
| F1 | 指令資料格式 | 能表示 `pitch`、`roll`、`yaw` |
| F2 | 指令安全限制 | 過大數值會被限制 |
| F3 | mock flight controller | 能記錄送出的指令 |
| F4 | AI 轉控制指令 | AI 結果可轉成安全指令 |
| F5 | 中止機制 | 停止狀態下不繼續送指令 |
| F6 | mock AirSim 控制整合 | mock 環境中可驗證控制指令流程 |

## 測試優先順序

1. 先測 mock。
2. 再測單一模組。
3. 再測完整流程。
4. 最後才測完整 mock 流程。
