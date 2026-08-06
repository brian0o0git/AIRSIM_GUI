# Codex 實作 Prompt 索引

本資料夾集中保存各開發階段交給 Codex 執行的 Markdown Prompt。

## 使用原則

1. Codex 必須先切換到專案根目錄，也就是可直接看到 `config.py`、`main_gui.py`、`src/`、`yolo/`、`gui/` 與 `tests/` 的位置。
2. 每次只執行一個階段的 Prompt，不可自行跨階段擴充。
3. 每個階段必須依 Prompt 內的 Step 順序執行，完成測試後才能進入下一步。
4. 專案已使用既有的 uv 環境。Codex 不得安裝或升級 uv、不得重建 `.venv`、不得建立第二套虛擬環境。
5. 所有 Python 執行與測試均優先使用 `uv run python ...`。
6. 若既有環境缺少套件，Codex應停止並回報缺少的套件，不得自行重建環境；只有取得使用者明確授權後，才能調整相依套件。

## 資料夾規劃

```text
prompts/
├─ README.md
├─ stage-01-real-yolo/
│  └─ CODEX-STAGE-01-REAL-YOLO.md
├─ stage-02-airsim-yolo/          # 後續規劃
├─ stage-03-depth-gui/            # 後續規劃
└─ stage-04-autonomous-flight/    # 後續規劃
```

## 目前可執行階段

| 階段 | Prompt | 目標 |
|---|---|---|
| Stage 01 | `stage-01-real-yolo/CODEX-STAGE-01-REAL-YOLO.md` | 將真實 YOLO 串接 Sample 圖片、Pipeline 與 PySide6 GUI |
