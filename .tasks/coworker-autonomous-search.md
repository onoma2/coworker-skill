# coworker-autonomous-search

## Goal
Automate the "Search First" iron law by integrating autonomous technical memory retrieval into the core orchestration scripts. Orchestrators should automatically query the .cowork FTS5 index based on the input question/proposal and inject relevant past decisions into the coworker prompts.

## Key files
- `skills/coworker-main/scripts/coworker_lib.py` — core search and prompt rendering logic
- `skills/coworker-main/scripts/brainstorm-coworkers.py` — automated search injection for brainstorms
- `skills/coworker-main/scripts/coworker-vote.py` — automated search injection for votes
- `skills/coworker-main/scripts/coworker-decide.py` — indexing verification

## Decisions log
- 2026-05-10: Decided to automate the "Search First" mandate to ensure all coworker interactions are grounded in past decisions without manual intervention.
- 2026-05-10: Completed autonomous search automation: all orchestrators (`brainstorm`, `vote`) and helpers (`ask-*`, `task-*`) now perform automatic vault searches. Verified with a real-life brainstorm run.

## Open questions
- None. (Distillation decided: use first-line summaries of Top 5 decisions to avoid context bloat).

## Completed steps
- [x] Automated Retrieval: add failing tests for `CoworkSearch.get_relevant_context(query)` that returns a formatted prompt block of related decisions.
- [x] Brainstorm Integration: add failing tests for `brainstorm-coworkers.py` ensuring the final payload includes an `autonomous_context` field populated from search.
- [x] Vote Integration: add failing tests for `coworker-vote.py` ensuring the proposal sent to providers is augmented with relevant vault history.
- [x] Integrated `CoworkSearch` into all individual `ask-*` and `task-*` helpers for standalone autonomy.

## TDD readiness
- Automated Retrieval: ready (FTS5 search is already implemented, needs prompt-formatter).
- Orchestrator Wiring: ready (wrappers use `PromptPayload` which can be extended).

## Notes
- Pattern: "Search-Augmented Generation" (SAG) for agents.
- Goal: zero-effort grounding.
