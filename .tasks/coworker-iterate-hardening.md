# coworker-iterate-hardening

## Goal
Bring the `coworker-iterate.py` and `coworker-meeting.py` multi-turn scripts up to the new high-rigor ecosystem standards. This includes automating the "Search First" vault grounding, ensuring they parse the new `PromptPayload` structure, and hardening them against timeouts using the `run_with_preview` error handling patterns.

## Key files
- `skills/coworker-main/scripts/coworker-iterate.py`
- `skills/coworker-main/scripts/coworker-meeting.py`

## Decisions log
- 2026-05-10: Decided to upgrade the multi-turn conversational tools to match the automation and isolation standards established by the orchestrators (`brainstorm`, `vote`).
- 2026-05-10: Completed iterate hardening: implemented timeout resilience in `coworker-iterate.py` and `coworker-meeting.py`, and added autonomous FTS5 search injection. Verified with TDD.

## Open questions
- None. (Iterate remains a purely conversational design tool; worktree staging is reserved for code generation).

## Completed steps
- [x] Automated Retrieval: verify `iterate` and `meeting` inject `autonomous_context` from the FTS5 search into the initial room state.
- [x] Timeout Hardening: verify that intermediate turns failing due to timeout are logged as degraded turns rather than crashing the loop.
- [x] Updated `coworker-iterate.py` with search and timeout logic.
- [x] Updated `coworker-meeting.py` with search and timeout logic.

## TDD readiness
- Search Injection: ready (can reuse `CoworkSearch.get_relevant_context()`).
- Error Handling: ready (can mirror the `try...except subprocess.TimeoutExpired` pattern from `SwarmOrchestrator`).
