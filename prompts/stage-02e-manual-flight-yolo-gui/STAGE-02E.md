# Stage 2E｜手動飛行控制＋AirSim YOLO 即時 GUI

## 目標

在 Stage 2D 即時 RGB＋YOLO GUI 上加入**人工鍵盤與按鈕飛行控制**。

```text
AirSim front_center → YOLO → GUI
                         +
GUI 操作 → 獨立 Control Worker → AirSim 飛行 API
```

本階段允許使用：

```python
enableApiControl()
isApiControlEnabled()
armDisarm()
takeoffAsync()
hoverAsync()
landAsync()
moveByVelocityBodyFrameAsync()
getMultirotorState()
```

仍禁止：

```python
reset()
simSetVehiclePose()
simSetCameraPose()
```

不實作自主飛行、路徑規劃、避障、Depth、Tracking 或錄影。

## 先閱讀

```text
AGENTS.md
config.py
src/airsim_real.py
src/airsim_yolo_stream.py
gui/airsim_yolo_stream_window.py
main_stage_2d_airsim_yolo_gui_stream.py
```

先保留 Stage 2D 串流架構，不為追求 12 FPS 改解析度、模型或影像管線。

## 預計檔案

修改：

```text
config.py
src/__init__.py
gui/__init__.py
README.md
```

只有必要時最小修改：

```text
gui/airsim_yolo_stream_window.py
```

新增：

```text
src/airsim_manual_control.py
gui/airsim_manual_control_window.py
main_stage_2e_manual_flight_yolo_gui.py
tests/test_stage_2e_manual_flight.py
tests/test_stage_2e_manual_flight_live.py
```

## 設定

在 `config.py` 新增 `Stage2EManualFlightConfig`，至少包含：

```python
horizontal_speed_mps = 1.5
vertical_speed_mps = 1.0
yaw_rate_deg_s = 30.0
control_rate_hz = 10.0
command_duration_s = 0.15
auto_hover_on_key_release = True
auto_hover_on_close = True
auto_land_on_close = False
require_window_focus = True
```

數值必須為正；`command_duration_s` 應略大於控制週期。

## 控制架構

新增 `AirSimManualControlWorker`，使用**獨立 QThread 與獨立 MultirotorClient**。不得把控制命令塞入 Stage 2D 的影像／YOLO Worker，避免串流延遲影響操作反應。

Control Worker：

1. 連線同一個 `127.0.0.1:41451`。
2. 維護目前按鍵狀態，只保留最新控制狀態。
3. 依 `control_rate_hz` 送出短時間 body-frame velocity 指令。
4. 不建立無上限命令 Queue。
5. 沒有方向鍵時只在狀態轉換時送出 `hoverAsync()`，不要每個週期重複送。
6. 所有 RPC 錯誤透過 Signal 回 GUI。
7. 不使用 `QThread.terminate()`。

座標映射：

```text
W：前進，vx > 0
S：後退，vx < 0
A：左移，vy < 0
D：右移，vy > 0
R：上升，vz < 0
F：下降，vz > 0
Q：左轉，yaw rate < 0
E：右轉，yaw rate > 0
Space：Hover
```

同時按下相反方向時該軸為 0。

## GUI

新增 `AirSimManualControlWindow`，延伸或組合 Stage 2D 視窗，保留即時影像與效能資訊，並加入：

```text
Enable API Control
Arm
Takeoff
Hover / Emergency Hover
Land
Disarm（僅落地後可用）
Disable API Control（僅落地且已解除武裝時可用）
```

顯示：

```text
API Control
Armed
Landed State
Position x/y/z
Velocity
目前按鍵
目前命令 vx/vy/vz/yaw
Control Worker 狀態
```

規則：

- 程式啟動後不得自動取得 API Control、Arm 或 Takeoff。
- 使用者必須依序操作 `Enable API → Arm → Takeoff`。
- 未啟用 API、未 Arm 或尚未起飛時，方向鍵不得送出移動命令。
- Takeoff、Land、Arm、Disarm 必須避免重複提交。
- Disarm 在空中必須被拒絕。
- Disable API Control 在空中必須被拒絕。
- 視窗未聚焦時清除移動按鍵並 Hover。
- Key release 後清除對應方向；全部放開時 Hover。
- ESC 不可直接讓空中載具失控：若在空中，先 Hover，再停止 Worker。
- 關閉時預設不自動 Land、不 Disarm、不 Reset。
- GUI 中清楚顯示鍵盤操作說明。

## 主程式

新增：

```text
main_stage_2e_manual_flight_yolo_gui.py
```

流程：

```text
確認 CUDA
→ 確認／啟動 CityEnviron
→ 啟動 Stage 2D Stream Worker
→ 啟動獨立 Control Worker
→ 顯示 Stage 2E GUI
→ 使用者人工 Enable／Arm／Takeoff／控制／Land
→ 關閉時安全停止兩個 Worker
→ 保留 CityEnviron
```

兩個 Worker 必須各自正常 `quit()`／`wait()`，不得殘留 Python Thread。

## 測試

### 必跑

```powershell
uv run python tests\test_stage_2d_airsim_yolo_gui_stream.py
uv run python tests\test_stage_2e_manual_flight.py
uv run python tests\test_stage_2e_manual_flight_live.py
```

不需要重跑所有舊 Stage。

### 離線測試至少驗證

- 按鍵到 body-frame 速度映射。
- 相反按鍵互相抵銷。
- 未 Enable／Arm／Takeoff 時不移動。
- 空中禁止 Disarm 與 Disable API。
- Key release／失焦／關閉會要求 Hover。
- 不自動 Takeoff。
- 不呼叫 `reset()`、Pose API。
- Control Worker 無無限 Queue。
- Stream Worker 與 Control Worker 分離。
- ESC／close 可安全結束。
- 不使用 `QThread.terminate()`。

### Live Test

預設只做無位移握手：

```text
RPC connect
→ 讀取狀態
→ Enable API
→ 驗證 isApiControlEnabled
→ 載具仍在地面時 Disable API
```

不得預設自動 Arm、Takeoff 或 Move。

真實飛行驗收由使用者執行：

```powershell
uv run python main_stage_2e_manual_flight_yolo_gui.py
```

人工驗證：

1. Enable API。
2. Arm。
3. Takeoff。
4. W/A/S/D/R/F/Q/E 操作正常。
5. 放開按鍵後 Hover。
6. YOLO GUI 持續更新且不凍結。
7. Land。
8. 落地後 Disarm。
9. Disable API。
10. 關閉後兩個 Worker 均結束，CityEnviron 保留。

可提供 opt-in 自動飛行測試，但只有設定：

```powershell
$env:STAGE_2E_ALLOW_FLIGHT_TEST="1"
```

時才能執行，而且只能做短距離、低速度、Takeoff → Hover → Land；預設不得執行。

## 驗收

- Stage 2D 即時 YOLO GUI 保持可用。
- 控制反應不受約 5 FPS 影像 Worker 阻塞。
- 模型與 VisionPipeline 仍只建立一次。
- 控制狀態只保留最新值，不累積命令。
- 不自動起飛。
- 空中不允許 Disarm／Disable API。
- Key release、失焦與關閉可 Hover。
- 不使用 Reset 或 Pose Teleport。
- 測試與正式 GUI 能正常結束。
- 不為達到 12 FPS 修改影像或模型設定。

## 最終回報

最後統一回報：

```text
完成狀態
環境與 GPU
Stream Worker／Control Worker 架構
鍵盤與按鈕功能
修改／新增檔案
執行指令
離線與 Live Test
人工飛行驗證結果
安全確認
尚未完成事項
```
