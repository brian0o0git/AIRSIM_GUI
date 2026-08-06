# Stage 2C Codex Prompt
## AirSim 單張 RGB CameraFrame＋真實 YOLO GPU 推理＋畫框輸出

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

### Stage 2A 已確認的環境執行檔

```text
C:\Users\a5201\Desktop\CityEnviron-portable-SimpleFlight-v1\WindowsNoEditor\CityEnviron.exe
```

### 既有環境

```text
C:\Users\a5201\Desktop\for_student\.venv
```

Stage 2A 已完成：

```text
CityEnviron.exe
→ AirSim RPC
→ RealAirSimClient
→ MultirotorState
→ DroneState
```

Stage 2B 已完成：

```text
AirSim front_center
→ ImageType.Scene
→ 未壓縮 RGB／RGBA
→ Pillow RGB Image
→ CameraFrame
```

Stage 1 已完成：

```text
Pillow Image
→ yolo26n.pt
→ GPU device=0
→ Detection List
→ drawing.py
→ 畫框圖片
```

Stage 2C 的任務是把以上既有能力接起來，不得重寫另一套 AirSim、YOLO 或 Drawing 系統。

---

# 1. uv、套件與網路規則

所有 Python 指令必須使用：

```powershell
uv run python ...
```

缺少必要套件時允許：

```powershell
uv pip install <package-name>
```

必須遵守：

- 不得重新安裝或升級 uv。
- 不得執行 `uv venv`。
- 不得刪除或重建 `.venv`。
- 不得建立 Conda、Poetry 或其他虛擬環境。
- 套件只能安裝到既有 `.venv`。
- 安裝前先檢查 `requirements.txt` 與目前環境。
- 所有套件安裝、移除或版本調整都必須記錄於最終報告。
- 可查閱官方 AirSim、Ultralytics、PyTorch 與 NVIDIA 文件。
- 可下載官方模型權重，但本階段固定使用既有 `yolo26n.pt`。
- 不得自行改用其他模型或重新訓練模型。

目前已確認：

```text
airsim 1.8.1
PyTorch 2.7.0+cu128
CUDA available=True
GPU=NVIDIA GeForce RTX 5060 Laptop GPU
model=yolo26n.pt
device=0
```

---

# 2. Stage 2C 目標

本階段唯一主要目標：

> 從 CityEnviron 的 AirSim 無人機 `front_center` 相機取得一張真實 RGB `CameraFrame`，交給既有 `VisionPipeline` 與 `yolo26n.pt`，使用 CUDA GPU `device=0` 完成單張物件偵測，再使用既有 `yolo/drawing.py` 畫框並輸出結果圖片。

完整資料流：

```text
CityEnviron
        ↓
AirSim RPC
        ↓
RealAirSimClient
        ↓
front_center Scene RGB
        ↓
CameraFrame
        ↓
VisionPipeline
        ↓
yolo26n.pt
        ↓
CUDA GPU device=0
        ↓
統一 Detection List
        ↓
yolo/drawing.py
        ↓
outputs/stage_2c_airsim_yolo/airsim_front_center_yolo.png
```

---

## 2.1 本階段必須完成

1. 延用 Stage 2A 的環境啟動與 RPC 連線。
2. 延用 Stage 2B 的 `RealAirSimClient.get_camera_image()`。
3. 延用既有 `VisionPipeline`。
4. 延用既有 `yolo/model.py`、`yolo/inference.py` 與 `yolo/drawing.py`。
5. 固定使用 `yolo26n.pt`。
6. 固定使用 `device=0`。
7. CUDA 不可用時明確失敗，不得自動退回 CPU。
8. 從 `front_center` 擷取一張 `Scene` RGB。
9. 將該 `CameraFrame` 送入真實 YOLO。
10. YOLO 結果必須維持既有統一格式：

```python
{
    "box": [x1, y1, x2, y2],
    "label": str,
    "confidence": float,
}
```

