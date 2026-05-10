import pathlib
import sys
import pytest
import subprocess
import os
import shutil

# Bootstrap library path
REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "coworker-main" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coworker_lib

def test_build_codex_env_isolates_state(tmp_path):
    project_root = tmp_path / "project"
    project_root.mkdir()
    (project_root / ".cowork").mkdir()
    
    # Mock find_project_root to use our temp project
    def mock_find_project_root(start=None):
        return project_root
    
    import unittest.mock
    with unittest.mock.patch("coworker_lib.find_project_root", side_of_effect=mock_find_project_root):
        env_bundle = coworker_lib.build_codex_env("codex")
        
        assert env_bundle.base_dir.exists()
        assert "XDG_STATE_HOME" in env_bundle.env
        assert "CODEX_CONFIG_DIR" in env_bundle.env
        assert str(env_bundle.base_dir) in env_bundle.env["XDG_STATE_HOME"]
        
        # Cleanup
        shutil.rmtree(env_bundle.base_dir)

def test_recursion_guard_aborts_loop(monkeypatch, capsys):
    # Set the environment variable to simulate a loop
    monkeypatch.setenv("COWORKER_LEVEL", "2")
    
    # We'll test this in a hypothetical entry point function or similar
    # For now, let's assume we add a check_recursion_guard helper
    with pytest.raises(SystemExit) as exc:
        coworker_lib.check_recursion_guard()
    assert exc.value.code == 1
    
    captured = capsys.readouterr()
    assert "Self-Recursion Loop Detected" in captured.err

def test_classify_codex_failure():
    # Test quota exceeded
    failure = coworker_lib.classify_provider_failure("codex", 1, "", "Error: Quota exceeded for this period")
    assert failure == "provider"
    
    # Test missing model
    failure = coworker_lib.classify_provider_failure("codex", 1, "", "Error: Model 'invalid' not found")
    assert failure == "provider"
    
    # Test generic failure
    failure = coworker_lib.classify_provider_failure("codex", 1, "", "Some other error")
    assert failure == "runtime"
