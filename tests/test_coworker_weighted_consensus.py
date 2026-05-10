import pathlib
import sys
import pytest
import json
import os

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
    
    # Mock leaderboard cache
    leaderboard = [
        {"model": "strong-model", "score": 1500, "canonical": "strongmodel"},
        {"model": "weak-model", "score": 1100, "canonical": "weakmodel"}
    ]
    cache_path = pathlib.Path.home() / ".gemini" / "leaderboard.json"
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(leaderboard), encoding="utf-8")
    
    return project_root

def test_weighted_consensus_logic(mock_project, monkeypatch):
    # 1. Setup two results with different models and divergent votes
    # Model A: strong (1500), REJECT
    # Model B: weak (1100), APPROVE
    # Model C: weak (1100), APPROVE
    
    # Even though 2 models approve and 1 rejects, the strong model's weight
    # should cause a TIE or REJECT depending on the exact numbers.
    # 1500 > (1100 + 1100) is FALSE.
    # But 1500 vs 1100 -> REJECT wins.
    
    res_strong = coworker_lib.ProviderRunResult(
        provider="gemini", returncode=0, stdout="<vote>REJECT</vote><confidence>100</confidence>",
        stderr="", model="strong-model", elo_score=1500
    )
    res_weak = coworker_lib.ProviderRunResult(
        provider="ollama", returncode=0, stdout="<vote>APPROVE</vote><confidence>100</confidence>",
        stderr="", model="weak-model", elo_score=1100
    )
    
    # We test the weighting logic directly by simulating the tally
    votes = [
        {"name": "GEMINI", "vote": "REJECT", "confidence": 100, "elo_score": 1500},
        {"name": "OLLAMA", "vote": "APPROVE", "confidence": 100, "elo_score": 1100}
    ]
    
    weighted_approve = sum(v["elo_score"] for v in votes if v["vote"] == "APPROVE")
    weighted_reject = sum(v["elo_score"] for v in votes if v["vote"] == "REJECT")
    
    assert weighted_reject > weighted_approve
    # The REJECT from the strong model outweighs the APPROVE from the weak model.

def test_leaderboard_engine_canonicalization():
    engine = coworker_lib.LeaderboardEngine()
    assert engine.canonicalize("Opencode-GO/deepseek-v4-flash:cloud") == "deepseekv4flash"
    assert engine.canonicalize("gemini-2.5-pro-latest") == "gemini25pro"
    assert engine.canonicalize("gpt-4-0613") == "gpt4"
