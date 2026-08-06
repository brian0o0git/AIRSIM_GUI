# Stage 2B Codex Prompt
## 從 CityEnviron AirSim 前置相機擷取一張 RGB Scene 圖片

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

Stage 2A 已完成：

```text
CityEnviron.exe
→ AirSim RPC 127.0.0.1:41451
→ airsim.MultirotorClient
→ getMultirotorState()
→ DroneState
```

Stage 2B 必須延伸既有 Stage 2A，不得重寫另一套 AirSim 連線系統。

---

## 1. uv 與套件規則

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
- 所有安裝、移除或版本調整都必須回報指令、版本、原因與驗證結果。
- 優先使用 Microsoft AirSim 官方文件與 AirSim 1.8.1 API。
- 不得使用來源不明的套件或 wheel。

目前已確認：

```text
airsim 1.8.1
PyTorch CUDA 可用
NVIDIA GeForce RTX 5060 Laptop GPU
```

Stage 2B 不執行 YOLO，因此不得為本階段額外調整 PyTorch 或 CUDA。

---

# 2. Stage 2B 目標

本階段唯一主要目標：

> 從已連線的 CityEnviron AirSim 無人機 `front_center` 相機取得一張未壓縮 RGB Scene 影像，轉成專案既有 `CameraFrame`，儲存為圖片，並完成離線與真實環境測試。

資料流程：

```text
CityEnviron
        ↓
AirSim RPC
        ↓
RealAirSimClient
        ↓
front_center camera
        ↓
ImageType.Scene
        ↓
simGetImages()
        ↓
未壓縮 uint8 RGB bytes
        ↓
NumPy H × W × C
        ↓
垂直方向修正
        ↓
Pillow RGB Image
        ↓
CameraFrame
        ↓
outputs/stage_2b_airsim_rgb/airsim_front_center_scene.png
```

AirSim 官方多旋翼相機名稱包含：

```text
front_center
front_right
front_left
bottom_center
back_center
```

其中 `"0"` 是 `front_center` 的舊版相容別名。

本階段預設必須使用：

```text
front_center
```

不得在失敗時靜默改用其他相機；錯誤訊息可以提示使用者將設定改成 `"0"` 進行相容性診斷。

## 2.1 本階段必須完成

1. 延用 Stage 2A 的環境搜尋、啟動與 RPC 連線。
2. 延用既有 `RealAirSimClient`。
3. 將 `RealAirSimClient.get_camera_image()` 從 Stage 2A 的 `NotImplementedError` 改成真正擷取 RGB Scene 圖片。
4. 使用：

```python
airsim.ImageRequest(
    camera_name,
    airsim.ImageType.Scene,
    pixels_as_float=False,
    compress=False,
)
```

5. 使用 `simGetImages()` 取得一筆 `ImageResponse`。
6. 驗證回應數量、寬、高與影像 bytes。
7. 支援每像素 3 通道 RGB。
8. 為相容性可接受每像素 4 通道資料；若為 RGBA，只移除 Alpha，保留 RGB。
9. 修正 AirSim 未壓縮影像可能上下顛倒的問題。
10. 建立 Pillow `RGB` 圖片。
11. 回傳既有 `CameraFrame`。
12. 儲存單張 PNG。
13. 顯示相機名稱、解析度、資料長度、輸出路徑與擷取耗時。
14. 不控制無人機。
15. 不執行 YOLO。
16. 不建立即時串流。

## 2.2 本階段明確不實作

不得提前實作：

- YOLO 對 AirSim 圖片推理。
- AirSim 即時連續取圖。
- GUI 即時串流。
- Frame Queue。
- QThread／背景執行緒。
- Depth。
- Segmentation。
- Optical Flow。
- 多相機同步。
- 相機 Pose 控制。
- API 飛行控制。
- arm、takeoff、move、land 或 reset。
- 搖桿控制。
- 自主飛行。
- 修改 Unreal 地圖。
- 調整 AirSim 相機解析度或 FOV。

Stage 2C 才會進行：

```text
AirSim 單張 RGB → 真實 YOLO → drawing.py → 輸出結果
```

Stage 2D 才會進行即時 RGB＋YOLO＋GUI 串流。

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

允許的主要讀取操作：

```python
client.ping()
client.getMultirotorState(...)
client.simGetCameraInfo(...)
client.simGetImages(...)
```

不得為了取得圖片而接管或移動無人機。

---

