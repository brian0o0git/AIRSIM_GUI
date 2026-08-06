# Stage 2A Codex Prompt
## 尋找、啟動並連接 CityEnviron AirSim 環境

---

## 0. 路徑與環境

Python 專案根目錄：

```text
C:\Users\a5201\Desktop\for_student
```

外部 AirSim 可攜式環境：

```text
C:\Users\a5201\Desktop\CityEnviron-portable-SimpleFlight-v1
```

本專案必須沿用：

```text
C:\Users\a5201\Desktop\for_student\.venv
```

所有 Python 指令使用：

```powershell
uv run python ...
```

缺少套件時允許：

```powershell
uv pip install <package-name>
```

限制：

- 不得重新安裝或升級 uv。
- 不得執行 `uv venv`。
- 不得刪除或重建 `.venv`。
- 不得建立 Conda、Poetry 或其他環境。
- 安裝前先檢查 `requirements.txt` 與現有環境。
- 所有安裝都要回報指令、版本、原因及驗證結果。
- 優先查閱 Microsoft AirSim 官方文件與官方 GitHub。

---

## 1. Stage 2A 目標

Stage 2A 只完成：

```text
CityEnviron 可攜式環境
→ 尋找真正的 AirSim／Unreal 執行檔
→ 必要時由 Python 啟動環境
→ 等待 AirSim RPC Server
→ airsim.MultirotorClient 連線
→ 讀取 MultirotorState
→ 轉成既有 DroneState
→ 終端機顯示連線結果
```

本階段驗收重點：

1. 能找到正確環境主執行檔。
2. 能連接已手動啟動的環境。
3. 環境未啟動時，可由 Python 啟動。
4. 能連線 `127.0.0.1:41451`。
5. 能讀取一次 `getMultirotorState()`。
6. 能轉成既有 `DroneState`。
7. 失敗時有清楚 timeout 與錯誤分類。
8. 不接管、不解鎖、不起飛、不移動無人機。

---

## 2. 本階段禁止範圍

不得提前實作：

- AirSim RGB 圖片擷取。
- `simGetImage()` 或 `simGetImages()` 正式整合。
- YOLO 對 AirSim 即時畫面推理。
- 即時 GUI 串流。
- Depth、Segmentation。
- `enableApiControl(True)`。
- `armDisarm(True)`。
- 起飛、降落或移動。
- `reset()`。
- 搖桿或自主飛行。
- 多台無人機。

RGB 單張擷取留到 Stage 2B。

---

## 3. 安全規範

本階段禁止呼叫：

```python
client.enableApiControl(True)
client.armDisarm(True)
client.takeoffAsync()
client.landAsync()
client.moveToPositionAsync(...)
client.moveByVelocityAsync(...)
client.moveOnPathAsync(...)
client.reset()
```

本階段只允許讀取型操作：

```python
client.ping()
client.getMultirotorState(...)
client.getClientVersion()
client.getServerVersion()
```

Python 程式結束時，預設不得關閉 AirSim 視窗。

---

## 4. 預計修改與新增檔案

### 修改

```text
config.py
src/__init__.py
README.md
```

只有確認必要時才修改：

```text
src/airsim_interface.py
requirements.txt
```

不得破壞：

```text
src/airsim_mock.py
src/recorded_stream.py
src/vision_pipeline.py
yolo/
gui/
main_stage_1_5_recorded_gui.py
```

### 新增

```text
src/airsim_environment.py
src/airsim_real.py
main_stage_2a_airsim_connection.py
tests/test_stage_2a_airsim_connection.py
tests/test_stage_2a_airsim_live.py
```

---

# Step 0：確認基準狀態

執行：

```powershell
cd C:\Users\a5201\Desktop\for_student
uv run python -c "import sys; print(sys.executable)"
uv run python -c "import airsim; print('airsim import success'); print(getattr(airsim, '__version__', 'version attribute unavailable'))"
```

接著執行既有測試：

```powershell
uv run python tests\test_yolo_mock_api.py
uv run python tests\test_airsim_mock_pipeline.py
uv run python tests\test_mock_stream_display.py
uv run python tests\test_yolo_real_integration.py
uv run python tests\test_stage_1_5_recorded_stream.py
```

預期：

```text
28 passed、0 failed
```

任一既有測試失敗時，停止並回報。

---

# Step 1：檢查 CityEnviron 可攜式環境

確認資料夾：

