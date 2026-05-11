# Task Board
_Updated: 2026-05-11_

## 🔴 [coworker-audit-hardening-pass] — harden repo path boundaries, worker stop safety, and test collection
**Status:** active
**Where I stopped:** Implemented repo-bounded path resolution, Windows-aware wrapper root inference, worker pid ownership checks, and `pytest.ini`; targeted suites are green, but bare `pytest -q` still has unrelated async/home-permission/vote-shape failures.
**Next action:** Decide whether to keep this task open for the remaining unrelated test debt or pause it and switch back to the original leaderboard/model-selection work.
**Branch:** main

## 🟡 [coworker-leaderboard] — implement fact-based model selection via public/local benchmarks (Move 9)
**Status:** paused
**Where I stopped:** Paused after the model-tier/file-passing work landed so the new hardening audit can be addressed first.
**Next action:** Resume `coworker-leaderboard.py` data fetcher and mapping logic after the path-safety and test-harness fixes land.
**Branch:** main

## 🟡 [coworker-semantic-memory] — implement FastEmbed vector retrieval for technical memory (Move 7)
**Status:** pending
...

## 🟢 [coworker-zero-provider] — implement graceful failure and setup guide for missing backends
**Status:** done
**Where I stopped:** Implemented pre-flight check and detailed Setup Guide in `coworker.py`.
**Branch:** main

## 🟢 [coworker-worker-hardening] — fix background audit errors and stabilize daemon
**Status:** done
**Where I stopped:** Fixed 'audit_sessions' regression, integrated commit drift, and standardized on UTC.
**Branch:** main

## 🟢 [coworker-easy-mode] — design and implement 'Ultra-Easy' mode for zero-config coworker calls
**Status:** done
...

## 🟡 [coworker-model-tier-selection] — auto-select model tier based on task complexity
**Status:** paused
**Where I stopped:** Brainstorm synthesized; design doc saved. Awaiting user direction on which Phase to implement and ambiguity resolution.
**Next action:** Resolve open questions (classifier type, config layer, Phase scope) then implement `classify_complexity()` and tiered role expansion in wrappers.
**Branch:** main
