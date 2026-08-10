# STAGE-02E-MANUAL-FLIGHT-FINAL

> **用途**：本文件是 Stage 2E 的唯一正式實作規格。  
> Codex 必須先閱讀 `prompts/AGENTS.md`，再閱讀本文件。舊 Stage 2E、2E.1、2E.2、Hotfix 與其他歷史版本不得作為新實作依據。

---

## 1. Stage Goal

在已完成的 Stage 2D：

```text
AirSim front_center
→ YOLO
→ Drawing
→ PySide6 GUI
```

基礎上加入：

```text
Manual Flight
+ RPC Health / Recovery
+ Braking Handoff
+ Safe Manual Landing / Disarm
```

不得提前加入：

```text
Depth
Gamepad
Tracking
Autonomous Navigation
Obstacle Avoidance
Stage 3
```

---

## 2. Final Architecture

```text
CityEnviron
│
├─ AirSim Stream Client
│   ↓
│  Scene bytes
│   ↓  BGR/BGRA → RGB exactly once
│  Pillow RGB
│   ↓
│  YOLO → Drawing
│   ↓
│  QImage RGB888 → GUI
│
└─ AirSim Control Client
    ↑
   Control Worker
    ↑
Keyboard / GUI Buttons
```

硬性原則：

- Stage 2E 延伸 Stage 2D，不建立第二套 RGB、YOLO、Drawing 或 GUI Stream 系統。
- Stream Worker 與 Control Worker 使用**不同 AirSim Client instance**。
- Control Worker 使用獨立 `QThread + QTimer`，不得以永久 `while` 佔住 Qt event loop。
- Control Worker 只保存最新 input / pending action，不建立無上限命令 Queue。
- GUI thread 不直接執行 flight RPC。
- Control tick 不做 RGB capture、YOLO inference、Drawing 或 QImage conversion。
- 不使用 `QThread.terminate()`。

> **重要**：若目前 Stage 2D 的 shared AirSim image decode 尚未具備本文件第 13 節的 BGR/BGRA → RGB 邊界契約，Stage 2E 必須最小修改 shared `src/airsim_real.py` 補齊；不得因「沿用 Stage 2D」而保留錯誤的 raw-byte channel interpretation。

---

## 3. Stage 2E Config

在 `config.py` 集中設定：

```python
horizontal_speed_mps = 1.5
vertical_speed_mps = 1.0
yaw_rate_deg_s = 30.0

control_rate_hz = 10.0
command_duration_s = 0.15

braking_duration_s = 0.8
braking_max_duration_s = 3.0
braking_horizontal_speed_threshold_mps = 0.20
braking_vertical_speed_threshold_mps = 0.08
braking_angular_speed_threshold = 0.08
braking_stable_ticks_required = 4

ground_speed_xy_threshold_mps = 0.10
ground_speed_z_threshold_mps = 0.05
ground_angular_speed_threshold = 0.05
ground_confirmation_seconds = 1.0

auto_hover_on_key_release = True
auto_hover_on_close = True
auto_land_on_close = False
require_window_focus = True
```

要求：

- 數值集中於 config，不散落 magic numbers。
- `command_duration_s` 略大於一個 control period。
- `braking_max_duration_s >= braking_duration_s`。
- 不修改 PID / controller gains。

---

## 4. RPC Health / Recovery

Stage 2E 必須支援：

```text
NOT_LISTENING
LISTENING_UNRESPONSIVE
HEALTHY
```

要求：

- GUI 啟動前執行有限時間 RPC preflight。
- TCP Listen 不等於 RPC Healthy。
- `ping()` 必須有 timeout。
- 新啟動 CityEnviron 可等待正常 startup readiness。
- 已存在但 RPC 長時間無回應時有限時間失敗，不得永久卡住。
- 不自動 kill 使用者已開啟的 CityEnviron。
- GUI 提供 `Reconnect RPC`。
- RPC error 時清除 movement / pending action、停止控制命令、標記 disconnected、顯示 error。
- 不自動 Arm / Takeoff / Move。
- Control Client 使用有限 RPC timeout。

