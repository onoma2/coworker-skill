# coworker-wrapper-hardening

## Goal
Implement Move 2 of the Industrial Hardening phase: Industrial Polling. Harden the `run_with_preview` core logic to eliminate latency and prevent deadlocks without adding new dependencies (like asyncio).

## Key files
- `skills/coworker-main/scripts/coworker_lib.py` — refactor `run_with_preview` and `_kill_child`.

## Decisions log
- 2026-05-10: Decided to move from 'asyncio' to 'Industrial Polling' using standard `threading` and `selectors` to maintain zero-setup portability (Pattern: B3 - Robust Process Management).
- 2026-05-10: Completed implementation: hardened `run_with_preview` with 0.1s poll latency, continuous buffer draining, and `os.setsid()` for reliable process-group reaping. Verified with TDD.

## Open questions
- None. (Maintained zero external dependencies by sticking to stdlib threading/selectors).

## Completed steps
- [x] Analyze performance report and identify deadlock root causes.
- [x] Instant Response: verify the runner responds to output instantly without poll-interval delays.
- [x] Group Cleanup: verify that killing the runner also kills any sub-processes spawned by the provider.
- [x] Buffer Draining: verify the runner can handle massive outputs (100KB+) without deadlocking.

## TDD readiness
- selectors: ready.
- threading: ready.

## Notes
- Constraint: No new external dependencies.
- Fix: Solves the "10-minute Codex Reasoning hang".
