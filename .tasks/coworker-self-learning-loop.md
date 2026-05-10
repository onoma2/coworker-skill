# coworker-self-learning-loop

## Goal
Implement the 'Self-Learning Loop' (Move 1 / F16). Enable the system to autonomously mine failure patterns from `gaps.jsonl` and `sessions/` and propose behavioral corrections as modular fragments in `.cowork/instructions.d/`.

## Key files
- `skills/coworker-main/scripts/coworker_lib.py` — implement `CoworkRetrospective` and instruction merging logic.
- `skills/coworker-main/scripts/coworker-worker.py` — add `retrospective` command to the background auditor.
- `.cowork/instructions.d/` — directory for modular behavioral corrections.

## Decisions log
- 2026-05-10: Initialized d212. Decided to use the Unix-style `.d/` pattern for instruction fragments (`.cowork/instructions.d/`) to prevent agentic rot and preserve the Iron Laws.

## Open questions
- [ ] What is the minimum threshold of failures before a correction is proposed? (Default: 2 failures in 24h).
- [ ] How to visually distinguish human vs. machine instructions in the prompt?

## Next TDD tracks
- [ ] Instruction Merging: verify `get_coworker_guidelines()` correctly joins base `AGENTS.md` with fragments in `.cowork/instructions.d/`.
- [ ] Retrospective Mining: verify `CoworkRetrospective` identifies a "Timeout Chain" from `gaps.jsonl`.
- [ ] Fragment Proposal: verify the system can write a new fragment note with correct metadata.

## TDD readiness
- YAML Parsing: ready (via PyYAML upgrade).
- FTS5 Search: ready.

## Notes
- Pattern: F16 (Self-Learning Loop).
- Safeguard: Core `AGENTS.md` is immutable to agents.
