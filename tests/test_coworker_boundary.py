from __future__ import annotations

import importlib.util
import json
import pathlib
import subprocess
import sys


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "coworker-main" / "scripts"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coworker_lib  # noqa: E402


def _load_script_module(name: str, filename: str):
    path = SCRIPTS_DIR / filename
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


brainstorm_coworkers = _load_script_module(
    "brainstorm_coworkers",
    "brainstorm-coworkers.py",
)
ask_gemini = _load_script_module(
    "ask_gemini",
    "ask-gemini.py",
)
ask_ollama = _load_script_module(
    "ask_ollama",
    "ask-ollama.py",
)
coworker_vote = _load_script_module(
    "coworker_vote",
    "coworker-vote.py",
)


def test_build_provider_result_detects_provider_failure_with_zero_exit_code():
    result = coworker_lib.build_provider_result(
        "goose",
        0,
        "Ran into this error: Authentication error: Failed to get Kimi access token",
        "",
    )

    assert result.ok is False
    assert result.status == "failure"
    assert result.failure_kind == "provider"
    assert result.needs_escalation is False


def test_log_session_creates_session_note_with_frontmatter(tmp_path):
    project_root = tmp_path
    cowork_dir = project_root / ".cowork"
    cowork_dir.mkdir()
    (cowork_dir / "config.json").write_text('{"models": {}, "roles": {}}', encoding="utf-8")

    session_id = coworker_lib.log_session(
        schema="brainstorm",
        transcript="provider output\n",
        state={
            "question": "What should we build?",
            "providers": ["goose", "gemini"],
        },
        project_root=project_root,
    )

    session_note = project_root / ".cowork" / "sessions" / f"{session_id}.md"

    assert session_note.exists()
    text = session_note.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    assert f"id: {session_id}" in text
    assert "schema: brainstorm" in text
    assert "providers:" in text


def test_log_session_renders_related_decisions_wikilinks(tmp_path):
    project_root = tmp_path
    cowork_dir = project_root / ".cowork"
    cowork_dir.mkdir()
    (cowork_dir / "config.json").write_text('{"models": {}, "roles": {}}', encoding="utf-8")

    session_id = coworker_lib.log_session(
        schema="brainstorm",
        transcript="provider output\n",
        state={
            "providers": ["goose"],
            "related_decisions": ["d202", "d203"],
        },
        project_root=project_root,
    )

    text = (project_root / ".cowork" / "sessions" / f"{session_id}.md").read_text(encoding="utf-8")

    assert "related_decisions:" in text
    assert "[[consensus/d202]]" in text
    assert "[[consensus/d203]]" in text


def test_update_consensus_creates_decision_note_from_ledger(tmp_path, monkeypatch):
    project_root = tmp_path
    cowork_dir = project_root / ".cowork"
    cowork_dir.mkdir()
    monkeypatch.setattr(coworker_lib, "find_project_root", lambda start=None: project_root)

    coworker_lib.update_consensus(
        decision_id="d202",
        decision="Implement agent recall.",
        session_id="2026-05-10-0104-brainstorm-a72ce8",
        confidence=0.85,
    )

    decision_note = project_root / ".cowork" / "consensus" / "d202.md"

    assert decision_note.exists()
    text = decision_note.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    assert "decision_id: d202" in text
    assert "confidence: 0.85" in text
    assert "[[sessions/2026-05-10-0104-brainstorm-a72ce8]]" in text
    assert "discussed_in:" in text
    assert "Implement agent recall." in text


def test_update_consensus_generates_consensus_index(tmp_path, monkeypatch):
    project_root = tmp_path
    cowork_dir = project_root / ".cowork"
    cowork_dir.mkdir()
    monkeypatch.setattr(coworker_lib, "find_project_root", lambda start=None: project_root)

    coworker_lib.update_consensus(
        decision_id="d202",
        decision="Implement agent recall.",
        session_id="2026-05-10-0104-brainstorm-a72ce8",
        confidence=0.85,
    )

    # Wait for background indexing
    coworker_lib.CoworkBackgroundPool.get().shutdown(wait=True)
    coworker_lib.CoworkBackgroundPool._instance = None

    index_note = project_root / ".cowork" / "consensus" / "Index.md"

    assert index_note.exists()
    text = index_note.read_text(encoding="utf-8")
    assert "# Consensus Index" in text
    assert "[[consensus/d202]]" in text
    assert "Implement agent recall." in text


