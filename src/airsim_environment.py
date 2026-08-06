from __future__ import annotations

from dataclasses import dataclass
import subprocess
from pathlib import Path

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