11. 使用既有 `drawing.py` 畫框。
12. Detection 數量為 0 必須視為合法結果。
13. 輸出一張畫框後的 PNG。
14. 顯示 GPU、相機、圖片尺寸、Detection 數量、類別、信心值、輸出路徑與總耗時。
15. 保留 CityEnviron 視窗。
16. 不接管或移動無人機。

---

## 2.2 本階段明確不實作

不得提前實作：

- AirSim 連續 RGB 串流。
- 即時 YOLO GUI。
- QThread、背景執行緒或 Frame Queue。
- 跳幀推理。
- Tracking。
- Depth。
- Segmentation。
- Optical Flow。
- 多相機同步。
- 相機 Pose 控制。
- API 飛行控制。
- arm、takeoff、move、land 或 reset。
- 搖桿控制。
- 自主飛行。
- 模型訓練或微調。
- SAHI 切片推理。
- 修改 Unreal 地圖或 `settings.json`。

Stage 2D 才會進行：

```text
AirSim 即時 RGB
→ yolo26n.pt
→ GUI 連續更新
```

---

# 3. 安全限制

本階段禁止呼叫：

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

允許的主要操作：

```python
client.ping()
client.getMultirotorState(...)
client.simGetCameraInfo(...)
client.simGetImages(...)
```

不得為了讓畫面更容易偵測而移動無人機或改變相機 Pose。

---

# 4. 預計修改與新增檔案

## 4.1 修改檔案

```text
config.py
README.md
```

只有實際檢查後確實需要時才可修改：

```text
src/vision_pipeline.py
src/airsim_real.py
src/airsim_environment.py
src/__init__.py
yolo/inference.py
yolo/drawing.py
requirements.txt
```

不得任意修改或重構：

```text
src/airsim_mock.py
src/recorded_stream.py
yolo/model.py
gui/
main_stage_1_5_recorded_gui.py
main_stage_2a_airsim_connection.py
main_stage_2b_airsim_rgb_capture.py
```

## 4.2 新增檔案

```text
main_stage_2c_airsim_yolo_single_frame.py
tests/test_stage_2c_airsim_yolo_single_frame.py
tests/test_stage_2c_airsim_yolo_live.py
```

主程式名稱必須包含階段名稱：

```text
main_stage_2c_airsim_yolo_single_frame.py
```

正式輸出：

```text
outputs/stage_2c_airsim_yolo/airsim_front_center_yolo.png
```

Live Test 輸出：

```text
outputs/stage_2c_airsim_yolo/live_test_airsim_front_center_yolo.png
```

---

# Step 0：確認 Stage 0～2B 基準

## Step 0.1 確認 Python 環境

```powershell
cd C:\Users\a5201\Desktop\for_student
uv run python -c "import sys; print(sys.executable)"
```

預期：

```text
C:\Users\a5201\Desktop\for_student\.venv\Scripts\python.exe
```

## Step 0.2 確認 GPU

```powershell
uv run python -c "import torch; print('PyTorch:', torch.__version__); print('CUDA:', torch.cuda.is_available()); print('CUDA runtime:', torch.version.cuda); print('GPU:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU only')"
```

必須符合：

```text
torch.cuda.is_available() == True
torch.cuda.device_count() >= 1
```

## Step 0.3 執行全部既有離線測試

```powershell
uv run python tests\test_yolo_mock_api.py
uv run python tests\test_airsim_mock_pipeline.py
uv run python tests\test_mock_stream_display.py
uv run python tests\test_yolo_real_integration.py
uv run python tests\test_stage_1_5_recorded_stream.py
uv run python tests\test_stage_2a_airsim_connection.py
uv run python tests\test_stage_2b_airsim_rgb_capture.py
```

預期：

```text
56 passed、0 failed
```

## Step 0.4 執行既有 Live Tests

```powershell
uv run python tests\test_stage_2a_airsim_live.py
uv run python tests\test_stage_2b_airsim_rgb_live.py
```

預期：

```text
Stage 2A Live：6 passed、0 failed
Stage 2B Live：7 passed、0 failed
```

## Step 0.5 執行 Stage 2B 主程式