def test_write_evergreen_note_creates_frontmatter_and_notes_index(tmp_path, monkeypatch):
    project_root = tmp_path
    cowork_dir = project_root / ".cowork"
    cowork_dir.mkdir()
    monkeypatch.setattr(coworker_lib, "find_project_root", lambda start=None: project_root)

    coworker_lib.write_evergreen_note(
        note_id="provider-transport",
        title="Provider Transport",
        body="Use short prompts for opencode and stdin for ollama.\n",
        schema="architecture",
        status="active",
        tags=["transport", "providers"],
        related_decisions=["d203"],
        project_root=project_root,
    )

    # Wait for background indexing
    coworker_lib.CoworkBackgroundPool.get().shutdown(wait=True)
    coworker_lib.CoworkBackgroundPool._instance = None

    note_path = project_root / ".cowork" / "notes" / "provider-transport.md"
    index_path = project_root / ".cowork" / "notes" / "Index.md"

    assert note_path.exists()
    text = note_path.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    assert "schema: architecture" in text
    assert "status: active" in text
    assert "[[consensus/d203]]" in text
    assert "# Provider Transport" in text
    assert index_path.exists()
    index_text = index_path.read_text(encoding="utf-8")
    assert "[[notes/provider-transport]]" in index_text
    assert "Provider Transport" in index_text


def test_rebuild_vault_index_links_major_sections(tmp_path, monkeypatch):
    project_root = tmp_path
    cowork_dir = project_root / ".cowork"
    cowork_dir.mkdir()
    monkeypatch.setattr(coworker_lib, "find_project_root", lambda start=None: project_root)

    session_id = coworker_lib.log_session(
        schema="brainstorm",
        transcript="provider output\n",
        state={"providers": ["goose"]},
        project_root=project_root,
    )
    coworker_lib.update_consensus(
        decision_id="d202",
        decision="Implement agent recall.",
        session_id=session_id,
        confidence=0.85,
    )
    coworker_lib.write_evergreen_note(
        note_id="provider-transport",
        title="Provider Transport",
        body="Transport notes.\n",
        project_root=project_root,
    )

    # Wait for background indexing
    coworker_lib.CoworkBackgroundPool.get().shutdown(wait=True)
    coworker_lib.CoworkBackgroundPool._instance = None

    hub_path = project_root / ".cowork" / "Index.md"

    assert hub_path.exists()
    text = hub_path.read_text(encoding="utf-8")
    assert "# Cowork Vault" in text
    assert "[[sessions/" in text
    assert "[[consensus/Index]]" in text
    assert "[[notes/Index]]" in text
    assert "[[VISION.md]]" in text
    assert "[[AGENTS.md]]" in text


def test_log_session_does_not_require_legacy_history_output(tmp_path):
    project_root = tmp_path
    cowork_dir = project_root / ".cowork"
    cowork_dir.mkdir()
    (cowork_dir / "config.json").write_text('{"models": {}, "roles": {}}', encoding="utf-8")

    session_id = coworker_lib.log_session(
        schema="brainstorm",
        transcript="provider output\n",
        state={"providers": ["goose"]},
        project_root=project_root,
    )

    assert (project_root / ".cowork" / "sessions" / f"{session_id}.md").exists()
    assert not (project_root / ".cowork" / "history" / session_id).exists()


def test_migrate_history_to_sessions_converts_legacy_session_and_cleans_dir(tmp_path):
    project_root = tmp_path
    legacy_dir = project_root / ".cowork" / "history" / "2026-05-07-0454-brainstorm-eb17d3"
    legacy_dir.mkdir(parents=True)
    (project_root / ".cowork" / "config.json").write_text('{"models": {}, "roles": {}}', encoding="utf-8")
    (legacy_dir / "state.json").write_text(
        json.dumps(
            {
                "id": "2026-05-07-0454-brainstorm-eb17d3",
                "timestamp": "2026-05-07T04:54:00+03:00",
                "schema": "brainstorm",
                "config_hash": "abc123",
                "providers": ["goose", "gemini"],
            }
        ),
        encoding="utf-8",
    )
    (legacy_dir / "transcript.md").write_text("# Session\n\nlegacy transcript\n", encoding="utf-8")

    migrated = coworker_lib.migrate_history_to_sessions(project_root)

    session_note = project_root / ".cowork" / "sessions" / "2026-05-07-0454-brainstorm-eb17d3.md"
    assert migrated == ["2026-05-07-0454-brainstorm-eb17d3"]
    assert session_note.exists()
    assert "schema: brainstorm" in session_note.read_text(encoding="utf-8")
    assert not legacy_dir.exists()