---

## 5. Authorized Flight APIs

允許：

```text
enableApiControl()
isApiControlEnabled()
armDisarm()
takeoffAsync()
hoverAsync()
moveByVelocityBodyFrameAsync()
getMultirotorState()
```

`simGetCollisionInfo()` 可作 diagnostic，但不得成為 Grounded / Disarm 必要條件。

禁止：

```text
landAsync() 作為正常降落
reset()
simSetVehiclePose()
simSetCameraPose()
PID / controller gain 修改
```

程式啟動不得自動：

```text
Enable API
Arm
Takeoff
Disarm
```

---

## 6. Keyboard Mapping

```text
W → forward      vx > 0
S → backward     vx < 0
A → left         vy < 0
D → right        vy > 0
R → up           vz < 0
F → down         vz > 0
Q → yaw left     yaw rate < 0
E → yaw right    yaw rate > 0
Space → Hover / Emergency Hover
```

規則：

- 同軸相反按鍵互相抵銷。
- Qt auto-repeat 不得製造重複 transition。
- 多鍵時放開其中一鍵但仍有 movement intent，繼續 MOVE / DESCENDING。
- 只有最後一個 movement intent 消失才開始正常 braking handoff。

---

## 7. Control State Machine

必須具有：

```text
IDLE
MOVE
BRAKING
HOVER
DESCENDING
GROUND
```

`BRAKING` 內含：

```text
RAMP
SETTLE
```

正常 release：

```text
MOVE / DESCENDING
→ release 最後一個 movement key
→ BRAKING / RAMP
→ BRAKING / SETTLE
→ measured motion stable
→ hoverAsync() exactly once
→ HOVER
```

禁止：

```text
MOVE
→ release
→ 直接 hoverAsync()
```

---

## 8. BRAKING / RAMP

進入 BRAKING 時保存最後一筆已送出的 body-frame movement command，並記錄該 session 使用的 relevant axes：

```text
horizontal: vx / vy
vertical:   vz
yaw:        yaw_rate
```

RAMP：

```text
alpha = max(0, 1 - elapsed / braking_duration_s)
target = start_command * alpha
```

在約 `0.8 s` 內逐步將 `vx / vy / vz / yaw_rate` 降到 0。

要求：

- 使用 `moveByVelocityBodyFrameAsync()`。
- 使用短 `command_duration_s`。
- 不對每筆 movement command `.join()`。
- 每個 control tick 最多送一種 flight action。

### Hard Rule

```text
RAMP complete ≠ vehicle stopped
```

`alpha == 0` 只能：

```text
RAMP → SETTLE
```

不得直接 Hover。

---

## 9. BRAKING / SETTLE

SETTLE 只在 `BRAKING` mode 中送有限 duration 的：

```text
vx = 0
vy = 0
vz = 0
yaw_rate = 0
```

body-frame velocity command。

使用既有 control tick 的 `getMultirotorState()` measured kinematics；不得新增第二個高頻 state polling loop。

Relevant thresholds：

```text
horizontal movement → horizontal_speed <= 0.20 m/s
vertical movement   → abs(vz) <= 0.08 m/s
yaw movement        → abs(wz) <= 0.08
```

複合 movement 必須所有 relevant axes 同時符合。

必須連續：

```text
4 control ticks
```

達標後：

```text
exit_reason = stable_motion
→ hoverAsync() exactly once
→ HOVER
```

任一 relevant axis 再超標：

```text
stable_ticks = 0
```

### Timeout

整個 braking session 最長：

```text
3.0 s
```

逾時：

```text
exit_reason = timeout
→ hoverAsync() once
→ HOVER
```

Timeout 只作 safety fallback。

### New Input

BRAKING 中收到新 movement：

