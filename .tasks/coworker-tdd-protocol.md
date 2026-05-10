# coworker-tdd-protocol

## Goal
Operationalize a high-rigor TDD protocol for coworker generation tasks. This mandates the creation of Verification Transcripts by the primary agent to ensure all generated code is behaviorally verified before being presented as "done."

## Key files
- `skills/coworker-task/SKILL.md` — updated verification mandate and TDD cycle
- `skills/coworker-main/scripts/coworker_lib.py` — sentinel extraction for verification commands
- `.cowork/templates/verification-transcript.md` — standard template for evidence

## Decisions log
- 2026-05-10: REJECTED auto-execution of generated code in wrappers for security reasons; mandated primary agent verification instead.
- 2026-05-10: Completed TDD protocol operationalization: implemented `VerificationTranscript` and `CoworkTDDAuditor` in `coworker_lib.py`, updated `SKILL.md` mandates, and provided a standard template. Verified with TDD.

## Open questions
- None. (Transcripts are recorded as session artifacts to maintain atomicity; linking back to gaps is handled by the `CoworkTDDAuditor` generating new gaps if transcripts are missing).

## Completed steps
- [x] Sentinel Extraction: add failing tests for multiple `<verification_command>` blocks in a single response.
- [x] Transcript Rendering: add failing tests for a `VerificationTranscript` generator that produces the required TDD status headers.
- [x] Audit Integration: add failing tests for a post-hoc auditor that flags generation tasks without corresponding transcripts.
- [x] Implement TDD helpers in `coworker_lib.py`.
- [x] Update `coworker-task/SKILL.md` with the formal RED-GREEN-IMPROVE cycle.
- [x] Create `.cowork/templates/verification-transcript.md`.

## TDD readiness
- Protocol: ready (RED-GREEN-IMPROVE cycle defined).
- Templates: ready (standard markdown blocks selected).

## Notes
- Iron Law: No generation claim is valid without fresh verification evidence.
