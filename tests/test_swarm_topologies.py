import pathlib
import sys
import pytest
import subprocess
import shutil
import os

# Bootstrap library path
REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "coworker-main" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coworker_lib
from test_coworker_worktree import repo_with_commit

def test_swarm_orchestrator_initialization(tmp_path):
    room_dir = tmp_path / "room"
    room_dir.mkdir()
    
    # Valid init
    orch = coworker_lib.SwarmOrchestrator(
        providers=["gemini", "ollama"],
        topology="star",
        room_dir=room_dir,
        task_scripts=SCRIPTS_DIR,
        synthesizer="gemini"
    )
    assert orch.topology == "star"
    assert orch.synthesizer == "gemini"

    # Invalid topology
    with pytest.raises(ValueError, match="Unknown topology"):
        coworker_lib.SwarmOrchestrator(
            providers=["gemini"],
            topology="invalid",
            room_dir=room_dir,
            task_scripts=SCRIPTS_DIR
        )

def test_swarm_orchestrator_flat_topology(tmp_path, monkeypatch):
    room_dir = tmp_path / "room"
    room_dir.mkdir()
    
    orch = coworker_lib.SwarmOrchestrator(
        providers=["p1", "p2"],
        topology="flat",
        room_dir=room_dir,
        task_scripts=SCRIPTS_DIR
    )
    
    def mock_run_single(self, name, instruction, paths, autonomous_context="", env_bundle=None, cwd=None):
        return name, 0, f"Output from {name}", ""
        
    monkeypatch.setattr(coworker_lib.SwarmOrchestrator, "_run_single", mock_run_single)
    
    results = orch.run("test instruction", [])
    assert "p1" in results
    assert "p2" in results
    assert results["p1"] == (0, "Output from p1", "")

def test_swarm_orchestrator_star_topology(tmp_path, monkeypatch):
    room_dir = tmp_path / "room"
    room_dir.mkdir()
    
    orch = coworker_lib.SwarmOrchestrator(
        providers=["leaf1", "leaf2"],
        topology="star",
        room_dir=room_dir,
        task_scripts=SCRIPTS_DIR,
        synthesizer="gemini"
    )
    
    call_log = []
    def mock_run_single(self, name, instruction, paths, autonomous_context="", env_bundle=None, cwd=None):
        call_log.append(name)
        coworker_lib.write_atomic_turn(self.room_dir, name, f"Content from {name}", len(call_log))
        return name, 0, f"Result from {name}", ""
        
    monkeypatch.setattr(coworker_lib.SwarmOrchestrator, "_run_single", mock_run_single)
    
    results = orch.run("test", [])
    
    assert len(call_log) == 3
    assert call_log[-1] == "gemini"
    assert "leaf1" in call_log
    assert "leaf2" in call_log

def test_swarm_orchestrator_mesh_topology(tmp_path, monkeypatch):
    room_dir = tmp_path / "room"
    room_dir.mkdir()
    
    orch = coworker_lib.SwarmOrchestrator(
        providers=["p1", "p2"],
        topology="mesh",
        room_dir=room_dir,
        task_scripts=SCRIPTS_DIR,
        rounds=2
    )
    
    call_log = []
    def mock_run_single(self, name, instruction, paths, autonomous_context="", env_bundle=None, cwd=None):
        call_log.append(name)
        coworker_lib.write_atomic_turn(self.room_dir, name, f"Turn from {name}", len(call_log))
        return name, 0, f"Result {name}", ""
        
    monkeypatch.setattr(coworker_lib.SwarmOrchestrator, "_run_single", mock_run_single)
    
    orch.run("test", [])
    
    assert len(call_log) == 4
    assert call_log == ["p1", "p2", "p1", "p2"]

def test_swarm_orchestrator_master_role(tmp_path, monkeypatch):
    room_dir = tmp_path / "room"
    room_dir.mkdir()
    
    # 1. Test explicit master
    orch = coworker_lib.SwarmOrchestrator(
        providers=["p1"],
        topology="star",
        room_dir=room_dir,
        task_scripts=SCRIPTS_DIR,
        synthesizer="master",
        master_provider="ollama"
    )
    assert orch.master_provider == "ollama"
    assert orch.synthesizer == "ollama"

    # 2. Test config fallback
    config_dir = tmp_path / ".cowork"
    config_dir.mkdir()
    (config_dir / "config.json").write_text('{"master": "goose"}', encoding="utf-8")
    
    # Ensure find_project_root returns our mock dir
    monkeypatch.setattr(coworker_lib, "find_project_root", lambda start=None: tmp_path)
    
    orch2 = coworker_lib.SwarmOrchestrator(
        providers=["p1"],
        topology="star",
        room_dir=room_dir,
        task_scripts=SCRIPTS_DIR,
        synthesizer="master"
    )
    assert orch2.master_provider == "goose"

def test_swarm_orchestrator_with_worktrees(repo_with_commit, monkeypatch):
    project_root = repo_with_commit
    room_dir = project_root / ".cowork" / "rooms" / "test-swarm-wt"
    room_dir.mkdir(parents=True, exist_ok=True)
    
    # Ensure find_project_root returns the real repo for the orchestrator
    monkeypatch.setattr(coworker_lib, "find_project_root", lambda start=None: project_root)

    orch = coworker_lib.SwarmOrchestrator(
        providers=["p1", "p2"],
        topology="flat",
        room_dir=room_dir,
        task_scripts=SCRIPTS_DIR,
        use_worktrees=True
    )
    
    cwds = []
    def mock_run_single(self, name, instruction, paths, autonomous_context="", env_bundle=None, cwd=None):
        # Verify existence DURING execution before cleanup
        if cwd and pathlib.Path(cwd).exists():
            cwds.append(str(cwd))
        return name, 0, f"Result from {name}", ""
        
    monkeypatch.setattr(coworker_lib, "_kill_child", lambda proc: None) # Avoid subprocess issues
    monkeypatch.setattr(coworker_lib.SwarmOrchestrator, "_run_single", mock_run_single)
    
    orch.run("test", [])
    
    assert len(cwds) == 2
    for path in cwds:
        assert "worktrees" in path
