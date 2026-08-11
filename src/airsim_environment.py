from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import signal
import subprocess
import time

from .airsim_real import is_rpc_port_open


class AirSimExecutableNotFoundError(RuntimeError):
    pass


class AirSimExecutableAmbiguousError(RuntimeError):
    pass


class AirSimEnvironmentLaunchError(RuntimeError):
    pass


@dataclass(frozen=True)
class AirSimEnvironmentSession:
    already_running: bool
    launched_by_this_process: bool
    process: subprocess.Popen | None


_EXCLUDED_EXE_NAMES = {
    "crashreportclient.exe",
    "ue4prereqsetup_x64.exe",
    "ue4prereqsetup.exe",
    "dxsetup.exe",
    "vc_redist.x64.exe",
    "vc_redist.x86.exe",
}

_EXCLUDED_NAME_PARTS = (
    "uninstall",
    "unins",
    "python-",
    "directx",
    "redist",
    "prereq",
    "setup",
)


def discover_airsim_executable(environment_dir: Path) -> Path:
    root = Path(environment_dir)
    if not root.exists():
        raise AirSimExecutableNotFoundError(f"AirSim environment directory not found: {root}")

    if not root.is_dir():
        raise AirSimExecutableNotFoundError(f"AirSim environment path is not a directory: {root}")

    candidates = [path for path in root.rglob("*.exe") if _is_environment_executable_candidate(path)]
    if not candidates:
        raise AirSimExecutableNotFoundError(f"No AirSim environment executable found in: {root}")

    scored_candidates = sorted(
        ((_candidate_score(path, root), path) for path in candidates),
        key=lambda item: (-item[0], str(item[1]).lower()),
    )
    best_score = scored_candidates[0][0]
    best_paths = [path for score, path in scored_candidates if score == best_score]

    if len(best_paths) > 1:
        candidate_list = "\n".join(str(path) for path in best_paths)
        raise AirSimExecutableAmbiguousError(
            "Multiple AirSim environment executable candidates found:\n" + candidate_list
        )

    return best_paths[0]


def launch_airsim_environment(
    executable_path: Path,
    working_directory: Path | None = None,
) -> subprocess.Popen:
    executable = Path(executable_path)
    if not executable.is_file() or executable.suffix.lower() != ".exe":
        raise AirSimEnvironmentLaunchError(f"AirSim executable is invalid: {executable}")

    cwd = Path(working_directory) if working_directory is not None else executable.parent
    if not cwd.is_dir():
        raise AirSimEnvironmentLaunchError(f"AirSim working directory is invalid: {cwd}")

    launch_args = [str(executable)]
    settings_path = executable.parent / "settings.json"
    if settings_path.is_file():
        launch_args.append(f"-settings={settings_path}")

    try:
        return subprocess.Popen(launch_args, cwd=cwd)
    except OSError as error:
        raise AirSimEnvironmentLaunchError(f"Failed to launch AirSim environment: {executable}") from error


def ensure_airsim_environment_running(
    executable_path: Path,
    host: str,
    port: int,
    auto_launch: bool,
    working_directory: Path | None = None,
) -> AirSimEnvironmentSession:
    already_running = is_rpc_port_open(host, port)
    if already_running:
        return AirSimEnvironmentSession(
            already_running=True,
            launched_by_this_process=False,
            process=None,
        )

    if not auto_launch:
        raise AirSimEnvironmentLaunchError(
            f"AirSim RPC is not running at {host}:{port} and auto_launch is False."
        )

    process = launch_airsim_environment(executable_path, working_directory=working_directory)
    return AirSimEnvironmentSession(
        already_running=False,
        launched_by_this_process=True,
        process=process,
    )


