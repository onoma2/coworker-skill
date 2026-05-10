# coworker-decoupling-pass

## Goal
Implement Rigor Phase 3.5: Decoupling the Machine. Refactor coworker_lib.py to remove 'single-machine' assumptions and prepare for federated/distributed execution.

## Key files
- `skills/coworker-main/scripts/coworker_lib.py` — implement `TransportProvider` and `DistributedConsensus` metadata.

## Decisions log
- 2026-05-10: Received NO-GO from Codex for Phase 4 (d215). Decided to pivot to structural decoupling to prevent cascading transport/consensus failures.

## Open questions
- [ ] Should we use Lamport clocks or simple monotonic IDs for distributed consensus?
- [ ] How to define 'Local' vs 'Remote' in the `TransportProvider` without adding heavy network libraries?

## Next TDD tracks
- [ ] Transport Abstraction: verify that `SubprocessTransport` can run a command and report status via the same interface as a mock `RemoteTransport`.
- [ ] Consensus Identity: verify that `consensus.jsonl` entries include an `origin_id` and can be merged without data loss.
- [ ] Lease-based Watchdog: verify `VaultWatchdog` uses heartbeats as a 'lease' that expires, rather than just age.

## TDD readiness
- current code: ready for refactor.
- consensus logic: ready for metadata extension.

## Notes
- Pattern: Decoupling (Industrial Standard).
- Ground Truth: Robustness Audit (d215).
