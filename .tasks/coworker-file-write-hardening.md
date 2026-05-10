# coworker-file-write-hardening

## Goal
Harden the file-write boundary for `coworker-task` (generation) operations. Implement a "SafeFileWrite" utility that performs a pre-flight staleness check using git. If the target file has uncommitted changes, the script must abort the write to prevent silent overwrites of user work.

## Key files
- `skills/coworker-main/scripts/coworker_lib.py` — SafeFileWrite logic
- `skills/coworker-main/scripts/task-opencode.py` — integration of safe write
- `skills/coworker-main/scripts/task-goose.py` — integration of safe write
- `skills/coworker-main/scripts/task-ollama.py` — integration of safe write
- `skills/coworker-main/scripts/task-gemini.py` — integration of safe write

## Decisions log
- 2026-05-10: Decided to keep the full-file sentinel generation pattern but harden the final write step with git-based pre-flight checks, inspired by `ccpm` patterns.
- 2026-05-10: Completed file-write hardening: implemented `safe_file_write` utility with git-status checks to prevent overwriting dirty files, and integrated it into all `task-*` wrappers. Verified with TDD.

## Open questions
- None. (Task aborts completely on dirty files to force human resolution. Structural smoke tests deferred).

## Completed steps
- [x] SafeFileWrite Logic: add failing tests for a utility that checks `git status --porcelain` before writing.
- [x] Task Wrapper Integration: add failing tests for the `task-*` wrappers ensuring they abort/error when attempting to overwrite a dirty file.
- [x] Implemented `safe_file_write` in `coworker_lib.py`.
- [x] Updated all `task-*` wrappers to use the safe write utility.

## TDD readiness
- Git Pre-flight: ready (commands identified: `git status --porcelain <file>`).

## Notes
- Pattern: Pre-write Staleness Check.
- Reference: `ref/isolation/git-worktree/ccpm/skill/ccpm/references/execute.md` (Preflight checks).
