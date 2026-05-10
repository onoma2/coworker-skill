import pathlib
import sys
import pytest
import json
import shutil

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
    return project_root

def test_ensure_cowork_init_creates_profiles_dir(mock_project):
    coworker_lib.ensure_cowork_init(mock_project)
    profiles_dir = mock_project / ".cowork" / "profiles"
    
    assert profiles_dir.exists()
    assert (profiles_dir / "Index.md").exists()
    # It should create default profiles for gemini, ollama, opencode
    assert (profiles_dir / "gemini.md").exists()
    assert (profiles_dir / "ollama.md").exists()

def test_load_config_prioritizes_markdown_profiles(mock_project):
    coworker_lib.ensure_cowork_init(mock_project)
    
    # 1. Setup a JSON config
    config_json = mock_project / ".cowork" / "config.json"
    config_json.write_text(json.dumps({
        "master": "json_master",
        "models": {"gemini": {"1": "json_model"}}
    }))
    
    # 2. Setup a Markdown profile that should override it
    gemini_profile = mock_project / ".cowork" / "profiles" / "gemini.md"
    gemini_profile.write_text("""---
name: gemini
master: true
models:
  1: markdown_model
---
# Gemini Profile
""")
    
    # 3. Load config
    config = coworker_lib.load_config(mock_project)
    
    # It should resolve master to gemini (because master: true in profile)
    # and use the markdown model
    assert config["master"] == "gemini"
    assert config["models"]["gemini"]["1"] == "markdown_model"

def test_load_config_handles_multiple_profiles(mock_project):
    coworker_lib.ensure_cowork_init(mock_project)
    
    (mock_project / ".cowork" / "profiles" / "goose.md").write_text("""---
name: goose
models:
  1: goose-model
---
""")
    
    config = coworker_lib.load_config(mock_project)
    assert "goose" in config["models"]
    assert config["models"]["goose"]["1"] == "goose-model"