def terminate_verified_airsim_process(
    *,
    session: AirSimEnvironmentSession,
    executable_path: Path,
    host: str,
    port: int,
    timeout_seconds: float = 10.0,
    command_runner=subprocess.run,
    sleep_func=time.sleep,
) -> str:
    expected_executable = Path(executable_path)
    if session.process is not None and session.process.poll() is None:
        pid = int(session.process.pid)
        session.process.send_signal(signal.SIGTERM)
        try:
            session.process.wait(timeout=timeout_seconds)
        except subprocess.TimeoutExpired as error:
            raise AirSimEnvironmentLaunchError(
                f"Verified CityEnviron process did not exit within {timeout_seconds:.1f}s; pid={pid}"
            ) from error
        return f"Verified launched CityEnviron process closed; pid={pid}"

    listener_pid = find_rpc_listener_pid(host=host, port=port, command_runner=command_runner)
    if listener_pid is None:
        return "No AirSim RPC listener process was found; CityEnviron may already be closed."

    executable = get_process_executable_path(listener_pid, command_runner=command_runner)
    if executable is None:
        raise AirSimEnvironmentLaunchError(
            f"RPC listener PID {listener_pid} was found, but executable path could not be verified."
        )
    if not _same_windows_path(executable, expected_executable):
        raise AirSimEnvironmentLaunchError(
            "RPC listener executable does not match expected CityEnviron executable: "
            f"pid={listener_pid} executable={executable} expected={expected_executable}"
        )

    os.kill(listener_pid, signal.SIGTERM)
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if not is_process_running(listener_pid, command_runner=command_runner):
            return f"Verified existing CityEnviron process closed; pid={listener_pid}"
        sleep_func(0.25)
    raise AirSimEnvironmentLaunchError(
        f"Verified CityEnviron process did not exit within {timeout_seconds:.1f}s; pid={listener_pid}"
    )


def find_rpc_listener_pid(*, host: str, port: int, command_runner=subprocess.run) -> int | None:
    del host
    script = (
        "$conn = Get-NetTCPConnection "
        f"-LocalPort {int(port)} -State Listen -ErrorAction SilentlyContinue | "
        "Select-Object -First 1; "
        "if ($conn) { [Console]::WriteLine($conn.OwningProcess) }"
    )
    result = command_runner(
        ["powershell", "-NoProfile", "-Command", script],
        capture_output=True,
        text=True,
        timeout=5,
    )
    if result.returncode != 0:
        return None
    output = result.stdout.strip()
    return int(output) if output else None


def get_process_executable_path(pid: int, command_runner=subprocess.run) -> Path | None:
    script = (
        f"$proc = Get-CimInstance Win32_Process -Filter \"ProcessId = {int(pid)}\" "
        "-ErrorAction SilentlyContinue; "
        "if ($proc) { [Console]::WriteLine($proc.ExecutablePath) }"
    )
    result = command_runner(
        ["powershell", "-NoProfile", "-Command", script],
        capture_output=True,
        text=True,
        timeout=5,
    )
    if result.returncode != 0:
        return None
    output = result.stdout.strip()
    return Path(output) if output else None


def is_process_running(pid: int, command_runner=subprocess.run) -> bool:
    script = f"if (Get-Process -Id {int(pid)} -ErrorAction SilentlyContinue) {{ exit 0 }} else {{ exit 1 }}"
    result = command_runner(
        ["powershell", "-NoProfile", "-Command", script],
        capture_output=True,
        text=True,
        timeout=5,
    )
    return result.returncode == 0


def _is_environment_executable_candidate(path: Path) -> bool:
    name = path.name.lower()
    if name in _EXCLUDED_EXE_NAMES:
        return False

    if any(part in name for part in _EXCLUDED_NAME_PARTS):
        return False

    path_parts = {part.lower() for part in path.parts}
    if "redist" in path_parts or "tools" in path_parts:
        return False

    return True


def _candidate_score(path: Path, root: Path) -> int:
    relative_parts = [part.lower() for part in path.relative_to(root).parts]
    name = path.stem.lower()
    score = 0

    if "cityenviron" in name:
        score += 50
    if "city" in name or "environ" in name:
        score += 10
    if relative_parts[:1] == ["windowsnoeditor"]:
        score += 20
    if len(relative_parts) == 2 and relative_parts[0] == "windowsnoeditor":
        score += 30
    if "binaries" in relative_parts and "win64" in relative_parts:
        score += 10

    return score


def _same_windows_path(left: Path, right: Path) -> bool:
    return str(Path(left).expanduser().resolve()).casefold() == str(Path(right).expanduser().resolve()).casefold()
