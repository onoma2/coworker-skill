# coworker-model-tier-selection

## Goal
Nudge all coworker skills (ask, task, brainstorm, audit, etc.) to automatically select the most appropriate model tier/rank when dispatching work to providers, based on task complexity (easy analysis vs hard generation vs architecture design). Builds on the existing `LeaderboardEngine`, `get_model_for_role`, `detect_mode`, and config.json role mapping.

## Key files
- `skills/coworker-main/scripts/coworker_lib.py` — contains `LeaderboardEngine`, `get_model_for_role`, `detect_mode`
- `skills/coworker-main/scripts/ask-opencode.py:59` — static `DEFAULT_OPENCODE_MODEL` resolution
- `skills/coworker-main/scripts/task-codex.py:151` — static model resolution via `get_model_for_role`
- `skills/coworker-main/scripts/brainstorm-coworkers.py` — `auto_swarm` uses leaderboard for provider selection only
- `skills/coworker-main/config.json` — current empty `models` and `roles` mapping
- `.cowork/artifacts/model-rank-complexity-brainstorm.md` — design doc from dual-coworker brainstorm (codex only; opencode empty)

## Decisions log
- 2026-05-11: Brainstorm completed. Codex proposed 3 approaches; recommends **Tiered Role Expansion** (Phase 1) + **Leaderboard-Guided Fallback** (Phase 2). Synthesis saved to `.cowork/artifacts/model-rank-complexity-brainstorm.md`.
- 2026-05-11: Ambiguities identified: (1) rule-based vs smart classifier for complexity, (2) universal vs per-provider tier aliases, (3) alignment with in-flight [d210] markdown profiles, (4) no cost enforcement infra yet.
- 2026-05-11: **File-passing architecture flaw discovered.** All `ask-*`/`task-*` wrappers (except opencode) inline entire file contents via `read_corpus()` into the prompt. When `coworker_lib.py` (3917 lines) was passed, codex received a ~5700-line prompt. This is wasteful and breaks for large codebases. The redesign principle: **provider-native file reading, not background copypaste.** Agentic providers (codex, goose) have sandboxed file tools — they should receive paths, not inlined text. Only dumb providers (ollama) need inlining.
- 2026-05-11: **Third mode decision.** `render_analysis_prompt()` currently has a binary: `use_attached_files=True` (generic "attached files" message) vs `False` (giant `<corpus>` inline). A third mode is needed: `provider_reads_files` — lists explicit paths for agentic providers to read themselves. This preserves the global-skills-pool architecture because the wrapper validates paths locally and can resolve absolute paths via `infer_project_root()` before dispatch.

## Open questions
- [ ] Should `classify_complexity` be rule-based heuristic v0 or smarter classifier?
- [ ] Should tier aliases (`simple/medium/hard`) be universal across providers or per-provider?
- [ ] Does tier policy land in `config.json` or `.cowork/profiles/*.md` frontmatter (align with [d210])?
- [ ] Should we implement Phase 1 only, or Phase 1+2 together?
- [ ] **File-passing redesign scope:** Should the third mode (`provider_reads_files`) be implemented as part of this task or split into a separate hardening task? It affects all wrappers, not just model selection.
- [ ] **Provider capability map:** Do we maintain an explicit registry of which providers support file-reading (`codex`, `goose`, `opencode`) vs which need inlining (`ollama`)? Or do we detect at runtime?
- [ ] **Absolute vs relative paths:** When passing paths to agentic providers, should the wrapper resolve to absolute paths via `infer_project_root()` so global skill pool execution works correctly regardless of CWD?

## Completed steps
- [x] Dual-coworker brainstorm with opencode + codex (opencode empty, codex survivor)
- [x] Synthesize design doc with Architecture, Data Flow, Error Handling, Test Strategy
- [x] Identify ambiguity callouts for user confirmation
- [x] **TDD implementation of third mode (provider-native file referencing)**
  - Added `context_paths` to `PromptPayload` in `coworker_lib.py`
  - Updated `render_analysis_prompt()` to list paths when `context_paths` is set
  - Updated `render_generation_prompt()` to list reference files when `context_paths` is set
  - Fixed `deserialize_prompt_payload()` to restore tuple type for `context_paths`
  - Updated all `ask-*` wrappers to pass `context_paths` instead of inlining corpus
  - Updated all `task-*` wrappers to pass `context_paths` instead of inlining corpus
  - Fixed `task-opencode.py` to attach ALL paths via `--file`, not just `args.context`
  - Fixed pre-existing bug in `ask-goose.py` (missing `--model` arg referenced later)
  - Added `tests/test_coworker_prompt.py` with 18 tests covering payload, prompt rendering, and wrapper behavior
  - Full suite: 134 passed, 5 failed (3 pre-existing async, 1 pre-existing vote elo_score, 0 regressions from this change)

## Notes
- Related to active `coworker-leaderboard` task (Move 9) — this task consumes leaderboard data but changes dispatch logic, not benchmark fetching.
- Decision [d210] (Agent Profiles as Markdown) may change where config lives; design is compatible with either path.