```powershell
uv run python main_stage_2b_airsim_rgb_capture.py
```

必須成功輸出：

```text
outputs/stage_2b_airsim_rgb/airsim_front_center_scene.png
```

任一基準測試失敗時，停止 Stage 2C，最後統一回報阻塞原因，不得繼續修改核心程式。

---

# Step 1：檢查既有整合能力

請先檢查實際程式，而不是預設需要重構。

確認：

```text
RealAirSimClient
→ 符合 AirSimCameraClient／Pipeline 所需介面

VisionPipeline
→ 可接受 RealAirSimClient
→ 可傳遞 confidence、IoU、image_size、device
→ run_once() 可取得 CameraFrame
→ 可呼叫真實 YOLO
→ 可使用 drawing.py
→ 可指定輸出路徑
```

也確認：

```text
config.py
→ Stage 2A connection config
→ Stage 2B camera config
→ Stage 1／1.5 YOLO GPU config
```

## 修改原則

- 若現有 `VisionPipeline` 已可直接支援 Stage 2C，不得修改。
- 若只缺少一個很小的通用參數或輸出欄位，只做最小擴充。
- 不得為 Stage 2C 建立第二套 Pipeline。
- 不得在主程式內直接解析 Ultralytics `Results`。
- 不得在主程式內重寫 Bounding Box 繪製。

最終報告需說明：

- 是否修改 `VisionPipeline`。
- 是否修改 `RealAirSimClient`。
- 為何需要或不需要修改。

---

# Step 2：在 config.py 新增 Stage 2C 設定

新增：

```python
@dataclass(frozen=True)
class Stage2CAirSimYoloSingleFrameConfig:
```

至少包含：

```python
model_source: str
confidence_threshold: float
iou_threshold: float
image_size: int
device: int
output_dir: Path
output_filename: str
open_output_after_inference: bool
save_raw_frame: bool
raw_output_filename: str
```

新增：

```python
STAGE_2C_AIRSIM_YOLO_SINGLE_FRAME_CONFIG
```

預設：

```python
STAGE_2C_AIRSIM_YOLO_SINGLE_FRAME_CONFIG = Stage2CAirSimYoloSingleFrameConfig(
    model_source="yolo26n.pt",
    confidence_threshold=0.25,
    iou_threshold=0.45,
    image_size=640,
    device=0,
    output_dir=PROJECT_ROOT / "outputs" / "stage_2c_airsim_yolo",
    output_filename="airsim_front_center_yolo.png",
    open_output_after_inference=False,
    save_raw_frame=False,
    raw_output_filename="airsim_front_center_raw.png",
)
```

## 設計規則

- AirSim environment、host、port、timeout、vehicle 沿用 Stage 2A config。
- camera name、Scene、compress、flip 等沿用 Stage 2B config。
- Stage 2C config 只保存 YOLO 與 Stage 2C 輸出設定。
- `model_source` 必須為 `yolo26n.pt`。
- `device` 必須為 `0`。
- `confidence_threshold` 必須介於 0～1。
- `iou_threshold` 必須介於 0～1。
- `image_size` 必須為正整數。
- 輸出檔名必須為 `.png`。
- `save_raw_frame=False` 為預設，避免重複 Stage 2B 的正式輸出。

設定驗證：

```powershell
uv run python -c "from config import STAGE_2A_AIRSIM_CONNECTION_CONFIG, STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG, STAGE_2C_AIRSIM_YOLO_SINGLE_FRAME_CONFIG; print(STAGE_2A_AIRSIM_CONNECTION_CONFIG); print(STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG); print(STAGE_2C_AIRSIM_YOLO_SINGLE_FRAME_CONFIG)"
```

---

# Step 3：建立 Stage 2C 主程式

新增：

```text
main_stage_2c_airsim_yolo_single_frame.py
```

## Step 3.1 啟動流程