def test_validate_consensus_note_against_ledger_detects_drift(tmp_path, monkeypatch):
    project_root = tmp_path
    cowork_dir = project_root / ".cowork"
    cowork_dir.mkdir()
    monkeypatch.setattr(coworker_lib, "find_project_root", lambda start=None: project_root)

    coworker_lib.update_consensus(
        decision_id="d202",
        decision="Implement agent recall.",
        session_id="2026-05-10-0104-brainstorm-a72ce8",
        confidence=0.85,
    )

    note_path = project_root / ".cowork" / "consensus" / "d202.md"
    text = note_path.read_text(encoding="utf-8").replace("Implement agent recall.", "Rewrite the decision.")
    note_path.write_text(text, encoding="utf-8")

    assert coworker_lib.validate_consensus_note_against_ledger("d202", project_root=project_root) is False


def test_update_consensus_two_phase_logic(tmp_path, monkeypatch):
    project_root = tmp_path
    cowork_dir = project_root / ".cowork"
    cowork_dir.mkdir()
    monkeypatch.setattr(coworker_lib, "find_project_root", lambda start=None: project_root)

    # 1. Propose
    coworker_lib.update_consensus(
        decision_id="d301",
        decision="Use FTS5 for search.",
        session_id="session-123",
        confidence=0.9,
        phase="propose"
    )

    ledger = (cowork_dir / "consensus.jsonl").read_text(encoding="utf-8")
    assert '"phase": "propose"' in ledger
    
    # 2. Summary should skip proposals
    summary = coworker_lib.get_consensus_summary_text()
    assert "Use FTS5 for search" not in summary

    # 3. Commit
    coworker_lib.update_consensus(
        decision_id="d301",
        decision="Use FTS5 for search.",
        session_id="session-123",
        confidence=0.9,
        phase="commit"
    )

    summary = coworker_lib.get_consensus_summary_text()
    assert "Use FTS5 for search" in summary
    assert '"phase": "commit"' in (cowork_dir / "consensus.jsonl").read_text(encoding="utf-8")


def test_prompt_payload_roundtrips_with_xml_like_content():
    payload = coworker_lib.PromptPayload(
        mode="analysis",
        primary_text="What is <repository_guidelines>?",
        system="Be brief.",
        guidelines="<repository_guidelines>\nBe brief.\n</repository_guidelines>",
        history="<recent_history>\n<past_turn>hi</past_turn>\n</recent_history>",
    )

    encoded = coworker_lib.serialize_prompt_payload(payload)
    restored = coworker_lib.deserialize_prompt_payload(encoded)

    assert restored == payload


def test_build_provider_result_detects_environment_failure_and_escalation_hint():
    result = coworker_lib.build_provider_result(
        "opencode",
        1,
        "",
        "Failed to run the query 'PRAGMA wal_checkpoint(PASSIVE)'",
    )

    assert result.ok is False
    assert result.failure_kind == "environment"
    assert result.needs_escalation is True


def test_build_provider_result_opencode_wal_error_is_env_failure_without_extra_needles():
    result = coworker_lib.build_provider_result(
        "opencode",
        1,
        "",
        "Failed to run the query 'PRAGMA wal_checkpoint(PASSIVE)'",
    )

    assert result.ok is False
    assert result.status == "failure"
    assert result.failure_kind == "environment"
    assert result.needs_escalation is True


def test_format_result_section_marks_provider_failure_even_with_zero_exit_code():
    rendered = coworker_lib.format_result_section(
        "GOOSE",
        0,
        "Ran into this error: Authentication error",
        "",
        failure_kind="provider",
    )

    lines = rendered.splitlines()
    assert lines[0] == "=== GOOSE ==="
    assert lines[1] == "[status=failure exit_code=0] [failure_kind=provider]"


