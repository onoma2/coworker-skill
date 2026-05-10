# coworker-foundation-hardening

## Goal
Stabilize the coworker skill ecosystem by hardening the shared provider boundary first, then formalizing `.cowork/` persistence, then adding lightweight skill-contract validation. This keeps the repo aligned with the portability and local-persistence goals in `.cowork/VISION.md` while addressing the live provider failure modes seen in the brainstorm workflow.

## Key files
- `.cowork/VISION.md` — product intents, constraints, and parity/drift thresholds.
- `AGENTS.md` — workspace-level delegation and synchronization rules.
- `skills/coworker-main/scripts/coworker_lib.py` — shared wrapper mechanics and the likely Iteration 1 boundary.
- `skills/coworker-main/scripts/brainstorm-coworkers.py` — current multi-provider orchestration path and partial-failure behavior.
- `skills/coworker-main/scripts/ask-opencode.py` — provider-specific analysis wrapper with known WAL/checkpoint failure path.
- `skills/coworker-main/scripts/ask-goose.py` — provider-specific analysis wrapper with auth/invocation failure path.

## Decisions log
- 2026-05-07: Adopt the default task slug `coworker-foundation-hardening` and track the brainstorm-derived sequence as one workstream.
- 2026-05-07: Use the sequencing shared-boundary hardening -> `.cowork` schema formalization -> skill-contract validation as the current recommended path.
- 2026-05-07: Start Iteration 1 by introducing a shared `ProviderRunResult` classification path in `coworker_lib.py` and wiring the analysis wrappers plus `brainstorm-coworkers.py` to it before attempting broader persistence work.
- 2026-05-07: Fix the opencode wrapper contract immediately because both `ask-opencode.py` and `task-opencode.py` were building prompts without passing them to `opencode run`.
- 2026-05-07: The `coworker-testmatrix` attempt did not return usable output because `opencode` failed on environment/parser issues and `goose` timed out, so the first pytest suite was designed and implemented locally instead.
- 2026-05-07: Treat the repo as TDD-first from this point onward: failing test first, then implementation, then verification.
- 2026-05-07: Split the next work into two TDD tracks: local wrapper-reliability tests for known failure surfaces and installed-layout portability tests that simulate dropped skill folders under user home skill roots.
- 2026-05-07: The repo is now TDD-ready for wrapper reliability in repo layout, but not yet TDD-ready for the overall drop-folder ecosystem because installed-layout portability coverage is still missing.
- 2026-05-09: Split the skill contracts into `coworker-ask` for analysis and `coworker-task` for generation, but keep the Python helpers under `coworker-main/scripts/` until entrypoint ownership or config policy actually diverges.
- 2026-05-09: Align task-wrapper filenames and references on the `task-*` naming so the runtime surface matches the new skill split.
- 2026-05-10: Introduce a shared `PromptPayload` serialization/rendering boundary in `coworker_lib.py`, keep direct `--question`/`--spec` bare-prompt fallback intact, and migrate provider-facing wrappers away from XML-tagged prompt text.
- 2026-05-10: `opencode` needs a stricter provider-specific transport than the other backends: keep the positional message short and move coworker metadata into attached support files.
- 2026-05-10: The real `opencode` parser bug was that attached-file mode also needed `--` before the positional prompt, otherwise the prompt was parsed as another `--file` value.
- 2026-05-10: Completed foundation hardening: all wrappers are hardened against timeouts and environment failures, TDD coverage is established for repo and installed layouts, and the shared `coworker_lib.py` boundary is stable.

## Open questions
- None. (Questions regarding persistence split and nonzero codes deferred to `coworker-skill-evolution`).

