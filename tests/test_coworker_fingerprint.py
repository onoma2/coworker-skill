import pathlib
import sys
import pytest
import json
import hashlib

# Bootstrap library path
REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "coworker-main" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coworker_lib

@pytest.fixture
def mock_project(tmp_path):
    project_root = tmp_path / "project"
    project_root.mkdir()
    (project_root / ".cowork").mkdir()
    coworker_lib.ensure_cowork_init(project_root)
    return project_root

def test_compute_merkle_hash_is_deterministic():
    entry = {
        "id": "d1",
        "decision": "Test",
        "timestamp": "2026-05-10T10:00:00",
        "parent_hashes": ["abc", "def"]
    }
    h1 = coworker_lib.compute_merkle_hash(entry)
    h2 = coworker_lib.compute_merkle_hash(entry)
    assert h1 == h2
    assert isinstance(h1, str)
    assert len(h1) == 64 # SHA-256

def test_update_consensus_injects_hashes(mock_project):
    # 1. Create root decision
    coworker_lib.update_consensus("d1", "Root", "s1", 1.0, project_root=mock_project)
    
    ledger_path = mock_project / ".cowork" / "consensus.jsonl"
    line1 = ledger_path.read_text().splitlines()[-1]
    e1 = json.loads(line1)
    
    assert "entry_hash" in e1
    assert e1["parent_hashes"] == []
    
    # 2. Create child decision
    coworker_lib.update_consensus("d2", "Child", "s1", 1.0, supersedes=["d1"], project_root=mock_project)
    line2 = ledger_path.read_text().splitlines()[-1]
    e2 = json.loads(line2)
    
    assert "entry_hash" in e2
    assert e2["parent_hashes"] == [e1["entry_hash"]]
    assert e1["entry_hash"] != e2["entry_hash"]

def test_load_graph_detects_forks(mock_project):
    # Simulate a split-brain where two repos use same ID but different content
    ledger_path = mock_project / ".cowork" / "consensus.jsonl"
    
    e1 = {
        "id": "d10", "decision": "Decision A", "session": "s1", "confidence": 1.0, 
        "sequence_id": 1, "origin_repo": "repo_a", "entry_hash": "hash_a", "parent_hashes": [],
        "phase": "commit"
    }
    e2 = {
        "id": "d10", "decision": "Decision B", "session": "s2", "confidence": 1.0, 
        "sequence_id": 1, "origin_repo": "repo_b", "entry_hash": "hash_b", "parent_hashes": [],
        "phase": "commit"
    }
    
    with open(ledger_path, "w") as f:
        f.write(json.dumps(e1) + "\n")
        f.write(json.dumps(e2) + "\n")
        
    consensus = coworker_lib.CoworkConsensus(mock_project)
    # This should not throw, but should allow retrieving both or flagging conflict
    terminals = consensus.get_terminal_decisions()
    
    # In a fork, both are terminal until resolved
    ids = [t["id"] for t in terminals]
    assert "d10" in ids
    # How to handle the data structure for forks? 
    # Current design: keep all terminals.
    assert len(terminals) == 2
