---
name: coworker-codex
description: Use the Codex CLI as a headless provider for high-rigor analysis and generation.
disable-model-invocation: true
---

# Coworker Codex

## Purpose
Enables calling the Codex CLI headlessly as a specialized coworker. This skill provides an isolated execution environment for Codex, ensuring session state is persisted within the `.cowork/` vault while preventing self-recursive loops via a built-in recursion guard.

## Prerequisites
- Python 3
- `codex` CLI installed and configured
- `../coworker-main/scripts/ask-codex.py` and `task-codex.py` exist

## When To Use
- Using Codex as a swarm member for parallel brainstorming or voting.
- Offloading rote code generation (tests, boilerplate) to Codex.
- Analysis tasks that benefit from Codex's project-aware indexing.

## Workflow

### 1. Analysis (ask-codex)
Use Codex for multi-file analysis or question-answering:
```bash
python3 ../coworker-main/scripts/ask-codex.py --paths <files...> --question "<question>"
```

### 2. Generation (task-codex)
Use Codex to generate new files or refactor existing ones:
```bash
python3 ../coworker-main/scripts/task-codex.py --spec "<what to write>" --target <output-file> [--paths <context-files...>]
```

## Resilience & Safety
- **Recursion Guard**: Codex is prevented from calling itself recursively to avoid infinite delegation loops.
- **XDG Isolation**: Each Codex session is siloed with its own state and history directory.
- **Search First**: Grounding in the FTS5 vault is performed automatically before every Codex call.

## Notes
- Cost: Typically ~$0.02 per call.
- Context: Strips coworker XML tags to optimize context window usage.
