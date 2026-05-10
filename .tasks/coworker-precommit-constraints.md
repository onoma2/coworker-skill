# coworker-precommit-constraints

## Goal
Implement Move 3: Pre-Commit Constraint Enforcement (Pattern F21). Proactively enforce project integrity by validating consensus consistency, frontmatter schemas, and TDD compliance during the `git commit` lifecycle.

## Key files
- `skills/coworker-main/scripts/coworker_lib.py` — implement `CoworkValidator`.
- `skills/coworker-main/scripts/coworker-worker.py` — add `validate` command.
- `.git/hooks/pre-commit` — automated hook installation.

## Decisions log
- 2026-05-10: Initialized d213 implementation. Decided on a "Thin Wrapper" pattern for the git hook to maintain portability and unit-testability.

## Completed steps
- [x] Brainstorm Technical Roadmap (Move 3: F21).

## Next TDD tracks
- [ ] Hook Installation: verify `ensure_cowork_init()` correctly creates the `.git/hooks/pre-commit` file with executable permissions.
- [ ] Consensus Validation: verify `CoworkValidator` rejects a commit if a consensus note is modified but doesn't match the ledger.
- [ ] Schema Validation: verify rejection of notes with missing or malformed frontmatter.
- [ ] TDD Validation: verify rejection of `task` sessions missing verification transcripts.
- [ ] Stale File Check: verify rejection if a staged file has uncommitted working-tree changes.

## TDD readiness
- git-hooks: ready (can mock `.git/` in tests).
- validator: ready (can reuse `validate_consensus_note_against_ledger`).

## Notes
- Pattern: F21 (Constraint Enforcement).
- Escape Hatch: `git commit --no-verify`.
