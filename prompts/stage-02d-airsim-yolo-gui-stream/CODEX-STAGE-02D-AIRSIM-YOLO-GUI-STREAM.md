# Stage 2D Codex Prompt
## AirSim 即時 RGB 串流＋YOLO GPU 推理＋PySide6 GUI

---

## 0. 專案與外部環境

### Python 專案根目錄

```text
C:\Users\a5201\Desktop\for_student
```

### AirSim 可攜式環境

```text
C:\Users\a5201\Desktop\CityEnviron-portable-SimpleFlight-v1
```

### 已確認的環境執行檔

```text
C:\Users\a5201\Desktop\CityEnviron-portable-SimpleFlight-v1\WindowsNoEditor\CityEnviron.exe
```

目前已完成：

```text
Stage 2A
CityEnviron → AirSim RPC → MultirotorState

Stage 2B
AirSim front_center → RGB CameraFrame → PNG

Stage 2C
AirSim RGB CameraFrame → VisionPipeline → yolo26n.pt → drawing.py → 單張畫框 PNG
```

Stage 2D 必須延伸既有能力，不得另寫一套 AirSim、YOLO、Detection 或 Drawing 系統。

---

# 1. uv、Python 與 GPU 規則

沿用既有環境：

```text
C:\Users\a5201\Desktop\for_student\.venv
```

所有 Python 指令使用：

```powershell
uv run python ...
```

缺少必要套件時允許：

```powershell
uv pip install <package-name>
```

但必須遵守：

- 不得重新安裝或升級 uv。
- 不得執行 `uv venv`。
- 不得刪除或重建 `.venv`。
- 不得建立 Conda、Poetry 或其他虛擬環境。
- 安裝前先檢查 `requirements.txt` 與現有環境。
- 套件只能安裝到既有 `.venv`。
- 所有套件變更需在最終 Worker Report 中列出原因、指令與版本。
- 固定使用 `yolo26n.pt`。
- 固定使用 NVIDIA CUDA `device=0`。
- CUDA 不可用時不得自動退回 CPU，必須停止並統一回報。

已知環境：

```text
PyTorch 2.7.0+cu128
CUDA runtime 12.8
NVIDIA GeForce RTX 5060 Laptop GPU
airsim 1.8.1
PySide6 已存在
```

---

# 2. Stage 2D 主要目標

本階段目標：

> 連續取得 AirSim `front_center` RGB Scene 影像，使用既有 `VisionPipeline` 與 `yolo26n.pt` 在 CUDA GPU 上逐幀推理，使用既有 `drawing.py` 畫框，並透過 PySide6 GUI 持續更新畫面與效能資訊。

資料流程：

```text
CityEnviron
        ↓
AirSim RPC
        ↓
RealAirSimClient.get_camera_image("front_center")
        ↓
CameraFrame
        ↓
VisionPipeline
        ↓
yolo26n.pt / CUDA device=0
        ↓
Detection[]
        ↓
yolo/drawing.py
        ↓
Annotated RGB frame
        ↓
PySide6 signal
        ↓
QImage
        ↓
GUI thread 建立 QPixmap
        ↓
持續顯示
```

---

## 2.1 本階段必須完成

1. 自動確認或啟動 CityEnviron。
2. 建立 AirSim RPC 連線。
3. 連續取得 `front_center` Scene RGB。
4. 模型只載入一次。
5. `VisionPipeline` 只建立一次。
6. 執行至少一次 GPU warm-up。
7. Warm-up 不納入穩態 FPS。
8. 在背景 Worker Thread 中執行：
   - AirSim 擷取
   - YOLO 推理
   - Drawing
9. GUI 主執行緒只負責：
   - 視窗事件
   - QImage → QPixmap
   - 畫面與文字更新
10. 不得在 GUI 主執行緒執行長時間的 AirSim RPC 或 YOLO 推理。
11. 使用單一序列 Worker，避免建立無上限 Frame Queue。
12. 不允許影像處理速度慢時持續累積過期幀。
13. 顯示：
   - 相機名稱
   - Frame Index
   - Detection Count
   - Capture Time
   - Inference Time
   - Drawing Time
   - Total Frame Time
   - Instant FPS
   - Rolling Average FPS
   - GPU 名稱
