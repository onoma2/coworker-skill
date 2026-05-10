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

@pytest.fixture
def mock_project(tmp_path):
    project_root = tmp_path / "project"
    project_root.mkdir()
    (project_root / ".cowork").mkdir()
    return project_root

def test_get_coworker_guidelines_merges_fragments(mock_project, monkeypatch):
    # 1. Setup base AGENTS.md
    (mock_project / ".cowork" / "AGENTS.md").write_text("- Rule 1: Core", encoding="utf-8")
    
    # 2. Setup fragments dir
    instr_d = mock_project / ".cowork" / "instructions.d"
    instr_d.mkdir()
    (instr_d / "01-test.md").write_text("- Rule 2: Learned", encoding="utf-8")
    
    # Mock project root
    monkeypatch.setattr(coworker_lib, "find_project_root", lambda start=None: mock_project)
    
    guidelines = coworker_lib.get_coworker_guidelines_text()
    
    assert "Rule 1: Core" in guidelines
    assert "Rule 2: Learned" in guidelines

def test_retrospective_identifies_failure_pattern(mock_project, monkeypatch):
    registry = coworker_lib.CoworkGapRegistry(mock_project)
    
    # Simulate repeated timeouts for codex
    for i in range(3):
        registry.record_gap(
            path="some/file.py",
            gap_type="timeout",
            severity="critical",
            session_id=f"2026-05-10-task-codex-{i}",
            description="codex timed out"
        )
        
    retro = coworker_lib.CoworkRetrospective(mock_project)
    patterns = retro.mine_failure_patterns()
    
    assert "timeout" in patterns
    assert "codex" in patterns["timeout"]
    assert patterns["timeout"]["codex"]["count"] >= 3

def test_retrospective_proposes_fragment(mock_project, monkeypatch):
    retro = coworker_lib.CoworkRetrospective(mock_project)
    
    # Manually trigger a proposal
    retro.propose_correction(
        pattern_id="codex-timeout",
        instruction="For Codex, always use --timeout-sec 600",
        source_sessions=["session-1", "session-2"]
    )
    
    fragment_path = mock_project / ".cowork" / "instructions.d" / "codex-timeout.md"
    assert fragment_path.exists()
    
    text = fragment_path.read_text(encoding="utf-8")
    assert "For Codex, always use --timeout-sec 600" in text
    assert "session-1" in text
