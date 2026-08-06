# Stage 1.5 Codex Prompt
## 錄製飛行圖片串流＋真實 YOLO＋GPU＋GUI

---

## 0. 專案位置

Repository Root：

```text
C:\Users\a5201\Desktop\for_student
```

請先確認目前工作目錄是此專案根目錄，而且可以看到：

```text
config.py
main_yolo_gui.py
requirements.txt
src/
yolo/
gui/
tests/
assets/
outputs/
```

本專案使用既有 uv 環境：

```text
C:\Users\a5201\Desktop\for_student\.venv
```

所有 Python 指令與測試必須使用：

```powershell
uv run python ...
```

安裝缺少套件時，可使用：

```powershell
uv pip install <package-name>
```

允許查閱官方網路資料及下載必要的官方套件或模型權重，但必須遵守：

- 不得重新安裝或升級 uv。
- 不得執行 `uv venv`。
- 不得刪除或重建 `.venv`。
- 不得建立 Conda、Poetry 或其他虛擬環境。
- 所有套件必須安裝到既有 `.venv`。
- 安裝或調整套件後，必須回報指令、版本、原因及驗證結果。
- 優先使用官方 PyTorch、Ultralytics、NVIDIA 文件。
- 不得使用來路不明的套件安裝來源。

---

## 1. 本階段目標

Stage 1.5 的資料流程必須是：

```text
assets/recorded_flight/
        ↓
按照檔名順序讀取多張圖片
        ↓
RecordedFrameClient
        ↓
VisionPipeline
        ↓
yolo26n.pt
        ↓
NVIDIA GPU：device=0
        ↓
統一 Detection 格式
        ↓
既有 drawing.py 畫框
        ↓
PySide6 GUI 連續更新
```

本階段不是 AirSim 即時串流。

資料來源是使用者先前飛行時保存的連續圖片，例如：

```text
assets/recorded_flight/
├─ frame_000001.jpg
├─ frame_000002.jpg
├─ frame_000003.jpg
└─ ...
```

---

## 2. 本階段固定技術決策

### 2.1 YOLO 模型

固定使用：

```text
yolo26n.pt
```

不得自行改成：

```text
yolo26s.pt
yolo26m.pt
yolo26l.pt
yolo26x.pt
```

不得自行訓練模型。

### 2.2 GPU

本階段必須明確使用：

```python
device=0
```

代表使用第一張 NVIDIA CUDA GPU。

不得使用：

```python
device=None
device="cpu"
```

不得在 GPU 無法使用時自動退回 CPU。GPU 無法使用時，必須停止執行並清楚回報原因。

### 2.3 主程式命名

本階段新增的主程式必須命名為：

```text
main_stage_1_5_recorded_gui.py
```

後續所有新增的主程式都必須包含階段名稱，例如：

```text
main_stage_2_airsim_capture.py
main_stage_2_airsim_yolo_gui.py
main_stage_3_depth_gui.py
```

本次不得重新命名既有的：

```text
main_cli.py
main_gui.py
main_yolo_gui.py
```

### 2.4 本次資料來源

本階段只支援連續圖片資料夾，暫時不支援：

- MP4、AVI 或其他影片。
- AirSim 即時取圖。
- 網路攝影機。
- RTSP。
- 多相機。
- Depth 圖。
- 搖桿。
- 自主飛行。

---

## 3. 必須保留的既有功能

不得刪除或破壞：

```text
MockModel
MockAirSimClient
yolo/mock_inference.py
main_cli.py
main_gui.py
main_yolo_gui.py
tests/test_yolo_mock_api.py
tests/test_airsim_mock_pipeline.py
tests/test_mock_stream_display.py
tests/test_yolo_real_integration.py
```

原有 Stage 0 與 Stage 1 測試必須持續通過。

真實 YOLO 結果仍必須轉成以下統一格式：

```python
{
    "box": [x1, y1, x2, y2],
    "label": str,
    "confidence": float,
}
```

不得直接用 `result.plot()` 取代既有的 `yolo/drawing.py`。

---

## 4. 預計修改與新增的檔案

### 修改檔案

```text
config.py
src/__init__.py
README.md
```

檢查後只有在確實需要時才修改：

```text
src/vision_pipeline.py
yolo/inference.py
gui/pyside_display.py
```

不得為了方便而任意重構這三個核心檔案。

### 新增檔案

```text
src/recorded_stream.py
main_stage_1_5_recorded_gui.py
tests/test_stage_1_5_recorded_stream.py
assets/recorded_flight/README.md
```

