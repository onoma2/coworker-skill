# coworker-vault-watchdog-swarm

## Goal
Implement a 'Vault Integrity Subsystem' by building two parallel components:
1. **VaultWatchdog**: Monitors session activity and flags stalled agents.
2. **HealthDashboard**: Generates a visual health summary (`HEALTH.md`).

This task demonstrates **Actual Parallel Execution** using automated git-worktree isolation to modify `coworker_lib.py` concurrently.

## Key files
- `skills/coworker-main/scripts/coworker_lib.py` — implementation of watchdog and dashboard classes
- `skills/coworker-main/scripts/brainstorm-coworkers.py` — swarm orchestrator

## Decisions log
- 2026-05-10: Initialized 'Actual Parallel' swarm mission (d208) to verify automated isolation and star topology synthesis.

## Open questions
- [ ] How should the watchdog measure 'no output for >30s' given our current subprocess polling model?

## Next TDD tracks
- [ ] Parallel Brainstorm: run `brainstorm-coworkers.py` with `--use-worktrees` and `--topology star`.
- [ ] Subsystem Synthesis: Gemini master pass to unify components into a design doc.

## TDD readiness
- Automated Isolation: ready (logic verified in `test_swarm_orchestrator_with_worktrees`).
- Swarm Topology: ready (star topology verified).

## Notes
- Task ID: `d208`
- Agents: `goose`, `ollama` (Leaves), `gemini` (Master Synthesizer)