```text
cancel current braking session
→ MOVE / DESCENDING
```

不得先 Hover，舊 braking session 不可延遲重送。

---

## 10. Hover Semantics

### Normal Release

```text
movement release
→ RAMP
→ SETTLE
→ measured stable
→ Hover
```

### Emergency Hover

以下事件直接 Emergency Hover：

```text
Space
GUI Hover / Emergency Hover
focus lost
```

行為：

```text
clear movement intent
→ cancel BRAKING
→ hoverAsync() once
→ HOVER
```

### HOVER Invariant

進入 HOVER 後：

```text
timer tick
→ state polling only
→ flight_command = NONE
```

禁止：

```text
periodic hoverAsync()
periodic zero-velocity command
stale MOVE replay
stale BRAKING replay
同 tick movement/brake + Hover
```

Hover request 必須 idempotent。

---

## 11. Manual Landing / Confirm Grounded

Stage 2E **沒有 Land button**，正常 landing 不使用 `landAsync()`。

流程：

```text
F 人工下降
→ F release 後正常 BRAKING handoff
→ 使用者肉眼確認已停在安全表面
→ Motion Stability
→ Confirm Grounded
→ Safe To Disarm = True
→ 使用者手動 Disarm
```

`Confirm Grounded` 不得直接 Disarm。

### Motion Stability

必須：

```text
完成 Takeoff session
曾執行 F 人工下降
```

並持續至少 `1.0 s`：

```text
horizontal_speed <= 0.10 m/s
abs(vz) <= 0.05 m/s
angular_speed <= 0.05
```

成功：

```text
ground_contact_confirmed = True
safe_to_disarm = True
control_mode = GROUND
```

不得要求：

```text
AirSim LandedState == Landed
Collision == True
回到起飛 World Z
Depth / DepthPerspective
```

`LandedState`、World Z、Collision 僅可作 UI / diagnostic。

---

## 12. Disarm / Disable API

Disarm 必須人工觸發，至少符合：

```text
API Control = True
Armed = True
Control Worker connected = True
Action Busy = False
Safe To Disarm = True
```

Disarm 成功：

```text
Armed = False
reset ground session
record safe disarm completed
```

正常順序：

```text
Disarm
→ Armed = False
→ Disable API Control
→ API Control = False
```

Armed 時不得 Disable API。

安全 Disarm 完成後，不得因 AirSim `LandedState` 仍顯示 Flying 而阻止 Disable API。

---

## 13. AirSim Raw Scene Byte → RGB Contract

這是 Stage 2E 的**必要 shared image contract**，不可假設 Stage 2D 已經具備。

### 13.1 Raw-byte boundary

CityEnviron / AirSim `Scene` 的 `image_data_uint8` 在本專案必須按：

```text
3 channels → BGR
4 channels → BGRA
```

解讀。

轉換必須發生在：

```text
src/airsim_real.py
```

的 AirSim image decode boundary，且**只轉一次**：

```text
AirSim BGR/BGRA bytes
→ NumPy array
→ drop Alpha if present
→ BGR → RGB exactly once
→ contiguous uint8 RGB
→ Pillow Image mode="RGB"
```

不得把 raw Scene bytes 直接當 RGB。

### 13.2 RealAirSimClient contract

`RealAirSimClient` 必須明確支援 channel order，例如：

```python
channel_order: str = "BGR"
```

或等價的明確 shared contract。

Stage 2E Stream Client 必須明確使用：

```python
channel_order="BGR"
```

不得依賴模糊預設值。

若 Stage 2D base 的 `RealAirSimClient` / `_image_from_scene_response()` 尚未支援此能力，Stage 2E 必須最小修改 `src/airsim_real.py` 補上，不得在 GUI 或 Drawing 層 workaround。

### 13.3 Downstream invariant

完成 decode boundary 後，後面全系統一律是 RGB：

```text
Pillow RGB
→ YOLO
→ Drawing
→ contiguous uint8 RGB
→ QImage.Format_RGB888
→ QImage.copy()
→ QPixmap
```

