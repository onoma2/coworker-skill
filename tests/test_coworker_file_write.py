import pathlib
import sys
import pytest
import subprocess
import os

# Bootstrap library path
REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "coworker-main" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coworker_lib

@pytest.fixture
def clean_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init"], cwd=repo, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo)
    
    file_path = repo / "test.txt"
    file_path.write_text("original", encoding="utf-8")
    subprocess.run(["git", "add", "test.txt"], cwd=repo)
    subprocess.run(["git", "commit", "-m", "initial"], cwd=repo)
    
    return repo

def test_safe_file_write_allows_clean_file(clean_repo):
    file_path = clean_repo / "test.txt"
    
    # Should write successfully
    coworker_lib.safe_file_write(file_path, "new content", project_root=clean_repo)
    
    assert file_path.read_text(encoding="utf-8") == "new content"

def test_safe_file_write_aborts_on_dirty_file(clean_repo):
    file_path = clean_repo / "test.txt"
    
    # Make the file dirty
    file_path.write_text("dirty content", encoding="utf-8")
    
    # Should raise an error and NOT overwrite
    with pytest.raises(coworker_lib.StaleFileError, match="uncommitted changes"):
        coworker_lib.safe_file_write(file_path, "agent content", project_root=clean_repo)
        
    assert file_path.read_text(encoding="utf-8") == "dirty content"

def test_safe_file_write_allows_new_untracked_file(clean_repo):
    file_path = clean_repo / "new.txt"
    
    # Should write successfully because it doesn't exist yet
    coworker_lib.safe_file_write(file_path, "new content", project_root=clean_repo)
    
    assert file_path.read_text(encoding="utf-8") == "new content"
