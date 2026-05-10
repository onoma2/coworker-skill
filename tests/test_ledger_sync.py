import pathlib
import sys
import pytest
import subprocess
import shutil
import json

# Bootstrap library path
REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "coworker-main" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coworker_lib

@pytest.fixture
def dual_repos(tmp_path):
    repo_a = tmp_path / "repo_a"
    repo_b = tmp_path / "repo_b"
    repo_a.mkdir()
    repo_b.mkdir()
    
    coworker_lib.ensure_cowork_init(repo_a)
    coworker_lib.ensure_cowork_init(repo_b)
    
    return repo_a, repo_b

def test_ledger_sync_merges_new_decisions(dual_repos):
    repo_a, repo_b = dual_repos
    
    # 1. Create decision in Repo A
    coworker_lib.update_consensus("d_a", "Decision in A", "s1", 1.0, project_root=repo_a)
    
    # 2. Sync Repo B from Repo A
    merger = coworker_lib.ConsensusMerger(repo_b)
    stats = merger.merge_foreign_ledger(repo_a / ".cowork" / "consensus.jsonl")
    
    assert stats["imported"] == 1
    
    # 3. Verify B has the decision
    dag_b = coworker_lib.CoworkConsensus(repo_b)
    terminals = dag_b.get_terminal_decisions()
    assert any(t["id"] == "d_a" for t in terminals)

def test_ledger_sync_resolves_cross_repo_supersession(dual_repos):
    repo_a, repo_b = dual_repos
    
    # 1. Decision in A
    coworker_lib.update_consensus("d1", "Standard Rule", "s1", 1.0, project_root=repo_a)
    
    # 2. Sync B from A
    merger_b = coworker_lib.ConsensusMerger(repo_b)
    merger_b.merge_foreign_ledger(repo_a / ".cowork" / "consensus.jsonl")
    
    # 3. Decision in B supersedes A
    coworker_lib.update_consensus("d2", "Evolved Rule", "s2", 1.0, supersedes=["d1"], project_root=repo_b)
    
    # 4. Sync A from B
    merger_a = coworker_lib.ConsensusMerger(repo_a)
    stats = merger_a.merge_foreign_ledger(repo_b / ".cowork" / "consensus.jsonl")
    
    assert stats["imported"] == 1
    
    # 5. Verify A has d2 as the only terminal for that topic
    dag_a = coworker_lib.CoworkConsensus(repo_a)
    terminals = dag_a.get_terminal_decisions()
    assert any(t["id"] == "d2" for t in terminals)
    assert not any(t["id"] == "d1" for t in terminals) # d1 should be superseded

def test_ledger_sync_quarantines_unproven_lineage(dual_repos):
    repo_a, repo_b = dual_repos
    
    # 1. Decision d2 in Repo A supersedes d1 (which we won't sync yet)
    # Manually write d2 to A's ledger but make it supersede d1
    ledger_a = repo_a / ".cowork" / "consensus.jsonl"
    e2 = {
        "id": "d2", "decision": "Child", "session": "s1", "confidence": 1.0, 
        "sequence_id": 2, "origin_repo": "repo_a", "parent_hashes": ["fake_hash_d1"],
        "supersedes": ["d1"], "phase": "commit"
    }
    e2["entry_hash"] = coworker_lib.compute_merkle_hash(e2)
    with open(ledger_a, "a") as f:
        f.write(json.dumps(e2) + "\n")
        
    # 2. Sync B from A
    merger = coworker_lib.ConsensusMerger(repo_b)
    stats = merger.merge_foreign_ledger(ledger_a)
    
    # d2 should be quarantined because its parent 'fake_hash_d1' is missing in B
    assert stats["imported"] == 0
    assert stats["quarantined"] == 1
