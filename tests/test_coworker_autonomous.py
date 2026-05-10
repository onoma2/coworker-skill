import pathlib
import sys
import pytest
import time
import threading
import json

# Bootstrap library path
REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "coworker-main" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coworker_lib

def test_background_pool_singleton():
    pool1 = coworker_lib.CoworkBackgroundPool()
    pool2 = coworker_lib.CoworkBackgroundPool()
    assert pool1 is pool2

def test_background_pool_executes_async():
    pool = coworker_lib.CoworkBackgroundPool()
    
    execution_marker = threading.Event()
    
    def slow_task():
        time.sleep(0.2)
        execution_marker.set()
        
    start_time = time.monotonic()
    pool.submit(slow_task)
    end_time = time.monotonic()
    
    # Pool.submit should return almost instantly
    assert end_time - start_time < 0.1
    assert not execution_marker.is_set()
    
    # Wait for task to complete
    assert execution_marker.wait(timeout=1.0)
    assert execution_marker.is_set()

def test_watcher_detects_changes(tmp_path, monkeypatch):
    project_root = tmp_path / "project"
    project_root.mkdir()
    cowork_dir = project_root / ".cowork"
    cowork_dir.mkdir()
    
    # Mock index rebuild
    rebuild_called = threading.Event()
    def mock_rebuild():
        rebuild_called.set()
        
    # Instantiate watcher pointing to the fake vault
    watcher = coworker_lib.CoworkWatcher(
        vault_dir=cowork_dir, 
        rebuild_fn=mock_rebuild,
        poll_interval=0.1,
        debounce_seconds=0.1
    )
    watcher.start()
    
    try:
        # Create a new file in vault
        (cowork_dir / "test.md").write_text("# Test", encoding="utf-8")
        
        # Watcher should detect and call rebuild
        assert rebuild_called.wait(timeout=1.0)
    finally:
        watcher.stop()

def test_watchdog_detects_stall(tmp_path):
    gaps_path = tmp_path / "gaps.jsonl"
    
    # 30s threshold is too long for test, use 0.1s
    watchdog = coworker_lib.VaultWatchdog(
        gaps_path=gaps_path,
        silent_after_seconds=0.1,
        poll_interval=0.05
    )
    
    watchdog.start()
    try:
        # Register a worker and send a heartbeat
        watchdog.heartbeat("test-worker")
        
        # Wait for it to stall
        time.sleep(0.3)
        
        # Check gaps.jsonl
        assert gaps_path.exists()
        lines = gaps_path.read_text().splitlines()
        assert len(lines) >= 1
        gap = json.loads(lines[0])
        assert gap["worker_id"] == "test-worker"
        assert gap["reason"] == "silent_worker"
        
    finally:
        watchdog.stop()
