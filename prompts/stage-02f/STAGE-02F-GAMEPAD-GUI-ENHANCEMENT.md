# Stage 2F｜Gamepad Manual Flight＋GUI Usability Enhancement

> 本文件為 Stage 2F 的正式 Codex 實作 Prompt。  
> 本階段以已完成並通過實機驗收的 Stage 2E Final 為 Golden Base，只新增 Gamepad Manual Flight、YOLO 標註可讀性強化，以及安全的 Close All 功能。  
> 不得重新設計或破壞 Stage 2E 已驗證的飛行控制與安全流程。

---

## 1. 先閱讀

Codex 開始前必須完整閱讀：

```text
prompts/AGENTS.md
prompts/stage-02e-manual-flight-final/STAGE-02E-MANUAL-FLIGHT-FINAL.md
目前 Repository 的 Stage 2E source code
目前 Stage 2E 直接相關 tests
```

目前 Stage 2E 已是實機驗證成功的 Golden Base。

不得使用舊 Stage 2E、2E.1、2E.2、歷史 Hotfix、舊 Final v2/v3 作為實作依據。

---

## 2. Stage Goal

本階段完成三件事：

```text
A. Gamepad Manual Flight
B. YOLO Bounding Box Label 可讀性強化
C. GUI 新增安全的 Close All 按鈕
```

整體資料流：

```text
Keyboard ─┐
          ├→ Shared Control Intent
Gamepad ──┘
             ↓
        Stage 2E Control Worker
             ↓
        AirSim Flight RPC
```

Gamepad 不得直接控制 AirSim。

---

## 3. Stage Boundary

不得提前加入：

```text
Depth
Tracking
Autonomous Navigation
Obstacle Avoidance
Stage 3
```

不得修改：

```text
PID / controller gains
settings.json
Unreal map
Camera Pose
Vehicle Pose
```

不得新增：

```text
Land button
landAsync() normal landing
reset()
QThread.terminate()
```

---

## 4. Stage 2E Golden Functions Must Be Preserved

不得重新設計：

```text
RPC Health / Recovery
QThread + QTimer Control Worker
Manual Flight state machine
BRAKING / RAMP
BRAKING / SETTLE
Measured-speed handoff
Emergency Hover
Confirm Grounded
Safe To Disarm
Manual Disarm
BGR/BGRA → RGB exactly once
Stage 2D RGB → YOLO → Drawing → GUI stream
```

正常 movement release 必須保持：

```text
MOVE / DESCENDING
→ BRAKING / RAMP
→ BRAKING / SETTLE
→ measured stable
→ hoverAsync exactly once
→ HOVER
```

不得因 Gamepad 加入而改成 direct Hover。

---

# Part A｜Gamepad Manual Flight

## 5. Shared Control Intent

禁止：

```text
Gamepad
→ AirSim RPC
```

必須建立或延伸共用 input abstraction，例如：

```python
ManualControlIntent
```

至少能表示：

```text
forward_back
left_right
vertical
yaw
emergency_hover
input_source
```

Analog axis 統一值域：

```text
-1.0 ~ +1.0
```

最後由 Stage 2E 最大速度換算成：

```text
vx
vy
vz
yaw_rate
```

Keyboard 保持 full-scale discrete input，Gamepad 使用 analog magnitude。

---

## 6. Gamepad Mapping

採用：

```text
Left Stick Y  → Up / Down
Left Stick X  → Yaw Left / Right
Right Stick Y → Forward / Backward
Right Stick X → Left / Right
```

正規化後必須符合：

```text
Right Stick forward  → vx > 0
Right Stick backward → vx < 0

Right Stick left     → vy < 0
Right Stick right    → vy > 0

Left Stick up        → vz < 0
Left Stick down      → vz > 0

Left Stick left      → yaw_rate < 0
Left Stick right     → yaw_rate > 0
```

---

## 7. Analog Scaling

Gamepad analog magnitude 直接控制 Stage 2E 最大速度比例：

```text
vx       = horizontal_speed_mps × right_stick_y
vy       = horizontal_speed_mps × right_stick_x
vz       = vertical_speed_mps   × left_stick_y
yaw_rate = yaw_rate_deg_s       × left_stick_x
```

實作時依 backend 的實際 Y-axis sign 做正規化，最終方向以上述契約為準。

---

## 8. Deadzone

新增集中設定：

```python
gamepad_enabled = True
gamepad_deadzone = 0.08
gamepad_poll_rate_hz = 50.0
```

