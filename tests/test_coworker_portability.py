import pathlib
import sys
import pytest
import os
import json

# Bootstrap library path
REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "coworker-main" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coworker_lib

def test_path_normalization_to_posix():
    # Verify that paths are normalized to POSIX style regardless of input
    win_path = "subdir\\file.txt"
    posix_path = "subdir/file.txt"
    
    norm = coworker_lib.normalize_path_to_posix(win_path)
    assert norm == posix_path
    
    norm2 = coworker_lib.normalize_path_to_posix(posix_path)
    assert norm2 == posix_path

def test_gap_registry_normalizes_paths(tmp_path):
    # Verify gaps.jsonl stores POSIX paths even if provided with Windows separators
    project_root = tmp_path / "project"
    project_root.mkdir()
    (project_root / ".cowork").mkdir()
    
    registry = coworker_lib.CoworkGapRegistry(project_root)
    
    # Use Windows-style separator (explicitly string-based to bypass local OS behavior)
    win_path_str = "src\\main.py"
    
    registry.record_gap(
        path=win_path_str,
        gap_type="test_gap",
        severity="low",
        session_id="s1",
        description="test"
    )
    
    ledger_path = project_root / ".cowork" / "gaps.jsonl"
    line = ledger_path.read_text().splitlines()[-1]
    entry = json.loads(line)
    
    # Should be stored with /
    assert entry["path"] == "src/main.py"

def test_platform_aware_process_flags():
    # Verify we get the correct flags for the current OS
    flags = coworker_lib.get_subprocess_platform_flags()
    
    if os.name == "nt":
        import subprocess
        assert flags.get("creationflags") == subprocess.CREATE_NEW_PROCESS_GROUP
        assert "preexec_fn" not in flags
    else:
        assert flags.get("preexec_fn") == os.setsid
        assert "creationflags" not in flags
