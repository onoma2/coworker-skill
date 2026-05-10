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

@pytest.fixture
def repo_with_cowork(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "init"], cwd=root, check=True)
    (root / "README.md").write_text("# Test Repo", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-m", "initial"], cwd=root, check=True)
    
    # ensure_cowork_init installs the hook
    coworker_lib.ensure_cowork_init(root)
    return root

def test_hook_installation(repo_with_cowork):
    hook_path = repo_with_cowork / ".git" / "hooks" / "pre-commit"
    assert hook_path.exists()
    assert os.access(hook_path, os.X_OK)
    
    content = hook_path.read_text()
    assert "coworker-worker.py" in content
    assert "validate --staged" in content
    assert ".venv/bin/python" in content
    assert "pyenv which python3" in content
    assert 'python_cmd="$(command -v python3)"' in content

def test_validator_detects_consensus_mismatch(repo_with_cowork, monkeypatch):
    root = repo_with_cowork
    # Mock project root for internal library calls
    monkeypatch.setattr(coworker_lib, "find_project_root", lambda start=None: root)

    # 1. Create a valid consensus entry
    coworker_lib.update_consensus(
        decision_id="d1",
        decision="Original Decision",
        session_id="s1",
        confidence=1.0
    )
    
    # 2. Tamper with the note file manually
    note_path = root / ".cowork" / "consensus" / "d1.md"
    note_path.write_text("---\nid: d1\nschema: consensus\n---\nTampered Decision", encoding="utf-8")
    
    # 3. Stage the tampered note
    subprocess.run(["git", "add", ".cowork/consensus/d1.md"], cwd=root, check=True)
    
    validator = coworker_lib.CoworkValidator(root)
    issues = validator.validate_staged()
    
    assert any("Consensus note does not match" in i.message for i in issues)

def test_validator_detects_stale_file(repo_with_cowork, monkeypatch):
    root = repo_with_cowork
    monkeypatch.setattr(coworker_lib, "find_project_root", lambda start=None: root)

    test_file = root / "code.py"
    test_file.write_text("print('stable')", encoding="utf-8")
    subprocess.run(["git", "add", "code.py"], cwd=root, check=True)
    
    # Modify the file in the working tree without staging (making it stale)
    test_file.write_text("print('unstable')", encoding="utf-8")
    
    validator = coworker_lib.CoworkValidator(root)
    issues = validator.validate_staged()
    
    assert any("Stale file" in i.message for i in issues)

def test_validator_rejects_missing_tdd_transcript(repo_with_cowork, monkeypatch):
    root = repo_with_cowork
    monkeypatch.setattr(coworker_lib, "find_project_root", lambda start=None: root)

    # 1. Log a task session without a transcript
    session_id = coworker_lib.log_session(
        schema="task",
        transcript="Code was generated",
        state={"task": "do something"},
        project_root=root
    )
    
    # 2. Stage the session note
    subprocess.run(["git", "add", f".cowork/sessions/{session_id}.md"], cwd=root, check=True)
    
    validator = coworker_lib.CoworkValidator(root)
    issues = validator.validate_staged()
    
    assert any("Missing Verification Transcript" in i.message for i in issues)