deadzone：

```text
abs(value) < deadzone
→ 0
```

超過 deadzone 後可重新 normalize，避免剛超過 deadzone 時突然跳太大。

Gamepad magic numbers 不得散落在 GUI 或 Worker。

---

## 9. Gamepad Backend

先檢查現有 `.venv` 是否已有適合的 Windows Gamepad library。

若真正缺少：

```text
只安裝必要的單一套件
使用 uv pip install
不得重建 .venv
不得重裝 uv
```

最終報告需回報套件名稱、版本、安裝原因與指令。

Gamepad backend 必須：

```text
非阻塞 GUI
非阻塞 Control Worker
只保存最新 controller state
不建立 unbounded queue
可安全 disconnect / reconnect
```

---

## 10. Keyboard / Gamepad Arbitration

每個 control tick 最終只能有：

```text
ONE effective Control Intent
```

不得讓 Keyboard 與 Gamepad 分別送 flight command。

規則：

```text
Gamepad sticks 全部在 deadzone
→ Keyboard 可以成為 active input

Gamepad 有有效 analog input
→ Gamepad 成為 active input source
```

Gamepad 回到 neutral：

```text
視為 movement intent release
→ BRAKING / RAMP
→ BRAKING / SETTLE
→ Hover
```

不得 direct Hover。

Gamepad braking 中若 Keyboard 出現新 movement：

```text
cancel BRAKING
→ MOVE / DESCENDING
```

Keyboard braking 中 Gamepad 出現有效 movement 也應取消 braking 並接管。

GUI 顯示：

```text
Input Source = None / Keyboard / Gamepad
```

---

## 11. Gamepad Emergency Hover

指定一個容易按到的 Gamepad button：

```text
Emergency Hover
```

初始可使用：

```text
A / South Button
```

但必須依 backend 的實際 button naming 建立明確 mapping。

行為必須完全等同：

```text
Space
GUI Hover / Emergency Hover
```

即：

```text
clear movement intent
→ cancel BRAKING
→ hoverAsync exactly once
→ HOVER
```

不得另建 Gamepad Hover state machine。

---

## 12. Gamepad Disconnect Safety

若 Gamepad 正在控制 movement 時發生：

```text
controller disconnect
polling error
device lost
worker error
```

不得保留最後 stick value。

必須：

```text
clear Gamepad intent
→ 不再 replay stale velocity
→ Stage 2E safety handoff
```

正常：

```text
BRAKING
→ SETTLE
→ HOVER
```

若 backend 狀態無法可靠取得，使用安全 Emergency Hover。

禁止：

```text
最後一筆 forward stick
→ controller 拔除
→ 無人機持續向前
```

GUI 顯示：

```text
Gamepad Connected
Gamepad Device
Input Source
Left Stick X / Y
Right Stick X / Y
```

---

## 13. Safety Buttons Remain GUI-Controlled

初版 Gamepad 不綁定：

```text
Enable API
Arm
Takeoff
Confirm Grounded
Disarm
Disable API
```

這些安全操作仍由 GUI 執行。

---

# Part B｜YOLO Label Readability

## 14. Goal

目前 bounding box 上的：

```text
class name
confidence
```

在 1280×720 GUI 下過小。

本階段需放大文字並提高可讀性。

---

## 15. Drawing Layer

修改位置應在：

```text
yolo/drawing.py
```

或既有 shared Drawing layer。

不得透過放大整張 GUI 畫面來解決文字太小。

建議集中設定：

```python
box_line_width = 3
label_font_size = 24
label_padding = 4
```

目標：

```text
class name 清楚可讀
confidence 清楚可讀
box 線條較明顯
```

Label 格式保持：

```text
<class name> <confidence>
```

例如：

```text
person 0.87
car 0.92
```

---

## 16. Font Rules

優先使用系統 TrueType font：

```text
Segoe UI
Arial
```

要求：

- 不把 font file 複製進 Repository。
- 不提交任何字型檔。
- 找不到指定 font 時有安全 fallback。
- 字體大小由集中設定調整。

---

## 17. Label Background

每個 label 加入：

```text
實心背景 rectangle
padding
高對比文字
```

要求：

```text
文字不能超出 image boundary
label background 不能超出 image boundary
box 與 label 正確對應 detection
```

不得使用：

```text
Ultralytics result.plot()
```

Detection 格式不得改變。

---

## 18. YOLO Parameters Must Stay Unchanged

本階段不要改：