因此禁止在以下位置再次 R/B swap：

```text
VisionPipeline
Drawing
image_conversion.py
QImage / QPixmap
Stage 2E GUI
```

### 13.4 Diagnostic rule

Drawing 必須在已正確解碼的 Pillow RGB 上執行。

若：

```text
背景顏色錯
但後畫的 bounding box 顏色正確
```

優先判定 raw AirSim decode boundary 尚未符合本節，不得在 QImage / GUI 層補 swap。

---

## 14. GUI / Stream

Stage 2E GUI 延伸 Stage 2D GUI，保留即時 RGB＋YOLO 與效能資訊。

Buttons：

```text
Enable API Control
Arm
Takeoff
Hover / Emergency Hover
Confirm Grounded
Disarm
Disable API Control
Reconnect RPC
Restart Stream
```

不得有：

```text
Land
```

### QImage / Resize

使用共用 helper：

```text
Pillow RGB
→ contiguous uint8 RGB
→ QImage.Format_RGB888
→ QImage.copy()
```

GUI：

- 保存 `_latest_source_qimage`。
- resize 永遠從原始 QImage 建立顯示 pixmap。
- 不從 QLabel 已縮放 pixmap 再次 resample。
- RGB / YOLO Stream 延遲不得阻塞 Control Worker。

### Formal / Test Mode

正式 Stage 2E：

```text
STAGE_2E_TEST_MODE != 1
→ 不套用 frame limit
```

只有：

```text
STAGE_2E_TEST_MODE=1
```

時：

```text
STAGE_2E_MAX_STREAM_FRAMES
```

才生效。

Stage 2D residual frame-limit variables 不得停止 Stage 2E 正式 GUI。

Stop reason 至少：

```text
StoppedByUser
StoppedByTestLimit
StoppedByError
UnexpectedFinished
```

`Restart Stream` 只在舊 Worker / QThread 完整停止後建立 replacement。

---

## 15. Diagnostics

可選：

```text
STAGE_2E_CONTROL_DIAGNOSTICS=1
```

預設 OFF。

可記錄：

```text
[CONTROL-STATE]
position
linear velocity
angular velocity
orientation / RPY
horizontal_speed
mode
pressed_keys
tick / timing

[CONTROL-BRAKE]
generation
phase
elapsed
alpha
start / target command
measured horizontal speed / vz / wz
axis checks
stable count
exit reason
```

Diagnostics：

- 不新增 flight command。
- 不新增高頻 state polling loop。
- 不改變 state machine。

---

## 16. Shutdown

正常操作：

```text
F
→ Confirm Grounded
→ Disarm
→ Disable API Control
→ X
```

Close / ESC：

- 清除 movement。
- 若仍 API-enabled、Armed 且 Airborne，依 `auto_hover_on_close` Hover。
- 停止 Stream Worker。
- 停止 Control Worker。
- QThread 正常 `quit()` / `wait()`。
- 不 `QThread.terminate()`。
- 不 `reset()`。
- 不 Pose teleport。
- 不自動 Land / Disarm。
- Python 結束後 CityEnviron 保持開啟。

---

## 17. Main Files

優先延伸：

```text
config.py
src/airsim_environment.py
src/airsim_real.py
src/airsim_yolo_stream.py
gui/airsim_yolo_stream_window.py
gui/image_conversion.py
src/__init__.py
gui/__init__.py
```

主要 Stage 2E：

```text
src/airsim_manual_control.py
gui/airsim_manual_control_window.py
main_stage_2e_manual_flight_yolo_gui.py
tests/test_stage_2e_manual_flight.py
tests/test_stage_2e_stream_display_landing.py
```

不得複製第二套：

```text
AirSim RGB
YOLO
Drawing
image conversion
```

---

## 18. Required Tests

預設：

