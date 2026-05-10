# coworker-integrity-sentinel

## Goal
Implement Move 5 of the Industrial Hardening phase: The Integrity Sentinel. Enforce rigorous use of the .cowork/ infrastructure by the Primary Agent through runtime decorators, automated search-proof injection, and commit-to-ledger drift auditing.

## Key files
- `skills/coworker-main/scripts/coworker_lib.py` — implement `@enforce_vault`, `activate_session`, and updated `render_prompt` logic.
- `skills/coworker-main/scripts/coworker-worker.py` — add drift audit pass.

## Decisions log
- 2026-05-10: Received high-rigor design from Codex (d217). Decided to implement runtime enforcement to prevent vault bypass.

## Open questions
- [ ] How should the agent 'announce' its session ID to the library? (Decision: Use `COWORK_SESSION_ID` environment variable as the standard transport).

## Next TDD tracks
- [ ] Session Enforcement: verify `safe_file_write` raises `SessionEnforcementError` if no session is active.
- [ ] Search Proof: verify `render_generation_prompt` auto-injects search results if no proof artifact exists.
- [ ] Ledger Drift: verify `CoworkTDDAuditor` detects a commit touching `coworker_lib.py` that lacks a corresponding consensus entry.

## TDD readiness
- Decorators: ready.
- Git Log: ready (via subprocess).

## Notes
- Pattern: F21 (Constraint Enforcement).
- Iron Law: Mandatory Decision Recording.
