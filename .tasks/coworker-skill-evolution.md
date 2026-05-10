# coworker-skill-evolution

## Goal
Implement high-signal improvements to the coworker skill ecosystem, including SQLite FTS5 hybrid search for memory, two-phase consensus for voting, and standardized severity reporting for audits and test matrices.

## Key files
- `skills/coworker-main/scripts/coworker_lib.py` — core logic for search indexing and consensus
- `skills/coworker-main/scripts/coworker-vote.py` — implementation of two-phase commit logic
- `skills/coworker-main/scripts/brainstorm-coworkers.py` — integration with hybrid search
- `skills/coworker-audit/SKILL.md` — severity block standardization
- `skills/coworker-testmatrix/SKILL.md` — gap analysis patterns

## Decisions log
- 2026-05-10: Synthesized Design Document recommending SQLite FTS5 over external vector DBs for "intentionally light" hybrid search.
- 2026-05-10: Completed skill evolution: implemented FTS5 search, two-phase voting, severity extraction, and gap ledger. All verified with TDD.

## Open questions
- None. (Immutable ledger vs live state decided: `gaps.jsonl` is append-only for history, but status field allows for "closing" gaps).

## Completed steps
- [x] Brainstorm and Design Synthesis for skill evolution.
- [x] Search Indexing: add failing tests for `CoworkSearch` FTS5 upsert, entity extraction (`[[links]]`, `#tags`), and keyword ranking.
- [x] Consensus Evolution: add failing tests for `update_consensus` two-phase logic (`propose` vs `commit`) and indexer filtering.
- [x] Severity Extraction: add failing tests for `extract_sentinel_block` with multiple severities and nested markdown.
- [x] Gap Ledger: add failing tests for `CoworkGapRegistry` appending to `gaps.jsonl` and link-back to sessions.

## TDD readiness
- SQLite FTS5 Search: ready (schema defined in design).
- Two-Phase Voting: ready (logic identified in design).
- Severity Reporting: ready (sentinel patterns selected).

## Notes
- Reference: `ref/agentic-skills-comparison.md`
- Target pattern: `everything-claude-code` style severity levels and `ruflo-testgen` gap analysis.
