# Codex Stage 01 實作 Prompt：真實 YOLO＋Sample 圖片＋GUI

## 0. 執行身分與工作位置

你是本專案的 Codex 實作者。本次只能完成 **Stage 01：真實 YOLO＋Sample 圖片＋GUI 顯示**。

開始前，必須確認目前工作目錄為專案根目錄，也就是能直接看到：

```text
config.py
main_cli.py
main_gui.py
requirements.txt
assets/
src/
yolo/
gui/
tests/
prompts/
```

預期使用者本機路徑為：

```text
C:\Users\a5201\OneDrive\Desktop\for_student
```

若專案被移動，以目前包含 `config.py` 的資料夾作為 Repository Root，不可把絕對路徑寫死在程式中。

---

# 一、uv 環境強制規則

本專案已經在既有的 uv 環境中進行。你必須沿用專案內現有環境。

## 必須遵守

- 使用既有 `.venv` 與既有 uv。
- 所有 Python 執行、匯入檢查及測試均使用：

```powershell
uv run python ...
```

- 修改程式前先執行：

```powershell
uv run python --version
uv run python -c "import sys; print(sys.executable)"
uv run python -c "import ultralytics, PIL, PySide6; print('Stage 01 dependencies available')"
```

## 嚴格禁止

不可執行或等效執行下列行為：

```text
安裝 uv
升級 uv
pip install uv
python -m pip install uv
winget install uv
重新執行 uv venv
刪除或重建 .venv
建立其他 venv、conda 或 poetry 環境
改用系統 Python 繞過既有 uv 環境
```

若既有環境缺少 `ultralytics`、`Pillow`、`PySide6` 或其他必要套件：

1. 立即停止實作。
2. 回報缺少的套件與原始錯誤。
3. 不得自行安裝、升級或重建環境。
4. 等待使用者明確授權後再處理相依套件。

---

# 二、本次任務目標

本次資料流必須是：

```text
assets/sample_drone_view.jpg
        ↓
MockAirSimClient 只負責提供 Sample 圖片
        ↓
VisionPipeline
        ↓
真實 Ultralytics YOLO26n
        ↓
統一 Detection 格式
        ↓
既有 yolo/drawing.py 畫框
        ↓
PySideDisplay 顯示單張結果
```

預設真實模型來源：

```text
yolo26n.pt
```

真實 YOLO 的每筆偵測結果必須轉成專案統一格式：

```python
{
    "box": [x1, y1, x2, y2],
    "label": "person",
    "confidence": 0.91,
}
```

本階段完成後，應能執行：

```powershell
uv run python main_yolo_gui.py
```

並得到：

- 真實 YOLO 推理結果。
- PySide6 GUI 顯示結果圖片。
- `outputs/real_yolo_result.jpg` 輸出檔案。
- 原有 Stage 00 Mock 測試仍全部通過。

---

# 三、本次允許與禁止的範圍

## 本次允許

- 真實 YOLO 模型載入。
- 單張 Sample 圖片推理。
- 將 Ultralytics Results 轉為統一 Detection 格式。
- 使用既有 `drawing.py` 畫框。
- 使用既有 `PySideDisplay` 顯示結果。
- 新增第一階段專用入口與整合測試。

## 本次禁止

- 真實 AirSim 連線。
- Unreal Engine 控制。
- Depth 深度圖。
- 搖桿或鍵盤飛行控制。
- 自主飛行。
- 模型訓練或微調。
- 物件追蹤。
- React、Web GUI 或更換 GUI 框架。
- 刪除 Mock 功能。
- 使用 `result.plot()` 取代現有 `drawing.py`。
- 在 `main_yolo_gui.py` 內直接實作模型解析或畫框邏輯。

---

# 四、必須保留的既有內容

不得刪除或破壞：

```text
MockModel
MockAirSimClient
yolo/mock_inference.py
main_cli.py
main_gui.py
tests/test_yolo_mock_api.py
tests/test_airsim_mock_pipeline.py
tests/test_mock_stream_display.py
```