```powershell
Test-Path "C:\Users\a5201\Desktop\CityEnviron-portable-SimpleFlight-v1"
Get-ChildItem "C:\Users\a5201\Desktop\CityEnviron-portable-SimpleFlight-v1" -Force
```

遞迴尋找 `.exe`：

```powershell
Get-ChildItem "C:\Users\a5201\Desktop\CityEnviron-portable-SimpleFlight-v1" -Recurse -Filter *.exe |
    Select-Object FullName, Length
```

排除至少：

```text
CrashReportClient.exe
UE4PrereqSetup_x64.exe
Uninstall.exe
unins*.exe
```

不得事先猜測主程式檔名。必須依實際資料夾結構判斷：

- 檔名是否與 CityEnviron 或環境名稱相符。
- 是否位於封裝環境根目錄、`WindowsNoEditor` 或 `Binaries\Win64`。
- 是否為真正遊戲／模擬環境，而非輔助工具。

若仍有多個同等候選，停止並列出完整候選，不得隨機選擇。

尋找 `settings.json`：

```powershell
Get-ChildItem "C:\Users\a5201\Desktop\CityEnviron-portable-SimpleFlight-v1" -Recurse -Filter settings.json
Test-Path "$HOME\Documents\AirSim\settings.json"
```

檢查：

```text
SettingsVersion
SimMode
RpcEnabled
LocalHostIp
ApiServerPort
Vehicles
```

預期連線設定：

```text
SimMode = Multirotor
RpcEnabled = true
LocalHostIp = 127.0.0.1
ApiServerPort = 41451
```

欄位缺省可以使用 AirSim 預設值。若需要修改 `settings.json`：

1. 先建立備份。
2. 只修改必要欄位。
3. 不得刪除原有 Vehicle 或 Camera 設定。
4. 回報修改前後差異。

完成後回報：找到的 exe、最終主程式、判定理由、settings 位置與是否修改。

---

# Step 2：修改 config.py

新增：

```python
@dataclass(frozen=True)
class Stage2AAirSimConnectionConfig:
    environment_dir: Path
    environment_executable: Path
    auto_launch_environment: bool
    host: str
    port: int
    rpc_startup_timeout_seconds: float
    rpc_poll_interval_seconds: float
    vehicle_name: str
    close_environment_on_exit: bool
```

新增：

```python
STAGE_2A_AIRSIM_CONNECTION_CONFIG = Stage2AAirSimConnectionConfig(
    environment_dir=Path(
        r"C:\Users\a5201\Desktop\CityEnviron-portable-SimpleFlight-v1"
    ),
    environment_executable=Path(
        r"<Step 1 實際找到的完整 exe 路徑>"
    ),
    auto_launch_environment=True,
    host="127.0.0.1",
    port=41451,
    rpc_startup_timeout_seconds=90.0,
    rpc_poll_interval_seconds=1.0,
    vehicle_name="",
    close_environment_on_exit=False,
)
```

驗證：

- environment_dir 存在且為資料夾。
- environment_executable 存在且為 `.exe`。
- host 不為空。
- port 介於 1～65535。
- timeout 與 poll interval 大於 0。
- poll interval 不得大於 timeout。

---

# Step 3：新增 src/airsim_environment.py

新增例外：

```python
class AirSimExecutableNotFoundError(RuntimeError): ...
class AirSimExecutableAmbiguousError(RuntimeError): ...
class AirSimEnvironmentLaunchError(RuntimeError): ...
```

新增函式：

```python
def discover_airsim_executable(environment_dir: Path) -> Path:
    ...

def launch_airsim_environment(
    executable_path: Path,
    working_directory: Path | None = None,
) -> subprocess.Popen:
    ...
```

`discover_airsim_executable()` 必須：

- 驗證資料夾。
- 遞迴找 `.exe`。
- 排除輔助程式。
- 唯一高可信候選才回傳。
- 無候選時拋出 NotFound。
- 多個同等候選時拋出 Ambiguous，錯誤內列出完整路徑。
- 不得啟動程式。

`launch_airsim_environment()` 必須：

- 驗證 `.exe`。
- 使用 `subprocess.Popen` 非阻塞啟動。
- 使用正確 working directory。
- 不得使用 `shell=True`。
- 回傳 process handle。
- 不得終止其他同名程序。
- 不得在此函式等待 RPC。

---

# Step 4：新增 src/airsim_real.py

新增：

```python
class AirSimConnectionError(RuntimeError): ...
class RealAirSimClient:
    ...
```

必須與既有 AirSim Client 資料契約相容，至少提供：