# 4. 預計修改與新增檔案

## 4.1 修改檔案

```text
config.py
src/airsim_real.py
README.md
```

檢查後只有確實需要時才修改：

```text
src/airsim_environment.py
src/airsim_interface.py
src/__init__.py
requirements.txt
```

不得修改或破壞：

```text
src/airsim_mock.py
src/recorded_stream.py
src/vision_pipeline.py
yolo/
gui/
main_stage_1_5_recorded_gui.py
main_stage_2a_airsim_connection.py
```

## 4.2 新增檔案

```text
main_stage_2b_airsim_rgb_capture.py
tests/test_stage_2b_airsim_rgb_capture.py
tests/test_stage_2b_airsim_rgb_live.py
```

本階段主程式必須包含階段名稱：

```text
main_stage_2b_airsim_rgb_capture.py
```

輸出資料夾由程式自動建立：

```text
outputs/stage_2b_airsim_rgb/
```

---

# Step 0：確認 Stage 2A 基準

## Step 0.1 確認工作目錄與 Python

```powershell
cd C:\Users\a5201\Desktop\for_student
uv run python -c "import sys; print(sys.executable)"
```

預期：

```text
C:\Users\a5201\Desktop\for_student\.venv\Scripts\python.exe
```

## Step 0.2 確認 AirSim 版本

```powershell
uv run python -c "import airsim; print('airsim import success'); print(getattr(airsim, '__version__', 'version attribute unavailable'))"
```

預期套件版本為 `1.8.1`，或至少現有 Stage 2A 連線測試可通過。

## Step 0.3 執行既有離線測試

```powershell
uv run python tests\test_yolo_mock_api.py
uv run python tests\test_airsim_mock_pipeline.py
uv run python tests\test_mock_stream_display.py
uv run python tests\test_yolo_real_integration.py
uv run python tests\test_stage_1_5_recorded_stream.py
uv run python tests\test_stage_2a_airsim_connection.py
```

預期：

```text
40 passed、0 failed
```

## Step 0.4 執行 Stage 2A Live Test

```powershell
uv run python tests\test_stage_2a_airsim_live.py
```

預期：

```text
6 passed、0 failed
```

## Step 0.5 確認主程式

```powershell
uv run python main_stage_2a_airsim_connection.py
```

必須成功連線並讀取 `MultirotorState`。

任一基準測試失敗時停止，不得直接進入 Stage 2B 修改。

---

# Step 1：檢查現有相機與設定

## Step 1.1 讀取現有設定

檢查：

```text
C:\Users\a5201\Desktop\CityEnviron-portable-SimpleFlight-v1\WindowsNoEditor\settings.json
```

只讀取，不要修改。

確認是否有：

```text
CameraDefaults
Vehicles
Cameras
CaptureSettings
```

即使沒有這些欄位，也不代表無法擷取；AirSim 有預設前置相機。

## Step 1.2 診斷 front_center 相機

使用一次性診斷指令或短暫測試程式：

```python
client.simGetCameraInfo(
    "front_center",
    vehicle_name=config.vehicle_name,
)
```

記錄：

- camera name
- FOV
- pose
- 是否成功

也可以測試相容別名 `"0"`，但正式設定仍維持 `front_center`。

不得修改 camera pose。

## Step 1.3 不修改 settings.json

Stage 2A 已能成功連線，本階段優先使用現有相機設定。

只有在官方 API 明確回報相機設定無效，而且原因已被證明時，才可提出修改建議；本 Prompt 不授權直接改寫 `settings.json`。

完成後回報：

- `front_center` 是否可查詢。
- `"0"` 是否可查詢。
- FOV 與 Pose。
- `settings.json` 是否包含相機自訂設定。
- 是否需要停止請使用者確認。

---

# Step 2：在 config.py 新增 Stage 2B 設定

新增：

```python
@dataclass(frozen=True)
class Stage2BAirSimRgbCaptureConfig:
```

至少包含：

```python
camera_name: str
image_type_name: str
pixels_as_float: bool
compress: bool
external_camera: bool
output_dir: Path
output_filename: str
open_output_after_capture: bool
```

新增：

```python
STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG
```

預設：

```python
STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG = Stage2BAirSimRgbCaptureConfig(
    camera_name="front_center",
    image_type_name="Scene",
    pixels_as_float=False,
    compress=False,
    external_camera=False,
    output_dir=PROJECT_ROOT / "outputs" / "stage_2b_airsim_rgb",
    output_filename="airsim_front_center_scene.png",
    open_output_after_capture=False,
)
```