原本下列呼叫必須繼續有效：

```python
load_model()
VisionPipeline(MockAirSimClient())
```

它們仍應使用 `mock-yolo`，不可因加入真實 YOLO 而改變 Stage 00 的預設行為。

---

# 五、預計修改與新增檔案

## 修改

```text
config.py
yolo/model.py
yolo/__init__.py
src/vision_pipeline.py
```

## 新增

```text
yolo/inference.py
main_yolo_gui.py
tests/test_yolo_real_integration.py
```

## 原則上不修改

```text
src/airsim_interface.py
src/airsim_mock.py
yolo/mock_inference.py
yolo/preprocessing.py
yolo/drawing.py
gui/pyside_display.py
gui/cli_display.py
main_cli.py
main_gui.py
```

若確實需要修改原則上不修改的檔案，必須先停止並說明原因，不可自行擴張範圍。

---

# 六、逐步實作指令

# Step 0：檢查既有 uv 環境與建立修改前基準

## 目的

確認 Codex 使用的是專案既有環境，並建立 Stage 00 的測試基準。

## 執行

```powershell
uv run python --version
uv run python -c "import sys; print(sys.executable)"
uv run python -c "import ultralytics, PIL, PySide6; print('Stage 01 dependencies available')"

uv run python tests\test_yolo_mock_api.py
uv run python tests\test_airsim_mock_pipeline.py
uv run python tests\test_mock_stream_display.py
```

## 驗收

預期：

```text
test_yolo_mock_api.py：3 passed
test_airsim_mock_pipeline.py：4 passed
test_mock_stream_display.py：4 passed
合計：11 passed、0 failed
```

## 失敗處理

- 環境匯入失敗：停止並回報，不得自行安裝 uv 或重建 `.venv`。
- 原有測試失敗：停止並回報，不得開始修改。

## Step 回報

說明：

- `sys.executable` 指向的位置。
- 三份測試結果。
- 是否符合既有 uv 環境要求。

---

# Step 1：修改 `config.py`

## 要修改的程式

新增第一階段專用 frozen dataclass：

```python
@dataclass(frozen=True)
class YoloImageConfig:
    sample_image_path: Path
    model_source: str
    confidence_threshold: float
    iou_threshold: float
    image_size: int
    device: str | int | None
    output_path: Path
    window_name: str
```

新增設定物件：

```python
YOLO_IMAGE_CONFIG = YoloImageConfig(
    sample_image_path=PROJECT_ROOT / "assets" / "sample_drone_view.jpg",
    model_source="yolo26n.pt",
    confidence_threshold=0.25,
    iou_threshold=0.45,
    image_size=640,
    device=None,
    output_path=PROJECT_ROOT / "outputs" / "real_yolo_result.jpg",
    window_name="Real YOLO Sample Image",
)
```

不得刪除或修改既有：

```text
StreamConfig
CLI_STREAM_CONFIG
GUI_STREAM_CONFIG
```

## 為什麼這樣改

模型來源、Sample 圖片、信心門檻、IoU、影像尺寸、執行裝置與輸出路徑都是可調整設定，不應寫死在主程式或推理函式內。

## 驗證

```powershell
uv run python -c "from config import YOLO_IMAGE_CONFIG; print(YOLO_IMAGE_CONFIG)"
```

確認所有路徑由 `PROJECT_ROOT` 組合，不包含固定使用者絕對路徑。

---

# Step 2：修改 `yolo/model.py`

## 要修改的程式

保留既有 `MockModel`，修改 `load_model()` 讓它同時支援 Mock 與真實 YOLO。

建議介面：

```python
def load_model(model_source: str = "mock-yolo"):
    ...
```

行為：

```text
model_source == "mock-yolo"
→ 回傳既有 MockModel

其他 model_source
→ 延遲匯入 from ultralytics import YOLO
→ 回傳 YOLO(model_source)
```

由於可能回傳不同模型型別，修正不再準確的回傳型別標註；不可繼續宣告只會回傳 `MockModel`。

## 錯誤處理

