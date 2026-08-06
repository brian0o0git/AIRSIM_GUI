# AirSim Python AI 教學框架

本專案用來教學生用 Python 串接 AirSim、取得無人機影像、交給 YOLO 判斷，並把結果畫面顯示出來。第二階段再延伸到 AI 自動下達 `pitch`、`roll`、`yaw` 飛行指令。

目前主軸是開發流程與專案架構，程式碼可以先用 mock 完成。

## 環境設定

本專案已使用既有 uv 與 `.venv`。一般執行與測試請沿用：

```powershell
uv run python ...
```

缺少套件時，安裝到既有 `.venv`：

```powershell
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

## Stage 1.5：錄製飛行圖片串流

功能流程：

```text
先前飛行圖片資料夾
→ yolo26n.pt
→ CUDA GPU device 0
→ PySide6 GUI
```

圖片位置：

```text
assets/recorded_flight/
```

啟動指令：

```powershell
uv run python main_stage_1_5_recorded_gui.py
```

GPU 檢查：

```powershell
uv run python -c "import torch; print(torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU only')"
```

測試指令：

```powershell
uv run python tests\test_stage_1_5_recorded_stream.py
```

本階段尚未包含：

- AirSim 即時連線。
- 影片讀取。
- Depth。
- 搖桿。
- 自主飛行。

## Stage 2A：CityEnviron AirSim 連線

功能流程：

```text
CityEnviron 可攜式環境
→ 尋找真正的 AirSim / Unreal 執行檔
→ 連線 127.0.0.1:41451
→ 讀取 MultirotorState
→ 轉成 DroneState
```

外部環境位置：

```text
C:\Users\a5201\Desktop\CityEnviron-portable-SimpleFlight-v1
```

主程式：

```powershell
uv run python main_stage_2a_airsim_connection.py
```

離線測試：

```powershell
uv run python tests\test_stage_2a_airsim_connection.py
```

正式連線測試：

```powershell
uv run python tests\test_stage_2a_airsim_live.py
```

安全範圍：

- 不取得 RGB 或 Depth 圖片。
- 不呼叫 `enableApiControl(True)`。
- 不 arm。
- 不起飛、不降落、不移動。
- 不呼叫 `reset()`。
- Python 結束時預設保留 AirSim 視窗。

## Stage 2B：AirSim 前置相機 RGB 擷取

功能流程：

```text
CityEnviron front_center
→ AirSim ImageType.Scene
→ uncompressed RGB
→ CameraFrame
→ PNG
```

執行：

```powershell
uv run python main_stage_2b_airsim_rgb_capture.py
```

離線測試：

```powershell
uv run python tests\test_stage_2b_airsim_rgb_capture.py
```

Live Test：

```powershell
uv run python tests\test_stage_2b_airsim_rgb_live.py
```

輸出位置：

```text
outputs/stage_2b_airsim_rgb/airsim_front_center_scene.png
```

重要說明：

- 擷取的是無人機 `front_center` 相機，不是 Unreal 視窗中的第三人稱追蹤畫面。
- 本階段不執行 YOLO。
- 本階段不持續串流。
- 本階段不控制無人機。
- 無人機所在位置與朝向會影響擷取圖片內容。
- CityEnviron 目前未壓縮 RGB 回應已是正向，設定使用 `flip_vertical=False`。

## Stage 2C：AirSim 單張 RGB＋YOLO

功能流程：

```text
CityEnviron front_center
→ AirSim RGB CameraFrame
→ yolo26n.pt
→ CUDA device 0
→ Detection
→ drawing.py
→ PNG
```

執行：

```powershell
uv run python main_stage_2c_airsim_yolo_single_frame.py
```

離線測試：

```powershell
uv run python tests\test_stage_2c_airsim_yolo_single_frame.py
```

Live Test：

```powershell
uv run python tests\test_stage_2c_airsim_yolo_live.py
```

輸出：

```text
outputs/stage_2c_airsim_yolo/airsim_front_center_yolo.png
```

重要說明：

- 使用真實 AirSim `front_center` Camera API。
- 使用 `yolo26n.pt`。
- 使用 CUDA GPU `device=0`。
- Detection 為 0 是合法結果。
- 本階段只處理單張畫面。
- 本階段不控制無人機。
- 本階段不提供即時 GUI。

## Stage 2D：AirSim YOLO 即時 GUI

功能流程：

```text
AirSim front_center live RGB
→ yolo26n.pt GPU
→ Detection
→ drawing.py
→ PySide6 GUI
```

執行：

```powershell
uv run python main_stage_2d_airsim_yolo_gui_stream.py
```

離線測試：

```powershell
$env:QT_QPA_PLATFORM="offscreen"
uv run python tests\test_stage_2d_airsim_yolo_gui_stream.py
```

Live Test：

```powershell
$env:QT_QPA_PLATFORM="offscreen"
uv run python tests\test_stage_2d_airsim_yolo_gui_live.py
```

操作：

- 關閉視窗：標準關閉按鈕。
- ESC：關閉視窗。
- 本階段沒有飛行控制。

重要說明：

- GUI 顯示的是無人機 `front_center` 相機。
- YOLO 使用 CUDA `device=0`。
- Worker 只序列處理一幀，不累積過期幀。
- Python 結束後 CityEnviron 預設保留。