```text
讀取 Stage 2A config
        ↓
讀取 Stage 2B config
        ↓
讀取 Stage 2C config
        ↓
檢查 CUDA device 0
        ↓
確認／啟動 CityEnviron
        ↓
建立 RealAirSimClient
        ↓
建立 VisionPipeline
        ↓
run_once()
        ↓
AirSim RGB CameraFrame
        ↓
yolo26n.pt GPU 推理
        ↓
Detection List
        ↓
drawing.py 畫框
        ↓
儲存 PNG
        ↓
讀回驗證
        ↓
輸出摘要
```

## Step 3.2 GPU 前置檢查

在載入 YOLO 前確認：

```python
torch.cuda.is_available()
torch.cuda.device_count() > 0
```

若不成立，拋出：

```text
Stage 2C requires CUDA GPU device 0, but CUDA is unavailable.
```

不得改用 CPU。

啟動資訊至少輸出：

```text
[STAGE] Stage 2C AirSim YOLO Single Frame
[DEVICE] requested=0
[DEVICE] CUDA available=True
[DEVICE] GPU=<name>
[DEVICE] PyTorch=<version>
[DEVICE] CUDA runtime=<version>
[MODEL] source=yolo26n.pt
```

## Step 3.3 環境與相機資訊

至少輸出：

```text
[ENV] executable=...
[ENV] already_running=True/False
[ENV] launched_by_this_process=True/False
[RPC] host=127.0.0.1
[RPC] port=41451
[CAMERA] name=front_center
[CAMERA] image_type=Scene
```

## Step 3.4 使用 VisionPipeline

必須建立既有 `VisionPipeline`，概念：

```python
pipeline = VisionPipeline(
    airsim_client=real_client,
    camera_name=stage_2b.camera_name,
    model_name=stage_2c.model_source,
    confidence_threshold=stage_2c.confidence_threshold,
    iou_threshold=stage_2c.iou_threshold,
    image_size=stage_2c.image_size,
    device=stage_2c.device,
)
```

實際參數名稱必須依現有程式確認。

不得：

- 在主程式直接呼叫 `YOLO(...)`。
- 在主程式直接呼叫 `model.predict()`。
- 在主程式直接解析 `result.boxes`。
- 在主程式重新實作畫框。

## Step 3.5 連線次數

檢查 `VisionPipeline.run_once()` 是否會自行呼叫 `connect()`。

- 若 Pipeline 會連線，主程式不要重複連線。
- 若 Pipeline 要求預先連線，主程式只連線一次。
- 不得造成重複 `confirmConnection()` 或重複 client 建立。

## Step 3.6 輸出圖片

正式輸出：

```text
C:\Users\a5201\Desktop\for_student\outputs\stage_2c_airsim_yolo\airsim_front_center_yolo.png
```

要求：

- 自動建立父資料夾。
- 使用 Pipeline／drawing.py 的既有輸出能力。
- 儲存後以 Pillow 重新讀取。
- 驗證模式為 RGB。
- 驗證尺寸與原 CameraFrame 相同。
- Detection 為 0 時仍要輸出原畫面。
- 重複執行可覆寫同一 Stage 2C 驗證輸出。

若 `save_raw_frame=True`，額外儲存：

```text
outputs/stage_2c_airsim_yolo/airsim_front_center_raw.png
```

但預設為 `False`。

## Step 3.7 Detection 摘要

至少輸出：

```text
[CAPTURE] frame_index=...
[CAPTURE] width=...
[CAPTURE] height=...
[INFERENCE] detection_count=...
[INFERENCE] elapsed_ms=...
[OUTPUT] path=...
[OUTPUT] exists=True
[OUTPUT] bytes=...
```

每個 Detection 輸出：

```text
[DETECTION 1] label=... confidence=... box=[x1, y1, x2, y2]
```

不得因 Detection 數量為 0 而宣告失敗。

## Step 3.8 結束行為

- 安全 disconnect Python client。
- 不 reset。
- 不關閉 CityEnviron。
- 不呼叫任何控制 API。
- `open_output_after_inference=False` 時不得自動開圖。
- 設為 `True` 時，Windows 可用 `os.startfile()` 開啟輸出。

執行：

```powershell
uv run python main_stage_2c_airsim_yolo_single_frame.py
```