```text
model
confidence threshold
IoU
imgsz
device=0
```

---

## 19. RGB Contract Must Be Preserved

目前 Golden contract：

```text
AirSim BGR/BGRA
→ src/airsim_real.py
→ RGB exactly once
→ Pillow RGB
→ Drawing
→ QImage RGB888
```

修改 `drawing.py` 後必須確認：

```text
黃色仍為黃色
紅色仍為紅色
藍色仍為藍色
```

禁止新的 RGB/BGR swap。

---

# Part C｜GUI Close All

## 20. New Button

Stage 2F GUI 新增：

```text
Close All
```

或：

```text
Exit All
```

用途：

```text
一次關閉 Stage GUI
+
目前使用中的 CityEnviron
```

---

## 21. X / ESC Must Keep Old Meaning

原本：

```text
X / ESC
→ Close GUI Only
→ CityEnviron 保留
```

不能改。

新功能：

```text
Close All
→ Close GUI
→ Close verified CityEnviron
```

兩者必須明確區分。

---

## 22. Close All Safety Gate

只有：

```text
Armed == False
AND
API Control == False
AND
沒有 pending flight action
```

才允許 Close All。

若：

```text
Armed == True
OR
API Control == True
```

按下 Close All：

```text
不得關閉 CityEnviron
不得 kill process
GUI 顯示提示
```

例如：

```text
Please Disarm and Disable API Control before Close All
```

---

## 23. Verified CityEnviron Process Only

禁止：

```powershell
taskkill /IM CityEnviron.exe /F
```

或依 process name 廣泛殺程序。

必須只終止「目前 Stage 正在使用的 CityEnviron instance」。

優先順序：

### A. Environment 由本 Python session 啟動

使用既有：

```text
AirSimEnvironmentSession.process
```

### B. Environment 在 Python 前已存在

使用：

```text
127.0.0.1:41451
→ RPC listener PID
→ process identity
```

確認確實是目前 AirSim / CityEnviron listener 後才允許終止。

不得終止其他無關 process。

---

## 24. Close All Shutdown Sequence

```text
Close All clicked
→ verify Armed=False
→ verify API Control=False
→ verify no pending flight action
→ clear Keyboard/Gamepad movement
→ stop Gamepad Worker
→ stop Stream Worker
→ stop Control Worker
→ QThread quit / wait
→ close Stage GUI
→ terminate verified CityEnviron process
→ bounded wait for exit
→ Python exit
```

CityEnviron 若在 timeout 內無法正常關閉：

```text
不得永久等待
輸出明確 error
```

---

# Part D｜GUI

## 25. GUI Must Preserve Stage 2E

保留：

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

新增：

```text
Close All
```

仍不得有：

```text
Land
```

新增 Gamepad 狀態：

```text
Gamepad Connected
Gamepad Device
Input Source
Left Stick X
Left Stick Y
Right Stick X
Right Stick Y
```

---

# Part E｜Recommended Files

## 26. Prefer Extension, Not Duplication

優先檢查／延伸：

```text
config.py
src/airsim_manual_control.py
src/airsim_environment.py
gui/airsim_manual_control_window.py
yolo/drawing.py
main_stage_2e_manual_flight_yolo_gui.py
```

可新增：

```text
src/gamepad_input.py
```

或等價單一 Gamepad abstraction。

正式入口可新增：

```text
main_stage_2f_gamepad_manual_flight_yolo_gui.py
```

若新建 Stage 2F GUI class，必須繼承／延伸 Stage 2E GUI，不得複製整套 Window。

---

# Part F｜Tests

## 27. Testing Strategy

只跑：

```text
Stage 2F tests
修改模組的直接依賴 smoke tests
必要 Stage 2E regression
```

不預設重跑 Stage 0～Stage 2E 全部測試。

---

## 28. Gamepad Tests

至少驗證：

```text
1. neutral sticks → zero intent
2. deadzone 內 → zero intent
3. Right Y forward/back mapping
4. Right X left/right mapping
5. Left Y up/down mapping
6. Left X yaw mapping
7. analog magnitude scale 正確
8. Keyboard 仍能正常控制
9. Gamepad active 時只有一份 effective intent
10. stick release → BRAKING，不 direct Hover
11. new Gamepad input cancels BRAKING
12. Gamepad Emergency Hover 等同 Space
13. disconnect 清除 movement
14. disconnect 不 replay stale velocity
15. Gamepad backend 無 unbounded queue
16. Gamepad backend 不直接呼叫 AirSim RPC
```

