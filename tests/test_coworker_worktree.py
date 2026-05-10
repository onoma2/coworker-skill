import pathlib
import sys
import pytest
import subprocess
import shutil
import unittest.mock

# Bootstrap library path
REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "coworker-main" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coworker_lib

@pytest.fixture
def repo_with_commit(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init"], cwd=repo, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo)
    (repo / "README.md").write_text("initial", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo)
    subprocess.run(["git", "commit", "-m", "initial"], cwd=repo)
    return repo

def test_worktree_manager_create_and_remove(repo_with_commit):
    manager = coworker_lib.WorktreeManager(repo_with_commit)
    
    worktree_name = "test-wt"
    branch_name = "coworker/test-wt"
    
    # 1. Create worktree
    wt_path = manager.create(worktree_name, branch_name)
    
    assert wt_path.exists()
    assert (wt_path / "README.md").exists()
    
    # Verify it is a git worktree
    res = subprocess.run(["git", "worktree", "list"], cwd=repo_with_commit, capture_output=True, text=True)
    assert str(wt_path) in res.stdout
    
    # 2. Remove worktree
    manager.remove(worktree_name)
    
    assert not wt_path.exists()
    res = subprocess.run(["git", "worktree", "list"], cwd=repo_with_commit, capture_output=True, text=True)
    assert str(wt_path) not in res.stdout

def test_worktree_manager_list(repo_with_commit):
    manager = coworker_lib.WorktreeManager(repo_with_commit)
    
    manager.create("wt1", "branch1")
    manager.create("wt2", "branch2")
    
    wts = manager.list_worktrees()
    names = [wt["name"] for wt in wts]
    assert "wt1" in names
    assert "wt2" in names
    
    manager.remove("wt1")
    manager.remove("wt2")

def test_staging_area_submit_and_get_manifest(tmp_path):
    project_root = tmp_path
    (project_root / ".cowork").mkdir()
    
    staging = coworker_lib.StagingArea(project_root)
    task_id = "d207"
    
    # 1. Submit a patch from provider 'goose'
    staging.submit(
        task_id=task_id,
        provider="goose",
        patch="diff --git a/file.py b/file.py\n...",
        transcript="GREEN: verified.",
        files_touched=["file.py"]
    )
    
    # 2. Verify manifest
    manifest = staging.get_manifest(task_id)
    assert len(manifest) == 1
    assert manifest[0]["provider"] == "goose"
    assert manifest[0]["files_touched"] == ["file.py"]
    
    # 3. Verify files were written
    staging_dir = project_root / ".cowork" / "staging" / task_id
    assert (staging_dir / "patches" / "goose.patch").exists()
    assert (staging_dir / "transcripts" / "goose.md").exists()

def test_staging_area_deduplication(tmp_path):
    project_root = tmp_path
    (project_root / ".cowork").mkdir()
    staging = coworker_lib.StagingArea(project_root)
    task_id = "d207"
    
    staging.submit(task_id, "goose", "patch1", "trans1", ["f1"])
    staging.submit(task_id, "goose", "patch2", "trans2", ["f2"])
    
    manifest = staging.get_manifest(task_id)
    assert len(manifest) == 1
    assert manifest[0]["patch_path"].endswith("goose.patch")
    # Content should be the latest
    patch_path = project_root / ".cowork" / "staging" / task_id / "patches" / "goose.patch"
    assert patch_path.read_text() == "patch2"

def test_convergence_engine_integrate(repo_with_commit):
    staging = coworker_lib.StagingArea(repo_with_commit)
    task_id = "task-conv"
    
    # 1. Create a patch
    (repo_with_commit / "feature.py").write_text("print('hello')", encoding="utf-8")
    subprocess.run(["git", "add", "feature.py"], cwd=repo_with_commit)
    res = subprocess.run(["git", "diff", "--staged", "feature.py"], cwd=repo_with_commit, capture_output=True, text=True)
    patch = res.stdout
    # Restore file so patch can be applied later
    (repo_with_commit / "feature.py").unlink()
    subprocess.run(["git", "rm", "--cached", "feature.py"], cwd=repo_with_commit)
    
    # 2. Submit to staging
    transcript_text = "# Transcript\nStatus: GREEN\n<verification_command>python3 feature.py</verification_command>\nOutput: hello"
    staging.submit(task_id, "goose", patch, transcript_text, ["feature.py"])
    
    # 3. Integrate
    engine = coworker_lib.ConvergenceEngine(repo_with_commit)
    
    # Mocking the verification re-run success
    def mock_run_verify(cmd, cwd):
        return 0, "hello", ""
    
    import unittest.mock as mock
    with unittest.mock.patch("coworker_lib.run_with_preview", return_value=(0, "hello", "", 0, 0)):
        results = engine.integrate(task_id)
    
    assert results["goose"]["status"] == "INTEGRATED"
    assert (repo_with_commit / "feature.py").exists()
    assert (repo_with_commit / "feature.py").read_text() == "print('hello')"

def test_convergence_engine_fails_on_red(repo_with_commit):
    staging = coworker_lib.StagingArea(repo_with_commit)
    task_id = "task-fail"
    
    (repo_with_commit / "bad.py").write_text("exit(1)", encoding="utf-8")
    subprocess.run(["git", "add", "bad.py"], cwd=repo_with_commit)
    res = subprocess.run(["git", "diff", "--staged", "bad.py"], cwd=repo_with_commit, capture_output=True, text=True)
    patch = res.stdout
    (repo_with_commit / "bad.py").unlink()
    subprocess.run(["git", "rm", "--cached", "bad.py"], cwd=repo_with_commit)
    
    staging.submit(task_id, "ollama", patch, "Status: GREEN\n<verification_command>python3 bad.py</verification_command>", ["bad.py"])
    
    engine = coworker_lib.ConvergenceEngine(repo_with_commit)
    
    # Mocking the verification re-run failure (RC=1)
    with unittest.mock.patch("coworker_lib.run_with_preview", return_value=(1, "", "Error", 0, 0)):
        results = engine.integrate(task_id)
        
    assert results["ollama"]["status"] == "REJECTED"
    # Should have recorded a gap
    gaps = coworker_lib.CoworkGapRegistry(repo_with_commit).get_all_gaps()
    assert any("Convergence verification failed" in g["description"] for g in gaps)

def test_convergence_engine_uses_worktrees(repo_with_commit):
    root = repo_with_commit
    # 1. Create a patch that fails verification
    (root / "fail.py").write_text("print('fail')", encoding="utf-8")
    subprocess.run(["git", "add", "fail.py"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-m", "add fail script"], cwd=root, check=True)
    
    # Modify it so we can create a patch
    (root / "fail.py").write_text("print('fail modified')", encoding="utf-8")
    patch = subprocess.run(["git", "diff"], cwd=root, capture_output=True, text=True).stdout
    subprocess.run(["git", "checkout", "fail.py"], cwd=root, check=True) # Reset main
    
    # 2. Setup StagingArea
    staging = coworker_lib.StagingArea(root)
    # Transcript with a failing command
    transcript = """
<verification_command>
python3 fail.py && exit 1
</verification_command>
"""
    staging.submit("task-fail-wt", "p1", patch, transcript, ["fail.py"])
    
    # 3. Create a 'dirty' file in main repo to test isolation
    (root / "user_edit.txt").write_text("precious data", encoding="utf-8")
    
    # 4. Integrate
    engine = coworker_lib.ConvergenceEngine(root)
    results = engine.integrate("task-fail-wt")
    
    # 5. Verify results
    assert results["p1"]["status"] == "REJECTED"
    # Main repo should be untouched
    assert (root / "user_edit.txt").exists()
    assert (root / "user_edit.txt").read_text() == "precious data"
    assert (root / "fail.py").read_text() == "print('fail')" # No modification applied
    
    # Check that no worktrees were left behind
    # Note: list_worktrees might return empty if the root itself is not a worktree in a simple test repo
    manager = coworker_lib.WorktreeManager(root)
    wts = manager.list_worktrees()
    # Ensure our ephemeral one is gone
    assert not any(wt["name"] == "task-fail-wt" for wt in wts)