14. Detection 為 0 時仍正常顯示原始畫面。
15. 關閉 GUI 時安全停止 Worker。
16. Python 結束後預設保留 CityEnviron 視窗。
17. AirSim 或 YOLO 發生錯誤時，在 GUI 顯示錯誤並安全停止。
18. GUI 不得因工作執行緒發生錯誤而無限卡住。
19. 支援使用 ESC 或視窗關閉按鈕結束。
20. 最終必須量測第一幀與穩態效能。

---

## 2.2 本階段明確不實作

不得提前實作：

- 飛行控制。
- `enableApiControl(True)`。
- arm、takeoff、land、move 或 reset。
- 鍵盤控制無人機。
- 搖桿控制。
- 自主飛行。
- Tracking 或持久 ID。
- Depth。
- Segmentation。
- Optical Flow。
- 多相機同步。
- 錄影器。
- RTSP。
- Webcam。
- 網路串流。
- 修改相機 Pose。
- 修改 `settings.json`。
- 修改 Unreal 地圖。
- 在 GUI 中加入飛行控制按鈕。

---

# 3. 安全限制

禁止呼叫：

```python
client.enableApiControl(True)
client.armDisarm(True)
client.takeoffAsync()
client.landAsync()
client.moveToPositionAsync(...)
client.moveByVelocityAsync(...)
client.moveOnPathAsync(...)
client.simSetVehiclePose(...)
client.simSetCameraPose(...)
client.reset()
```

本階段只允許讀取與推理：

```python
client.ping()
client.getMultirotorState(...)
client.simGetCameraInfo(...)
client.simGetImages(...)
```

---

# 4. 測試策略

本階段不預設重跑 Stage 0 到 Stage 2C 的全部測試。

## 4.1 必跑

只執行：

1. Stage 2D 新增的離線測試。
2. Stage 2D 新增的 Live Test。
3. Stage 2D 正式 GUI 主程式。
4. Stage 2C 單幀整合 Smoke Test。
5. GUI 直接依賴模組的必要 Smoke Test。

## 4.2 只有在以下情況才擴大測試

- 修改 `src/airsim_real.py`：
  - 加跑 Stage 2B、2C 的直接相關測試。
- 修改 `src/vision_pipeline.py`、`yolo/inference.py` 或 `yolo/drawing.py`：
  - 加跑真實 YOLO 與 Stage 2C 測試。
- 修改 `gui/pyside_display.py`：
  - 加跑 Stage 1.5 GUI／Display 相關測試。
- 修改共用資料契約：
  - 加跑所有直接受影響測試。
- 修改套件版本或 `requirements.txt`：
  - 執行完整回歸。
- 發生原因不明的測試失敗：
  - 逐步擴大測試範圍。

不得只為了保守而每次執行全部舊 Stage。

---

# 5. 預計修改與新增檔案

## 5.1 預計修改

```text
config.py
gui/__init__.py
src/__init__.py
README.md
```

只有檢查後確實需要時才修改：

```text
gui/pyside_display.py
src/airsim_real.py
src/vision_pipeline.py
src/airsim_environment.py
yolo/inference.py
yolo/drawing.py
requirements.txt
```

禁止為了形式而重構已通過 Stage 2C 的核心管線。

## 5.2 預計新增

```text
src/airsim_yolo_stream.py
gui/airsim_yolo_stream_window.py
main_stage_2d_airsim_yolo_gui_stream.py
tests/test_stage_2d_airsim_yolo_gui_stream.py
tests/test_stage_2d_airsim_yolo_gui_live.py
```

正式主程式名稱必須是：

```text
main_stage_2d_airsim_yolo_gui_stream.py
```

---

# Step 0：檢查目前專案

只做必要檢查，不執行所有舊 Stage。

## Step 0.1 Python 與套件

```powershell
cd C:\Users\a5201\Desktop\for_student
uv run python -c "import sys; print(sys.executable)"
uv run python -c "import torch; print(torch.__version__); print(torch.cuda.is_available()); print(torch.cuda.get_device_name(0))"
uv run python -c "import airsim, PySide6, ultralytics; print('imports ok')"
```

## Step 0.2 檢查既有程式

閱讀：

