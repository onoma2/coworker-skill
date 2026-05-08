from __future__ import annotations

import importlib.util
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


def test_ask_gemini_timeout_reports_selected_model(monkeypatch, capsys):
    monkeypatch.setattr(ask_gemini, "ensure_binary", lambda _: "/tmp/fake-gemini")
    monkeypatch.setattr(ask_gemini, "validate_existing_paths", lambda paths: list(paths))
    monkeypatch.setattr(ask_gemini, "resolve_text_input", lambda *args, **kwargs: "question text")
    monkeypatch.setattr(ask_gemini, "get_coworker_guidelines", lambda: "")
    monkeypatch.setattr(ask_gemini, "get_consensus_summary", lambda: "")
    monkeypatch.setattr(ask_gemini, "get_recent_history", lambda: "")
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
