---
name: coworker-search
description: Search the .cowork vault using SQLite FTS5 for keywords, #tags, and [[wikilinks]].
disable-model-invocation: true
---

# Coworker Search

## Purpose
Perform high-performance technical memory retrieval across the entire .cowork vault. This tool allows agents and humans to find "ground truth" decisions and relevant session history without manual file scanning.

## Prerequisites
- Python 3
- `../coworker-main/scripts/coworker-search.py` exists
- SQLite3 with FTS5 support (standard in modern Python)

## When To Use
- **Search First Rule**: Before starting any task, search the vault for related decisions.
- Finding specific technical patterns or bug diagnoses in past sessions.
- Navigating the knowledge graph via tags or wikilinks.

## Workflow
1. Identify the keyword, tag, or link to search for.
2. Run the search script:

```bash
python3 ../coworker-main/scripts/coworker-search.py "query" [--limit 10]
```

3. Review the results (IDs and content snippets).
4. Read the full content of relevant notes using `read_file`.

## Notes
- This skill is global-ready: the folder can be copied directly under `~/.gemini/skills/coworker-search/`.
- The search index is automatically updated during `write_evergreen_note`, `log_session`, and `update_consensus`.