- 不可在模組頂層匯入 `ultralytics`，必須延遲到真實模型分支才匯入。
- 缺少 `ultralytics` 時，拋出包含解決線索的 `RuntimeError`，但不得自行安裝套件。
- 模型載入失敗時，保留原始 exception chain。
- 不可在載入真實模型失敗時默默回退為 MockModel。

## 為什麼這樣改

這能維持 Stage 00 的 `load_model()` 預設行為，同時讓 Stage 01 使用同一個公開入口載入真實模型。

## 驗證

```powershell
uv run python tests\test_yolo_mock_api.py
```

必須維持 3 passed、0 failed。

---

# Step 3：新增 `yolo/inference.py`

## 要新增的程式

建立統一推理入口：

```python
def infer(
    model,
    image,
    confidence_threshold: float = 0.25,
    iou_threshold: float = 0.45,
    image_size: int = 640,
    device: str | int | None = None,
) -> list[Detection]:
    ...
```

## Mock 分支

若 `model` 是 `MockModel`：

```text
呼叫 yolo.mock_inference.infer(model, image)
```

不可重寫 Mock 推理邏輯。

## 真實 YOLO 分支

呼叫：

```python
model.predict(
    source=image,
    conf=confidence_threshold,
    iou=iou_threshold,
    imgsz=image_size,
    verbose=False,
)
```

只有 `device is not None` 時才傳入 `device`。

解析第一個 Results 物件：

```text
result.boxes.xyxy
result.boxes.conf
result.boxes.cls
result.names
```

轉換為：

```python
{
    "box": [int(x1), int(y1), int(x2), int(y2)],
    "label": str,
    "confidence": float,
}
```

## 邊界處理

- 沒有 Results：回傳 `[]`。
- `result.boxes is None`：回傳 `[]`。
- 沒有偵測框：回傳 `[]`。
- Tensor 必須先 `detach()`（若適用）、移到 CPU，再轉成 Python 資料。
- `result.names` 必須支援 dict 與 sequence。
- 不可使用 `result.plot()`。
- 不可畫框、儲存圖片或操作 GUI。

## 為什麼這樣改

`VisionPipeline`、`drawing.py` 與 GUI 只應依賴專案統一 Detection 格式，不應直接耦合 Ultralytics 的 Results 物件。

## 驗證

在尚未切換公開 API 前，直接檢查新入口的 Mock 相容性：

```powershell
uv run python -c "from PIL import Image; from yolo.model import load_model; from yolo.inference import infer; image=Image.open('assets/sample_drone_view.jpg').convert('RGB'); print(infer(load_model(), image))"
```

再執行：

```powershell
uv run python tests\test_yolo_mock_api.py
```

---

# Step 4：修改 `yolo/__init__.py`

## 要修改的程式

將原本直接公開 Mock 推理：

```python
from .mock_inference import infer
```

改成公開統一推理入口：

```python
from .inference import infer
```

保留：

```text
load_model
load_image
draw
__all__
```

外部呼叫方式必須維持：

```python
from yolo import load_model, load_image, infer, draw
```

## 為什麼這樣改

外部模組不需要知道模型是 Mock 還是真實 YOLO；模型差異應封裝在 `yolo/inference.py`。

## 驗證

```powershell
uv run python tests\test_yolo_mock_api.py
uv run python tests\test_airsim_mock_pipeline.py
uv run python tests\test_mock_stream_display.py
```

必須維持 11 passed、0 failed。

---

# Step 5：修改 `src/vision_pipeline.py`

## 要修改的程式

在 `VisionPipeline.__init__()` 新增：

```python
confidence_threshold: float = 0.25
iou_threshold: float = 0.45
image_size: int = 640
device: str | int | None = None
```

保存為 instance 欄位。

`run_once()` 呼叫 `infer()` 時傳入：

```text
confidence_threshold
iou_threshold
image_size
device
```

## 必須維持

```python
VisionPipeline(MockAirSimClient())
```

仍應：

