# coworker-federated-ledger

## Goal
Implement Move 4: The Federated Ledger. Enable high-rigor cross-repository consensus synchronization by introducing repository identity and causal ordering (clocks) to the decision ledger. This allows multiple projects to share a unified 'Ground Truth' without split-brain conflicts.

## Key files
- `skills/coworker-main/scripts/coworker_lib.py` — implement `repo_id`, `CausalClock`, and `ConsensusMerger`.
- `skills/coworker-main/scripts/coworker-sync.py` — CLI for pulling/merging consensus from sibling repos.

## Decisions log
- 2026-05-10: Pivoted focus from Remote Transport to Multi-Repo Coordination (d216).
- 2026-05-10: Decided on a 'Shared Memory' approach where repositories can pull consensus fragments from each other using existing filesystem paths or git remotes.

## Open questions
- [ ] Should we use Lamport Clocks or simple wall-clock + repo_id tiebreaking?
- [ ] How to define 'Sibling' repositories? (Manual config in `config.json` vs. automated discovery).

## Completed steps
- [x] Brainstorm Technical Roadmap (Move 4: D12).
- [x] Phase 1: Ledger Identity and Causal Clocks (repo_id, sequence_id).
- [x] Phase 2: Integrity and Fingerprinting (Merkle-DAG, entry_hash).
- [x] Phase 3: Consensus Merger (local path sync).

## Next TDD tracks
- [ ] Remote Transport: verify `coworker-sync.py` can fetch a ledger from a git remote using `git fetch` and `git show`.
- [ ] Sync Storm Prevention: verify `ConsensusMerger` ignores entries where `origin_repo == local_repo_id`.
- [ ] Auth Handling: verify the sync tool fails gracefully if SSH auth is missing or remote is unreachable.

## TDD readiness
- current consensus logic: ready for metadata extension.
- FTS5 indexing: ready for multi-repo data.

## Notes
- Pattern: D12 (Federated Consensus / ADR Sync).
- Priority: P0 (User requested multi-repo coordination).
