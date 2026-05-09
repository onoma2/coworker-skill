---
name: coworker-ask
description: Offload bounded analysis, reading, comparison, and extraction tasks to coworker CLI wrappers backed by opencode, goose, ollama, or gemini.
disable-model-invocation: true
---

# Coworker Ask

## Purpose
Delegate bounded analysis and reading tasks to `opencode run`, `goose run`, `ollama run`, or `gemini` while keeping the input corpus explicit and reproducible.

## Prerequisites
- Python 3
- Sibling helper scripts in `../coworker-main/scripts/`
- `opencode`, `goose`, `ollama`, or `gemini` CLI installed and configured

## Tool Choice
- Prefer `opencode` for larger or easier tasks where explicit file attachments are helpful and session-style tool use is acceptable.
- Prefer `goose`, `gemini`, or `ollama` for medium or harder bounded tasks where a tighter one-shot prompt is preferable. Note: Ollama uses `:cloud` models. Default models can be configured via environment variables or `.cowork/config.json`.
- Constraints: The `opencode` helpers pin the model to `opencode-go/deepseek-v4-flash`; do not use `--pure` with them because that provider is unavailable in pure mode.

## When To Delegate

### Trigger Phrases
Treat short user phrasings like these as direct triggers for this skill:
- `coworker compare ...`
- `coworker analyze ...`
- `coworker read ...`
- `use coworker-ask ...`
- `have coworker inspect ...`

### Delegate analysis
Use a coworker analysis helper when asked to analyze, summarize, search, or extract information across multiple files.

Good use cases:
- Find one class of bug across several files.
- Summarize a subsystem flow before targeted edits.
- Compare a small group of implementations for one behavior.
- Identify obvious test coverage gaps from source plus tests.

Read files directly instead when exact line-level editing decisions are needed immediately.

## Do Not Delegate
- Tiny tasks where reading locally is cheaper than delegation overhead.
- Architectural decisions, debugging strategy, or behavior tradeoffs.
- Safety-critical, security-critical, or hardware-risky reasoning.
- Exact patch construction when the next action depends on close local inspection first.

## Failure Handling
- If a coworker runner fails before analysis starts because of sandbox, logging, DB, session, or permission errors, retry the same helper with escalated permissions first.
- Escalation: Retry with `sudo` or an elevated shell if the failure is a local file permission, log-file creation, or DB checkpoint error.
- Only fall back to another runner or to direct local reading if the escalated retry also fails.

## Blocking Rule
- When this skill is invoked, treat the coworker wrapper as a blocking step.
- Do not continue with local file inspection, local comparison, or implementation while the wrapper is still running.
- Wait for the wrapper to exit and inspect its output first.

## File Selection Rule
- If the user asks for coworker analysis but does not provide an explicit file list or reference file, resolve a small bounded file set locally before invoking the wrapper.
- Prefer:
  - files explicitly named by the user
  - files matched by the subsystem, feature, or path named in the request
  - if still ambiguous, 1 to 5 highly relevant files rather than a repo-wide sweep
- Do not pass an open-ended repo-wide file set to the coworker wrapper by default.
- State briefly which files were selected and why when the selection was inferred locally.

## Workflow
1. Resolve the exact files to analyze.
2. Write one narrow prompt.
3. Choose the runner:
   - `opencode` for larger/easier tasks
   - `goose`, `gemini`, or `ollama` for medium/harder tasks
4. For analysis with `opencode`, run:

```bash
python3 ../coworker-main/scripts/ask-opencode.py --paths <files...> --question "<question>" [--dir <working-dir>]
```

5. For analysis with `goose`, run:

```bash
python3 ../coworker-main/scripts/ask-goose.py --paths <files...> --question "<question>"
```

6. For analysis with `ollama`, run:

```bash
python3 ../coworker-main/scripts/ask-ollama.py --paths <files...> --question "<question>" [--model <model>]
```

7. For analysis with `gemini`, run:

```bash
python3 ../coworker-main/scripts/ask-gemini.py --paths <files...> --question "<question>" [--model <model>]
```

8. Wait for the helper to complete before doing local analysis or implementation.
9. Read the coworker output, reason locally, and verify any doubtful or high-risk claims against the live file before editing.

## Workflow Pattern

### Bulk analysis plus local reasoning
Phase 1: coworker gathers data.

```bash
python3 ../coworker-main/scripts/ask-opencode.py \
  --paths file1 file2 file3 \
  --question "List all unvalidated user inputs with file and line references."
```

Phase 2: read the summary locally, reason about the findings, then make targeted edits.

## Notes
- The analysis helper now prefers `opencode run --file` attachments so the prompt stays small; `--inline-corpus` remains available when numbered inline context is needed.
- The helper scripts only send the files passed via `--paths`; they do not let `opencode` wander the repo on its own.
- The Goose helpers use one-shot `goose run --no-session -q --system ... --text ...` calls and inline the provided corpus into the prompt.
- Known local CLI failures such as log-file creation errors, local DB checkpoint errors, or similar permission problems should be treated as retry-with-escalation cases, not as task-level failures.