- 使用預設 `model_name="mock-yolo"`。
- 自動連接 Mock Client。
- 取得一幀 Sample 圖片。
- 產生原本 Mock Detection。
- 回傳相同欄位的 `VisionPipelineResult`。

不可修改：

```text
VisionPipelineResult 欄位
run_stream() 的既有基本行為
CameraFrame
DroneState
```

## 為什麼這樣改

真實 YOLO 需要可設定的信心門檻、IoU、推理尺寸與裝置；但預設值必須確保 Mock 使用者完全不受影響。

## 驗證

```powershell
uv run python tests\test_yolo_mock_api.py
uv run python tests\test_airsim_mock_pipeline.py
uv run python tests\test_mock_stream_display.py
```

必須維持 11 passed、0 failed。

---

# Step 6：新增 `main_yolo_gui.py`

## 要新增的程式

建立第一階段專用入口。

責任只能包括：

1. 讀取 `YOLO_IMAGE_CONFIG`。
2. 驗證 `sample_image_path` 存在且為檔案。
3. 建立 `MockAirSimClient(image_path=config.sample_image_path)`。
4. 建立 `VisionPipeline`。
5. 傳入真實 YOLO 與推理設定。
6. 執行 `pipeline.run_once(output_path=config.output_path)`。
7. 在終端輸出模型來源、Detection 數量與輸出位置。
8. 建立 `PySideDisplay(window_title=config.window_name)`。
9. 呼叫 `display.show_result(result)`。
10. 提供 `main()` 與直接執行保護。

參考組裝方式：

```python
def main() -> None:
    config = YOLO_IMAGE_CONFIG

    if not config.sample_image_path.is_file():
        raise FileNotFoundError(
            f"Sample image not found: {config.sample_image_path}"
        )

    client = MockAirSimClient(image_path=config.sample_image_path)
    pipeline = VisionPipeline(
        client,
        model_name=config.model_source,
        confidence_threshold=config.confidence_threshold,
        iou_threshold=config.iou_threshold,
        image_size=config.image_size,
        device=config.device,
    )

    result = pipeline.run_once(output_path=config.output_path)
    display = PySideDisplay(window_title=config.window_name)
    display.show_result(result)


if __name__ == "__main__":
    main()
```

## 禁止事項

`main_yolo_gui.py` 不可：

- 直接匯入 `ultralytics.YOLO`。
- 解析 Results。
- 自己畫框。
- 實作真實 AirSim。
- 寫入模型內部推理邏輯。

## 為什麼這樣改

新增獨立入口可完整保留 `main_gui.py` 的 Stage 00 Mock 行為，並讓 Stage 01 問題容易隔離。

## 驗證

```powershell
uv run python main_yolo_gui.py
```

第一次執行若既有 Ultralytics 自動取得官方權重，允許其正常行為；但 Codex 不得自行安裝或升級 uv，也不得建立新環境。

若權重取得失敗：

- 保留並回報真實錯誤。
- 不可切換 Mock 假裝成功。

預期輸出：

```text
outputs/real_yolo_result.jpg
```

---

# Step 7：新增 `tests/test_yolo_real_integration.py`

## 測試風格

沿用現有直接執行測試風格：

```text
print_pass()
print_fail()
run_case()
main()
[SUMMARY]
失敗時 raise SystemExit(1)
```

不可改成 pytest。

## 測試 1：`test_real_model_loads`

- 使用 `YOLO_IMAGE_CONFIG.model_source`。
- `load_model()` 不可回傳 `None`。
- 不可回傳 `MockModel`。

## 測試 2：`test_real_inference_returns_detection_list`

- 載入 `sample_image_path`。
- 執行真實 `infer()`。
- 結果必須為 `list`。
- 不可要求一定偵測到物件。
- 若有 Detection，每筆必須包含：

```text
box
label
confidence
```

## 測試 3：`test_real_detection_values_are_valid`

若有 Detection：

- `box` 長度為 4。
- 座標皆為 `int`。
- `label` 為 `str`。
- `confidence` 可轉為 `float`。
- `confidence` 介於 0 和 1。

