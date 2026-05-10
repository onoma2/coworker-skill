---
id: GUT-2
schema: consensus
decision: Use high-level library classes (CoworkConsensus, CoworkGapRegistry) for 'coworker-pulse.py'
  metrics. Data integrity and consistency with the append-only ledger take priority
  over raw SQLite query speed. This ensures terminal nodes are correctly resolved.
session: GUT-Phase-2
confidence: 1.0
phase: commit
created_at: '2026-05-10T16:19:15.308726'
tags:
- consensus
---
# Consensus Decision GUT-2

Use high-level library classes (CoworkConsensus, CoworkGapRegistry) for 'coworker-pulse.py' metrics. Data integrity and consistency with the append-only ledger take priority over raw SQLite query speed. This ensures terminal nodes are correctly resolved.
