from __future__ import annotations

import pathlib
import shutil
import subprocess
import sys
import json


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SKILLS_DIR = REPO_ROOT / "skills"


def _install_skill_tree(tmp_path: pathlib.Path) -> pathlib.Path:
    skills_root = tmp_path / "fake-home" / ".codex" / "skills"
    shutil.copytree(SKILLS_DIR / "coworker-main", skills_root / "coworker-main")
    shutil.copytree(SKILLS_DIR / "coworker-brainstorm", skills_root / "coworker-brainstorm")
    return skills_root


def test_installed_ask_opencode_works_from_unrelated_cwd(tmp_path):
    skills_root = _install_skill_tree(tmp_path)
    installed_script = skills_root / "coworker-main" / "scripts" / "ask-opencode.py"

    fake_opencode = tmp_path / "bin" / "opencode"
    fake_opencode.parent.mkdir(parents=True, exist_ok=True)
    argv_log = tmp_path / "argv.txt"
    fake_opencode.write_text(
        "#!/bin/sh\n"
        f"for arg in \"$@\"; do printf \"%s\\n\" \"$arg\" >> \"{argv_log}\"; done\n",
        encoding="utf-8",
    )
    fake_opencode.chmod(0o755)

    project_dir = tmp_path / "project"
    project_dir.mkdir()
    (project_dir / ".git").mkdir()
    sample = project_dir / "sample.txt"
    sample.write_text("sample payload\n", encoding="utf-8")

    result = subprocess.run(
        [
            sys.executable,
            str(installed_script),
            "--opencode-bin",
            str(fake_opencode),
            "--paths",
            str(sample),
            "--question",
            "Summarize the sample payload.",
            "--inline-corpus",
            "--timeout-sec",
            "5",
        ],
        cwd=project_dir,
        capture_output=True,
        text=True,
        check=False,
    )

    argv = argv_log.read_text(encoding="utf-8")

    assert result.returncode == 0
    assert "Question: Summarize the sample payload." in argv
    assert "<corpus>" in argv
    assert "sample payload" in argv


def test_installed_ask_opencode_attached_mode_uses_short_prompt_and_metadata_files(tmp_path):
    skills_root = _install_skill_tree(tmp_path)
    installed_script = skills_root / "coworker-main" / "scripts" / "ask-opencode.py"

    fake_opencode = tmp_path / "bin" / "opencode"
    fake_opencode.parent.mkdir(parents=True, exist_ok=True)
    argv_log = tmp_path / "argv.txt"
    fake_opencode.write_text(
        "#!/bin/sh\n"
        f"for arg in \"$@\"; do printf \"%s\\n\" \"$arg\" >> \"{argv_log}\"; done\n",
        encoding="utf-8",
    )
    fake_opencode.chmod(0o755)

    project_dir = tmp_path / "project"
    project_dir.mkdir()
    (project_dir / ".git").mkdir()
    sample = project_dir / "sample.txt"
    sample.write_text("sample payload\n", encoding="utf-8")

    result = subprocess.run(
        [
            sys.executable,
            str(installed_script),
            "--opencode-bin",
            str(fake_opencode),
            "--paths",
            str(sample),
            "--question",
            "Summarize the sample payload.",
            "--timeout-sec",
            "5",
        ],
        cwd=project_dir,
        capture_output=True,
        text=True,
        check=False,
    )

    argv = argv_log.read_text(encoding="utf-8")
    lines = argv.splitlines()

    assert result.returncode == 0
    assert lines.count("--file") >= 2
    assert "--" in lines
    prompt_index = next(i for i, line in enumerate(lines) if "Summarize the sample payload." in line)
    assert lines.index("--") < prompt_index
    assert "Repository guidelines:" not in argv
    assert "Prior decisions:" not in argv
    assert "Recent history:" not in argv
    assert "Summarize the sample payload." in argv