不得新增另一套重複的 YOLO 推理或畫框系統。

---

# Step 0：確認現況與執行基準測試

## Step 0.1 確認既有 uv 環境

執行：

```powershell
uv run python -c "import sys; print(sys.executable)"
```

預期使用：

```text
C:\Users\a5201\Desktop\for_student\.venv\Scripts\python.exe
```

若不是此環境，立即停止。

## Step 0.2 執行既有測試

```powershell
uv run python tests\test_yolo_mock_api.py
uv run python tests\test_airsim_mock_pipeline.py
uv run python tests\test_mock_stream_display.py
uv run python tests\test_yolo_real_integration.py
```

預期：

```text
Mock YOLO：3 passed、0 failed
Mock AirSim Pipeline：4 passed、0 failed
Mock Stream Display：4 passed、0 failed
Real YOLO Integration：5 passed、0 failed
```

總計：

```text
16 passed、0 failed
```

任一測試失敗時，停止實作並回報，不得直接進入下一個 Step。

## Step 0.3 回報

回報：

- 使用的 `sys.executable`
- 四份測試結果
- 是否可以開始 Stage 1.5
- 尚未修改任何程式

---

# Step 1：確認 CUDA GPU 環境

## Step 1.1 執行 CUDA 檢查

```powershell
uv run python -c "import torch; print('PyTorch:', torch.__version__); print('CUDA available:', torch.cuda.is_available()); print('CUDA version:', torch.version.cuda); print('GPU count:', torch.cuda.device_count()); print('GPU:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU only')"
```

另外執行：

```powershell
nvidia-smi
```

## Step 1.2 成功條件

必須同時滿足：

```text
torch.cuda.is_available() == True
torch.cuda.device_count() >= 1
```

而且能取得 NVIDIA GPU 名稱。

## Step 1.3 PyTorch 為 CPU 版本時

先確認：

- 電腦確實存在 NVIDIA GPU。
- `nvidia-smi` 正常。
- NVIDIA Driver 正常。
- 目前 PyTorch 是否為 CPU-only build。

若硬體與驅動正常，但 PyTorch 是 CPU 版本，可以查閱官方 PyTorch 安裝文件，將 CUDA 版本的 PyTorch 安裝到既有 `.venv`。

不得重新安裝 uv、重建 `.venv`、自行猜測 CUDA 套件來源，或使用非官方 PyTorch 下載來源。

安裝完成後重新執行 CUDA 檢查。

## Step 1.4 無 NVIDIA GPU 時

立即停止，回報：

```text
Stage 1.5 要求 device=0，但目前環境沒有可用 CUDA GPU。
```

不得自動改成 CPU。

## Step 1.5 回報

回報：

- PyTorch 版本
- CUDA 版本
- GPU 名稱
- GPU 數量
- 是否安裝或調整 PyTorch
- 實際執行的安裝指令
- 為何需要調整

---

# Step 2：修改 config.py

## Step 2.1 修改既有 Stage 1 設定

找到 `YOLO_IMAGE_CONFIG`，將：

```python
device=None
```

改成：

```python
device=0
```

目的：讓既有 Stage 1 單張圖片推理也明確使用第一張 NVIDIA GPU，不再由 Ultralytics 自動選擇裝置。

不得修改：

```text
model_source="yolo26n.pt"
```

## Step 2.2 新增 Stage 1.5 設定類別

在 `config.py` 新增：

```python
@dataclass(frozen=True)
class Stage15RecordedStreamConfig:
```

至少包含：

```python
source_dir: Path
image_patterns: tuple[str, ...]
camera_name: str
fps: float
frame_limit: int | None
loop: bool
model_source: str
confidence_threshold: float
iou_threshold: float
image_size: int
device: int
save_frames: bool
output_dir: Path
output_name_prefix: str
window_name: str
```

新增設定常數：

```python
STAGE_1_5_RECORDED_STREAM_CONFIG
```

預設值：

```python
STAGE_1_5_RECORDED_STREAM_CONFIG = Stage15RecordedStreamConfig(
    source_dir=PROJECT_ROOT / "assets" / "recorded_flight",
    image_patterns=("*.jpg", "*.jpeg", "*.png"),
    camera_name="recorded_front_center",
    fps=12.0,
    frame_limit=None,
    loop=False,
    model_source="yolo26n.pt",
    confidence_threshold=0.25,
    iou_threshold=0.45,
    image_size=640,
    device=0,
    save_frames=False,
    output_dir=PROJECT_ROOT / "outputs" / "stage_1_5_recorded_stream",
    output_name_prefix="stage_1_5_frame",
    window_name="Stage 1.5 Recorded Flight YOLO",
)
```