## Completed steps
- [x] Added a repo-root `AGENTS.md` by combining the repo-specific architecture boilerplate with the reusable coworker delegation contract.
- [x] Ran the `coworker-brainstorm` workflow on next moves and captured the resulting sequencing as a local synthesis.
- [x] Initialized `.tasks/` and created the task board entry for this workstream.
- [x] Added shared provider result classification to `coworker_lib.py` and switched the analysis wrappers plus `brainstorm-coworkers.py` to use it.
- [x] Fixed prompt forwarding in `ask-opencode.py` and `task-opencode.py` and verified both wrappers against fake local binaries.
- [x] Added `tests/test_coworker_boundary.py` and verified the first local suite with `pytest -q tests/test_coworker_boundary.py`.
- [x] Added the first red TDD test for shared env classification ownership and verified it fails with `failure_kind == 'runtime'` instead of `environment`.
- [x] Completed the first green TDD change by moving provider-specific env-needle ownership into `coworker_lib.py` and updating callers/tests so the local suite passes again.
- [x] Added a red TDD test for `ask-gemini.py` timeout diagnostics and completed the green change so timeout stderr includes the selected Gemini model.
- [x] Added `tests/test_installed_skill_portability.py` and verified the first installed-layout portability cases for copied `coworker-main` scripts under a fake home skills root.
- [x] Expanded `tests/test_installed_skill_portability.py` to cover installed `ask-goose.py` provider-failure behavior and installed `task-opencode.py` target writing from an unrelated cwd.
- [x] Expanded `tests/test_installed_skill_portability.py` again to cover installed `ask-gemini.py` timeout diagnostics and installed `task-gemini.py` target writing from an unrelated cwd.
- [x] Added installed non-main sibling skill coverage by verifying the copied `coworker-brainstorm` entry path works from its installed skill directory and logs `.cowork/history` under the analyzed project root.
- [x] Added `skills/coworker-ask/SKILL.md`, narrowed `skills/coworker-task/SKILL.md` to generation only, and aligned the task-wrapper filenames and references on `task-*` with the full suite still green.
- [x] Added `skills/coworker-vote/SKILL.md` so vote is a first-class skill surface instead of only an internal `coworker-vote.py` orchestration script.
- [x] Added a shared `PromptPayload` contract with payload roundtrip tests, optional `--payload-json` support for `ask-opencode.py`, and plain-text prompt renderers that remove coworker-owned XML tags before provider invocation.
- [x] Migrated provider-facing ask/task wrappers and higher-level coworker flows away from XML-tagged provider prompts while preserving the direct no-payload bare prompt path.
- [x] Switched `ask-opencode.py` and `task-opencode.py` to a short-message-plus-attached-support-files transport and locked it with repo-layout plus installed-layout tests.
- [x] Added `--` termination for `opencode run --file ... -- <prompt>` in attached-file mode and verified repo-local `ask-opencode.py` against the live CLI without the previous `File not found:` failure.
- [x] Added a positive-path repo test for `ask-ollama.py` that verifies selected model forwarding and stdin prompt delivery to the delegated CLI.
- [x] Hardened `coworker-vote.py` so worker timeouts degrade into partial tallies with structured `provider_failures` instead of raising out of the orchestration loop.
- [x] Hardened `brainstorm-coworkers.py` with `subprocess.TimeoutExpired` handling to match the vote script's reliability.

## Next TDD tracks
- [ ] Wrapper reliability track: add failing tests for shared provider env classification ownership, `ask-gemini.py` timeout behavior, malformed opencode escalation paths, and brainstorm mixed-result logging.
- [ ] Installed-layout portability track: add failing tests that copy the `coworker-*` folders into a temp skills root, inject fake `opencode`/`goose`/`gemini`/`ollama` binaries on `PATH`, and verify the scripts work from repo-root, skills-root, unrelated cwd, and installed-layout invocations.
- [ ] Ensure every future wrapper bugfix has both a repo-layout test and an installed-layout portability test before claiming drop-folder portability.

## TDD readiness
- Repo-layout wrapper reliability: ready.
  Evidence: `tests/test_coworker_boundary.py` exists and the current local suite is green.
- Installed drop-folder ecosystem: ready for the current coworker skill surface.
  Evidence: `tests/test_installed_skill_portability.py` now covers copied-skill execution for `ask-opencode.py`, `ask-goose.py`, `ask-gemini.py`, `task-opencode.py`, `task-gemini.py`, `brainstorm-coworkers.py`, and a non-main installed `coworker-brainstorm` entry path from its sibling skill directory.

## Notes
The first brainstorm run failed on infrastructure rather than analysis: `opencode` hit `Failed to run the query 'PRAGMA wal_checkpoint(PASSIVE)'`, and `goose` hit provider authentication failure. An escalated `opencode` retry produced substantive analysis; the escalated `goose` retry failed at invocation with `You must provide a message or a command`.
