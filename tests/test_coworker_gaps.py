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

def test_cowork_gap_registry_records_and_retrieves(tmp_path):
    project_root = tmp_path
    (project_root / ".cowork").mkdir()
    
    registry = coworker_lib.CoworkGapRegistry(project_root)
    
    # Record a gap
    registry.record_gap(
        path="skills/coworker-main/scripts/coworker_lib.py",
        gap_type="test-coverage",
        severity="warning",
        session_id="session-456",
        description="Missing tests for search indexing."
    )
    
    ledger_path = project_root / ".cowork" / "gaps.jsonl"
    assert ledger_path.exists()
    
    # Verify content
    line = ledger_path.read_text(encoding="utf-8").strip()
    data = json.loads(line)
    assert data["path"] == "skills/coworker-main/scripts/coworker_lib.py"
    assert data["session"] == "session-456"
    assert data["severity"] == "warning"

    # Retrieve gaps
    gaps = registry.get_all_gaps()
    assert len(gaps) == 1
    assert gaps[0]["gap_type"] == "test-coverage"