## Step 2.3 設定規則

- `frame_limit=None`：處理資料夾內全部圖片。
- `frame_limit` 為正整數：最多處理指定張數。
- `frame_limit` 為零或負數：視為無效設定。
- `loop=False`：預設不循環。
- 若保留 `loop=True`，不得與 `frame_limit=None` 形成無法停止的無限串流。
- `device` 必須固定為 `0`。

## Step 2.4 驗證

```powershell
uv run python -c "from config import YOLO_IMAGE_CONFIG, STAGE_1_5_RECORDED_STREAM_CONFIG; print(YOLO_IMAGE_CONFIG); print(STAGE_1_5_RECORDED_STREAM_CONFIG)"
```

確認兩個設定的 `device` 都是 `0`。

## Step 2.5 回報

回報：

- 修改了 `config.py` 哪些區塊
- 新增了哪些欄位
- 為何 Stage 1 與 Stage 1.5 都指定 `device=0`
- 驗證結果

---

# Step 3：新增 src/recorded_stream.py

新增：

```text
src/recorded_stream.py
```

## Step 3.1 建立例外類別

```python
class RecordedStreamExhaustedError(RuntimeError):
    pass
```

用途：非循環模式下，圖片已全部讀完時，提供明確錯誤，而不是模糊的 `IndexError`。

## Step 3.2 建立 RecordedFrameClient

建立：

```python
class RecordedFrameClient:
```

它需要符合目前 `AirSimCameraClient` 所要求的基本操作介面：

```python
is_connected
connect()
get_drone_state()
get_camera_image()
```

可以額外提供：

```python
disconnect()
reset()
available_frame_count
image_paths
```

## Step 3.3 初始化參數

至少接受：

```python
source_dir: Path
image_patterns: tuple[str, ...]
vehicle_name: str = "RecordedFlight"
loop: bool = False
```

初始化時不得立刻讀取所有影像內容，只需保存設定。

## Step 3.4 connect()

`connect()` 必須：

1. 確認 `source_dir` 存在。
2. 確認 `source_dir` 是資料夾。
3. 依照所有 `image_patterns` 搜尋圖片。
4. 移除重複路徑。
5. 依照自然數字順序排列檔案。
6. 找不到任何圖片時拋出包含完整路徑的 `FileNotFoundError`。
7. 將內部 index 重設為 0。
8. 將 `is_connected` 設為 `True`。

## Step 3.5 自然排序

排序必須能正確處理：

```text
frame_1.jpg
frame_2.jpg
frame_10.jpg
```

正確順序：

```text
frame_1.jpg
frame_2.jpg
frame_10.jpg
```

不可使用只依字串排序而產生：

```text
frame_1.jpg
frame_10.jpg
frame_2.jpg
```

優先使用 Python 標準函式庫與 regex 實作，不要為此安裝額外套件。

## Step 3.6 get_drone_state()

錄製圖片沒有真實飛行狀態。回傳合法的 `DroneState`，例如：

```python
DroneState(
    vehicle_name="RecordedFlight",
    is_connected=True,
    position_xyz=(0.0, 0.0, 0.0),
    orientation_yaw=0.0,
)
```

這些數值只是保持現有 Pipeline 資料契約，不得聲稱是真實飛行紀錄。

## Step 3.7 get_camera_image()

每呼叫一次：

1. 取得下一張圖片路徑。
2. 使用 Pillow 讀取。
3. 轉換成 RGB。
4. 增加 `frame_index`。
5. 回傳既有 `CameraFrame`。

```python
CameraFrame(
    camera_name=camera_name,
    frame_index=...,
    image=...,
    width=...,
    height=...,
)
```

不得在此檔案執行 YOLO、畫框、開啟 GUI、儲存推理結果或使用 OpenCV 顯示視窗。

## Step 3.8 圖片結束處理

- `loop=False`：圖片結束後拋出 `RecordedStreamExhaustedError`。
- `loop=True`：回到第一張，且不得造成無限制記憶體成長。

## Step 3.9 reset()

`reset()` 將讀取位置恢復到第一張，但不重新掃描資料夾。

## Step 3.10 驗證

以臨時資料夾建立：

```text
frame_10.jpg
frame_2.jpg
frame_1.jpg
```

確認排序結果是：