---

# Step 4：新增離線測試

新增：

```text
tests/test_stage_2c_airsim_yolo_single_frame.py
```

沿用專案現有直接執行測試風格，不改用 pytest。

離線測試不得要求 CityEnviron 已啟動。

至少建立以下測試：

## Test 1：Stage 2C config 合法

確認：

```text
model_source=yolo26n.pt
device=0
confidence、IoU 合法
image_size > 0
輸出為 PNG
```

## Test 2：GPU 設定不可改成 CPU

確認 config 為 `device=0`，並驗證 Stage 2C GPU guard 在 CUDA 不可用時明確失敗。

此測試可 mock CUDA，不可真的修改使用者 PyTorch。

## Test 3：AirSim 相機來源與 YOLO Pipeline 能組合

使用 Fake AirSim Client 回傳已知 `CameraFrame`，交給 Pipeline。

## Test 4：統一 Detection 格式

確認每筆結果具有：

```text
box
label
confidence
```

## Test 5：零 Detection 合法

Fake infer 回傳 `[]` 時：

- Pipeline 不失敗。
- 輸出圖片成功。
- 圖片尺寸不變。

## Test 6：一筆 Detection 能正確畫框

使用已知 Detection，確認輸出像素與原圖不同，且輸出檔存在。

## Test 7：多筆 Detection

確認多筆資料均被保留並傳給 drawing。

## Test 8：輸出尺寸與模式

確認：

```text
mode=RGB
size 與 CameraFrame 相同
```

## Test 9：輸出資料夾自動建立

使用 `TemporaryDirectory`，不得污染正式 outputs。

## Test 10：Detection 座標格式驗證

確認 box 長度為 4，座標可安全轉整數。

## Test 11：VisionPipeline 使用 device=0

透過 fake infer／mock call 驗證 device 確實被傳入。

## Test 12：沒有直接 result.plot()

以程式結構或 mock 驗證 Stage 2C 繼續使用既有 `drawing.py`。

## Test 13：沒有飛行控制副作用

Fake AirSim Client 驗證未呼叫：

```text
enableApiControl
armDisarm
takeoff
move
reset
simSetVehiclePose
simSetCameraPose
```

## Test 14：Stage 2B 相機功能仍正常

擴充 Stage 2C 後，Fake `get_camera_image()` 契約仍可使用。

## Test 15：Stage 1 真實 YOLO API 未被破壞

至少確認 `load_model("yolo26n.pt")` 與統一 `infer()` 入口仍存在。

若此測試會下載或載入大型模型，可沿用現有 Stage 1 測試結果，不要重複增加不必要的下載。

---

# Step 5：新增 Live Test

新增：

```text
tests/test_stage_2c_airsim_yolo_live.py
```

這是正式 CityEnviron＋GPU＋YOLO 整合測試。

執行：

```powershell
uv run python tests\test_stage_2c_airsim_yolo_live.py
```

流程：

1. 讀取 Stage 2A、2B、2C config。
2. 驗證 CUDA `device=0`。
3. 確認／啟動 CityEnviron。
4. 建立 `RealAirSimClient`。
5. 使用既有 `VisionPipeline`。
6. 擷取一張 `front_center` Scene RGB。
7. 使用 `yolo26n.pt` 在 GPU 推理。
8. 驗證 Detection 結果為 list。
9. 有 Detection 時驗證格式。
10. 使用 drawing.py 產生結果圖。
11. 儲存：

```text
outputs/stage_2c_airsim_yolo/live_test_airsim_front_center_yolo.png
```

12. 重新讀取並驗證 RGB 與尺寸。
13. 驗證未呼叫控制 API。
14. 保留 CityEnviron 視窗。

成功摘要至少：

```text
[PASS] AirSim environment ready
[PASS] RPC connected
[PASS] front_center CameraFrame captured
[PASS] yolo26n.pt loaded
[PASS] CUDA device 0 used
[PASS] inference returned detection list
[PASS] annotated output saved
[PASS] no control command sent
[SUMMARY] passed=8 failed=0
```

