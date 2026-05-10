# coworker-context-optimization

## Goal
Implement Move 1 of the Industrial Hardening phase: Smart Context Truncation. Build a `TokenBudgetManager` to prevent '400 Bad Request' errors by dynamically truncating session history and corpus data based on model-specific limits and priority scoring.

## Key files
- `skills/coworker-main/scripts/coworker_lib.py` — implement `TokenBudgetManager` and update `read_corpus`.
- `skills/coworker-main/scripts/ask-*.py` — integrate token awareness into all wrappers.

## Decisions log
- 2026-05-10: Decided via Master Synthesis (d214) to prioritize Context Optimization over event-driven wrappers due to immediate ROI in preventing context-overflow failures.
- 2026-05-10: Completed implementation: added `TokenBudgetManager` with heuristic character-to-token ratio, priority-aware block truncation, and structural XML `<turn>` boundary detection. Verified with TDD.

## Open questions
- None. (Used 4:1 heuristic for portability; set default budget to 8k tokens).

## Completed steps
- [x] Budget Calculation: verify `TokenBudgetManager` correctly identifies when a corpus exceeds a specified limit.
- [x] Priority Truncation: verify the manager preserves 'HIGH' priority blocks (consensus) over 'LOW' priority blocks (repo files).
- [x] Sliding Window: verify large meeting transcripts are truncated by turn boundaries.
- [x] Implement `TokenBudgetManager` in `coworker_lib.py`.
- [x] Integrate truncation logic into `render_analysis_prompt` and `render_generation_prompt`.
- [x] Refactor `get_recent_history_text` to be budget-aware.

## TDD readiness
- Heuristic logic: ready.
- Corpus reading: ready.

## Notes
- Pattern: F18 (Context Windowing / Smart RAG).
- Constraint: No external library dependencies for the tokenizer (maintain drop-folder portability).