```python
is_connected
connect()
disconnect()
get_drone_state()
get_camera_image()
```

要求：

1. 延遲匯入 `airsim`，避免 Mock 與 Recorded 測試受影響。
2. `__init__()` 不得立刻連線。
3. `connect()` 先在有限 timeout 內輪詢 TCP host／port。
4. RPC 可用後建立：

```python
airsim.MultirotorClient(
    ip=host,
    port=port,
    timeout_value=<合理值>,
)
```

5. 呼叫 `ping()`。
6. 呼叫一次 `getMultirotorState(vehicle_name=...)`。
7. 全部成功後才設定 `is_connected=True`。
8. 失敗時錯誤訊息包含 host、port、timeout。
9. 不得自動重試到無限久。

`get_drone_state()` 將：

```text
kinematics_estimated.position
kinematics_estimated.orientation
```

轉成既有：

```python
DroneState(
    vehicle_name=...,
    is_connected=True,
    position_xyz=(x, y, z),
    orientation_yaw=yaw,
)
```

保留 AirSim NED 座標，不得暗中轉換座標系。

Stage 2A 的 `get_camera_image()` 必須明確：

```python
raise NotImplementedError(
    "AirSim RGB capture is implemented in Stage 2B."
)
```

`disconnect()` 不得 reset、關閉 AirSim 或控制無人機。

---

# Step 5：修改 src/__init__.py

公開：

```python
AirSimConnectionError
AirSimExecutableAmbiguousError
AirSimExecutableNotFoundError
AirSimEnvironmentLaunchError
RealAirSimClient
discover_airsim_executable
launch_airsim_environment
```

不得破壞既有：

```python
MockAirSimClient
RecordedFrameClient
VisionPipeline
```

---

# Step 6：新增 main_stage_2a_airsim_connection.py

主程式流程：

```text
讀取 Stage 2A config
→ 驗證環境與 exe
→ 檢查 RPC port 是否已開放
→ 已開放：直接連線
→ 未開放且 auto_launch=True：啟動 exe
→ 等待 RPC
→ RealAirSimClient.connect()
→ get_drone_state()
→ 輸出狀態
→ 不接管、不起飛、不關閉環境
```

至少輸出：

```text
[STAGE] Stage 2A AirSim Connection
[ENV] directory=...
[ENV] executable=...
[ENV] auto_launch=True
[RPC] host=127.0.0.1
[RPC] port=41451
[RPC] already_running=True/False
[RPC] launched_by_this_process=True/False
[CONNECTED] True
[VEHICLE] name=...
[STATE] position_x=...
[STATE] position_y=...
[STATE] position_z=...
[STATE] yaw=...
[SAFETY] api_control_enabled_by_stage_2a=False
[SAFETY] arm_or_takeoff_command_sent=False
```

當 `close_environment_on_exit=False`：

- Python 結束後保留 AirSim 視窗。
- 即使由本次 Python 啟動，也不得自動終止。
- 不得終止執行前已存在的 AirSim 程序。

---

# Step 7：新增離線測試

新增：

```text
tests/test_stage_2a_airsim_connection.py
```

沿用專案直接執行測試風格，不改用 pytest。

至少測試：

1. Stage 2A config 欄位合法。
2. 不存在資料夾會明確失敗。
3. 空資料夾拋出 NotFound。
4. CrashReportClient 與 prerequisites 不會被誤判。
5. 唯一合法 exe 可被找到。
6. 多個同等候選拋出 Ambiguous。
7. RealAirSimClient 初始化不連線。
8. Fake AirSim Client 連線成功，`ping()` 與 state 被呼叫。
9. DroneState 的 x、y、z、yaw 映射正確。
10. 連線失敗錯誤包含 host、port、timeout。
11. `get_camera_image()` 明確拋出 Stage 2B NotImplementedError。
12. disconnect 不會呼叫控制、reset 或關閉環境。

所有離線測試必須可在 AirSim 未啟動時通過。

---

# Step 8：新增正式連線測試

新增：

```text
tests/test_stage_2a_airsim_live.py
```

執行：

```powershell
uv run python tests\test_stage_2a_airsim_live.py
```

流程：

1. 讀取 config。
2. 檢查／啟動環境。
3. 等待 RPC。
4. 建立連線。
5. 讀取一次 MultirotorState。
6. 轉成 DroneState。
7. 確認位置與 yaw 為有限數值。
8. 確認未呼叫任何控制 API。
9. 正常結束並保留 AirSim 視窗。

