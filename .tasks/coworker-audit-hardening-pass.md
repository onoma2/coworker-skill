# coworker-audit-hardening-pass

## Goal
Harden the live coworker repo after a `.cowork`-grounded audit. The immediate target is to close real local-safety gaps in repo path handling, prevent the worker stop path from signaling unrelated processes, and make the default test command hermetic so the hardening story matches the repo's portability and integrity claims.

## Key files
- `.cowork/VISION.md` — portability and local-persistence constraints that this hardening pass must preserve.
- `.cowork/consensus.jsonl` — recent decision history and hardening priorities already recorded in the vault.
- `skills/coworker-main/scripts/coworker_lib.py` — `validate_existing_paths`, `safe_file_write`, and related path/write boundaries.
- `skills/coworker-main/scripts/coworker-worker.py` — `_stop_background()` pidfile shutdown path.
- `skills/coworker-main/scripts/ask-codex.py` — representative analysis wrapper now forwarding validated path lists.
- `skills/coworker-main/scripts/task-opencode.py` — representative generation wrapper now attaching validated path lists to a provider.
- `tests/test_coworker_prompt.py` — current prompt-path coverage; likely home for new path-boundary tests.
- `tests/test_coworker_hooks.py` — existing hook coverage; likely reusable for hermetic test-harness checks.
- `ref/agent-frameworks/PraisonAI/src/praisonai-agents/simple_test.py` — current unwanted pytest collection target proving the repo lacks collection boundaries.

## Decisions log
- 2026-05-11: Implemented the path hardening with a shared repo-bounded resolver plus wrapper-level project-root inference from explicit paths/targets, rather than anchoring validation to the current cwd. This preserves installed-skill portability and makes Windows-relative separators testable.
- 2026-05-11: Added `pytest.ini` with `testpaths = tests` and `norecursedirs = ref .cowork` to stop default collection from executing reference-framework fixtures outside the repo's owned test surface.
- 2026-05-11: Implemented best-effort worker pid ownership verification before stop/kill using platform-specific process command-line inspection (`ps` on Unix, PowerShell CIM query on Windows).
- 2026-05-11: Split this hardening pass into its own task instead of folding it into `coworker-leaderboard`, because the audit surfaced concrete safety and test-harness flaws unrelated to benchmark/model-selection work.
- 2026-05-11: Treat repo-bounded path resolution as the first fix, because the recent provider-native file-reading change widened the blast radius of weak path validation for both prompt context reads and generated output writes.
- 2026-05-11: Treat worker pid ownership verification as a separate hardening concern from general daemon stability; the issue is not liveness but trust in `worker.pid` as an authority.
- 2026-05-11: Treat default `pytest -q` collection as a product hardening issue, not just test cleanup, because collecting `ref/` fixtures currently causes API-dependent import failure and makes the repo's own default test command non-hermetic.

## Open questions
- [ ] Should repo-bounded context paths allow any file under the checkout, or only a narrower allowlist such as `skills/`, `tests/`, `.cowork/`, and explicit user targets?
- [ ] How should pid ownership verification work cross-platform: command-line matching only, cwd plus executable check, or a nonce stored alongside `worker.pid`?
- [ ] Should hermetic pytest configuration only set `testpaths = tests`, or also exclude `.cowork/`, `ref/`, and staging directories explicitly with `norecursedirs`?

## Completed steps
- [x] Read `.cowork/VISION.md` and `.cowork/consensus.jsonl` before auditing code paths.
- [x] Audit live wrappers and shared library for path validation, file-write, and worker-control flaws.
- [x] Confirm that focused coworker tests pass while top-level `pytest -q` fails during collection because `ref/.../simple_test.py` imports API-dependent code.
- [x] Identify four concrete hardening findings with file references: repo-escape write risk, over-broad readable context paths, pid trust in worker shutdown, and missing pytest collection boundaries.
- [x] Add red TDD coverage for repo-escape write/read paths, Windows-style relative path normalization, worker stop pid ownership, and missing pytest collection config.
- [x] Implement `resolve_repo_path()` and update `validate_existing_paths()` / `safe_file_write()` to reject escapes while allowing Windows-style relative separators.
- [x] Update task wrappers to infer the relevant project root from explicit context/target paths before validation, provider execution, and final writes.
- [x] Update ask wrappers to infer the relevant project root from explicit paths before validation and provider execution, so the analysis side matches the generation side for installed-skill and unrelated-cwd runs.
- [x] Update `coworker-meeting.py`, `coworker-iterate.py`, and `coworker-vision-check.py` to infer project root from explicit `--paths` before repo init and delegated provider execution.
- [x] Add pid ownership verification to `coworker-worker.py` before sending stop signals.
- [x] Add `pytest.ini` so bare `pytest -q` no longer recurses into `ref/` and `.cowork/`.
- [x] Verify targeted suites: `tests/test_coworker_file_write.py`, `tests/test_coworker_hardening.py`, `tests/test_coworker_prompt.py`, and the affected `task-opencode` boundary case all pass.

## Notes
- Verified today: `pytest tests/test_coworker_hooks.py tests/test_coworker_prompt.py` passed, while bare `pytest -q` failed in collection due to `OPENAI_API_KEY` requirements from `ref/agent-frameworks/PraisonAI/.../simple_test.py`.
- Updated verification after the fixes: bare `pytest -q` now gets past the old `ref/` collection trap, but still reports unrelated existing failures in `tests/test_coworker_async.py`, `tests/test_coworker_weighted_consensus.py`, and two `tests/test_coworker_boundary.py` cases not directly tied to this hardening change.
- Related existing tasks: `coworker-file-write-hardening` completed the dirty-file guard but did not constrain target paths to remain inside the repo; `coworker-precommit-constraints` and `coworker-worker-hardening` cover adjacent surfaces but not these newly-audited gaps.
