# coworker-swarm-topologies

## Goal
Extend the brainstorming and orchestration scripts to support advanced swarm topologies (Star, Mesh, Hierarchical). This allows for multi-round reasoning and designated synthesis agents, improving the quality of complex technical designs.

## Key files
- `skills/coworker-main/scripts/coworker_lib.py` — shared SwarmOrchestrator logic
- `skills/coworker-main/scripts/brainstorm-coworkers.py` — topology routing and dispatch
- `skills/coworker-main/scripts/coworker-meeting.py` — mesh-turn reference implementation

## Decisions log
- 2026-05-10: Synthesized Design Document recommending a Static Topology Router approach for lowest complexity.
- 2026-05-10: Completed swarm topologies implementation: added `SwarmOrchestrator` to `coworker_lib.py` and updated `brainstorm-coworkers.py`. Verified with TDD.

## Open questions
- None. (Cascading failures handled by early-return in `run_star`; multi-round turns logged via standard room pattern).

## Completed steps
- [x] Topology Routing: add failing tests for `SwarmOrchestrator.dispatch(mode='star')` that verifies sequential synthesis after parallel leaves.
- [x] Mesh Convergence: add failing tests for Mesh mode that terminates early when `check_similarity` exceeds 0.95.
- [x] State Persistence: add failing tests ensuring intermediate turns are correctly logged in the session room.
- [x] Implement `SwarmOrchestrator` base class in `coworker_lib.py`.
- [x] Update `brainstorm-coworkers.py` with `--topology` and `--synthesizer` support.

## TDD readiness
- Star Topology: ready (sequential dispatch pattern known).
- Mesh Topology: ready (reuses Meeting/Iterate room patterns).

## Notes
- Pattern: STAR (parallel → synthesize), MESH (sequential round-robin).