```text
frame_1.jpg
frame_2.jpg
frame_10.jpg
```

回報：

- 新增哪些類別與方法
- 如何符合既有 AirSim Client 介面
- 為何圖片讀取與 YOLO 推理要分離
- 排序驗證結果

---

# Step 4：修改 src/__init__.py

公開：

```python
RecordedFrameClient
RecordedStreamExhaustedError
```

外部應能使用：

```python
from src import RecordedFrameClient
```

不得破壞既有：

```python
from src import MockAirSimClient, VisionPipeline
```

執行：

```powershell
uv run python -c "from src import RecordedFrameClient, RecordedStreamExhaustedError; print(RecordedFrameClient); print(RecordedStreamExhaustedError)"
```

完成後回報修改原因與驗證結果。

---

# Step 5：檢查 GPU 參數傳遞鏈

檢查現有：

```text
config.py
→ VisionPipeline
→ yolo.inference.infer()
→ model.predict()
```

必須確認：

```python
device=0
```

確實會傳到：

```python
model.predict(..., device=0)
```

## Step 5.1 修改限制

只有在發現現有程式沒有正確傳遞 `device` 時，才修改：

```text
src/vision_pipeline.py
yolo/inference.py
```

若現有程式已正確支援 `device: str | int | None` 並會傳給 `model.predict()`，不得進行無意義重構。

## Step 5.2 禁止 CPU fallback

不得加入 GPU 失敗後自動改用 CPU 的 fallback。GPU 推理失敗時必須保留原始錯誤並清楚回報。

## Step 5.3 回報

回報：

- 是否需要修改 `vision_pipeline.py`
- 是否需要修改 `yolo/inference.py`
- `device=0` 的實際傳遞路徑
- 為何沒有修改或為何必須修改

---

# Step 6：新增 main_stage_1_5_recorded_gui.py

新增：

```text
main_stage_1_5_recorded_gui.py
```

## Step 6.1 主程式責任

此檔案只負責：

1. 讀取 `STAGE_1_5_RECORDED_STREAM_CONFIG`。
2. 執行 CUDA GPU 前置檢查。
3. 顯示實際 GPU 名稱。
4. 建立 `RecordedFrameClient`。
5. 掃描圖片。
6. 計算本次要處理的 Frame 數量。
7. 建立 `VisionPipeline`。
8. 傳入 `yolo26n.pt` 與 `device=0`。
9. 建立串流 Generator。
10. 使用既有 `PySideDisplay` 顯示。
11. 計算總耗時及平均 FPS。
12. 正常處理使用者提前關閉 GUI。
13. 提供 `main()`。
14. 提供 `if __name__ == "__main__": main()`。

## Step 6.2 GPU 前置檢查

在建立 YOLO 前確認：

```python
torch.cuda.is_available()
torch.cuda.device_count() > 0
```

若不成立，拋出清楚的 `RuntimeError`：

```text
Stage 1.5 requires CUDA GPU device 0, but CUDA is unavailable.
```

啟動時至少輸出：

```text
[DEVICE] requested=0
[DEVICE] CUDA available=True
[DEVICE] GPU=<GPU name>
[DEVICE] PyTorch=<version>
[DEVICE] CUDA runtime=<version>
```

## Step 6.3 圖片數量

先呼叫 `client.connect()`，取得 `client.available_frame_count`。

- `frame_limit is None`：處理全部圖片。
- `frame_limit` 為正整數：`frame_count = min(frame_limit, available_frame_count)`。
- 資料夾為空時不可開啟 GUI。

## Step 6.4 Pipeline

建立 Pipeline 時傳入：

```python
model_name=config.model_source
confidence_threshold=config.confidence_threshold
iou_threshold=config.iou_threshold
image_size=config.image_size
device=config.device
```

其中必須是：

```text
model_name=yolo26n.pt
device=0
```

## Step 6.5 儲存結果

- `save_frames=False`：不儲存逐幀結果。
- `save_frames=True`：儲存在 `outputs/stage_1_5_recorded_stream/`。
- 檔名格式：`stage_1_5_frame_000001.jpg`、`stage_1_5_frame_000002.jpg`。
- 優先使用既有 `VisionPipeline.run_stream()` 的輸出參數，不可重複實作另一套儲存邏輯。

## Step 6.6 效能輸出

GUI 關閉或串流結束後輸出：

```text
[SUMMARY] available_frames=...
[SUMMARY] processed_frames=...
[SUMMARY] elapsed_seconds=...
[SUMMARY] average_fps=...
[SUMMARY] model=yolo26n.pt
[SUMMARY] device=0
```

