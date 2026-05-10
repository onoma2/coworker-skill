# coworker-dag-consensus

## Goal
Formalize the consensus ledger as a Directed Acyclic Graph (DAG) by supporting append-only supersession events. This allows the system to track the complete evolution of decisions while always providing a "Ground Truth" of current, non-superseded rules.

## Key files
- `skills/coworker-main/scripts/coworker_lib.py` — CoworkConsensus class and DAG traversal
- `skills/coworker-main/scripts/coworker-decide.py` — CLI for superseding decisions
- `skills/coworker-main/scripts/coworker-search.py` — filtering for terminal nodes in DAG

## Decisions log
- 2026-05-10: Decided on an Append-Only DAG model to maintain Obsidian-style data integrity and auditability.
- 2026-05-10: Completed DAG consensus evolution: implemented `CoworkConsensus` in `coworker_lib.py`, hardened `update_consensus` with cycle detection, and updated the visual index to show supersession chains. Verified with TDD.

## Open questions
- None. (Linearity preferred; multiple superseders allowed but flagged as forking during retrieval. Zombies logged as gaps).

## Completed steps
- [x] DAG Traversal: add failing tests for `CoworkConsensus.get_terminal_decisions()` that ignores superseded entries.
- [x] Conflict Detection: add failing tests for `CoworkSearch` flagging new decisions that keyword-overlap with active terminal decisions.
- [x] Index Integrity: add failing tests ensuring `_rebuild_consensus_index` correctly renders the supersession chain.
- [x] Implement `CoworkConsensus` class in `coworker_lib.py`.
- [x] Harden `update_consensus` with cycle and zombie detection.
- [x] Update search and summary functions to respect terminal nodes.

## TDD readiness
- DAG Model: ready (ledger schema supports `supersedes` array).
- Search Filtering: ready (FTS5 can be filtered by `phase` and `supersedes` status).

## Notes
- Pattern: Terminal Node Retrieval.
