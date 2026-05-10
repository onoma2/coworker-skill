---
name: coworker-decide
description: Record formal decisions in the consensus ledger and sync them to the technical memory vault.
disable-model-invocation: true
---

# Coworker Decide

## Purpose
Formalize primary agent decisions into the permanent, immutable record of the project. This tool ensures that technical conclusions reached during human-agent dialogue are not lost and are discoverable by future agents.

## Prerequisites
- Python 3
- `../coworker-main/scripts/coworker-decide.py` exists

## When To Use
- **Mandatory Decision Recording Rule**: After reaching an architectural or technical conclusion in chat.
- Formalizing a "Draft" proposal into a "Committed" decision.
- Superseding previous decisions with new technical truths.

## Workflow
1. Summarize the conclusion reached with the user.
2. Choose a unique decision ID (e.g., d501).
3. Record the decision:

```bash
python3 ../coworker-main/scripts/coworker-decide.py \
  --id "dXXX" \
  --decision "The clear technical statement." \
  --session "current-session-id" \
  --phase "commit" [--supersedes dYYY dZZZ]
```

4. Verify the ledger and vault index update.

## Notes
- This skill is global-ready: the folder can be copied directly under `~/.gemini/skills/coworker-decide/`.
- Decisions are automatically indexed in the FTS5 search.