平均 FPS：

```text
processed_frames / elapsed_seconds
```

不可將設定的播放 FPS 假裝成實際推理 FPS。

## Step 6.7 GUI 執行緒範圍

本階段先沿用現有 `PySideDisplay`。不要主動實作：

- 多執行緒 Frame Queue。
- QThread Worker。
- 非同步 YOLO。
- 跳幀推理。
- Detection Tracking。

只有在現有 GUI 完全無法消耗串流時，才能進行最小必要修改，並在修改前說明原因。

## Step 6.8 執行

```powershell
uv run python main_stage_1_5_recorded_gui.py
```

完成後回報：

- 實際 GPU
- 找到的圖片數量
- 處理的圖片數量
- 平均 FPS
- GUI 是否正常更新
- 是否有儲存輸出

---

# Step 7：新增 assets/recorded_flight/README.md

建立：

```text
assets/recorded_flight/README.md
```

內容說明：

```text
此資料夾放置 Stage 1.5 使用的先前飛行圖片。

建議檔名：
frame_000001.jpg
frame_000002.jpg
frame_000003.jpg

支援副檔名：
.jpg
.jpeg
.png

建議保持：
相同解析度
相同相機來源
依時間順序命名
```

不得自行從網路下載無關圖片填入此資料夾。若目前資料夾沒有使用者的飛行圖片，建立 README 後回報，等待使用者放入圖片。

---

# Step 8：新增 tests/test_stage_1_5_recorded_stream.py

沿用專案現有測試風格：

```text
print_pass()
print_fail()
run_case()
main()
[SUMMARY]
失敗時 raise SystemExit(1)
```

不要改用 pytest。

至少建立以下測試：

1. CUDA 可使用：`torch.cuda.is_available() == True` 且 `torch.cuda.device_count() >= 1`。
2. Stage 1.5 設定使用 GPU：`device == 0`，模型為 `yolo26n.pt`。
3. 找不到資料夾時 `connect()` 拋出 `FileNotFoundError`，且訊息包含完整路徑。
4. 空資料夾時 `connect()` 拋出 `FileNotFoundError`。
5. 自然排序正確：`frame_1.jpg`、`frame_2.jpg`、`frame_10.jpg`。
6. Frame index 正確：連續讀取三張後為 `1、2、3`。
7. RGB 與圖片尺寸正確：`image.mode == "RGB"`、寬高大於 0。
8. 非循環模式結束處理：全部讀完後拋出 `RecordedStreamExhaustedError`。
9. `reset()` 正常：重設後下一張重新從第一張開始。
10. 真實 YOLO GPU 單幀整合：`RecordedFrameClient → VisionPipeline → yolo26n.pt → device=0 → Detection List`。
11. 多張串流結果數量正確：三張圖片產生三個 `VisionPipelineResult`。
12. 啟用儲存時輸出數量正確：三張圖片產生三張結果圖。

測試必須使用 `TemporaryDirectory`，不得污染正式資料夾。

執行：

```powershell
uv run python tests\test_stage_1_5_recorded_stream.py
```

回報各項測試結果。

---

# Step 9：更新 README.md

在專案 README 加入 Stage 1.5 說明，至少包含：

## 功能

```text
先前飛行圖片資料夾
→ yolo26n.pt
→ CUDA GPU device 0
→ PySide6 GUI
```

## 圖片位置

```text
assets/recorded_flight/
```

## 啟動指令

```powershell
uv run python main_stage_1_5_recorded_gui.py
```

## GPU 檢查

```powershell
uv run python -c "import torch; print(torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU only')"
```

## 測試指令

```powershell
uv run python tests\test_stage_1_5_recorded_stream.py
```

## 限制

明確註明本階段尚未包含：

- AirSim 即時連線。
- 影片讀取。
- Depth。
- 搖桿。
- 自主飛行。

---

# Step 10：完整回歸測試

依序執行：

```powershell
uv run python tests\test_yolo_mock_api.py
uv run python tests\test_airsim_mock_pipeline.py
uv run python tests\test_mock_stream_display.py
uv run python tests\test_yolo_real_integration.py
uv run python tests\test_stage_1_5_recorded_stream.py
```

原有四份測試必須維持 `16 passed、0 failed`，新增 Stage 1.5 測試也必須全部通過。

完成後執行：

```powershell
uv run python main_yolo_gui.py
```