def test_brainstorm_main_logs_partial_failure_state(monkeypatch):
    captured: dict[str, object] = {}

    def fake_run_with_preview(
        cmd,
        env_bundle,
        timeout_sec,
        preview_lines,
        *,
        cwd=None,
        print_lock=None,
        stdout_preview_label=None,
        stderr_preview_label=None,
        wait_banner=None,
    ):
        helper_name = pathlib.Path(cmd[1]).name
        if helper_name == "ask-opencode.py":
            return 0, "opencode ok", "", 0, 0
        return 0, "Ran into this error: Authentication error", "", 0, 0

    def fake_log_session(*, schema, transcript, state, artifacts=None, project_root=None):
        captured["schema"] = schema
        captured["transcript"] = transcript
        captured["state"] = state
        captured["artifacts"] = artifacts
        captured["project_root"] = project_root
        return "session-123"

    monkeypatch.setattr(coworker_lib, "run_with_preview", fake_run_with_preview)
    monkeypatch.setattr(brainstorm_coworkers, "run_with_preview", fake_run_with_preview)
    monkeypatch.setattr(brainstorm_coworkers, "log_session", fake_log_session)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "brainstorm-coworkers.py",
            "--paths",
            "skills/coworker-main/scripts/coworker_lib.py",
            "--question",
            "test question for partial failure",
            "--providers",
            "opencode",
            "goose",
        ],
    )

    rc = brainstorm_coworkers.main()

    assert rc == 1
    assert captured["schema"] == "brainstorm"
    state = captured["state"]
    assert state["results"]["OPENCODE"]["status"] == "success"
    assert state["results"]["GOOSE"]["status"] == "failure"
    assert state["results"]["GOOSE"]["failure_kind"] == "provider"


def test_ask_opencode_forwards_prompt_and_corpus(tmp_path):
    fake_opencode = tmp_path / "opencode"
    argv_log = tmp_path / "argv.txt"
    fake_opencode.write_text(
        "#!/bin/sh\n"
        f"for arg in \"$@\"; do printf \"%s\\n\" \"$arg\" >> \"{argv_log}\"; done\n",
        encoding="utf-8",
    )
    fake_opencode.chmod(0o755)

    sample = REPO_ROOT / "AGENTS.md"
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS_DIR / "ask-opencode.py"),
            "--opencode-bin",
            str(fake_opencode),
            "--paths",
            str(sample),
            "--question",
            "Explain the root instructions in one sentence.",
            "--inline-corpus",
            "--timeout-sec",
            "5",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    argv = argv_log.read_text(encoding="utf-8")

    assert result.returncode == 0
    assert "Question: Explain the root instructions in one sentence." in argv
    assert "<corpus>" in argv
    assert "<repository_guidelines>" not in argv
    assert "</repository_guidelines>" not in argv
    assert "Repository guidelines:" in argv


def test_ask_opencode_accepts_payload_json_without_question_flags(tmp_path):
    fake_opencode = tmp_path / "opencode"
    argv_log = tmp_path / "argv.txt"
    fake_opencode.write_text(
        "#!/bin/sh\n"
        f"for arg in \"$@\"; do printf \"%s\\n\" \"$arg\" >> \"{argv_log}\"; done\n",
        encoding="utf-8",
    )
    fake_opencode.chmod(0o755)

    sample = REPO_ROOT / "AGENTS.md"
    payload = coworker_lib.PromptPayload(
        mode="analysis",
        primary_text="Explain the root instructions in one sentence.",
        system="Be concise.",
        corpus="# AGENTS.md\ncontent\n",
        guidelines="Use bullets only.",
        consensus="- [d1] Keep answers short.",
        history="Previous session abc [brainstorm]:\nStable result.",
        use_attached_files=False,
    )

    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS_DIR / "ask-opencode.py"),
            "--opencode-bin",
            str(fake_opencode),
            "--paths",
            str(sample),
            "--payload-json",
            coworker_lib.serialize_prompt_payload(payload),
            "--timeout-sec",
            "5",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    argv = argv_log.read_text(encoding="utf-8")

    assert result.returncode == 0
    assert "Question: Explain the root instructions in one sentence." in argv
    assert "Repository guidelines:" in argv
    assert "Use bullets only." in argv
    assert "<repository_guidelines>" not in argv


