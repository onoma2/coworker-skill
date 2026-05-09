# Task Board
_Updated: 2026-05-10_

## 🔴 [coworker-obsidian-vault] — evolve `.cowork/` into a note-first Obsidian-style knowledge layer while keeping the decision ledger immutable
**Status:** active
**Where I stopped:** Added bidirectional semantic links: session notes now render `related_decisions`, and consensus notes now render `discussed_in`, on top of the new notes layer and vault indexes.
**Next action:** Decide whether to stop here and keep the vault semantics intentionally light, or add one final relationship type such as note-to-note `relates_to`.
**Branch:** main

## 🔴 [coworker-foundation-hardening] — harden shared provider boundary, formalize .cowork persistence, and add skill-contract validation
**Status:** active
**Where I stopped:** Added positive-path repo coverage for `ask-ollama.py` prompt/model forwarding and hardened `coworker-vote.py` so worker timeouts degrade into partial tallies with structured `provider_failures` instead of crashing the vote.
**Next action:** Sync the updated wrappers to `~/.codex/skills` and rerun the installed `coworker-brainstorm` and `coworker-vote` smoke paths against real providers.
**Branch:** main

---
