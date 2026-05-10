import pathlib
import sys
import pytest
import os
import shutil

# Bootstrap library path
REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "coworker-main" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coworker_lib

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

    # Missing synthesizer for star
    with pytest.raises(ValueError, match="star topology requires a synthesizer provider"):
        coworker_lib.SwarmOrchestrator(
            providers=["gemini"],
            topology="star",
            room_dir=room_dir,
            task_scripts=SCRIPTS_DIR,
            synthesizer=None
        )

def test_swarm_orchestrator_flat_topology(tmp_path, monkeypatch):
    # We will mock _run_single to avoid real LLM calls
    room_dir = tmp_path / "room"
    room_dir.mkdir()
    
    orch = coworker_lib.SwarmOrchestrator(
        providers=["p1", "p2"],
        topology="flat",
        room_dir=room_dir,
        task_scripts=SCRIPTS_DIR
    )
    
    def mock_run_single(self, name, instruction, paths, autonomous_context="", env_bundle=None):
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
    def mock_run_single(self, name, instruction, paths, autonomous_context="", env_bundle=None):
        call_log.append(name)
        # Simulate room context update (normally done in _run_single if rc=0)
        coworker_lib.write_atomic_turn(self.room_dir, name, f"Content from {name}", len(call_log))
        return name, 0, f"Result from {name}", ""
        
    monkeypatch.setattr(coworker_lib.SwarmOrchestrator, "_run_single", mock_run_single)
    
    results = orch.run("test", [])
    
    # In star, leaves run first, then synthesizer
    # Since we used ThreadPoolExecutor for leaves, their order might vary, but gemini should be LAST.
    assert len(call_log) == 3
    assert call_log[-1] == "gemini"
    assert "leaf1" in call_log
    assert "leaf2" in call_log
    
    # Verify room context was readable by synthesizer
    # (The actual synthesizer turn in our mock just logs its name)
    assert (room_dir / "001_leaf1.md").exists() or (room_dir / "001_leaf2.md").exists()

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
    def mock_run_single(self, name, instruction, paths, autonomous_context="", env_bundle=None):
        call_log.append(name)
        # Simulate turn writing
        coworker_lib.write_atomic_turn(self.room_dir, name, f"Turn from {name}", len(call_log))
        return name, 0, f"Result {name}", ""
        
    monkeypatch.setattr(coworker_lib.SwarmOrchestrator, "_run_single", mock_run_single)
    
    orch.run("test", [])
    
    # Mesh with 2 providers and 2 rounds = 4 sequential calls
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
    assert orch._script_map["synthesizer"] == "ask-ollama.py"

    # 2. Test config fallback
    # Create a fake config
    config_dir = tmp_path / ".cowork"
    config_dir.mkdir()
    (config_dir / "config.json").write_text('{"master": "goose"}', encoding="utf-8")
    monkeypatch.setattr(coworker_lib, "ensure_cowork_init", lambda start=None: config_dir.parent)
    
    orch2 = coworker_lib.SwarmOrchestrator(
        providers=["p1"],
        topology="star",
        room_dir=room_dir,
        task_scripts=SCRIPTS_DIR,
        synthesizer="master"
    )
    assert orch2.master_provider == "goose"
    assert orch2.synthesizer == "goose"
    assert orch2._script_map["synthesizer"] == "ask-goose.py"
