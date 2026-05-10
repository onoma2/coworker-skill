import pathlib
import sys
import pytest
import json

# Bootstrap library path
REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "coworker-main" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coworker_lib

def test_cowork_consensus_terminal_node_retrieval(tmp_path):
    project_root = tmp_path
    cowork_dir = project_root / ".cowork"
    cowork_dir.mkdir()
    
    # 1. Linear chain: d1 -> d2 -> d3
    ledger = [
        {"id": "d1", "decision": "Rule 1", "session": "s1", "phase": "commit", "timestamp": "2026-05-10T10:00:00"},
        {"id": "d2", "decision": "Rule 1 evolved", "session": "s2", "phase": "commit", "timestamp": "2026-05-10T10:05:00", "supersedes": ["d1"]},
        {"id": "d3", "decision": "Rule 1 finalized", "session": "s3", "phase": "commit", "timestamp": "2026-05-10T10:10:00", "supersedes": ["d2"]}
    ]
    ledger_path = cowork_dir / "consensus.jsonl"
    with open(ledger_path, "w") as f:
        for entry in ledger:
            f.write(json.dumps(entry) + "\n")
            
    consensus = coworker_lib.CoworkConsensus(project_root)
    terminals = consensus.get_terminal_decisions()
    
    # Only d3 should be terminal
    assert len(terminals) == 1
    assert terminals[0]["id"] == "d3"

def test_cowork_consensus_forking_and_merging(tmp_path):
    project_root = tmp_path
    cowork_dir = project_root / ".cowork"
    cowork_dir.mkdir()
    
    # Fork: d1 -> d2, d1 -> d3
    # Merge: d2, d3 -> d4
    ledger = [
        {"id": "d1", "decision": "Root", "session": "s1", "phase": "commit", "timestamp": "2026-05-10T10:00:00"},
        {"id": "d2", "decision": "Fork A", "session": "s2", "phase": "commit", "timestamp": "2026-05-10T10:05:00", "supersedes": ["d1"]},
        {"id": "d3", "decision": "Fork B", "session": "s3", "phase": "commit", "timestamp": "2026-05-10T10:10:00", "supersedes": ["d1"]},
    ]
    ledger_path = cowork_dir / "consensus.jsonl"
    with open(ledger_path, "w") as f:
        for entry in ledger:
            f.write(json.dumps(entry) + "\n")
            
    consensus = coworker_lib.CoworkConsensus(project_root)
    terminals = consensus.get_terminal_decisions()
    
    # Both d2 and d3 are terminal (fork)
    assert len(terminals) == 2
    ids = {t["id"] for t in terminals}
    assert ids == {"d2", "d3"}
    
    # Now merge them
    with open(ledger_path, "a") as f:
        f.write(json.dumps({"id": "d4", "decision": "Merge", "session": "s4", "phase": "commit", "timestamp": "2026-05-10T10:15:00", "supersedes": ["d2", "d3"]}) + "\n")
        
    terminals = consensus.get_terminal_decisions()
    assert len(terminals) == 1
    assert terminals[0]["id"] == "d4"

def test_cowork_consensus_cycle_detection(tmp_path, monkeypatch):
    project_root = tmp_path
    cowork_dir = project_root / ".cowork"
    cowork_dir.mkdir()
    (cowork_dir / "consensus").mkdir()
    (cowork_dir / "config.json").write_text('{"models": {}, "roles": {}}', encoding="utf-8")
    monkeypatch.setattr(coworker_lib, "find_project_root", lambda start=None: project_root)
    
    # Create chain d1 -> d2
    coworker_lib.update_consensus("d1", "Rule 1", "s1", 1.0)
    coworker_lib.update_consensus("d2", "Rule 2", "s2", 1.0, supersedes=["d1"])
    
    # Verify graph state
    dag = coworker_lib.CoworkConsensus(project_root)
    assert "d1" in dag._entries
    assert "d2" in dag._entries
    assert "d1" in dag._entries["d2"]["supersedes"]

    # Attempt d1 -> d2 (cycle)
    # d2 supersedes d1. If d1 supersedes d2, we have d1 -> d2 -> d1.
    with pytest.raises(ValueError, match="Circular supersession detected"):
        coworker_lib.update_consensus("d1", "Rule 1 updated", "s3", 1.0, supersedes=["d2"])

def test_cowork_consensus_visual_index(tmp_path, monkeypatch):
    project_root = tmp_path
    cowork_dir = project_root / ".cowork"
    cowork_dir.mkdir()
    (cowork_dir / "consensus").mkdir()
    (cowork_dir / "config.json").write_text('{"models": {}, "roles": {}}', encoding="utf-8")
    monkeypatch.setattr(coworker_lib, "find_project_root", lambda start=None: project_root)

    # d1 -> d2
    coworker_lib.update_consensus("d1", "Rule 1", "s1", 1.0)
    coworker_lib.update_consensus("d2", "Rule 1 evolved", "s2", 1.0, supersedes=["d1"])

    # Wait for background pool to finish indexing
    coworker_lib.CoworkBackgroundPool.get().shutdown(wait=True)
    # Re-init for other tests (it's a singleton, but shutdown marks it as unusable)
    coworker_lib.CoworkBackgroundPool._instance = None

    index_path = cowork_dir / "consensus" / "Index.md"

    content = index_path.read_text(encoding="utf-8")
    
    # Should show the chain
    assert "- [[consensus/d2]] Rule 1 evolved" in content
    assert "  └─ [[consensus/d1]] Rule 1" in content
