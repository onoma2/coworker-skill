import pathlib
import sys
import pytest

# Bootstrap library path
REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "coworker-main" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coworker_lib

def test_extract_verification_commands():
    text = """
    I have generated the tests.
    <verification_command>pytest tests/test_new_feature.py</verification_command>
    Also run lint:
    <verification_command>ruff check .</verification_command>
    """
    commands = coworker_lib.extract_verification_commands(text)
    assert commands == ["pytest tests/test_new_feature.py", "ruff check ."]

def test_verification_transcript_rendering():
    transcript = coworker_lib.VerificationTranscript(
        session_id="session-123",
        status="GREEN",
        command="pytest tests/test_search.py",
        output="7 passed in 0.05s",
        design_challenge="Verified FTS5 robustness with large inputs."
    )
    rendered = transcript.render()
    
    assert "# Verification Transcript: session-123" in rendered
    assert "**Status**: GREEN" in rendered
    assert "```bash\npytest tests/test_search.py\n```" in rendered
    assert "7 passed in 0.05s" in rendered
    assert "## Design Challenge" in rendered
    assert "Verified FTS5 robustness" in rendered

def test_post_hoc_audit_flags_missing_transcripts(tmp_path):
    project_root = tmp_path
    cowork_dir = project_root / ".cowork"
    cowork_dir.mkdir()
    (cowork_dir / "sessions").mkdir()
    (cowork_dir / "artifacts").mkdir()
    
    # 1. Session with generation but no transcript
    session_id = "s1"
    session_note = (cowork_dir / "sessions" / f"{session_id}.md")
    session_note.write_text("---\nschema: task\n---\nGenerated code.", encoding="utf-8")
    
    auditor = coworker_lib.CoworkTDDAuditor(project_root)
    gaps = auditor.audit_session(session_id)
    
    assert len(gaps) == 1
    assert gaps[0]["gap_type"] == "missing-verification-transcript"
    assert gaps[0]["severity"] == "critical"
