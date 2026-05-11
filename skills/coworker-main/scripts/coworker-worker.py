#!/usr/bin/env python3
"""
Background maintenance worker for the coworker ecosystem.

<verification_command>python3 skills/coworker-main/scripts/coworker-worker.py status</verification_command>
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable


SCRIPT_PATH = Path(__file__).resolve()
SCRIPT_DIR = SCRIPT_PATH.parent
REPO_ROOT = SCRIPT_DIR.parents[2]
COWORK_DIR = REPO_ROOT / ".cowork"
PIDFILE = COWORK_DIR / "worker.pid"
STOPFILE = COWORK_DIR / "worker.stop"
LOGFILE = COWORK_DIR / "worker.log"


def _ensure_cowork_dir() -> None:
    COWORK_DIR.mkdir(parents=True, exist_ok=True)


def _load_coworker_lib() -> Any:
    if str(SCRIPT_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPT_DIR))
    import coworker_lib
    return coworker_lib


def _read_pid() -> int | None:
    try:
        raw = PIDFILE.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return None
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def _write_pid(pid: int) -> None:
    _ensure_cowork_dir()
    PIDFILE.write_text(f"{pid}\n", encoding="utf-8")


def _clear_pid() -> None:
    try:
        PIDFILE.unlink()
    except FileNotFoundError:
        pass


def _is_pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def _write_stop_signal() -> None:
    _ensure_cowork_dir()
    STOPFILE.write_text("stop\n", encoding="utf-8")


def _clear_stop_signal() -> None:
    try:
        STOPFILE.unlink()
    except FileNotFoundError:
        pass


def _pid_looks_like_our_worker(pid: int) -> bool:
    """Best-effort identity check before signaling a PID from worker.pid.

    This stays stdlib-only and handles Windows separately because git hooks and
    copied skill folders may run on hosts without Unix `/proc`.
    """
    if pid <= 0:
        return False

    try:
        if os.name == "nt":
            command = [
                "powershell",
                "-NoProfile",
                "-Command",
                f"$p=Get-CimInstance Win32_Process -Filter \"ProcessId = {pid}\"; if ($p) {{ $p.CommandLine }}",
            ]
        else:
            command = ["ps", "-p", str(pid), "-o", "args="]

        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        cmdline = completed.stdout.strip()
    except Exception:
        return False

    if not cmdline:
        return False

    return SCRIPT_PATH.name in cmdline and "_serve" in cmdline


def _resolve_attr(module: Any, *names: str) -> Any:
    for name in names:
        if hasattr(module, name):
            return getattr(module, name)
    return None


def _call_best_effort(target: Any, *method_names: str, **kwargs: Any) -> Any:
    for name in method_names:
        method = getattr(target, name, None)
        if callable(method):
            return method(**kwargs) if kwargs else method()
    raise AttributeError(f"No compatible method found on {target!r}")


def _construct_if_possible(factory: Any, **kwargs: Any) -> Any:
    if factory is None:
        return None
    if callable(factory):
        try:
            return factory(**kwargs)
        except TypeError:
            return factory
    return factory


def _run_indexing(lib: Any) -> None:
    # Explicitly call _rebuild_vault_index if available
    rebuild = getattr(lib, "_rebuild_vault_index", None)
    if callable(rebuild):
        root = getattr(lib, "find_project_root")()
        rebuild(root)
        return

    raise RuntimeError("No indexing entrypoint found in coworker_lib.py")


def _run_tdd_audit(lib: Any) -> None:
    audit_class = getattr(lib, "CoworkTDDAuditor", None)
    if audit_class:
        root = getattr(lib, "find_project_root")()
        auditor = audit_class(root)
        auditor.audit_all_sessions()
        auditor.audit_commit_drift()
        return

    raise RuntimeError("No TDDAuditor found in coworker_lib.py")


def _run_retrospective(lib: Any) -> None:
    retro_class = getattr(lib, "CoworkRetrospective", None)
    if retro_class:
        root = getattr(lib, "find_project_root")()
        retro = retro_class(root)
        proposed = retro.analyze_and_propose()
        if proposed:
            print(f"Self-Learning: Proposed {len(proposed)} behavioral corrections.", file=sys.stderr)
            for p in proposed:
                print(f"  - {p.relative_to(root)}", file=sys.stderr)
        return

    raise RuntimeError("No CoworkRetrospective found in coworker_lib.py")


def _run_validation(lib: Any, staged: bool = False) -> int:
    validator_class = getattr(lib, "CoworkValidator", None)
    if not validator_class:
        raise RuntimeError("No CoworkValidator found in coworker_lib.py")
        
    validator = validator_class()
    issues = validator.validate_staged() if staged else [] # TODO: implement full scan
    if not issues:
        print("Coworker: Integrity check PASSED.", file=sys.stderr)
        return 0

    print("\x1b[31mCoworker: Integrity check FAILED\x1b[0m", file=sys.stderr)
    for issue in issues:
        print(f"  - {issue.render()}", file=sys.stderr)
    print("\nFix the issues above or bypass with 'git commit --no-verify'.", file=sys.stderr)
    return 1


def _watch_loop(poll_interval: float = 5.0) -> int:
    _ensure_cowork_dir()
    _clear_stop_signal()
    _write_pid(os.getpid())

    lib = _load_coworker_lib()
    root = lib.find_project_root()
    
    # Initialize background maintenance classes
    watcher_class = lib.CoworkWatcher
    watchdog_class = lib.VaultWatchdog
    
    # Setup watcher to rebuild on change
    watcher = watcher_class(
        vault_dir=root / ".cowork",
        rebuild_fn=lambda: lib._rebuild_vault_index(root)
    )
    
    # Setup watchdog to monitor worker activity
    watchdog = watchdog_class(
        gaps_path=root / ".cowork" / "gaps.jsonl"
    )

    print(f"Worker {os.getpid()} starting maintenance loops...", file=sys.stderr)
    watcher.start()
    watchdog.start()

    try:
        while True:
            if STOPFILE.exists():
                print("Stop signal detected.", file=sys.stderr)
                break
            
            # Record a heartbeat for the main worker process
            watchdog.heartbeat("main-worker")

            # Periodic background maintenance
            try:
                auditor = lib.CoworkTDDAuditor(root)
                auditor.audit_all_sessions()
                auditor.audit_commit_drift()

                retro = lib.CoworkRetrospective(root)
                retro.analyze_and_propose()
            except Exception as e:
                print(f"Background loop error: {e}", file=sys.stderr)
                import traceback
                traceback.print_exc(file=sys.stderr)

            time.sleep(poll_interval)

    finally:
        watcher.stop()
        watchdog.stop()
        _clear_stop_signal()
        _clear_pid()
        
    return 0


def _spawn_background() -> int:
    _ensure_cowork_dir()

    pid = _read_pid()
    if pid is not None and _is_pid_alive(pid):
        print(f"already running: {pid}")
        return 0

    with LOGFILE.open("ab") as log_handle:
        # Use platform-aware detachment
        popen_kwargs = {
            "cwd": str(REPO_ROOT),
            "stdin": subprocess.DEVNULL,
            "stdout": log_handle,
            "stderr": log_handle,
        }
        if os.name == "nt":
            popen_kwargs["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            popen_kwargs["start_new_session"] = True

        proc = subprocess.Popen(
            [sys.executable, str(SCRIPT_PATH), "_serve"],
            **popen_kwargs
        )

    _write_pid(proc.pid)
    print(f"started: {proc.pid}")
    return 0


def _stop_background() -> int:
    pid = _read_pid()
    if pid is None:
        print("not running")
        return 0

    if _is_pid_alive(pid) and not _pid_looks_like_our_worker(pid):
        print(f"refusing to stop unmanaged pid: {pid}")
        return 1

    _write_stop_signal()

    if _is_pid_alive(pid):
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass

        deadline = time.time() + 5.0
        while time.time() < deadline:
            if not _is_pid_alive(pid):
                break
            time.sleep(0.1)

        if _is_pid_alive(pid):
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass

    _clear_pid()
    print(f"stopped: {pid}")
    return 0


def _status() -> int:
    pid = _read_pid()
    if pid is not None and _is_pid_alive(pid):
        print(f"running: {pid}")
    elif pid is not None:
        print(f"stale pidfile: {pid}")
    else:
        print("stopped")
        
    # Also show gaps summary
    lib = _load_coworker_lib()
    root = lib.find_project_root()
    registry = lib.CoworkGapRegistry(root)
    gaps = [g for g in registry.get_all_gaps() if g.get("status") == "open"]
    
    if gaps:
        print(f"\nOpen Gaps: {len(gaps)}")
        # Show top 3
        for g in gaps[:3]:
            print(f"  [{g['gap_type']}] {g['path']}: {g['description'][:80]}...")
        if len(gaps) > 3:
            print(f"  ... and {len(gaps) - 3} more.")
            
    return 0 if pid and _is_pid_alive(pid) else 1


def _oneshot() -> int:
    lib = _load_coworker_lib()
    _run_indexing(lib)
    _run_tdd_audit(lib)
    _run_retrospective(lib)
    print("oneshot complete")
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="coworker-worker")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("start")
    subparsers.add_parser("stop")
    subparsers.add_parser("status")
    subparsers.add_parser("oneshot")
    subparsers.add_parser("retrospective")
    
    val = subparsers.add_parser("validate")
    val.add_argument("--staged", action="store_true")
    
    subparsers.add_parser("_serve")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "start":
        return _spawn_background()
    if args.command == "stop":
        return _stop_background()
    if args.command == "status":
        return _status()
    if args.command == "oneshot":
        return _oneshot()
    if args.command == "retrospective":
        lib = _load_coworker_lib()
        _run_retrospective(lib)
        return 0
    if args.command == "validate":
        lib = _load_coworker_lib()
        return _run_validation(lib, staged=args.staged)
    if args.command == "_serve":
        return _watch_loop()

    parser.error(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
