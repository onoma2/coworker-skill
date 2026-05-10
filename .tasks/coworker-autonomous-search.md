# coworker-autonomous-search

## Goal
Implement a background worker system that autonomously performs health audits, vision checks, and gap detection. This operationalizes the 'Background Workers' (F17) pattern and the 'Vault Integrity Subsystem' design (d208).

## Key files
- `skills/coworker-main/scripts/coworker-worker.py` — background worker wrapper
- `skills/coworker-main/scripts/coworker_lib.py` — `VaultWatchdog` and `HealthDashboard` classes
- `.cowork/HEALTH.md` — visual pulse of the project

## Decisions log
- 2026-05-10: Initialized 'Autonomous Auditor' (d211) to move from reactive to continuous project health enforcement.

## Open questions
- [ ] How to handle process priority (niceness) for background workers?
- [ ] Should we use a crontab-like scheduler or a simple sleep loop?
- [ ] How to visualize metrics in `HEALTH.md` without complex graphing libraries (sticking to standard Markdown/Unicode)?

## Next TDD tracks
- [ ] Worker Wrapper: add tests for `coworker-worker.py` spawning detached processes and logging to a dedicated worker log.
- [ ] Watchdog Heartbeat: verify `VaultWatchdog` can detect a worker that stops outputting and record a gap.
- [ ] Metric Synthesis: verify `HealthDashboard` can correctly calculate parity/drift/creep from the vault.

## TDD readiness
- Background Spawning: ready (can reuse `run_with_preview` logic with `is_background=True` style).
- FTS5 Metrics: ready (can query the existing search.db).

## Notes
- Pattern: F17 (Background Workers).
- Priority: High (Hardens project integrity).