若沒有 Detection，此測試仍可通過，但必須明確輸出「Sample 圖片沒有符合模型類別的物件」。

## 測試 4：`test_real_draw_saves_output`

- 使用既有 `draw()`。
- 輸出圖片尺寸與原圖相同。
- `YOLO_IMAGE_CONFIG.output_path` 確實存在。

## 測試 5：`test_draw_accepts_empty_detection_list`

```python
draw(image, [])
```

必須：

- 不拋出錯誤。
- 圖片尺寸保持不變。

## 為什麼這樣改

Sample 圖片可能沒有 COCO 預訓練類別中的物件，因此「成功推理」不等於「必須有 Detection」。測試應驗證流程與格式，而不是強迫模型產生錯誤的辨識框。

## 驗證

```powershell
uv run python tests\test_yolo_real_integration.py
```

---

# Step 8：最終回歸與手動驗收

## 執行全部 Mock 測試

```powershell
uv run python tests\test_yolo_mock_api.py
uv run python tests\test_airsim_mock_pipeline.py
uv run python tests\test_mock_stream_display.py
```

## 執行真實 YOLO 整合測試

```powershell
uv run python tests\test_yolo_real_integration.py
```

## 執行第一階段 GUI

```powershell
uv run python main_yolo_gui.py
```

## 最終驗收條件

- [ ] 既有 uv 與 `.venv` 被沿用。
- [ ] 沒有安裝或升級 uv。
- [ ] 沒有建立新的虛擬環境。
- [ ] 原有 Mock 測試維持 11 passed、0 failed。
- [ ] 真實 YOLO 模型可以載入。
- [ ] Sample 圖片可以完成真實推理。
- [ ] Detection 轉換為統一格式。
- [ ] 空 Detection List 不造成錯誤。
- [ ] 既有 `drawing.py` 可以畫出真實結果。
- [ ] PySide6 GUI 可以顯示結果。
- [ ] `outputs/real_yolo_result.jpg` 成功產生。
- [ ] 沒有實作真實 AirSim。
- [ ] 沒有實作 Depth。
- [ ] 沒有實作搖桿控制或自主飛行。
- [ ] 沒有刪除或破壞 Mock 功能。

---

# 七、每個 Step 的強制回報格式

每完成一個 Step，先回報，不可默默連續執行全部步驟。

```text
## Step N 執行回報

### 修改或新增檔案
- 路徑：
- 修改的類別／函式：

### 修改內容
- 

### 為什麼這樣修改
- 

### 執行指令
- 

### 驗證結果
- 成功／失敗
- passed：
- failed：

### 阻塞問題
- 無／具體內容
```

測試失敗時：

1. 不得進入下一個 Step。
2. 先說明失敗檔案、錯誤位置與可能原因。
3. 提出最小修正方案。
4. 修正並重新測試通過後，才能繼續。

---

# 八、最終 Codex Worker Report

完成所有 Step 後，使用以下格式回報：

```text
# Stage 01 Codex Worker Report

## 1. 完成狀態
- 成功／部分成功／失敗

## 2. uv 環境確認
- uv 是否沿用：
- sys.executable：
- 是否建立新環境：否
- 是否安裝或升級 uv：否

## 3. 修改檔案
- 檔案路徑
- 修改內容
- 修改原因

## 4. 新增檔案
- 檔案路徑
- 功用

## 5. 各 Step 執行結果
- Step 0：
- Step 1：
- Step 2：
- Step 3：
- Step 4：
- Step 5：
- Step 6：
- Step 7：
- Step 8：

## 6. 測試結果
- Mock YOLO：
- Mock AirSim Pipeline：
- Mock Stream Display：
- Real YOLO Integration：
- GUI 手動驗證：

## 7. 輸出結果
- 模型來源：
- Sample 圖片：
- 輸出圖片：
- Detection 數量：

## 8. 尚未完成或阻塞問題
- 沒有則填「無」。

## 9. 本階段明確未實作
- 真實 AirSim
- Depth
- 搖桿控制
- 自主飛行
```