重要：

- Detection 數量可以為 0。
- 0 Detection 不代表 Live Test 失敗。
- 只要模型成功推理、結果格式正確、圖片成功輸出，就算整合成功。
- 不得為了增加 Detection 而移動無人機。

---

# Step 6：更新 README.md

加入 Stage 2C：

## 功能

```text
CityEnviron front_center
→ AirSim RGB CameraFrame
→ yolo26n.pt
→ CUDA device 0
→ Detection
→ drawing.py
→ PNG
```

## 執行

```powershell
uv run python main_stage_2c_airsim_yolo_single_frame.py
```

## 離線測試

```powershell
uv run python tests\test_stage_2c_airsim_yolo_single_frame.py
```

## Live Test

```powershell
uv run python tests\test_stage_2c_airsim_yolo_live.py
```

## 輸出

```text
outputs/stage_2c_airsim_yolo/airsim_front_center_yolo.png
```

## 重要說明

- 使用真實 AirSim `front_center` Camera API。
- 使用 `yolo26n.pt`。
- 使用 CUDA GPU `device=0`。
- Detection 為 0 是合法結果。
- 本階段只處理單張畫面。
- 本階段不控制無人機。
- 本階段不提供即時 GUI。

---

# Step 7：完整回歸與驗收

## Step 7.1 全部離線測試

```powershell
uv run python tests\test_yolo_mock_api.py
uv run python tests\test_airsim_mock_pipeline.py
uv run python tests\test_mock_stream_display.py
uv run python tests\test_yolo_real_integration.py
uv run python tests\test_stage_1_5_recorded_stream.py
uv run python tests\test_stage_2a_airsim_connection.py
uv run python tests\test_stage_2b_airsim_rgb_capture.py
uv run python tests\test_stage_2c_airsim_yolo_single_frame.py
```

原有離線測試必須維持：

```text
56 passed、0 failed
```

Stage 2C 新增離線測試也必須全部通過。

## Step 7.2 Live Tests

```powershell
uv run python tests\test_stage_2a_airsim_live.py
uv run python tests\test_stage_2b_airsim_rgb_live.py
uv run python tests\test_stage_2c_airsim_yolo_live.py
```

## Step 7.3 主程式

```powershell
uv run python main_stage_2a_airsim_connection.py
uv run python main_stage_2b_airsim_rgb_capture.py
uv run python main_stage_2c_airsim_yolo_single_frame.py
```

## Step 7.4 人工圖片驗證

```powershell
Test-Path .\outputs\stage_2c_airsim_yolo\airsim_front_center_yolo.png
Get-Item .\outputs\stage_2c_airsim_yolo\airsim_front_center_yolo.png
Start-Process .\outputs\stage_2c_airsim_yolo\airsim_front_center_yolo.png
```

人工確認：

- 圖片方向正常。
- 色彩正常。
- 圖片不是損壞檔。
- 有 Detection 時框與標籤位置合理。
- 沒有 Detection 時仍顯示原始 AirSim 畫面。

---

# 8. Stage 2C 最終驗收條件

必須符合：

1. 沿用既有 uv 與 `.venv`。
2. 沿用 Stage 2A 環境啟動與 RPC。
3. 沿用 Stage 2B 的 `RealAirSimClient` 相機擷取。
4. 沿用既有 `VisionPipeline`。
5. 沿用既有 YOLO model／inference／drawing 模組。
6. 固定使用 `yolo26n.pt`。
7. 固定使用 CUDA `device=0`。
8. 不可自動退回 CPU。
9. 成功取得 `front_center` RGB `CameraFrame`。
10. 成功執行真實 YOLO 推理。
11. Detection List 格式正確。
12. 0 Detection 被視為合法。
13. 使用既有 drawing.py。
14. 成功輸出並讀回 PNG。
15. 輸出尺寸與 CameraFrame 一致。
16. 不控制無人機或相機 Pose。
17. 不修改 `settings.json`。
18. 不實作連續串流或 GUI。
19. Python 結束後保留 CityEnviron。
20. Stage 0～2B 功能未被破壞。

