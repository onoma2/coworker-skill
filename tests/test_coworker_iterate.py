import pathlib
import sys
import pytest
import subprocess

# Bootstrap library path
REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "coworker-main" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coworker_lib
import importlib.util

def load_module_from_path(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

coworker_iterate = load_module_from_path("coworker_iterate", SCRIPTS_DIR / "coworker-iterate.py")
coworker_meeting = load_module_from_path("coworker_meeting", SCRIPTS_DIR / "coworker-meeting.py")
coworker_vision_check = load_module_from_path("coworker_vision_check", SCRIPTS_DIR / "coworker-vision-check.py")

def test_iterate_main_logs_timeout_gracefully(monkeypatch, tmp_path):
    project_root = tmp_path
    (project_root / ".cowork").mkdir()
    (project_root / ".cowork" / "config.json").write_text('{"models": {}, "roles": {}}', encoding="utf-8")
    monkeypatch.setattr(coworker_lib, "find_project_root", lambda start=None: project_root)
    
    captured = {}
    
    def fake_run_with_preview(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], kwargs.get("timeout_sec", 0))

    def fake_log_session(*, schema, transcript, state, artifacts=None, project_root=None):
        captured["state"] = state
        return "session-123"

    monkeypatch.setattr(coworker_iterate, "run_with_preview", fake_run_with_preview)
    monkeypatch.setattr(coworker_iterate, "log_session", fake_log_session)
    monkeypatch.setattr(coworker_lib, "run_with_preview", fake_run_with_preview) # Catch lib calls too

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "coworker-iterate.py",
            "--paths",
            "skills/coworker-main/scripts/coworker_lib.py",
            "--task",
            "Discuss timeout.",
            "--provider",
            "opencode",
            "--max-turns",
            "1",
            "--timeout-sec",
            "5"
        ],
    )

    rc = coworker_iterate.main()
    
    assert rc == 0
    assert "timeout" in captured["state"]["results"][0]["failure_kind"]

def test_meeting_main_logs_timeout_gracefully(monkeypatch, tmp_path):
    project_root = tmp_path
    (project_root / ".cowork").mkdir()
    (project_root / ".cowork" / "config.json").write_text('{"models": {}, "roles": {}}', encoding="utf-8")
    monkeypatch.setattr(coworker_lib, "find_project_root", lambda start=None: project_root)
    
    captured = {}
    
    def fake_run_with_preview(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], kwargs.get("timeout_sec", 0))

    def fake_log_session(*, schema, transcript, state, artifacts=None, project_root=None):
        captured["state"] = state
        return "session-123"

    monkeypatch.setattr(coworker_meeting, "run_with_preview", fake_run_with_preview)
    monkeypatch.setattr(coworker_meeting, "log_session", fake_log_session)
    monkeypatch.setattr(coworker_lib, "run_with_preview", fake_run_with_preview)

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "coworker-meeting.py",
            "--paths",
            "skills/coworker-main/scripts/coworker_lib.py",
            "--topic",
            "Discuss timeout.",
            "--providers",
            "opencode",
            "goose",
            "--timeout-sec",
            "5"
        ],
    )

    rc = coworker_meeting.main()
    
    assert rc == 0
    assert any("timeout" == res["failure_kind"] for phase in captured["state"]["results"].values() for res in phase if res)


def test_iterate_main_infers_project_root_from_explicit_paths(monkeypatch, tmp_path):
    project_root = tmp_path / "project"
    project_root.mkdir()
    (project_root / ".cowork").mkdir()
    (project_root / ".cowork" / "config.json").write_text('{"models": {}, "roles": {}}', encoding="utf-8")
    context = project_root / "context.txt"
    context.write_text("reference text\n", encoding="utf-8")

    captured = {}

    monkeypatch.setattr(coworker_iterate, "infer_project_root", lambda paths, fallback=None: project_root)
    monkeypatch.setattr(coworker_iterate, "ensure_cowork_init", lambda root_hint=None: captured.setdefault("root_hint", root_hint) or project_root)
    monkeypatch.setattr(coworker_iterate, "run_with_preview", lambda *args, **kwargs: (0, "ok", "", 0, 0))
    monkeypatch.setattr(coworker_iterate, "log_session", lambda **kwargs: "session-123")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "coworker-iterate.py",
            "--paths",
            str(context),
            "--task",
            "Discuss root inference.",
            "--provider",
            "opencode",
            "--max-turns",
            "1",
            "--timeout-sec",
            "5",
        ],
    )

    rc = coworker_iterate.main()

    assert rc == 0
    assert captured["root_hint"] == project_root


def test_meeting_main_infers_project_root_from_explicit_paths(monkeypatch, tmp_path):
    project_root = tmp_path / "project"
    project_root.mkdir()
    (project_root / ".cowork").mkdir()
    (project_root / ".cowork" / "config.json").write_text('{"models": {}, "roles": {}}', encoding="utf-8")
    context = project_root / "context.txt"
    context.write_text("reference text\n", encoding="utf-8")

    captured = {}

    monkeypatch.setattr(coworker_meeting, "infer_project_root", lambda paths, fallback=None: project_root)
    monkeypatch.setattr(coworker_meeting, "ensure_cowork_init", lambda root_hint=None: captured.setdefault("root_hint", root_hint) or project_root)
    monkeypatch.setattr(coworker_meeting, "run_with_preview", lambda *args, **kwargs: (0, "ok", "", 0, 0))
    monkeypatch.setattr(coworker_meeting, "log_session", lambda **kwargs: "session-123")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "coworker-meeting.py",
            "--paths",
            str(context),
            "--topic",
            "Discuss root inference.",
            "--providers",
            "opencode",
            "--timeout-sec",
            "5",
        ],
    )

    rc = coworker_meeting.main()

    assert rc == 0
    assert captured["root_hint"] == project_root


def test_vision_check_infers_project_root_from_explicit_paths(monkeypatch, tmp_path):
    project_root = tmp_path / "project"
    project_root.mkdir()
    (project_root / ".cowork").mkdir()
    (project_root / ".cowork" / "config.json").write_text('{"models": {}, "roles": {}}', encoding="utf-8")
    context = project_root / "context.txt"
    context.write_text("reference text\n", encoding="utf-8")

    captured = {}

    monkeypatch.setattr(coworker_vision_check, "infer_project_root", lambda paths, fallback=None: project_root)
    monkeypatch.setattr(coworker_vision_check, "ensure_cowork_init", lambda root_hint=None: captured.setdefault("root_hint", root_hint) or project_root)
    monkeypatch.setattr(coworker_vision_check, "get_vision_summary", lambda: "vision")
    monkeypatch.setattr(coworker_vision_check, "run_with_preview", lambda *args, **kwargs: (0, "<metrics>\nparity: 80\ndrift: 10\ncreep: 5\n</metrics>", "", 0, 0))
    monkeypatch.setattr(coworker_vision_check, "log_session", lambda **kwargs: "session-123")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "coworker-vision-check.py",
            "--paths",
            str(context),
            "--providers",
            "gemini",
            "--timeout-sec",
            "5",
        ],
    )

    rc = coworker_vision_check.main()

    assert rc == 0
    assert captured["root_hint"] == project_root
