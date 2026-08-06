# AGENTS.md｜for_student 專案長期規則

本檔案是 Codex 在此 Repository 內工作的固定規則。各 Stage 文件只描述當次差異，不再重複本檔內容。

## 環境

- Repository：`C:\Users\a5201\Desktop\for_student`
- 沿用：`C:\Users\a5201\Desktop\for_student\.venv`
- Python 指令：`uv run python ...`
- 套件安裝：只有確實缺少時才使用 `uv pip install ...`
- 禁止重裝／升級 uv、執行 `uv venv`、刪除或重建 `.venv`、建立其他虛擬環境。
- 固定使用 `yolo26n.pt` 與 CUDA `device=0`；CUDA 不可用時不可自動退回 CPU。
- 外部環境：`C:\Users\a5201\Desktop\CityEnviron-portable-SimpleFlight-v1`
- CityEnviron 預設在 Python 結束後保持開啟。
- 不得修改外部 CityEnviron、地圖或 `settings.json`，除非當次 Stage 明確授權。

## 架構

- 優先延伸既有模組，不建立功能重複的新系統。
- AirSim、CameraFrame、VisionPipeline、YOLO、Drawing、GUI 的既有資料契約不得任意改動。
- 模型與 Pipeline 不得逐幀重建。
- GUI 長時間工作必須在 Worker Thread；GUI Thread 只處理 Qt 事件與畫面更新。
- 不使用 `QThread.terminate()`，不得建立無上限 Queue。
- 飛行控制 API 預設禁止；只有當次 Stage 明確授權時才能使用。
- 永遠禁止以 `reset()` 作為一般收尾或錯誤復原手段。

## 測試

- 預設只測當次 Stage、新增／修改模組及直接依賴的必要 Smoke Test。
- 不預設重跑 Stage 0 到目前階段的全部測試。
- 修改共用核心、共用契約、套件版本或發生不明失敗時，才擴大回歸範圍。
- 測試不得無限執行；GUI／Live Test 必須能有限幀或有限時間結束。
- 真實飛行或位移測試必須有明確人工操作或 opt-in 環境變數，禁止測試啟動後自動起飛。

## 執行與回報

- 先閱讀本檔與當次 Stage 文件，再自行檢查必要程式。
- 依 Stage 文件一次完成，不需逐步等待確認。
- 最後統一回報：修改檔案、原因、指令、測試、實際結果、安全確認與未完成事項。
- 遇到未授權外部修改、CUDA／RPC 阻塞、資料契約衝突或可能造成危險動作時，停止並統一回報。
