import pathlib
import os
import subprocess
import pytest
import sys

# Bootstrap library path
REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "coworker-main" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coworker_lib
from test_coworker_hooks import repo_with_cowork

@pytest.fixture
def mock_project(tmp_path):
    project_root = tmp_path / "project"
    project_root.mkdir()
    (project_root / ".cowork").mkdir()
    coworker_lib.ensure_cowork_init(project_root)
    return project_root

def test_enforce_vault_raises_error_without_session(mock_project):
    # Ensure environment and thread-local are clean
    if "COWORK_SESSION_ID" in os.environ:
        del os.environ["COWORK_SESSION_ID"]
    coworker_lib._SESSION_STATE.active_session_id = None
    
    # Attempt to write a file - should fail
    test_file = mock_project / "denied.py"
    
    with pytest.raises(coworker_lib.SessionEnforcementError) as exc:
        coworker_lib.safe_file_write(test_file, "print('denied')")
    
    assert "Active session required" in str(exc.value)
    assert not test_file.exists()

def test_enforce_vault_allows_write_with_session(mock_project, monkeypatch):
    # 1. Start a session
    with coworker_lib.activate_session("test-session"):
        session_id = coworker_lib.log_session(
            schema="test",
            transcript="Session started",
            state={"task": "testing"},
            project_root=mock_project
        )
    
    # 2. Activate session via env var
    monkeypatch.setenv("COWORK_SESSION_ID", session_id)
    
    # 3. Attempt to write - should succeed
    test_file = mock_project / "allowed.py"
    coworker_lib.safe_file_write(test_file, "print('allowed')", project_root=mock_project)
    
    assert test_file.exists()
    assert test_file.read_text() == "print('allowed')"

def test_activate_session_context_manager(mock_project):
    test_file = mock_project / "context_allowed.py"
    
    with coworker_lib.activate_session("manual-session-123"):
        coworker_lib.safe_file_write(test_file, "print('context')", project_root=mock_project)
        
    assert test_file.exists()
    assert test_file.read_text() == "print('context')"

def test_automated_grounding_injects_if_no_proof(mock_project, monkeypatch):
    # 1. Setup a decision to search for
    with coworker_lib.activate_session("setup-session"):
        coworker_lib.update_consensus("d1", "Test Rule", "s1", 1.0, project_root=mock_project)
    
    # Wait for background indexing
    coworker_lib.CoworkBackgroundPool.get().shutdown(wait=True)
    coworker_lib.CoworkBackgroundPool._instance = None

    # 2. Activate session without proof
    monkeypatch.setattr(coworker_lib, "find_project_root", lambda start=None: mock_project)
    
    with coworker_lib.activate_session("session-no-proof"):
        # Verify search works
        search = coworker_lib.CoworkSearch(mock_project)
        results = search.search("Test Rule")
        assert len(results) > 0
    
        # 3. Render prompt
        payload = coworker_lib.PromptPayload(mode="analysis", primary_text="Test Rule")
        prompt = coworker_lib.render_analysis_prompt(payload)
    
    assert "GROUND TRUTH (Auto-Injected Search First)" in prompt
    assert "Test Rule" in prompt

def test_automated_grounding_silent_if_proof_exists(mock_project, monkeypatch):
    # 1. Activate session
    sid = "session-with-proof"
    monkeypatch.setattr(coworker_lib, "find_project_root", lambda start=None: mock_project)
    
    with coworker_lib.activate_session(sid):
        # 2. Mark search performed
        coworker_lib.mark_search_performed(sid, "query", ["d1"], project_root=mock_project)
        
        # 3. Render prompt
        payload = coworker_lib.PromptPayload(mode="analysis", primary_text="something")
        prompt = coworker_lib.render_analysis_prompt(payload)
    
    assert "GROUND TRUTH (Auto-Injected Search First)" not in prompt

def test_audit_detects_unledgered_commit(repo_with_cowork, monkeypatch):
    # Use repo_with_cowork fixture which has a real git repo
    root = repo_with_cowork
    monkeypatch.setattr(coworker_lib, "find_project_root", lambda start=None: root)

    # 1. Make a 'silent' change to a sensitive file and commit it
    lib_path = root / "skills" / "coworker-main" / "scripts" / "coworker_lib.py"
    lib_path.parent.mkdir(parents=True, exist_ok=True)
    lib_path.write_text("# Silent modification", encoding="utf-8")
    
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    # Bypass the pre-commit hook we just installed!
    subprocess.run(["git", "commit", "-m", "silent change", "--no-verify"], cwd=root, check=True)
    
    # 2. Run the auditor
    auditor = coworker_lib.CoworkTDDAuditor(root)
    gaps = auditor.audit_commit_drift(limit=1)
    
    # 3. Verify it found the gap
    assert len(gaps) == 1
    assert gaps[0]["gap_type"] == "decision-not-ledgered"
    assert "silent change" in gaps[0]["description"]
