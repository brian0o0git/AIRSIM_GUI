# AirSim Python AI 教學框架

本專案用來教學生用 Python 串接 AirSim、取得無人機影像、交給 YOLO 判斷，並把結果畫面顯示出來。第二階段再延伸到 AI 自動下達 `pitch`、`roll`、`yaw` 飛行指令。

目前主軸是開發流程與專案架構，程式碼可以先用 mock 完成。

## 環境設定

```powershell
uv venv
uv pip install -r requirements.txt
```

## 啟動方式

```powershell
uv run python main_cli.py
uv run python main_gui.py
```

CLI 視窗可按 `q` 或 `Esc` 提前停止。要調整 frame 數量、FPS、是否存圖或是否開視窗，請修改 `config.py`。

## 專案資料夾

- `main_cli.py`：CLI 串流入口。
- `main_gui.py`：PySide6 GUI 串流入口。
- `config.py`：CLI / GUI 共用設定。
- `src/`：核心 Python 邏輯。
- `yolo/`：YOLO 模型、設定或後續 YOLO 相關檔案。
- `gui/`：介面層，先做 CLI 與 PySide6，不做 React。
- `tests/`：測試檔。
- `assets/`：教材與 mock 測試素材。
- `docs/`：開發流程與待測項目。

## 開始閱讀

1. `docs/00_master_execution_guide.md`
2. `docs/01_development_flow.md`
3. `docs/02_test_items.md`
4. `docs/03_yolo_mock_api.md`
5. `docs/04_src_airsim_mock.md`
6. `docs/05_gui_stream_display.md`