def test_ask_opencode_attached_mode_uses_short_prompt_and_metadata_files(tmp_path):
    fake_opencode = tmp_path / "opencode"
    argv_log = tmp_path / "argv.txt"
    fake_opencode.write_text(
        "#!/bin/sh\n"
        f"for arg in \"$@\"; do printf \"%s\\n\" \"$arg\" >> \"{argv_log}\"; done\n",
        encoding="utf-8",
    )
    fake_opencode.chmod(0o755)

    sample = REPO_ROOT / "AGENTS.md"
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS_DIR / "ask-opencode.py"),
            "--opencode-bin",
            str(fake_opencode),
            "--paths",
            str(sample),
            "--question",
            "Explain the root instructions in one sentence.",
            "--timeout-sec",
            "5",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    argv = argv_log.read_text(encoding="utf-8")
    lines = argv.splitlines()

    assert result.returncode == 0
    assert lines.count("--file") >= 2
    assert "--" in lines
    prompt_index = next(i for i, line in enumerate(lines) if "Explain the root instructions in one sentence." in line)
    assert lines.index("--") < prompt_index
    assert "Repository guidelines:" not in argv
    assert "Prior decisions:" not in argv
    assert "Recent history:" not in argv
    assert "Explain the root instructions in one sentence." in argv
    assert "<corpus>" not in argv


def test_task_opencode_attached_mode_uses_short_prompt_and_metadata_files(tmp_path):
    fake_opencode = tmp_path / "opencode"
    argv_log = tmp_path / "argv.txt"
    fake_opencode.write_text(
        "#!/bin/sh\n"
        f"for arg in \"$@\"; do printf \"%s\\n\" \"$arg\" >> \"{argv_log}\"; done\n"
        "printf \"<<<FILE_CONTENT_BEGIN>>>\\nhello\\n<<<FILE_CONTENT_END>>>\\n<verification_command>ls</verification_command>\\n\"\n",
        encoding="utf-8",
    )

    fake_opencode.chmod(0o755)

    context = tmp_path / "context.txt"
    context.write_text("reference text\n", encoding="utf-8")
    target = tmp_path / "out.txt"
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS_DIR / "task-opencode.py"),
            "--opencode-bin",
            str(fake_opencode),
            "--spec",
            "Write a short greeting file.",
            "--context",
            str(context),
            "--target",
            str(target),
            "--timeout-sec",
            "5",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    argv = argv_log.read_text(encoding="utf-8")
    lines = argv.splitlines()

    assert result.returncode == 0
    assert lines.count("--file") >= 2
    assert "--" in lines
    prompt_index = next(i for i, line in enumerate(lines) if "Write a short greeting file." in line)
    assert lines.index("--") < prompt_index
    assert "Repository guidelines:" not in argv
    assert "Prior decisions:" not in argv
    assert "Recent history:" not in argv
    assert "Write a short greeting file." in argv
    assert "Target path:" not in argv


def test_ask_ollama_forwards_prompt_and_selected_model(tmp_path):
    fake_ollama = tmp_path / "ollama"
    argv_log = tmp_path / "argv.txt"
    stdin_log = tmp_path / "stdin.txt"
    fake_ollama.write_text(
        "#!/bin/sh\n"
        f"for arg in \"$@\"; do printf \"%s\\n\" \"$arg\" >> \"{argv_log}\"; done\n"
        f"cat > \"{stdin_log}\"\n"
        "printf -- \"- analysis result\\n\"\n",
        encoding="utf-8",
    )
    fake_ollama.chmod(0o755)

    sample = REPO_ROOT / "AGENTS.md"
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS_DIR / "ask-ollama.py"),
            "--ollama-bin",
            str(fake_ollama),
            "--model",
            "ollama-test-model",
            "--paths",
            str(sample),
            "--question",
            "Explain the root instructions in one sentence.",
            "--timeout-sec",
            "5",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    argv = argv_log.read_text(encoding="utf-8")
    stdin_text = stdin_log.read_text(encoding="utf-8")

    assert result.returncode == 0
    assert "ollama-test-model" in argv
    assert "Explain the root instructions in one sentence." in stdin_text
    assert "Repository guidelines:" in stdin_text
    assert "- analysis result" in result.stdout