def test_installed_brainstorm_discovers_sibling_helpers_and_logs_results(tmp_path):
    skills_root = _install_skill_tree(tmp_path)
    installed_script = skills_root / "coworker-main" / "scripts" / "brainstorm-coworkers.py"

    project_dir = tmp_path / "project"
    project_dir.mkdir()
    (project_dir / ".git").mkdir()
    sample = project_dir / "sample.txt"
    sample.write_text("sample payload\n", encoding="utf-8")

    fake_helpers = {
        "ask-opencode.py": "print('opencode ok')\n",
        "ask-goose.py": "print('Ran into this error: Authentication error')\n",
    }
    for helper_name, body in fake_helpers.items():
        helper = skills_root / "coworker-main" / "scripts" / helper_name
        helper.write_text(
            "#!/usr/bin/env python3\n"
            "from __future__ import annotations\n"
            f"{body}",
            encoding="utf-8",
        )

    result = subprocess.run(
        [
            sys.executable,
            str(installed_script),
            "--paths",
            str(sample),
            "--question",
            "Compare provider behavior.",
            "--providers",
            "opencode",
            "goose",
            "--timeout-sec",
            "5",
        ],
        cwd=project_dir,
        capture_output=True,
        text=True,
        check=False,
    )

    session_notes = sorted([p for p in (project_dir / ".cowork" / "sessions").glob("*.md") if p.name != "Index.md"])

    assert session_notes
    session_text = session_notes[-1].read_text(encoding="utf-8")

    assert result.returncode == 1
    assert session_text.startswith("---\n")
    assert "schema: brainstorm" in session_text
    assert "providers:" in session_text
    assert "=== OPENCODE ===" in session_text
    assert "=== GOOSE ===" in session_text
    assert "Authentication error" in session_text


