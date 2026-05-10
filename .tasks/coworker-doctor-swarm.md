# coworker-doctor-swarm

## Goal
Implement a new diagnostic tool `coworker-doctor` to verify vault integrity.
1. **Ledger Integrity**: Verify all `supersedes` IDs in `consensus.jsonl` exist.
2. **Index Consistency**: Verify all session notes are listed in `Index.md`.

This task uses **Swarm Worktree Isolation** to build components in parallel.

## Key files
- `skills/coworker-main/scripts/coworker_lib.py` — implementation of integrity classes
- `skills/coworker-main/scripts/coworker-doctor.py` — new CLI wrapper
- `.cowork/staging/coworker-doctor/` — staging area for parallel components

## Decisions log
- 2026-05-10: Initialized parallel implementation using `coworker-worktree` to demonstrate isolation and convergence.
- 2026-05-10: Completed `coworker-doctor` implementation: built ledger and index checkers in parallel isolated worktrees, integrated via staging area, and verified behavioral consistency.

## Open questions
- None. (`coworker-doctor` currently reports only; automatic fixing deferred to future enhancement).

## Completed steps
- [x] Ledger Integrity: implement `LedgerIntegrityChecker` in isolated worktree.
- [x] Index Consistency: implement `IndexConsistencyChecker` in isolated worktree.
- [x] Convergence: integrate both components into the main branch.
- [x] Implement `coworker-doctor.py` CLI wrapper.
- [x] Cleanup worktrees.

## TDD readiness
- Swarm Isolation: ready (`coworker-worktree` CLI active).
- Component Design: ready (requirements clear).

## Notes
- Task ID: `coworker-doctor`
- Worktrees: `doctor-ledger`, `doctor-index`