```powershell
uv run python -m py_compile config.py src\airsim_manual_control.py gui\airsim_manual_control_window.py main_stage_2e_manual_flight_yolo_gui.py
uv run python tests\test_stage_2e_manual_flight.py
uv run python tests\test_stage_2e_stream_display_landing.py
```

修改 shared Stage 2D helper / contract 時，加跑直接相關 Stage 2D smoke test。

不要預設重跑 Stage 0～2D 全部測試。

### 18.1 RPC / Thread

至少驗證：

1. RPC 三種 health state 與 bounded timeout。
2. Control Worker `QTimer` event loop。
3. Stream / Control Worker 與 client 分離。
4. 無 unbounded command queue。
5. 無 `QThread.terminate()`。

### 18.2 Manual / Braking

至少驗證：

6. 鍵盤 mapping / opposite-key cancellation。
7. 未 Enable / Arm / Airborne 不 movement。
8. multi-key release 規則。
9. final key release → BRAKING，不直接 Hover。
10. RAMP command 漸減。
11. RAMP complete → SETTLE，不 Hover。
12. SETTLE 高速時持續 zero velocity。
13. measured stability 連續 4 ticks 才 Hover。
14. unstable sample reset counter。
15. timeout fallback。
16. BRAKING 中新 input 取消 braking。
17. 單 tick 不可 brake + Hover。
18. HOVER 後不再送 flight command。
19. Space / focus lost Emergency Hover。

### 18.3 Ground / Safety

至少驗證：

20. 無 Land button / 無正常 `landAsync()`。
21. Confirm Grounded 需要 Takeoff + F descent + Motion Stability。
22. Confirm Grounded 不直接 Disarm。
23. World Z / Collision / LandedState 單獨不能 Safe To Disarm。
24. Safe To Disarm 後才人工 Disarm。
25. Disarm 後可 Disable API。
26. 禁止 Depth / reset / Pose / PID gains。

### 18.4 Raw AirSim Byte Boundary — 必測

不能只測 Pillow→QImage；必須直接測 `src/airsim_real.py` raw response decode。

Fake AirSim `Scene` response 至少驗證：

```text
raw BGR bytes        expected Pillow RGB
------------------------------------------
(0, 0, 255)       → (255, 0, 0)     red
(0, 255, 0)       → (0, 255, 0)     green
(255, 0, 0)       → (0, 0, 255)     blue
(0, 255, 255)     → (255, 255, 0)   yellow
```

並驗證 BGRA：

```text
(B, G, R, A)
→ Alpha removed
→ BGR → RGB
→ expected RGB
```

必須確認：

- `channel_order="BGR"` 路徑真的執行 R/B swap exactly once。
- decode 後 Pillow mode 為 `RGB`。
- 黃色不得變 Cyan。
- 紅色不得變 Blue。

### 18.5 End-to-End RGB Chain

必須另測：

```text
Fake AirSim BGR raw
→ RealAirSimClient decode
→ Pillow RGB
→ Drawing
→ pil_rgb_to_qimage()
→ QImage RGB888 readback
```

最終像素必須與 expected RGB 一致。

此測試**不能只從已建立好的 Pillow RGB 開始**。

### 18.6 Stream / Resize

至少驗證：

- formal mode 不吃 residual frame limit。
- Restart Stream 不 duplicate thread。
- Drawing 不改背景 RGB。
- QImage 是 RGB888 independent copy。
- resize 永遠使用 source QImage。
- Stream delay / repaint 不影響 Control RPC。

---

## 19. Mandatory CityEnviron Live Acceptance

自動測試通過後仍需人工實機驗收：

```powershell
uv run python main_stage_2e_manual_flight_yolo_gui.py
```

### A. RGB — 必先驗證

正式飛行前先比較 CityEnviron 與 Stage 2E GUI：

```text
黃色物體 → GUI 必須仍為黃色
紅色物體 → GUI 必須仍為紅色
藍色物體 → GUI 必須仍為藍色
```