```text
config.py
src/airsim_real.py
src/airsim_environment.py
src/vision_pipeline.py
yolo/inference.py
yolo/drawing.py
gui/pyside_display.py
main_stage_1_5_recorded_gui.py
main_stage_2c_airsim_yolo_single_frame.py
```

確認：

- `RealAirSimClient` 能連續呼叫 `get_camera_image()`。
- `VisionPipeline` 不會每次重新載入模型。
- `drawing.py` 可對每幀畫框。
- 現有 `PySideDisplay` 是否適合即時外部 Worker 更新。
- 若不適合，新增 Stage 2D 專用視窗，不強行破壞既有 Display。

## Step 0.3 最小 Smoke Test

執行：

```powershell
uv run python tests\test_stage_2c_airsim_yolo_single_frame.py
```

不需要執行 Stage 0～2B 全部測試。

若 Stage 2C 離線測試失敗，停止並統一回報。

---

# Step 1：新增 Stage 2D 設定

在 `config.py` 新增：

```python
@dataclass(frozen=True)
class Stage2DAirSimYoloGuiStreamConfig:
```

至少包含：

```python
camera_name: str
model_source: str
confidence_threshold: float
iou_threshold: float
image_size: int
device: int
target_fps: float
warmup_frames: int
rolling_fps_window: int
window_name: str
window_width: int
window_height: int
close_environment_on_exit: bool
save_last_frame_on_exit: bool
output_dir: Path
last_frame_filename: str
```

新增：

```python
STAGE_2D_AIRSIM_YOLO_GUI_STREAM_CONFIG
```

預設：

```python
STAGE_2D_AIRSIM_YOLO_GUI_STREAM_CONFIG = Stage2DAirSimYoloGuiStreamConfig(
    camera_name="front_center",
    model_source="yolo26n.pt",
    confidence_threshold=0.25,
    iou_threshold=0.45,
    image_size=640,
    device=0,
    target_fps=12.0,
    warmup_frames=2,
    rolling_fps_window=30,
    window_name="Stage 2D AirSim YOLO Stream",
    window_width=1280,
    window_height=820,
    close_environment_on_exit=False,
    save_last_frame_on_exit=False,
    output_dir=PROJECT_ROOT / "outputs" / "stage_2d_airsim_yolo_stream",
    last_frame_filename="last_annotated_frame.png",
)
```

驗證：

- `camera_name` 不可為空。
- `model_source` 固定 `yolo26n.pt`。
- `device` 固定 `0`。
- `target_fps > 0`。
- `warmup_frames >= 1`。
- `rolling_fps_window >= 2`。
- 視窗尺寸必須為正。
- 輸出檔名必須是 `.png`。

---

# Step 2：新增 src/airsim_yolo_stream.py

此模組不應依賴 PySide6，方便離線測試。

新增資料類別，例如：

```python
@dataclass(frozen=True)
class StreamTiming:
    capture_ms: float
    inference_ms: float
    drawing_ms: float
    total_ms: float
    instant_fps: float
    rolling_fps: float

@dataclass(frozen=True)
class StreamFrameResult:
    camera_frame: CameraFrame
    annotated_image: Image.Image
    detections: tuple[dict, ...]
    timing: StreamTiming
```

新增：

```python
class AirSimYoloStreamProcessor:
```

## 2.1 職責

它只負責：

```text
RealAirSimClient
→ get_camera_image()
→ VisionPipeline
→ Detection
→ drawing.py
→ StreamFrameResult
```

不得：

- 建立 QApplication。
- 建立 QWidget。
- 操作 QPixmap。
- 啟動 CityEnviron。
- 控制無人機。

## 2.2 初始化

至少接受：

```python
client
pipeline
camera_name
target_fps
rolling_fps_window
```

不要在 `__init__()` 中執行網路或推理。

## 2.3 start()

執行必要檢查：

- client 已連線。
- pipeline 已準備。
- camera name 合法。
- 重設 metrics。
- 設為 running。

## 2.4 warmup()

執行設定指定數量的 warm-up frame。

規則：

- 使用真實擷取與 YOLO 推理。
- Warm-up 結果不納入穩態 metrics。
- 不要求 GUI 顯示 Warm-up frame。
- 失敗時拋出清楚錯誤。
- 模型不可在每次 warm-up 重新載入。