設計規則：

- Stage 2B 的連線、外部環境與 vehicle 設定沿用：

```python
STAGE_2A_AIRSIM_CONNECTION_CONFIG
```

- 不得在 Stage 2B 重複保存 environment path、host、port、timeout。
- `camera_name` 不可為空。
- `image_type_name` 本階段只允許 `"Scene"`。
- `pixels_as_float` 必須是 `False`。
- `compress` 必須是 `False`。
- `external_camera` 必須是 `False`。
- `output_filename` 必須是 `.png`。
- `open_output_after_capture=False` 為預設，避免測試自動開啟圖片程式。

執行設定驗證：

```powershell
uv run python -c "from config import STAGE_2A_AIRSIM_CONNECTION_CONFIG, STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG; print(STAGE_2A_AIRSIM_CONNECTION_CONFIG); print(STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG)"
```

---

# Step 3：修改 src/airsim_real.py

## Step 3.1 保留 Stage 2A 功能

不得破壞：

```python
connect()
disconnect()
get_drone_state()
is_connected
```

Stage 2A 的所有測試必須持續通過。

## Step 3.2 新增 frame index

在 `RealAirSimClient` 內部加入：

```python
self._frame_index = 0
```

成功取得圖片後才增加。

連線失敗、空回應或解碼失敗時不得增加。

## Step 3.3 實作 get_camera_image()

函式介面保持符合既有資料契約：

```python
def get_camera_image(self, camera_name: str) -> CameraFrame:
```

必要流程：

1. 尚未連線時拋出清楚例外。
2. 驗證 camera name。
3. 建立一個 Scene Request：

```python
airsim.ImageRequest(
    camera_name,
    airsim.ImageType.Scene,
    False,
    False,
)
```

4. 呼叫：

```python
responses = self._client.simGetImages(
    [request],
    vehicle_name=self.vehicle_name,
    external=False,
)
```

5. 驗證 `responses` 至少包含一筆。
6. 取得第一筆 response。
7. 驗證：

```text
response.width > 0
response.height > 0
response.pixels_as_float == False
image_data_uint8 非空
```

8. 將 `image_data_uint8` 轉成：

```python
np.frombuffer(..., dtype=np.uint8)
```

不得使用已棄用的 `np.fromstring()` binary 模式。

9. 依資料長度判斷通道：

```text
width × height × 3 → RGB
width × height × 4 → RGBA，移除 Alpha
其他長度 → 明確失敗
```

10. reshape 成：

```text
height × width × channels
```

11. 依 AirSim 未壓縮影像格式執行垂直翻轉：

```python
np.flipud(...)
```

12. 轉為 contiguous array：

```python
np.ascontiguousarray(...)
```

13. 建立 Pillow：

```python
Image.fromarray(rgb_array, mode="RGB")
```

14. 成功後增加 frame index。
15. 回傳：

```python
CameraFrame(
    camera_name=camera_name,
    frame_index=self._frame_index,
    image=image,
    width=response.width,
    height=response.height,
)
```

## Step 3.4 建立清楚例外

新增或沿用專用例外，例如：

```python
class AirSimImageCaptureError(RuntimeError):
    pass
```

錯誤訊息至少區分：

- 尚未連線。
- camera name 空白。
- response list 為空。
- width／height 無效。
- image data 為空。
- 通道數或資料長度不符合。
- Pillow 轉換失敗。
- RPC image call 失敗。

錯誤訊息需包含：

```text
camera_name
vehicle_name
expected width/height（可取得時）
received byte count
```

## Step 3.5 可選擇新增 get_camera_info()

可新增：

```python
def get_camera_info(self, camera_name: str):
```

只包裝：

```python
simGetCameraInfo(...)
```

不得暴露控制型功能。

---

# Step 4：檢查／最小擴充 src/airsim_environment.py

Stage 2B 主程式必須沿用 Stage 2A 的外部環境啟動能力。

先檢查現有檔案是否已有：

- RPC port 檢查。
- AirSim 已執行判斷。
- 未執行時啟動 executable。
- process handle 與 launched-by-this-process 狀態。

若 Stage 2A 的這些流程只寫在 `main_stage_2a_airsim_connection.py`，可以將**共用且與畫面無關的最小邏輯**移到：

```text
src/airsim_environment.py
```

