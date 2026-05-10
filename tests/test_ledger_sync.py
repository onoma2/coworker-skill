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

def test_ledger_sync_prevents_recursion(dual_repos):
    repo_a, repo_b = dual_repos
    config_a = coworker_lib.load_config(repo_a)
    rid_a = config_a["repo_id"]
    
    # 1. Create a decision in Repo B that looks like it originated from Repo A
    coworker_lib.update_consensus(
        decision_id="d_fake", 
        decision="Fake", 
        session_id="s1", 
        confidence=1.0, 
        project_root=repo_b
    )
    
    # Modify the entry in B to have Repo A's origin
    ledger_b = repo_b / ".cowork" / "consensus.jsonl"
    line = ledger_b.read_text().splitlines()[-1]
    entry = json.loads(line)
    entry["origin_repo"] = rid_a
    entry["entry_hash"] = coworker_lib.compute_merkle_hash(entry) # Update hash
    ledger_b.write_text(json.dumps(entry) + "\n")
    
    # 2. Sync Repo A from Repo B
    merger_a = coworker_lib.ConsensusMerger(repo_a)
    stats = merger_a.merge_foreign_ledger(ledger_b)
    
    # Should skip because origin_repo == local_repo_id
    assert stats["imported"] == 0
    assert stats["skipped"] == 1

def test_sync_script_handles_remotes(tmp_path, monkeypatch):
    # Mocking git fetch/show is complex, so let's mock the internal fetch_remote_ledger function
    local_repo = tmp_path / "local"
    local_repo.mkdir()
    coworker_lib.ensure_cowork_init(local_repo)
    
    # Create a fake foreign ledger
    foreign_ledger = tmp_path / "foreign_consensus.jsonl"
    e = {
        "id": "remote_d1", "decision": "From Remote", "session": "s1", "confidence": 1.0,
        "sequence_id": 1, "origin_repo": "remote_repo", "parent_hashes": [], "phase": "commit"
    }
    e["entry_hash"] = coworker_lib.compute_merkle_hash(e)
    foreign_ledger.write_text(json.dumps(e) + "\n")
    
    # Mock the git interaction
    def mock_fetch(remote_url, branch="main"):
        return foreign_ledger
        
    monkeypatch.setattr(coworker_lib, "fetch_remote_ledger", mock_fetch)
    monkeypatch.setattr(coworker_lib, "find_project_root", lambda start=None: local_repo)
    
    # Run sync tool with a dummy remote URL
    import importlib.util
    spec = importlib.util.spec_from_file_location("coworker_sync", str(SCRIPTS_DIR / "coworker-sync.py"))
    coworker_sync = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(coworker_sync)
    sync_main = coworker_sync.main
    
    # Simulate CLI call
    sync_main(["--from", "git@github.com:user/repo.git"])
    
    # Verify local repo has the remote decision
    dag = coworker_lib.CoworkConsensus(local_repo)
    assert any(t["id"] == "remote_d1" for t in dag.get_terminal_decisions())
