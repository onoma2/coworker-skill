# coworker-codex-provider

## Goal
Integrate the Codex CLI as a headless provider in the coworker ecosystem. This enables calling Codex for analysis and generation tasks from other agents, using the established `ask-*` and `task-*` patterns.

## Key files
- `skills/coworker-main/scripts/coworker_lib.py` — add `build_codex_env()` and failure classification
- `skills/coworker-main/scripts/ask-codex.py` — headless analysis wrapper
- `skills/coworker-main/scripts/task-codex.py` — headless generation wrapper
- `skills/coworker-codex/SKILL.md` — skill definition for Codex

## Decisions log
- 2026-05-10: Decided via brainstorm (Ollama/Opencode) to use XDG environment isolation and a `COWORKER_LEVEL` recursion guard for Codex.
- 2026-05-10: Completed implementation of headless Codex integration: added `ask-codex.py` and `task-codex.py` with XDG isolation, stdin transport, and recursion guard. Verified with TDD.

## Open questions
- None. (Chose `codex run` for initial transport for simplicity and stdout reliability).

## Completed steps
- [x] Codex Transport: add failing tests for `ask-codex.py` delivering prompt via stdin.
- [x] Isolation: add failing tests for `build_codex_env()` creating distinct XDG state directories.
- [x] Recursion Guard: add failing tests for the `COWORKER_LEVEL` abort logic.
- [x] Implement library helpers for Codex in `coworker_lib.py`.
- [x] Create `ask-codex.py` and `task-codex.py` wrappers.
- [x] Create `skills/coworker-codex/SKILL.md`.

## TDD readiness
- Wrappers: ready (copy-paste from existing `ask-*/task-*`).
- Env Logic: ready.

## Notes
- Pattern: Wrapped CLI provider.
- Tool: `codex`.