例如：

```python
@dataclass(frozen=True)
class AirSimEnvironmentSession:
    already_running: bool
    launched_by_this_process: bool
    process: subprocess.Popen | None
```

以及：

```python
def ensure_airsim_environment_running(...) -> AirSimEnvironmentSession:
```

修改規則：

- Stage 2A 主程式也改用共用 helper。
- Stage 2A 行為與輸出不可改變。
- 不得複製兩套近乎相同的啟動邏輯。
- 不得終止原先已存在的 CityEnviron。
- `close_environment_on_exit=False` 時保留視窗。
- 本 Step 不得處理圖片。

若現有 helper 已足夠，不得為了形式重構。

---

# Step 5：新增 main_stage_2b_airsim_rgb_capture.py

新增：

```text
main_stage_2b_airsim_rgb_capture.py
```

## Step 5.1 執行流程

```text
讀取 Stage 2A connection config
        ↓
讀取 Stage 2B RGB config
        ↓
確認／啟動 CityEnviron
        ↓
RealAirSimClient.connect()
        ↓
讀取 DroneState
        ↓
讀取 front_center CameraInfo
        ↓
get_camera_image("front_center")
        ↓
建立 outputs/stage_2b_airsim_rgb/
        ↓
儲存 PNG
        ↓
讀回 PNG 驗證
        ↓
輸出摘要
        ↓
保留 CityEnviron 視窗
```

## Step 5.2 啟動輸出

至少輸出：

```text
[STAGE] Stage 2B AirSim RGB Capture
[ENV] executable=...
[ENV] already_running=True/False
[ENV] launched_by_this_process=True/False
[RPC] host=127.0.0.1
[RPC] port=41451
[CAMERA] requested=front_center
[CAMERA] image_type=Scene
[CAMERA] compress=False
[CAMERA] pixels_as_float=False
```

## Step 5.3 擷取摘要

成功後輸出：

```text
[CAPTURE] success=True
[CAPTURE] camera=front_center
[CAPTURE] frame_index=1
[CAPTURE] width=...
[CAPTURE] height=...
[CAPTURE] mode=RGB
[CAPTURE] elapsed_ms=...
[OUTPUT] path=...
[OUTPUT] exists=True
[OUTPUT] bytes=...
```

## Step 5.4 儲存規則

輸出：

```text
C:\Users\a5201\Desktop\for_student\outputs\stage_2b_airsim_rgb\airsim_front_center_scene.png
```

要求：

- 先建立父資料夾。
- 使用 Pillow `save()`。
- 儲存後重新以 Pillow 開啟。
- 驗證 mode 為 RGB 或可轉 RGB。
- 驗證尺寸與 `CameraFrame` 相同。
- 不覆寫輸入或外部環境檔案。
- 重複執行可以覆寫同一個 Stage 2B 驗證輸出。

## Step 5.5 開啟圖片

設定：

```python
open_output_after_capture=False
```

時不得自動開啟。

若使用者將設定改為 `True`，Windows 可使用：

```python
os.startfile(output_path)
```

但測試中必須保持 `False`。

## Step 5.6 結束行為

- 呼叫 Python client 的安全 disconnect。
- 不 reset。
- 不關閉 CityEnviron。
- 不呼叫任何控制 API。

執行：

```powershell
uv run python main_stage_2b_airsim_rgb_capture.py
```

---

# Step 6：新增離線測試 tests/test_stage_2b_airsim_rgb_capture.py

沿用專案現有直接執行測試格式，不改用 pytest。

離線測試不可要求 CityEnviron 已啟動。

至少建立：

1. Stage 2B config 合法。
2. 未連線禁止擷取。
3. 空 camera name 失敗。
4. `ImageRequest` 參數正確。
5. RGB 三通道轉換正確。
6. RGBA 四通道相容且移除 Alpha。
7. 空 response list 明確失敗。
8. width 或 height 為 0 時失敗。
9. 空 `image_data_uint8` 時失敗。
10. 資料長度不符合 3／4 通道時失敗。
11. 失敗時 frame index 不增加。
12. 連續兩次成功時 frame index 為 1、2。
13. 回傳 `CameraFrame` 契約正確。
14. 沒有控制 API 副作用。
15. Stage 2A `get_drone_state()` 仍正常。

測試必須使用 fake AirSim module／client，不能連接真實 RPC。

---

# Step 7：新增 Live Test tests/test_stage_2b_airsim_rgb_live.py