---

## 29. Drawing Tests

至少驗證：

```text
17. label font size 可調
18. bounding-box line width 可調
19. class/confidence string 正確
20. label background 不超出 image boundary
21. Drawing 不改背景 RGB
22. BGR→RGB shared contract 不被破壞
23. 不使用 result.plot()
```

---

## 30. Close All Tests

至少驗證：

```text
24. Armed=True → Close All rejected
25. API Control=True → Close All rejected
26. Safe state → Close All allowed
27. X / ESC 不關 CityEnviron
28. Close All 只終止 verified CityEnviron PID
29. 不使用廣泛 process-name kill
30. Stream / Control / Gamepad Workers 均正常停止
31. 不使用 QThread.terminate()
```

---

## 31. Stage 2E Regression Smoke

至少保護：

```text
BRAKING RAMP
BRAKING SETTLE
HOVER no repeated command
Confirm Grounded
Safe Disarm
Raw BGR/BGRA → RGB contract
Keyboard Manual Flight
```

若修改：

```text
yolo/drawing.py
```

加跑 Drawing / Stage 1 / Stage 2C 直接相關 smoke tests。

---

# Part G｜Manual Live Acceptance

## 32. Codex Safety

Codex 不得自動：

```text
Arm
Takeoff
Move
Disarm
```

真實飛行由使用者人工操作。

---

## 33. Keyboard Regression

人工：

```text
Enable API
→ Arm
→ Takeoff
→ W/A/S/D/R/F/Q/E
→ release
→ BRAKING / SETTLE
→ stable Hover
```

Keyboard 不得因 Gamepad 加入而退化。

---

## 34. Gamepad Flight

Takeoff 穩定後：

```text
Right Stick Y → Forward / Backward
Right Stick X → Left / Right
Left Stick Y  → Up / Down
Left Stick X  → Yaw Left / Right
```

確認：

```text
analog movement 平順
stick magnitude 能影響速度
```

放開 stick：

```text
→ BRAKING / RAMP
→ BRAKING / SETTLE
→ measured stable
→ Hover
```

---

## 35. Gamepad Emergency Hover

```text
Gamepad movement
→ Emergency Hover button
→ immediate Hover
```

不要求 Soft Braking。

---

## 36. Gamepad Disconnect

只在安全高度、低速下測：

```text
Gamepad movement
→ controller disconnect
```

確認：

```text
不再 replay 最後 movement
→ safety handoff
→ Hover
```

---

## 37. YOLO Label Acceptance

1280×720 GUI：

```text
class name 可讀
confidence 可讀
font 明顯比 Stage 2E 大
box 清楚
label 不超出畫面
RGB 顏色正確
```

---

## 38. Close All Acceptance

先：

```text
F
→ Confirm Grounded
→ Disarm
→ Disable API Control
```

再按：

```text
Close All
```

確認：

```text
Stage GUI 關閉
CityEnviron 關閉
PowerShell 返回
無 Python / Qt / Gamepad Worker 殘留
```

另外測：

```text
Armed=True
→ Close All
```

必須被拒絕，CityEnviron 不得關閉。

---

# 39. Forbidden

禁止：

```text
重寫 Stage 2E flight controller
Gamepad 直接 AirSim RPC
第二套 BRAKING / HOVER state machine

Depth
Tracking
Autonomous Navigation
Obstacle Avoidance

Gamepad 自動 Arm / Takeoff / Disarm
Land button
landAsync() normal landing
reset()
Pose API
PID gain changes
QThread.terminate()

unbounded Gamepad input queue
RGB/BGR 再次交換
Ultralytics result.plot()
提交 font file

依 process name 廣泛 kill CityEnviron
飛行中 Close All 強制終止 simulator
```

---

# 40. Final Report

最後統一回報：

```text
1. 完成狀態
2. 修改／新增檔案
3. Gamepad backend
4. Keyboard / Gamepad shared Control Intent
5. Gamepad mapping / deadzone
6. Gamepad disconnect safety
7. Stage 2E BRAKING preservation
8. YOLO label font / box readability changes
9. RGB contract preservation
10. Close All safety gate
11. CityEnviron verified-process shutdown design
12. 執行 tests 與結果
13. 尚待人工 Gamepad / flight 驗收項目
14. 禁止事項確認
15. 尚未完成／阻塞問題
```

不要自行：

```text
commit
tag
merge
```

過程不需要逐步詢問或等待確認。

**最後結果統一回報即可。**