## 2.5 process_next_frame()

每次只處理一幀：

1. 記錄 capture 起訖時間。
2. 呼叫 `get_camera_image()`。
3. 記錄 inference 起訖時間。
4. 呼叫既有 `VisionPipeline`。
5. 取得既有 Detection 格式。
6. 使用既有 `drawing.py`。
7. 記錄 drawing 與 total。
8. 計算 instant FPS。
9. 更新 rolling average FPS。
10. 回傳新的 `StreamFrameResult`。

要求：

- Detection=0 合法。
- 不得修改原始 `CameraFrame.image`；繪圖使用 copy 或既有安全行為。
- 回傳 tuple／immutable copy，避免 GUI 讀取時被後續幀修改。
- 失敗時不得把部分結果當成成功。
- 不建立 Frame Queue。

## 2.6 stop()

- 設為 not running。
- 不關閉 CityEnviron。
- 不 reset。
- 不控制無人機。
- 可安全 disconnect Python client。

## 2.7 FPS 節流

提供：

```python
compute_sleep_seconds(frame_elapsed_seconds)
```

或等價功能，使 Worker 可控制最高 target FPS。

不得為追求 target FPS 而並行建立多個推理任務。

---

# Step 3：新增 gui/airsim_yolo_stream_window.py

此檔案負責 PySide6 視窗與工作執行緒。

## 3.1 Worker

新增：

```python
class AirSimYoloStreamWorker(QObject):
```

Signals 至少包含：

```python
frame_ready
stats_ready
status_changed
error_occurred
finished
```

Slots 至少包含：

```python
run()
stop()
```

## 3.2 Worker Thread 規則

Worker 必須在 `QThread` 中執行：

```text
AirSim capture
YOLO inference
Drawing
```

GUI thread 不得執行上述工作。

Worker loop：

```text
start processor
→ warm-up
→ reset metrics
→ while not stop_requested:
     process_next_frame()
     emit frame_ready
     emit stats_ready
     sleep until target FPS
→ processor.stop()
→ emit finished
```

要求：

- 只允許一個 Worker。
- 不允許同時處理多幀。
- 不建立無上限 queue。
- `stop()` 使用 thread-safe flag 或 `threading.Event`。
- 不使用 `QThread.terminate()`。
- GUI 關閉時等待 Worker 正常結束。
- 等待需有合理 timeout。
- Timeout 時回報錯誤，不得永久卡住。

## 3.3 跨執行緒影像傳遞

建議：

- Worker 將 Pillow RGB 轉成 `QImage.copy()` 後 emit。
- GUI thread 收到 `QImage` 後才建立 `QPixmap`。
- 不得在 Worker Thread 建立或操作 `QPixmap`。

也可傳 immutable Pillow copy，但必須證明 thread-safe 且不被後續幀修改。

## 3.4 主視窗

新增：

```python
class AirSimYoloStreamWindow(QMainWindow):
```

至少顯示：

- 影像區域。
- 狀態文字。
- Frame Index。
- Detection Count。
- Capture ms。
- Inference ms。
- Drawing ms。
- Total ms。
- Instant FPS。
- Rolling FPS。
- GPU 名稱。
- Camera Name。

視窗行為：

- 影像保持比例縮放。
- 視窗縮放時重新適配畫面。
- Detection=0 時仍更新。
- 啟動中顯示 `Connecting / Warming up`。
- 錯誤時顯示清楚錯誤。
- ESC 關閉。
- `closeEvent()` 安全要求 Worker 停止。
- 關閉時不得 reset 或關閉 CityEnviron。

不要求漂亮設計，但版面必須清楚且可讀。

---

# Step 4：更新 gui/__init__.py 與 src/__init__.py

公開：

```python
AirSimYoloStreamWindow
AirSimYoloStreamWorker
AirSimYoloStreamProcessor
StreamFrameResult
StreamTiming
```

不得破壞既有 imports。

---

# Step 5：新增 main_stage_2d_airsim_yolo_gui_stream.py

正式入口：

```text
main_stage_2d_airsim_yolo_gui_stream.py
```

執行流程：