def test_ask_gemini_timeout_reports_selected_model(monkeypatch, capsys):
    monkeypatch.setattr(ask_gemini, "ensure_binary", lambda _: "/tmp/fake-gemini")
    monkeypatch.setattr(ask_gemini, "validate_existing_paths", lambda paths, **_: list(paths))
    monkeypatch.setattr(ask_gemini, "resolve_text_input", lambda *args, **kwargs: "question text")
    monkeypatch.setattr(ask_gemini, "get_coworker_guidelines_text", lambda: "")
    monkeypatch.setattr(ask_gemini, "get_consensus_summary_text", lambda: "")
    monkeypatch.setattr(ask_gemini, "get_recent_history_text", lambda: "")
    monkeypatch.setattr(ask_gemini, "read_corpus", lambda paths: "<file>content</file>")

    def fake_run_with_preview(*args, **kwargs):
        raise subprocess.TimeoutExpired(["/tmp/fake-gemini"], 3)

    monkeypatch.setattr(ask_gemini, "run_with_preview", fake_run_with_preview)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "ask-gemini.py",
            "--paths",
            "skills/coworker-main/scripts/coworker_lib.py",
            "--question",
            "question text",
            "--timeout-sec",
            "3",
            "--model",
            "gemini-test-model",
        ],
    )

    rc = ask_gemini.main()
    captured = capsys.readouterr()

    assert rc == 124
    assert "gemini did not return within 3 seconds" in captured.err
    assert "gemini-test-model" in captured.err


def test_coworker_vote_degrades_timeout_to_partial_tally(monkeypatch, capsys):
    captured: dict[str, object] = {}

    def fake_run_with_preview(
        cmd,
        env_bundle,
        timeout_sec,
        preview_lines,
        *,
        cwd=None,
        print_lock=None,
        stdout_preview_label=None,
        stderr_preview_label=None,
        wait_banner=None,
    ):
        helper_name = pathlib.Path(cmd[1]).name
        if helper_name == "ask-opencode.py":
            return 0, "<vote>APPROVE</vote>\n<confidence>80</confidence>\nGood change.\n", "", 0, 0
        raise subprocess.TimeoutExpired(cmd, timeout_sec)

    def fake_log_session(*, schema, transcript, state, artifacts=None, project_root=None):
        captured["schema"] = schema
        captured["transcript"] = transcript
        captured["state"] = state
        return "session-vote-123"

    monkeypatch.setattr(coworker_lib, "run_with_preview", fake_run_with_preview)
    monkeypatch.setattr(coworker_vote, "run_with_preview", fake_run_with_preview)
    monkeypatch.setattr(coworker_vote, "log_session", fake_log_session)

    monkeypatch.setattr(coworker_vote, "update_consensus", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "coworker-vote.py",
            "--paths",
            "skills/coworker-main/scripts/coworker_lib.py",
            "--proposal",
            "Should we add model metadata to provider results?",
            "--providers",
            "opencode",
            "goose",
            "--timeout-sec",
            "5",
        ],
    )

    rc = coworker_vote.main()
    captured_io = capsys.readouterr()

    if captured["state"]["outcome"] != "APPROVED":
        print(f"DEBUG_TEST: outcome={captured['state']['outcome']} votes={captured['state']['votes']}", file=sys.stderr)
        print(f"DEBUG_TEST_IO: {captured_io.out}", file=sys.stderr)

    assert rc == 0

    assert captured["schema"] == "vote"
    assert captured["state"]["outcome"] == "APPROVED"
    assert captured["state"]["votes"] == [
        {"name": "OPENCODE", "vote": "APPROVE", "confidence": 80.0}
    ]
    assert captured["state"]["provider_failures"] == [
        {"name": "GOOSE", "failure_kind": "timeout", "status": "failure"}
    ]
    assert "OPENCODE: APPROVE" in captured_io.out
    assert "GOOSE: TIMEOUT" in captured_io.out
