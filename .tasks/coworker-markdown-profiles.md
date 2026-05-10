# coworker-markdown-profiles

## Goal
Implement "Agent Profiles as Markdown" (A1) to move project configuration into the `.cowork/` vault. This replaces the hidden `config.json` with human-browsable markdown files with YAML frontmatter, making the vault a self-contained unit of memory and configuration.

## Key files
- `skills/coworker-main/scripts/coworker_lib.py` — update `load_config` and `ensure_cowork_init`
- `.cowork/profiles/` — new directory for agent/provider definitions
- `.cowork/profiles/Index.md` — visual index of active profiles

## Decisions log
- 2026-05-10: Decided via multi-provider vote (d209/d210) to implement markdown profiles as the next foundational feature.
- 2026-05-10: Completed implementation: upgraded to full YAML parsing, moved configuration into `.cowork/profiles/`, and automated profiles indexing. Verified with TDD.

## Open questions
- None. (Performance concerns mitigated by lightweight YAML parsing; sensitive keys remain in environment).

## Completed steps
- [x] Profile Directory: add failing tests for `ensure_cowork_init` creating the `profiles/` directory and default profiles.
- [x] Markdown Config Loading: add failing tests for `load_config` prioritizing markdown profiles over JSON.
- [x] Frontmatter Parsing: add failing tests for complex YAML frontmatter in profiles (model lists, role mapping).
- [x] Upgrade custom frontmatter parser to PyYAML.
- [x] Implement default profile generation in `ensure_cowork_init`.
- [x] Refactor `load_config` to merge profiles into the global configuration.

## TDD readiness
- Directory Structure: ready.
- Frontmatter Logic: ready (can reuse `_split_frontmatter`).

## Notes
- Pattern: A1 (Agent Profiles as Markdown).
- Reference: `ref/bandai-ideas.md`.