def test_installed_ask_goose_classifies_provider_failure_from_unrelated_cwd(tmp_path):
    skills_root = _install_skill_tree(tmp_path)
    installed_script = skills_root / "coworker-main" / "scripts" / "ask-goose.py"

    fake_goose = tmp_path / "bin" / "goose"
    fake_goose.parent.mkdir(parents=True, exist_ok=True)
    fake_goose.write_text(
        "#!/bin/sh\n"
        "printf \"Ran into this error: Authentication error\\n\"\n",
        encoding="utf-8",
    )
    fake_goose.chmod(0o755)

    project_dir = tmp_path / "project"
    project_dir.mkdir()
    (project_dir / ".git").mkdir()
    sample = project_dir / "sample.txt"
    sample.write_text("sample payload\n", encoding="utf-8")

    result = subprocess.run(
        [
            sys.executable,
            str(installed_script),
            "--goose-bin",
            str(fake_goose),
            "--paths",
            str(sample),
            "--question",
            "Summarize the sample payload.",
            "--timeout-sec",
            "5",
        ],
        cwd=project_dir,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 1
    assert "Ran into this error: Authentication error" in result.stdout


def test_installed_generate_opencode_writes_target_from_unrelated_cwd(tmp_path):
    skills_root = _install_skill_tree(tmp_path)
    installed_script = skills_root / "coworker-main" / "scripts" / "task-opencode.py"

    fake_opencode = tmp_path / "bin" / "opencode"
    fake_opencode.parent.mkdir(parents=True, exist_ok=True)
    fake_opencode.write_text(
        "#!/bin/sh\n"
        "printf \"<<<FILE_CONTENT_BEGIN>>>\\nhello from installed generate\\n<<<FILE_CONTENT_END>>>\\n<verification_command>ls</verification_command>\\n\"\n",
        encoding="utf-8",
    )
    fake_opencode.chmod(0o755)

    project_dir = tmp_path / "project"
    project_dir.mkdir()
    (project_dir / ".git").mkdir()
    context = project_dir / "context.txt"
    context.write_text("reference text\n", encoding="utf-8")
    target = project_dir / "out" / "generated.txt"

    result = subprocess.run(
        [
            sys.executable,
            str(installed_script),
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
        cwd=project_dir,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0
    assert target.read_text(encoding="utf-8") == "hello from installed generate\n"


def test_installed_ask_gemini_timeout_reports_selected_model_from_unrelated_cwd(tmp_path):
    skills_root = _install_skill_tree(tmp_path)
    installed_script = skills_root / "coworker-main" / "scripts" / "ask-gemini.py"

    fake_gemini = tmp_path / "bin" / "gemini"
    fake_gemini.parent.mkdir(parents=True, exist_ok=True)
    fake_gemini.write_text(
        "#!/bin/sh\n"
        "sleep 10\n",
        encoding="utf-8",
    )
    fake_gemini.chmod(0o755)

    project_dir = tmp_path / "project"
    project_dir.mkdir()
    (project_dir / ".git").mkdir()
    sample = project_dir / "sample.txt"
    sample.write_text("sample payload\n", encoding="utf-8")

    result = subprocess.run(
        [
            sys.executable,
            str(installed_script),
            "--gemini-bin",
            str(fake_gemini),
            "--paths",
            str(sample),
            "--question",
            "Summarize the sample payload.",
            "--timeout-sec",
            "1",
            "--model",
            "gemini-installed-test-model",
        ],
        cwd=project_dir,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 124
    assert "gemini did not return within 1 seconds" in result.stderr
    assert "gemini-installed-test-model" in result.stderr


def test_installed_task_gemini_writes_target_from_unrelated_cwd(tmp_path):
    skills_root = _install_skill_tree(tmp_path)
    installed_script = skills_root / "coworker-main" / "scripts" / "task-gemini.py"

    fake_gemini = tmp_path / "bin" / "gemini"
    fake_gemini.parent.mkdir(parents=True, exist_ok=True)
    fake_gemini.write_text(
        "#!/bin/sh\n"
        "printf \"<<<FILE_CONTENT_BEGIN>>>\\nhello from installed gemini generate\\n<<<FILE_CONTENT_END>>>\\n<verification_command>ls</verification_command>\\n\"\n",
        encoding="utf-8",
    )
    fake_gemini.chmod(0o755)

    project_dir = tmp_path / "project"
    project_dir.mkdir()
    (project_dir / ".git").mkdir()
    context = project_dir / "context.txt"
    context.write_text("reference text\n", encoding="utf-8")
    target = project_dir / "out" / "generated.txt"

    result = subprocess.run(
        [
            sys.executable,
            str(installed_script),
            "--gemini-bin",
            str(fake_gemini),
            "--spec",
            "Write a short greeting file.",
            "--context",
            str(context),
            "--target",
            str(target),
            "--timeout-sec",
            "5",
            "--model",
            "gemini-installed-task-model",
        ],
        cwd=project_dir,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0
    assert target.read_text(encoding="utf-8") == "hello from installed gemini generate\n"


def test_installed_coworker_brainstorm_skill_entry_path_works_from_skill_dir(tmp_path):
    skills_root = _install_skill_tree(tmp_path)
    skill_dir = skills_root / "coworker-brainstorm"
    installed_script = skill_dir / ".." / "coworker-main" / "scripts" / "brainstorm-coworkers.py"

    project_dir = tmp_path / "project"
    project_dir.mkdir()
    (project_dir / ".git").mkdir()
    sample = project_dir / "sample.txt"
    sample.write_text("sample payload\n", encoding="utf-8")

    fake_helpers = {
        "ask-opencode.py": "print('opencode ok')\n",
        "ask-goose.py": "print('Ran into this error: Authentication error')\n",
    }
    for helper_name, body in fake_helpers.items():
        helper = skills_root / "coworker-main" / "scripts" / helper_name
        helper.write_text(
            "#!/usr/bin/env python3\n"
            "from __future__ import annotations\n"
            f"{body}",
            encoding="utf-8",
        )

    result = subprocess.run(
        [
            sys.executable,
            str(installed_script),
            "--paths",
            str(sample),
            "--question",
            "Compare provider behavior from installed skill entry path.",
            "--providers",
            "opencode",
            "goose",
            "--timeout-sec",
            "5",
        ],
        cwd=skill_dir,
        capture_output=True,
        text=True,
        check=False,
    )

    session_notes = sorted([p for p in (project_dir / ".cowork" / "sessions").glob("*.md") if p.name != "Index.md"])

    assert session_notes
    session_text = session_notes[-1].read_text(encoding="utf-8")

    assert result.returncode == 1
    assert session_text.startswith("---\n")
    assert "schema: brainstorm" in session_text
    assert "providers:" in session_text
    assert "=== OPENCODE ===" in session_text
    assert "=== GOOSE ===" in session_text
    assert "Authentication error" in session_text