確認 Stage 1 單張圖片 GPU 推理仍正常。

再執行：

```powershell
uv run python main_stage_1_5_recorded_gui.py
```

確認 Stage 1.5 串流正常。

---

# Step 11：最終驗收條件

Stage 1.5 完成必須符合：

1. 沿用既有 uv 與 `.venv`。
2. 沒有安裝或重建 uv。
3. 固定使用 `yolo26n.pt`。
4. 固定使用 `device=0`。
5. CUDA 不可用時明確失敗。
6. 不可自動回退 CPU。
7. 可以掃描連續圖片資料夾。
8. 圖片依自然數字順序排列。
9. 每張圖片轉成 `CameraFrame`。
10. `VisionPipeline` 可逐張推理。
11. GUI 可以連續更新。
12. 可以取得實際平均 FPS。
13. 可選擇是否儲存每一幀。
14. Stage 0 與 Stage 1 功能未被破壞。
15. 尚未導入真實 AirSim。
16. 尚未加入影片來源。
17. 尚未加入 Depth。
18. 尚未加入搖桿或自主飛行。

---

# 12. 禁止事項

不得：

- 改用其他 YOLO 模型。
- 自行訓練模型。
- 自動退回 CPU。
- 刪除 Mock 功能。
- 刪除 Stage 1 單張圖片功能。
- 將逐張圖片程式寫進 `config.py`。
- 將 YOLO 推理寫進 `RecordedFrameClient`。
- 將圖片讀取寫進 GUI。
- 直接使用 Ultralytics `result.plot()`。
- 實作真實 AirSim。
- 實作 Depth。
- 實作自主飛行。
- 實作 React 或網頁 GUI。
- 建立新的 Python 虛擬環境。
- 安裝新的 uv。
- 無理由重構既有核心模組。
- 隱藏測試失敗。
- 使用 Mock 結果假裝 GPU 真實推理成功。

---

# 13. 每個 Step 的回報規則

每完成一個 Step，先回報：

```text
## Step X 完成報告

### 修改或新增檔案
- 路徑
- 修改內容

### 修改原因
- 為何需要修改
- 與前一階段的差異

### 執行指令
- 實際執行的命令

### 測試結果
- Passed
- Failed

### 問題或風險
- 沒有則填「無」
```

每個 Step 完成後才可進入下一個 Step。

---

# 14. 最終 Codex Worker Report 格式

```text
# Stage 1.5 Codex Worker Report

## 1. 完成狀態
- 成功／部分成功／失敗

## 2. uv 環境
- sys.executable：
- 是否沿用既有 .venv：
- 是否安裝或升級 uv：
- 是否建立新環境：

## 3. GPU 環境
- PyTorch 版本：
- CUDA available：
- CUDA runtime：
- GPU 名稱：
- device：
- 是否調整 PyTorch：
- 安裝指令：

## 4. 修改檔案
- 檔案路徑
- 修改內容
- 修改原因

## 5. 新增檔案
- 檔案路徑
- 功用

## 6. 各 Step 執行結果
- Step 0：
- Step 1：
- Step 2：
- Step 3：
- Step 4：
- Step 5：
- Step 6：
- Step 7：
- Step 8：
- Step 9：
- Step 10：
- Step 11：

## 7. 測試結果
- Mock YOLO：
- Mock AirSim Pipeline：
- Mock Stream Display：
- Real YOLO Integration：
- Stage 1.5 Recorded Stream：

## 8. Stage 1.5 執行結果
- 模型：
- 裝置：
- 圖片資料夾：
- 可用圖片數量：
- 實際處理數量：
- Detection 總數：
- 平均 FPS：
- 輸出資料夾：

## 9. GUI 驗證
- 是否正常開啟：
- 是否連續更新：
- 是否能正常關閉：
- 是否發生凍結：

## 10. 尚未完成或阻塞問題
沒有則填「無」。

## 11. 本階段未實作
- 真實 AirSim
- 影片讀取
- Depth
- 搖桿控制
- 自主飛行
```

---

## 核心改動摘要

```text
Stage 1：單張圖片
MockAirSimClient → 真實 YOLO → GUI

Stage 1.5：連續圖片
RecordedFrameClient → 真實 YOLO → GPU → GUI
```

`config.py` 只記錄資料夾、FPS、模型和 GPU 等設定；真正負責逐張抓取圖片的是：

```text
src/recorded_stream.py
```

主程式則使用帶階段名稱的：

```text
main_stage_1_5_recorded_gui.py
```