```text
讀取 Stage 2A config
→ 讀取 Stage 2D config
→ 驗證 CUDA device=0
→ 確認／啟動 CityEnviron
→ 建立 QApplication
→ 建立 Stage 2D Window
→ 建立 QThread＋Worker
→ Worker 內建立 RealAirSimClient
→ Worker 內載入一次 yolo26n.pt
→ Worker 內建立一次 VisionPipeline
→ Warm-up
→ 即時串流
→ 視窗關閉
→ Worker 安全停止
→ 保留 CityEnviron
```

## 5.1 CUDA 輸出

啟動時輸出：

```text
[DEVICE] requested=0
[DEVICE] cuda_available=True
[DEVICE] torch=...
[DEVICE] cuda_runtime=...
[DEVICE] gpu=...
```

CUDA 不可用則不得啟動 GUI Worker。

## 5.2 啟動資訊

至少輸出：

```text
[STAGE] Stage 2D AirSim YOLO GUI Stream
[ENV] executable=...
[ENV] already_running=True/False
[ENV] launched_by_this_process=True/False
[RPC] host=127.0.0.1
[RPC] port=41451
[CAMERA] front_center
[MODEL] yolo26n.pt
[MODEL] device=0
[TARGET] fps=12.0
```

## 5.3 模型載入

- 只載入一次。
- 不得每幀呼叫 `YOLO(model_path)`。
- 必須使用既有 `load_model()` 或專案既有 loader。
- 必須使用既有 `VisionPipeline`。
- 不得在主程式直接解析 `result.boxes`。
- 不得使用 `result.plot()`。

## 5.4 關閉行為

- GUI 關閉後 Worker 正常停止。
- QThread 正常 quit／wait。
- AirSim client 安全 disconnect。
- 預設保留 CityEnviron。
- 不得留下 Python Worker Thread。
- 不得留下重複的 CUDA 模型物件。

---

# Step 6：新增離線測試 tests/test_stage_2d_airsim_yolo_gui_stream.py

測試不可要求 CityEnviron 已啟動。

使用 Fake Client、Fake Pipeline 與 Qt offscreen：

```powershell
$env:QT_QPA_PLATFORM="offscreen"
uv run python tests\test_stage_2d_airsim_yolo_gui_stream.py
```

至少測試：

## Processor 測試

1. Stage 2D Config 合法。
2. Processor 初始化不會連線或推理。
3. `start()` 驗證 client 已連線。
4. Warm-up 指定幀數正確。
5. Warm-up 不納入 rolling FPS。
6. 單幀成功回傳 StreamFrameResult。
7. Detection=0 合法。
8. Timing 欄位皆為非負。
9. Rolling FPS 計算正確。
10. Failure 不回傳部分成功結果。
11. 原始 CameraFrame image 未被修改。
12. Stop 不會呼叫控制 API。
13. 不建立無上限 queue。
14. 模型／Pipeline 不會每幀重建。

## GUI／Thread 測試

15. Window 可在 offscreen 建立。
16. QImage 可更新到畫面。
17. Stats label 更新正確。
18. Detection=0 仍更新。
19. Error signal 會顯示錯誤。
20. Close 會要求 Worker stop。
21. 不使用 `QThread.terminate()`。
22. Worker finished 後 thread 可正常結束。
23. QPixmap 只在 GUI thread 建立。
24. 沒有呼叫控制 API。

測試沿用現有直接執行格式，輸出：

```text
[PASS]
[FAIL]
[SUMMARY]
```

失敗時：

```python
raise SystemExit(1)
```

---

# Step 7：新增 Live Test tests/test_stage_2d_airsim_yolo_gui_live.py

Live Test 不需要人工一直操作 GUI。

建議採用以下方式之一：

- 使用 offscreen Qt 視窗執行有限幀數。
- 或直接測 Processor 連續處理有限幀，再建立短時間 GUI Smoke Test。

不得讓測試無限執行。

執行：

```powershell
$env:QT_QPA_PLATFORM="offscreen"
uv run python tests\test_stage_2d_airsim_yolo_gui_live.py
```

至少驗證：

