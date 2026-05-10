# coworker-worktree-isolation

## Goal
Implement a high-rigor environment isolation system for multi-agent swarms using `git-worktree`. This ensures each swarm member has its own working directory to prevent file-system collisions, and provides a formal staging area for safe convergence and behavioral verification.

## Key files
- `skills/coworker-main/scripts/coworker_lib.py` — core worktree management logic
- `skills/coworker-main/scripts/coworker-worktree.py` — main CLI for lifecycle orchestration
- `.cowork/staging/` — persistent buffer for patches and transcripts

## Decisions log
- 2026-05-10: Synthesized Design Document recommending a "Staging-Area Convergence" approach for high-rigor verification.
- 2026-05-10: Completed worktree isolation and staging implementation: added `WorktreeManager`, `StagingArea`, and `ConvergenceEngine` to `coworker_lib.py`. Verified with TDD.

## Open questions
- None. (Symlinks preferred for static dependency directories; partial integration blocked by default for safety).

## Completed steps
- [x] Worktree Management: add failing tests for `WorktreeManager.create()` and `remove()`.
- [x] Staging Manifest: add failing tests for `StagingArea.submit()` recording patches and transcripts.
- [x] Convergence logic: add failing tests for `ConvergenceEngine.integrate()` re-verifying and committing.
- [x] Implement `WorktreeManager` class in `coworker_lib.py`.
- [x] Implement `StagingArea` class in `coworker_lib.py`.
- [x] Implement `ConvergenceEngine` class in `coworker_lib.py`.
- [x] Create `coworker-worktree.py` CLI wrapper.
- [x] Unify `ask` and `task` wrapper interfaces to support multiple paths.

## TDD readiness
- Worktree Manager: ready (git commands identified).
- Staging Area: ready (manifest schema selected).
- Convergence: ready (git apply --3way pattern selected).

## Notes
- Pattern: Worktree-per-provider, Staging-Area Convergence.
- Reference: `ref/isolation/README.md`