成功摘要至少包含：

```text
[PASS] environment executable found
[PASS] AirSim RPC reachable
[PASS] MultirotorClient connected
[PASS] MultirotorState received
[PASS] DroneState converted
[PASS] no control command sent
[SUMMARY] passed=6 failed=0
```

---

# Step 9：更新 README.md

加入：

- Stage 2A 功能與安全範圍。
- 外部資料夾位置。
- 主程式指令：

```powershell
uv run python main_stage_2a_airsim_connection.py
```

- 離線測試：

```powershell
uv run python tests\test_stage_2a_airsim_connection.py
```

- 正式連線測試：

```powershell
uv run python tests\test_stage_2a_airsim_live.py
```

明確註明：Stage 2A 不取得圖片、不接管、不 arm、不起飛、不移動、不 reset、不自動關閉 AirSim。

---

# Step 10：完整回歸測試

執行：

```powershell
uv run python tests\test_yolo_mock_api.py
uv run python tests\test_airsim_mock_pipeline.py
uv run python tests\test_mock_stream_display.py
uv run python tests\test_yolo_real_integration.py
uv run python tests\test_stage_1_5_recorded_stream.py
uv run python tests\test_stage_2a_airsim_connection.py
```

既有測試必須維持：

```text
28 passed、0 failed
```

再執行：

```powershell
uv run python tests\test_stage_2a_airsim_live.py
uv run python main_stage_2a_airsim_connection.py
```

---

# Step 11：最終驗收條件

1. 沿用既有 uv 與 `.venv`。
2. 外部 CityEnviron 未被搬進 Python 專案。
3. 正確找到環境主 exe。
4. 不誤啟動 CrashReportClient 或 prerequisites。
5. 可連接已啟動的 AirSim。
6. 未啟動時可由 Python 啟動。
7. RPC 等待有 timeout。
8. 能讀取 MultirotorState。
9. 能轉成既有 DroneState。
10. 未呼叫任何控制 API。
11. 未擷取 RGB 或 Depth。
12. Python 結束後保留 AirSim 視窗。
13. Stage 0、1、1.5 未被破壞。
14. 離線與 live test 全部通過。
15. 錯誤可區分：資料夾不存在、找不到 exe、候選不唯一、啟動失敗、RPC timeout、套件錯誤、Multirotor API 不可用。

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
- 與上一階段的差異

### 執行指令
- 實際執行命令

### 測試結果
- Passed
- Failed

### 安全確認
- enableApiControl：未呼叫
- arm：未呼叫
- 起飛／移動：未呼叫
- reset：未呼叫

### 問題或風險
- 沒有則填「無」
```

每完成一個 Step，先回報並等待使用者確認，不得自行跳到下一個 Step。

---

# 13. 最終 Worker Report

```text
# Stage 2A Codex Worker Report

## 1. 完成狀態
- 成功／部分成功／失敗

## 2. uv 環境
- sys.executable：
- 是否沿用既有 .venv：
- 是否安裝或升級 uv：
- 是否建立新環境：
- 是否安裝新套件：

## 3. 外部 AirSim 環境
- environment_dir：
- exe 候選：
- 最終 executable：
- 判定理由：
- settings.json 位置：
- 是否修改 settings.json：
- 備份位置：

## 4. RPC
- host：
- port：
- timeout：
- 環境是否由程式啟動：
- 連線是否成功：
- client version：
- server version：

## 5. MultirotorState
- vehicle_name：
- position_x：
- position_y：
- position_z：
- yaw：

## 6. 修改檔案
- 路徑、內容、原因

## 7. 新增檔案
- 路徑、功用

## 8. 測試
- 既有回歸測試：
- Stage 2A 離線測試：
- Stage 2A live test：
- main_stage_2a 執行：

## 9. 安全確認
- enableApiControl(True)：未呼叫
- armDisarm(True)：未呼叫
- 起飛／移動 API：未呼叫
- reset：未呼叫
- 圖片擷取：未實作
- AirSim 視窗是否保留：

## 10. 尚未完成或阻塞問題
沒有則填「無」。

## 11. 下一階段
Stage 2B：從已連線的 AirSim 相機取得一張 RGB Scene 圖片。
```

---

## 14. 官方參考

- https://microsoft.github.io/AirSim/apis/
- https://microsoft.github.io/AirSim/settings/
- https://microsoft.github.io/AirSim/api_docs/html/
- https://github.com/microsoft/AirSim