1. CityEnviron ready。
2. RPC connected。
3. CUDA device=0。
4. `yolo26n.pt` 真實載入一次。
5. Warm-up 完成。
6. 連續取得至少 10 個成功 frame。
7. 每幀尺寸為 1280 × 720 或當前相機合法尺寸。
8. 每幀 Pillow／QImage 格式合法。
9. Detection=0 或大於 0 都合法。
10. Frame index 嚴格遞增。
11. Rolling FPS 可計算。
12. 第一幀與穩態時間分開記錄。
13. Worker 可安全停止。
14. CityEnviron 保留。
15. 沒有飛行控制 API。
16. 沒有 CPU fallback。

Live Test 輸出至少：

```text
[PERF] warmup_frames=...
[PERF] first_measured_frame_ms=...
[PERF] steady_capture_ms_avg=...
[PERF] steady_inference_ms_avg=...
[PERF] steady_drawing_ms_avg=...
[PERF] steady_total_ms_avg=...
[PERF] steady_fps_avg=...
[PERF] steady_fps_min=...
[PERF] steady_fps_max=...
```

不要因偵測數為 0 判定失敗。

---

# Step 8：必要 Smoke Test

只執行直接依賴測試：

```powershell
uv run python tests\test_stage_2c_airsim_yolo_single_frame.py
uv run python tests\test_stage_2d_airsim_yolo_gui_stream.py
```

接著執行 Live：

```powershell
$env:QT_QPA_PLATFORM="offscreen"
uv run python tests\test_stage_2d_airsim_yolo_gui_live.py
```

若沒有修改共用核心模組，不需要重跑 Stage 0～2B。

若修改了共用核心，依第 4 節擴大相關測試。

---

# Step 9：正式 GUI 驗證

執行：

```powershell
cd C:\Users\a5201\Desktop\for_student
uv run python main_stage_2d_airsim_yolo_gui_stream.py
```

人工驗證至少 30 秒：

- 畫面持續更新。
- GUI 可拖動與縮放。
- GUI 不凍結。
- Detection 框與標籤可見。
- Detection=0 時畫面仍更新。
- Frame Index 持續增加。
- FPS 與 timing 持續更新。
- 第一次模型 Warm-up 後，穩態速度明顯可量測。
- 按 ESC 或關閉視窗能正常結束。
- CityEnviron 視窗仍保留。
- PowerShell 返回提示字元。
- 沒有殘留 Python Worker Thread。

可另外執行：

```powershell
nvidia-smi
```

確認 Python 使用 GPU。

---

# Step 10：效能診斷

Stage 2C 單幀曾出現約 1603 ms，可能包含首次 CUDA 初始化。

Stage 2D 必須分開記錄：

```text
Model load time
Warm-up frame times
First measured frame
Steady-state capture
Steady-state inference
Steady-state drawing
Steady-state GUI update
Steady-state total
```

若穩態推理仍異常慢，檢查：

- 是否每幀重新載入模型。
- 是否每幀重新建立 VisionPipeline。
- device=0 是否正確傳遞。
- 是否不必要地複製大型影像。
- 計時範圍是否混入 Model Load。
- 是否在每幀呼叫 CUDA 初始化。
- GUI 是否阻塞 Worker。
- AirSim capture 是否為主要瓶頸。

本階段不要求硬性達到某個 FPS，但必須提供真實穩態數據。

---

# Step 11：更新 README.md

加入 Stage 2D：

## 功能

```text
AirSim front_center live RGB
→ yolo26n.pt GPU
→ Detection
→ drawing.py
→ PySide6 GUI
```

## 執行

```powershell
uv run python main_stage_2d_airsim_yolo_gui_stream.py
```

## 離線測試

```powershell
$env:QT_QPA_PLATFORM="offscreen"
uv run python tests\test_stage_2d_airsim_yolo_gui_stream.py
```

## Live Test

```powershell
$env:QT_QPA_PLATFORM="offscreen"
uv run python tests\test_stage_2d_airsim_yolo_gui_live.py
```

## 操作

- 關閉視窗：標準關閉按鈕。
- ESC：關閉視窗。
- 本階段沒有飛行控制。

## 重要說明

- GUI 顯示的是無人機 `front_center` 相機。
- YOLO 使用 CUDA `device=0`。
- Worker 只序列處理一幀，不累積過期幀。
- Python 結束後 CityEnviron 預設保留。