執行：

```powershell
uv run python tests\test_stage_2b_airsim_rgb_live.py
```

流程：

1. 讀取 Stage 2A 與 Stage 2B config。
2. 確認／啟動 CityEnviron。
3. 連線 RPC。
4. 讀取一次 DroneState。
5. 查詢 `front_center` CameraInfo。
6. 擷取一張 Scene RGB。
7. 驗證：

```text
frame.width > 0
frame.height > 0
frame.image.mode == RGB
frame.image.size == (width, height)
frame_index == 1
```

8. 儲存到：

```text
outputs/stage_2b_airsim_rgb/live_test_front_center_scene.png
```

9. 重新讀回並驗證尺寸。
10. 驗證未呼叫控制 API。
11. 保留 AirSim 視窗。

成功摘要至少：

```text
[PASS] AirSim environment ready
[PASS] RPC connected
[PASS] front_center camera info available
[PASS] Scene response received
[PASS] RGB CameraFrame created
[PASS] output PNG saved
[PASS] no control command sent
[SUMMARY] passed=7 failed=0
```

若擷取到全黑或單一顏色圖片：

- 測試不應只因顏色單一就直接宣告 API 失敗。
- 必須回報像素最小值、最大值與平均值供診斷。
- width、height、bytes 或解碼不合法時才判定失敗。

---

# Step 8：更新 README.md

加入 Stage 2B：

## 功能

```text
CityEnviron front_center
→ AirSim ImageType.Scene
→ uncompressed RGB
→ CameraFrame
→ PNG
```

## 執行

```powershell
uv run python main_stage_2b_airsim_rgb_capture.py
```

## 離線測試

```powershell
uv run python tests\test_stage_2b_airsim_rgb_capture.py
```

## Live Test

```powershell
uv run python tests\test_stage_2b_airsim_rgb_live.py
```

## 輸出位置

```text
outputs/stage_2b_airsim_rgb/airsim_front_center_scene.png
```

## 重要說明

- 擷取的是無人機 `front_center` 相機，不是 Unreal 視窗中的第三人稱追蹤畫面。
- 本階段不執行 YOLO。
- 本階段不持續串流。
- 本階段不控制無人機。
- 無人機所在位置與朝向會影響擷取圖片內容。

---

# Step 9：完整測試

## Step 9.1 所有離線測試

```powershell
uv run python tests\test_yolo_mock_api.py
uv run python tests\test_airsim_mock_pipeline.py
uv run python tests\test_mock_stream_display.py
uv run python tests\test_yolo_real_integration.py
uv run python tests\test_stage_1_5_recorded_stream.py
uv run python tests\test_stage_2a_airsim_connection.py
uv run python tests\test_stage_2b_airsim_rgb_capture.py
```

原有離線測試必須維持：

```text
40 passed、0 failed
```

Stage 2B 新增離線測試也必須全部通過。

## Step 9.2 真實環境測試

```powershell
uv run python tests\test_stage_2a_airsim_live.py
uv run python tests\test_stage_2b_airsim_rgb_live.py
```

## Step 9.3 主程式

```powershell
uv run python main_stage_2a_airsim_connection.py
uv run python main_stage_2b_airsim_rgb_capture.py
```

## Step 9.4 手動驗證圖片

```powershell
Test-Path .\outputs\stage_2b_airsim_rgb\airsim_front_center_scene.png
Get-Item .\outputs\stage_2b_airsim_rgb\airsim_front_center_scene.png
Start-Process .\outputs\stage_2b_airsim_rgb\airsim_front_center_scene.png
```

人工確認：

- 圖片方向正常。
- 色彩正常。
- 不是損壞檔案。
- 畫面來自無人機前置相機。
- 與 CityEnviron 當下無人機位置合理對應。

---

# Step 10：Stage 2B 最終驗收

必須符合：

1. 沿用既有 uv 與 `.venv`。
2. 沿用 Stage 2A 的 CityEnviron 路徑與 RPC。
3. 不重寫 AirSim 連線架構。
4. `front_center` CameraInfo 可查詢。
5. `simGetImages()` 成功取得 Scene。
6. 使用未壓縮 uint8 資料。
7. 3 通道與 4 通道回應均有安全處理。
8. 上下方向修正正確。
9. 轉成 Pillow RGB。
10. 轉成既有 CameraFrame。
11. 成功儲存 PNG。
12. 儲存後可重新讀取。
13. 不執行 YOLO。
14. 不進行連續串流。
15. 不控制無人機或相機 pose。
16. 不修改 settings.json。
17. Python 結束時保留 CityEnviron 視窗。
18. Stage 0～2A 功能未被破壞。
19. 離線測試與 Live Test 全部通過。
20. 錯誤訊息能區分相機、RPC、空回應、尺寸與 bytes 問題。

