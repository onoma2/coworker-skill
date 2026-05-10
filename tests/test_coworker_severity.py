import pathlib
import sys
import pytest

# Bootstrap library path
REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "coworker-main" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coworker_lib

def test_extract_all_sentinels_with_multiple_blocks():
    text = """
    Some intro.
    <<<CRITICAL>>>
    Auth is broken.
    <<<CRITICAL>>>
    
    <<<WARNING>>>
    Linting issues.
    <<<WARNING>>>
    
    Outro.
    """
    results = coworker_lib.extract_all_sentinels(text, ["CRITICAL", "WARNING"])
    
    assert "CRITICAL" in results
    assert "Auth is broken." in results["CRITICAL"][0]
    assert "WARNING" in results
    assert "Linting issues." in results["WARNING"][0]

def test_extract_all_sentinels_nested_markdown():
    text = """
    <<<CRITICAL>>>
    # Security Hole
    - Item 1
    - Item 2
    <<<CRITICAL>>>
    """
    results = coworker_lib.extract_all_sentinels(text, ["CRITICAL"])
    assert "# Security Hole" in results["CRITICAL"][0]
    assert "- Item 1" in results["CRITICAL"][0]
