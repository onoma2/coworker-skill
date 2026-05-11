import pathlib
import sys
import pytest
import time
import threading
import os
import signal
import subprocess
import importlib.util
from unittest.mock import patch

# Bootstrap library path
REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "coworker-main" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coworker_lib


def _load_script_module(name: str, filename: str):
    path = SCRIPTS_DIR / filename
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


coworker_worker = _load_script_module("coworker_worker", "coworker-worker.py")

def test_run_with_preview_is_instant():
    # Verify that the runner responds to output instantly without polling delays
    # We'll run a command that outputs immediately and check elapsed time
    cmd = ["python3", "-c", "import time; print('ready'); time.sleep(0.1)"]
    
    start = time.monotonic()
    rc, out, err, out_len, _ = coworker_lib.run_with_preview(
        cmd,
        env_bundle=None,
        timeout_sec=5,
        preview_lines=1
    )
    elapsed = time.monotonic() - start
    
    assert rc == 0
    assert "ready" in out
    # If polling was slow (e.g. 5s), this would be much higher
    assert elapsed < 1.0

def test_run_with_preview_drains_large_buffers():
    # Generate 100KB of data to ensure pipes are drained continuously
    large_val = "x" * 100_000
    cmd = ["python3", "-c", f"import sys; print('{large_val}'); sys.stdout.flush()"]
    
    rc, out, err, out_len, _ = coworker_lib.run_with_preview(
        cmd,
        env_bundle=None,
        timeout_sec=10,
        preview_lines=1
    )
    
    assert rc == 0
    assert len(out.strip()) == 100_000

def test_kill_child_reaps_process_group():
    # Start a process that spawns a child and hangs
    # We want to verify that killing the parent reaps the entire group
    cmd = ["python3", "-c", "import subprocess, time; subprocess.Popen(['sleep', '100']); time.sleep(100)"]
    
    proc = subprocess.Popen(
        cmd, 
        stdout=subprocess.PIPE, 
        stderr=subprocess.PIPE, 
        text=True,
        preexec_fn=os.setsid # Create process group
    )
    
    # Wait for it to start
    time.sleep(0.5)
    pgid = os.getpgid(proc.pid)
    
    # Kill it via our helper
    coworker_lib._kill_child(proc)
    
    # Verify both are dead
    # Wait a bit for reaping
    time.sleep(0.5)
    
    try:
        os.kill(proc.pid, 0)
        assert False, "Parent should be dead"
    except ProcessLookupError:
        pass
        
    try:
        # Check if the process group still exists
        os.killpg(pgid, 0)
        assert False, "Process group should be reaped"
    except (ProcessLookupError, PermissionError):
        pass


def test_worker_stop_refuses_unowned_pid(monkeypatch, capsys):
    monkeypatch.setattr(coworker_worker, "_read_pid", lambda: 4242)
    monkeypatch.setattr(coworker_worker, "_is_pid_alive", lambda pid: True)
    monkeypatch.setattr(coworker_worker, "_write_stop_signal", lambda: None)
    monkeypatch.setattr(coworker_worker, "_clear_pid", lambda: None)
    monkeypatch.setattr(coworker_worker, "_pid_looks_like_our_worker", lambda pid: False)

    with patch.object(coworker_worker.os, "kill") as mock_kill:
        rc = coworker_worker._stop_background()

    out = capsys.readouterr().out
    assert rc == 1
    assert "refusing to stop unmanaged pid" in out
    mock_kill.assert_not_called()


def test_worker_stop_allows_owned_pid(monkeypatch, capsys):
    monkeypatch.setattr(coworker_worker, "_read_pid", lambda: 4242)
    monkeypatch.setattr(coworker_worker, "_is_pid_alive", lambda pid: False)
    monkeypatch.setattr(coworker_worker, "_write_stop_signal", lambda: None)
    monkeypatch.setattr(coworker_worker, "_clear_pid", lambda: None)
    monkeypatch.setattr(coworker_worker, "_pid_looks_like_our_worker", lambda pid: True)

    with patch.object(coworker_worker.os, "kill") as mock_kill:
        rc = coworker_worker._stop_background()

    out = capsys.readouterr().out
    assert rc == 0
    assert "stopped: 4242" in out
    mock_kill.assert_not_called()


def test_pytest_ini_limits_collection_to_tests():
    config = REPO_ROOT / "pytest.ini"
    assert config.exists()

    text = config.read_text(encoding="utf-8")
    assert "testpaths = tests" in text
    assert "norecursedirs = ref .cowork" in text