---

# 9. 禁止事項

不得：

- 新增另一套 YOLO loader、infer 或 drawing。
- 在主程式直接使用 `YOLO(...)` 或 `model.predict()`。
- 在主程式直接解析 Ultralytics Tensor。
- 使用 `result.plot()` 取代既有 `drawing.py`。
- 以 Stage 2B 已儲存的 PNG 代替即時 AirSim CameraFrame。
- 使用螢幕截圖代替 AirSim Camera API。
- 靜默改用 CPU。
- 改用其他 YOLO 權重。
- 自行訓練模型。
- 建立 while loop 或即時串流。
- 建立 QThread、背景執行緒或 Frame Queue。
- 實作 Tracking、Depth 或 Segmentation。
- 移動無人機或相機。
- 修改 CityEnviron 地圖或 `settings.json`。
- 重建 uv 或 `.venv`。
- 隱藏 Detection=0、輸出失敗或 GPU 錯誤。

---

# 10. 執行與回報規則

請依照 Step 0、Step 1、Step 2……順序完整執行。

**最後結果再統一回報就行。**

執行期間不需要每完成一個 Step 就停下來等待確認，也不需要逐步傳送中間報告。請持續執行到所有可完成步驟結束，再依照最終 Codex Worker Report 格式一次統一回報。

只有遇到以下情況才需要提前停止：

1. 既有回歸測試失敗。
2. CUDA GPU 無法使用。
3. CityEnviron 或 RPC 無法啟動。
4. 需要修改未授權的外部檔案。
5. 需要呼叫飛行控制或改變相機 Pose 才能繼續。
6. 發現 Stage 2C 與既有架構存在無法安全解決的衝突。

提前停止時，也只需輸出一份統一阻塞報告。

---

# 11. 最終 Codex Worker Report 格式

```text
# Stage 2C Codex Worker Report

## 1. 完成狀態
- 成功／部分成功／失敗

## 2. uv 與 GPU 環境
- sys.executable：
- 是否沿用既有 .venv：
- 是否安裝或升級 uv：
- 是否建立新環境：
- 是否安裝新套件：
- PyTorch 版本：
- CUDA available：
- CUDA runtime：
- GPU 名稱：
- device：

## 3. AirSim 環境
- environment executable：
- host：
- port：
- 環境是否由程式啟動：
- RPC 是否成功：
- vehicle_name：

## 4. 相機
- camera_name：
- image_type：
- width：
- height：
- Pillow mode：
- frame_index：

## 5. YOLO
- model：
- device：
- confidence threshold：
- IoU threshold：
- image size：
- model 是否為真實 Ultralytics YOLO：
- 是否使用既有 VisionPipeline：
- 是否使用既有 drawing.py：

## 6. 推理結果
- detection_count：
- Detection 類別與信心值：
- inference elapsed_ms：
- total elapsed_ms：
- Detection=0 時是否正常輸出：

## 7. 輸出
- output path：
- file exists：
- file size：
- read-back mode：
- read-back size：
- 人工方向與色彩驗證：
- 人工 Bounding Box 驗證：

## 8. 修改檔案
- 路徑
- 修改內容
- 修改原因

## 9. 新增檔案
- 路徑
- 功用

## 10. 測試結果
- Stage 0～2B 離線回歸：
- Stage 2C 離線測試：
- Stage 2A Live Test：
- Stage 2B Live Test：
- Stage 2C Live Test：
- main_stage_2c 執行：

## 11. 安全確認
- enableApiControl(True)：未呼叫
- armDisarm(True)：未呼叫
- 起飛／移動 API：未呼叫
- reset：未呼叫
- simSetCameraPose：未呼叫
- settings.json：未修改
- CPU fallback：未發生
- CityEnviron 視窗是否保留：

## 12. 尚未完成或阻塞問題
沒有則填「無」。

## 13. 下一階段
Stage 2D：AirSim 即時 RGB 串流＋yolo26n.pt GPU 推理＋PySide6 GUI 連續更新。
```