要求：

```text
背景色正確
YOLO box 顏色正確
沒有 Red/Blue swap
```

若背景錯色但 Drawing box 正確：

```text
停止驗收
→ 回查 src/airsim_real.py raw-byte boundary
```

不得在 `image_conversion.py` / QImage / GUI 再加 channel swap。

### B. Flight Smoothness

W/A/S/D/R/F/Q/E：

- 按住時連續平順。
- 不規律走一下、停一下。
- RGB / YOLO 不阻塞 control。

### C. Normal Release / Hover Stability

```text
Takeoff
→ 等待穩定
→ W 約 3 秒
→ release W
→ 不操作至少 10～15 秒
```

預期：

```text
MOVE
→ BRAKING / RAMP
→ BRAKING / SETTLE
→ stable_count 1/4 → 4/4
→ exit_reason=stable_motion
→ hoverAsync once
→ HOVER
→ flight_command=NONE
```

肉眼：

```text
前進
→ 平順減速
→ 接近停止
→ 穩定 Hover
```

W 通過後再測：

```text
S
A
D
R
F
Q
E
W + D
```

### D. Emergency Hover

```text
W movement
→ Space
```

Space 可直接 Hover，不要求 Soft Braking。

### E. Landing / Shutdown

```text
F 人工下降
→ 停穩
→ Confirm Grounded
→ Safe To Disarm = True
→ Disarm
→ Disable API Control
→ X
```

要求：

- Python 返回 PowerShell。
- Stream / Control QThread 結束。
- CityEnviron 保持開啟。

---

## 20. Forbidden

禁止：

```text
Land GUI button
landAsync() normal landing
Depth / DepthPerspective
Gamepad
Tracking
Autonomous Navigation
Obstacle Avoidance
Auto Arm / Takeoff / Disarm
reset()
simSetVehiclePose()
simSetCameraPose()
PID / controller gain changes
QThread.terminate()

Stream / Control 共用同一 AirSim Client
Control tick 執行 RGB / YOLO / GUI conversion
正式 GUI 套用測試 frame limit

Normal movement release 直接 Hover
RAMP complete 直接 Hover
HOVER periodic hoverAsync()
HOVER periodic zero velocity
HOVER stale movement / braking command

AirSim raw BGR/BGRA 直接當 RGB
在 Drawing / QImage / GUI 層補做第二次 R/B swap
只測 Pillow→QImage 而不測 raw AirSim bytes
```

---

## 21. Final User Operation

```text
1. uv run python main_stage_2e_manual_flight_yolo_gui.py
2. 先確認 RGB 顏色與 CityEnviron 一致
3. Enable API Control
4. Arm
5. Takeoff
6. W/A/S/D/R/F/Q/E 手動飛行
7. 正常 release 由 BRAKING 平順轉入 HOVER
8. Space 僅作 Hover / Emergency Hover
9. F 人工下降
10. 停穩並等待 Motion Stability
11. Confirm Grounded
12. Safe To Disarm = True
13. Disarm
14. Disable API Control
15. X
```

---

## 22. Codex Completion / Report

Codex 先閱讀：

```text
prompts/AGENTS.md
本文件
```

再檢查目前 Stage 2D source，依本文件一次完成 Stage 2E。

過程不需逐步等待確認。

最後統一回報：

```text
1. 完成狀態
2. 修改／新增檔案
3. RPC / Worker 架構
4. Manual Control state machine
5. BRAKING RAMP / SETTLE
6. Confirm Grounded / Disarm safety
7. AirSim raw BGR/BGRA → RGB boundary
8. Stream / QImage / Resize preservation
9. 執行指令
10. 自動測試結果
11. Raw-byte RGB tests 結果
12. 尚待人工 CityEnviron 驗收項目
13. 禁止事項確認
14. 尚未完成事項
```

**最後結果統一回報即可。**

---

此文件為 **Stage 2E 唯一正式實作規格**。
