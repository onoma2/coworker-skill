# coworker-generation-gate

## Goal
Implement Move 3 of the Industrial Hardening phase: XML Schema Enforcement (GenerationGate). Proactively enforce mandatory XML tags (like `<verification_command>`) at generation time by validating the model's output before it is accepted.

## Key files
- `skills/coworker-main/scripts/coworker_lib.py` — implement `XMLSchemaValidator` and update `render_generation_prompt`.
- `skills/coworker-main/scripts/task-*.py` — integrate the generation gate into all generation wrappers.

## Decisions log
- 2026-05-10: Initialized 'GenerationGate' (Move 3) based on the Advanced Hardening brainstorm. Decided to use `xml.etree.ElementTree` for rigorous parsing.
- 2026-05-10: Completed implementation: added `XMLSchemaValidator` with regex fallback for robustness, updated `render_generation_prompt` with skeleton injection, and integrated the gate into all `task-*.py` wrappers. Verified with TDD.

## Open questions
- None. (Handled partial XML via regex fallback; wrappers now return exit code 1 on compliance failure).

## Completed steps
- [x] XML Parser: verify `XMLSchemaValidator` handles valid/invalid tags and whitespace formatting.
- [x] Prompt Skeleton: verify `render_generation_prompt` injects the mandatory XML template.
- [x] Wrapper Enforcement: verify `task-codex.py` rejects a response that lacks the `<verification_command>` tag.
- [x] Integrate XML gate into all generation wrappers (Gemini, Goose, Ollama, Opencode).
- [x] Update test mocks to include mandatory tags.

## TDD readiness
- xml.etree: ready (stdlib).
- prompt logic: ready.

## Notes
- Pattern: Behavioral Rigor / Constraint Enforcement.
- Priority: High (Ensures TDD compliance).
