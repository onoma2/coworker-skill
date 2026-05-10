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

## Next TDD tracks
- [ ] Ledger Identity: verify `update_consensus` injects a unique `repo_id` into new entries.
- [ ] Causal Ordering: verify that a decision in Repo A can supersede a decision in Repo B correctly.
- [ ] Consensus Merger: verify that merging two divergent ledgers produces a deterministic 'Global Terminal Node' set.

## TDD readiness
- current consensus logic: ready for metadata extension.
- FTS5 indexing: ready for multi-repo data.

## Notes
- Pattern: D12 (Federated Consensus / ADR Sync).
- Priority: P0 (User requested multi-repo coordination).
