from __future__ import annotations

import os
import re
import stat
import subprocess
import sys
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Any

# Bootstrap library path
lib_dir = Path(__file__).resolve().parent.parent / "skills" / "coworker-main" / "scripts"
if str(lib_dir) not in sys.path:
    sys.path.insert(0, str(lib_dir))

import coworker_lib

DECISION_REF_RE = re.compile(r"\[(d[0-9]+)\]|\b(d[0-9]+)\b", re.IGNORECASE)
TEXT_EXTENSIONS = {
    ".json",
    ".jsonl",
    ".md",
    ".py",
    ".sh",
    ".txt",
    ".yaml",
    ".yml",
}


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    message: str
    path: str | None = None

    def render(self) -> str:
        if self.path:
            return f"[{self.code}] {self.path}: {self.message}"
        return f"[{self.code}] {self.message}"


class CoworkValidator:
    def __init__(self, repo_root: str | Path | None = None) -> None:
        self.repo_root = Path(repo_root or self._git_repo_root()).resolve()

    def get_staged_files(self) -> list[str]:
        output = self._git("diff", "--cached", "--name-only", "--diff-filter=ACMR")
        return [line.strip() for line in output.splitlines() if line.strip()]

    def validate_staged(self) -> list[ValidationIssue]:
        staged_files = self.get_staged_files()
        if not staged_files:
            return []

        issues: list[ValidationIssue] = []
        issues.extend(self._check_consensus_mismatch(staged_files))
        issues.extend(self._check_frontmatter_schema(staged_files))
        issues.extend(self._check_missing_tdd_transcript(staged_files))
        issues.extend(self._check_stale_staged_files(staged_files))
        return issues

    def _check_consensus_mismatch(self, staged_files: Iterable[str]) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        for path in staged_files:
            if not path.startswith(".cowork/consensus/"):
                continue
            if not path.endswith(".md"):
                continue
            
            # Check if note matches ledger
            note_id = Path(path).stem
            if not coworker_lib.validate_consensus_note_against_ledger(note_id, self.repo_root):
                issues.append(ValidationIssue(
                    code="consensus-mismatch",
                    path=path,
                    message="Consensus note does not match the append-only ledger."
                ))
        return issues

    def _check_frontmatter_schema(self, staged_files: Iterable[str]) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        for path in staged_files:
            if not path.endswith(".md"):
                continue
            
            full_path = self.repo_root / path
            if not full_path.exists():
                continue
                
            text = full_path.read_text(encoding="utf-8")
            if text.startswith("---\n"):
                try:
                    # Use existing coworker_lib splitter
                    fm, body = coworker_lib._split_frontmatter(text)
                    required = ["id", "schema"]
                    missing = [k for k in required if k not in fm]
                    if missing:
                        issues.append(ValidationIssue(
                            code="frontmatter-schema",
                            path=path,
                            message=f"Missing required keys: {', '.join(missing)}"
                        ))
                except Exception as e:
                    issues.append(ValidationIssue(
                        code="frontmatter-schema",
                        path=path,
                        message=f"Failed to parse frontmatter: {e}"
                    ))
        return issues

    def _check_missing_tdd_transcript(self, staged_files: Iterable[str]) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        for path in staged_files:
            if not path.startswith(".cowork/sessions/"):
                continue
            if not path.endswith(".md"):
                continue
            
            full_path = self.repo_root / path
            text = full_path.read_text(encoding="utf-8")
            fm, _ = coworker_lib._split_frontmatter(text)
            
            if fm.get("schema") == "task":
                session_id = Path(path).stem
                # Check for transcript artifact
                art_dir = self.repo_root / ".cowork" / "artifacts" / session_id
                transcript_exists = any(f.name.startswith("verification_transcript") for f in art_dir.glob("*.md")) if art_dir.exists() else False
                
                if not transcript_exists:
                    issues.append(ValidationIssue(
                        code="missing-tdd-transcript",
                        path=path,
                        message="Missing Verification Transcript for task session."
                    ))
        return issues

    def _check_stale_staged_files(self, staged_files: Iterable[str]) -> list[ValidationIssue]:
        unstaged_output = self._git("diff", "--name-only")
        unstaged = {line.strip() for line in unstaged_output.splitlines() if line.strip()}
        stale = sorted(path for path in staged_files if path in unstaged)
        return [
            ValidationIssue(
                code="stale-staged-files",
                path=path,
                message="Stale file: has unstaged modifications after staging."
            )
            for path in stale
        ]

    def _git(self, *args: str) -> str:
        completed = subprocess.run(
            ["git", *args],
            cwd=self.repo_root,
            check=True,
            capture_output=True,
            text=True,
        )
        return completed.stdout

    def _git_repo_root(self) -> str:
        completed = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            check=True,
            capture_output=True,
            text=True,
        )
        return completed.stdout.strip()


def install_precommit_hook(repo_root: str | Path | None = None) -> None:
    root = Path(repo_root or _git_repo_root()).resolve()
    hooks_dir = root / ".git" / "hooks"
    if not hooks_dir.exists():
        return

    hook_path = hooks_dir / "pre-commit"
    hook_body = f"""#!/usr/bin/env bash
# coworker-skill pre-commit hook
set -euo pipefail

repo_root="$(git rev-parse --show-toplevel 2>/dev/null || true)"
if [ -z "${{repo_root}}" ]; then
  echo "pre-commit: unable to resolve git repository root" >&2
  exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "pre-commit: python3 is required for coworker validation" >&2
  exit 1
fi

exec python3 "${{repo_root}}/skills/coworker-main/scripts/coworker-worker.py" validate --staged
"""
    hook_path.write_text(hook_body, encoding="utf-8")
    hook_path.chmod(hook_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _git_repo_root() -> str:
    completed = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        check=True,
        capture_output=True,
        text=True,
    )
    return completed.stdout.strip()


def main(argv: list[str] | None = None) -> int:
    args = argv or sys.argv[1:]
    if not args or args[0] != "validate":
        print("usage: coworker-worker validate [--staged]", file=sys.stderr)
        return 2

    validator = CoworkValidator()
    issues = validator.validate_staged()
    if not issues:
        print("Coworker: Integrity check PASSED.", file=sys.stderr)
        return 0

    print("\x1b[31mCoworker: Integrity check FAILED\x1b[0m", file=sys.stderr)
    for issue in issues:
        print(f"  - {issue.render()}", file=sys.stderr)
    print("\nFix the issues above or bypass with 'git commit --no-verify'.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