---

# Step 12：Stage 2D 最終驗收

必須符合：

1. 沿用既有 uv 與 `.venv`。
2. 不調整 PyTorch 或 CUDA 套件。
3. 固定 `yolo26n.pt`。
4. 固定 CUDA `device=0`。
5. AirSim RGB 可連續取得。
6. Model 只載入一次。
7. VisionPipeline 只建立一次。
8. 有 GPU warm-up。
9. Warm-up 不納入穩態 FPS。
10. AirSim＋YOLO＋Drawing 在 Worker Thread。
11. GUI thread 不執行長時間推理。
12. 不建立無限 Frame Queue。
13. GUI 可持續更新。
14. GUI 不凍結。
15. Detection=0 合法。
16. Timing 與 FPS 正確顯示。
17. 關閉 GUI 可安全停止。
18. 不使用 `QThread.terminate()`。
19. 不殘留 Worker Thread。
20. 不控制無人機。
21. 不修改 Camera Pose。
22. 不修改 `settings.json`。
23. 不執行 Depth 或 Tracking。
24. CityEnviron 視窗保留。
25. Stage 2C Smoke Test 通過。
26. Stage 2D 離線與 Live Test 通過。
27. 提供第一幀與穩態效能結果。

---

# 13. 執行與回報規則

請依序完成所有 Step，但：

> **最後結果再統一回報就行。**

過程中不需要每完成一個 Step 就停止，也不需要逐步傳送中間報告。

只有遇到以下情況才提前停止並輸出統一阻塞報告：

- Stage 2C Smoke Test 失敗。
- CUDA GPU 無法使用。
- CityEnviron 或 RPC 無法啟動。
- 需要修改未授權的外部檔案。
- 需要控制無人機才能繼續。
- Qt Worker 無法安全停止。
- 需要修改共用資料契約且可能破壞舊功能。
- 發現無法安全解決的架構衝突。

---

# 14. 最終 Codex Worker Report

```text
# Stage 2D Codex Worker Report

## 1. 完成狀態
- 成功／部分成功／失敗

## 2. uv 與 GPU
- sys.executable：
- 是否沿用既有 .venv：
- 是否安裝或升級 uv：
- 是否建立新環境：
- 是否安裝新套件：
- PyTorch：
- CUDA available：
- CUDA runtime：
- GPU：
- device：

## 3. AirSim
- executable：
- host：
- port：
- 是否由本程式啟動：
- RPC：
- vehicle_name：
- camera_name：

## 4. Stream 架構
- Processor：
- Worker：
- QThread：
- 是否建立 Frame Queue：
- 是否有 frame dropping：
- model load 次數：
- pipeline 建立次數：
- warmup frames：

## 5. GUI
- window：
- image update：
- stats update：
- resize：
- ESC：
- closeEvent：
- error display：
- 是否凍結：

## 6. 效能
- model load_ms：
- warmup frame times：
- first measured frame_ms：
- steady capture_ms avg：
- steady inference_ms avg：
- steady drawing_ms avg：
- steady GUI update_ms avg：
- steady total_ms avg：
- steady FPS avg：
- steady FPS min：
- steady FPS max：
- 測量幀數：

## 7. Detection
- 總處理幀數：
- 有 Detection 的幀數：
- Detection=0 的幀數：
- 代表性類別與信心值：

## 8. 修改檔案
- 路徑
- 修改內容
- 修改原因

## 9. 新增檔案
- 路徑
- 功用

## 10. 測試
- Stage 2C Smoke Test：
- Stage 2D Offline：
- Stage 2D Live：
- 正式 GUI 人工測試：
- 是否執行額外回歸：
- 額外回歸原因：

## 11. 安全確認
- enableApiControl(True)：未呼叫
- armDisarm(True)：未呼叫
- 起飛／移動 API：未呼叫
- reset：未呼叫
- simSetCameraPose：未呼叫
- CPU fallback：未發生
- CityEnviron 是否保留：
- Python Worker Thread 是否殘留：

## 12. 尚未完成或阻塞問題
- 沒有則填「無」。

## 13. 下一階段建議
- Stage 2E：手動飛行控制與即時 YOLO 顯示，或先進行效能優化與可靠性強化。
```
