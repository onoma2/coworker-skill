# coworker-obsidian-vault

## Goal
Evolve `.cowork/` into an Obsidian-style, note-first markdown knowledge layer without losing the append-only protection of the existing decision ledger. The intended end state is human-browsable markdown for sessions and decisions, while `consensus.jsonl` remains canonical for immutable decision history and hash-based drift detection.

## Key files
- `.cowork/VISION.md` — product constraints and local-filesystem persistence goals.
- `.cowork/AGENTS.md` — coworker behavior and repo-local guidance.
- `.cowork/config.json` — model/role mappings that may be reflected in session note metadata.
- `.cowork/consensus.jsonl` — canonical append-only decision ledger that must remain protected.
- `docs/providers.md` — provider transport constraints that affect how much metadata should live in note bodies versus artifacts.
- `.tasks/coworker-foundation-hardening.md` — related persistence and wrapper hardening workstream.

## Reference inputs
- `ref/agent-platforms/openclaw/skills/obsidian/SKILL.md` — Obsidian vault assumptions: normal folder, plain markdown, user-managed `.obsidian/`.
- `ref/planning-pm/md-projects/obsidian-pm/README.md` — plain markdown plus YAML frontmatter as structured state.
- `ref/planning-pm/md-projects/obsidian-project-planner/README.md` — frontmatter-backed notes with links and project/task semantics.

## Decisions log
- 2026-05-10: Use `sessions/` instead of `daily/` because these are agent/session records, not journaling notes.
- 2026-05-10: Keep `consensus.jsonl` as the canonical, append-only decision ledger even after adding markdown decision notes.
- 2026-05-10: Treat markdown decision notes as derived human-facing views, not the canonical immutable record.
- 2026-05-10: Do not create `.obsidian/` programmatically; Obsidian config remains user-managed.
- 2026-05-10: By the end of this task, the repo `.cowork/` should be cleaned of older legacy session storage; compatibility can exist during migration work, but the final repo state should be fully moved to the new note-first layout.
- 2026-05-10: Vote decision `d203` approved the statement that the current `.cowork/` implementation is already close to the Obsidian-style markdown management model in the reference materials, with the remaining mismatch centered on the deliberate canonical `consensus.jsonl` ledger.

## Target layout
```text
.cowork/
  AGENTS.md
  VISION.md
  config.json
  sessions/
  consensus/
  notes/
  templates/
  artifacts/
  consensus.jsonl
```

## Source of truth model
- Sessions: canonical markdown notes in `.cowork/sessions/`
- Decisions: canonical append-only entries in `.cowork/consensus.jsonl`
- Decision note views: derived markdown in `.cowork/consensus/`
- Evergreen knowledge: canonical markdown in `.cowork/notes/`

## Open questions
- [ ] Should `consensus.jsonl` stay at `.cowork/consensus.jsonl` or move under `.cowork/ledger/`?
- [ ] Should session artifacts live under `.cowork/artifacts/<session-id>/` or adjacent to session notes?
- [ ] Should session artifacts remain dual-written or collapse to one canonical location by task end?

## Planned first slice
- [x] Add failing tests for session note frontmatter generation.
- [x] Add failing tests for consensus note rendering from ledger entries.
- [x] Add failing tests for `Consensus Index.md` generation with wikilinks.
- [x] Implement new note-rendering helpers in `coworker_lib.py` while preserving legacy reads.
- [x] Keep `consensus.jsonl` immutable and derived markdown regenerable.

## Completed steps
- [x] `log_session()` now writes `.cowork/sessions/<session-id>.md` with YAML frontmatter as the canonical session record.
- [x] `update_consensus()` now appends to `consensus.jsonl` and also writes `.cowork/consensus/<decision-id>.md`.
- [x] `update_consensus()` now rebuilds `.cowork/consensus/Index.md` with wikilinks.
- [x] `get_recent_history()` and `get_recent_history_text()` now prefer the new `sessions/` notes and fall back to legacy `history/`.
- [x] Added migration coverage for converting existing `.cowork/history/` sessions into `.cowork/sessions/` notes and cleaning the repo copy afterward.
- [x] Migrated the checked-in legacy `.cowork/history/` session data into `.cowork/sessions/` and removed the legacy repo directories.
- [x] Stopped creating new `.cowork/history/` directories during normal initialization.
- [x] Added canonical evergreen note creation in `.cowork/notes/*.md` with minimal frontmatter and `related_decisions` wikilinks.
- [x] Added `.cowork/notes/Index.md` as a generated notes index.
- [x] Added `.cowork/Index.md` as a vault hub linking sessions, consensus, notes, templates, `VISION.md`, and `AGENTS.md`.
- [x] Added `related_decisions` wikilinks to session-note frontmatter for explicit session -> decision traceability.
- [x] Added `discussed_in` wikilinks to consensus-note frontmatter for explicit decision -> session traceability.

## Next slice
- [x] Add drift-validation tests that compare `consensus/<decision-id>.md` against the canonical `consensus.jsonl` entry.
- [ ] Decide whether session artifacts should remain dual-written or move behind one canonical path.
- [ ] Decide whether compatibility fallback for reading legacy `history/` data should stay in code or be removed after one more migration cycle.
- [ ] Decide whether to add note-to-note `relates_to` semantics, or deliberately stop before PM-style schema creep.

## End-state requirement
- The checked-in `.cowork/` tree should end this task without legacy `history/` session directories.
- Existing legacy session content may be used as migration input, but the final repo state should keep only the new note-first session layout plus the canonical ledger.

## Notes
The key architectural constraint is that Obsidian-style markdown alone does not protect decisions from silent rewrites. The hybrid design exists specifically to preserve the append-only, hashable ledger while improving human readability and graph navigation.