---

# 11. 禁止事項

不得：

- 使用螢幕截圖代替 AirSim Camera API。
- 擷取 Unreal 第三人稱視窗當成無人機前置相機。
- 靜默改用 `"0"`、其他相機或 external camera。
- 直接執行 YOLO。
- 建立即時 while loop。
- 建立背景執行緒或 Frame Queue。
- 實作 Depth。
- 改變相機 pose。
- 接管、arm、起飛或移動無人機。
- 修改 CityEnviron 地圖。
- 修改 settings.json。
- 刪除 Stage 2A 的安全限制。
- 重建 uv 或 `.venv`。
- 隱藏空圖、尺寸錯誤或解碼失敗。

---

# 12. 每個 Step 回報格式

```text
## Step X 完成報告

### 檢查結果
- 實際發現內容

### 修改或新增檔案
- 路徑
- 修改內容

### 修改原因
- 為何需要修改
- 如何延伸 Stage 2A

### 執行指令
- 實際執行命令

### 測試結果
- Passed
- Failed

### 圖片資訊
- camera_name：
- width：
- height：
- mode：
- byte count：
- output path：

### 安全確認
- enableApiControl：未呼叫
- arm／takeoff／move：未呼叫
- reset：未呼叫
- camera pose：未修改
- YOLO：未執行

### 問題或風險
- 沒有則填「無」
```

每完成一個 Step 必須先回報並等待使用者確認，不得自行跳到下一個 Step。

---

# 13. 最終 Codex Worker Report

```text
# Stage 2B Codex Worker Report

## 1. 完成狀態
- 成功／部分成功／失敗

## 2. uv 環境
- sys.executable：
- 是否沿用既有 .venv：
- 是否安裝或升級 uv：
- 是否建立新環境：
- 是否安裝新套件：

## 3. AirSim 環境
- environment executable：
- host：
- port：
- 環境是否由程式啟動：
- RPC 是否成功：
- vehicle_name：

## 4. 相機
- requested camera：
- resolved camera：
- image type：
- pixels_as_float：
- compress：
- external：
- FOV：
- pose：

## 5. RGB 擷取結果
- frame_index：
- width：
- height：
- input channel count：
- Pillow mode：
- image byte count：
- capture elapsed_ms：
- pixel min：
- pixel max：
- pixel mean：

## 6. 輸出
- output path：
- file exists：
- file size：
- read-back mode：
- read-back size：
- 人工方向驗證：

## 7. 修改檔案
- 路徑
- 修改內容
- 修改原因

## 8. 新增檔案
- 路徑
- 功用

## 9. 測試
- Stage 0～2A 離線回歸：
- Stage 2B 離線測試：
- Stage 2A Live Test：
- Stage 2B Live Test：
- main_stage_2b 執行：

## 10. 安全確認
- enableApiControl(True)：未呼叫
- armDisarm(True)：未呼叫
- 起飛／移動 API：未呼叫
- reset：未呼叫
- simSetCameraPose：未呼叫
- YOLO：未執行
- CityEnviron 視窗是否保留：

## 11. 尚未完成或阻塞問題
沒有則填「無」。

## 12. 下一階段
Stage 2C：將 AirSim 單張 RGB CameraFrame 送入既有 yolo26n.pt，完成真實 YOLO 推理與畫框輸出。
```

---

# 14. 官方參考資料

僅使用官方來源確認 API：

- AirSim Image APIs  
  https://microsoft.github.io/AirSim/image_apis/
- AirSim Core APIs  
  https://microsoft.github.io/AirSim/apis/
- AirSim Python API 1.8.1  
  https://microsoft.github.io/AirSim/api_docs/html/
- AirSim Settings  
  https://microsoft.github.io/AirSim/settings/

官方文件指出：

- Multirotor 可使用 `front_center` 等相機名稱。
- `"0"` 是 `front_center` 的相容別名。
- `simGetImages()` 可要求未壓縮 Scene RGB。
- 未壓縮影像可轉為 NumPy 陣列，並可能需要垂直翻轉。
