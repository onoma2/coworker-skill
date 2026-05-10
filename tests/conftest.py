import pytest
import os
import pathlib
import sys

# Bootstrap library path
REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "coworker-main" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coworker_lib

@pytest.fixture(autouse=True)
def auto_activate_session(monkeypatch):
    """Automatically activate a test session for every test to satisfy the Integrity Sentinel."""
    session_id = "test-session-autouse"
    with coworker_lib.activate_session(session_id):
        yield
