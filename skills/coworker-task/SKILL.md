---
name: coworker-task
description: Offload bulk file reading or boilerplate generation to coworker CLI wrappers backed by opencode or goose. Trigger when analyzing 3+ files, reading large files, or generating repetitive code/docs/tests where direct reading would waste the agent's context.
disable-model-invocation: true
---

# Coworker Task

## Purpose
Delegate bounded code or document tasks to `opencode run`, `goose run`, `ollama run`, or `gemini` while keeping the input corpus explicit and reproducible.

## Prerequisites
- Python 3
- Repo-local helper scripts in `skills/coworker-task/scripts/`
- `opencode`, `goose`, `ollama`, or `gemini` CLI installed and configured

## Tool Choice
- Prefer `opencode` for larger or easier tasks where explicit file attachments are helpful and session-style tool use is acceptable.
- Prefer `goose` for medium or harder bounded tasks where a tighter one-shot prompt is preferable.
- Use `ollama` for offline or privacy-preserving execution. Default models can be customized via the `COWORKER_OLLAMA_MODEL` environment variable.
- **Constraints:** The `opencode` helpers pin the model to `opencode-go/deepseek-v4-flash`; do not use `--pure` with them because that provider is unavailable in pure mode.

## When To Delegate

### Trigger Phrases
Treat short user phrasings like these as direct triggers for this skill:
- `coworker compare ...`
- `coworker analyze ...`
- `coworker read ...`
- `use coworker-task ...`
- `have coworker inspect ...`

### Delegate analysis
Use a coworker analysis helper when asked to analyze, summarize, search, or extract information across multiple files. Refer to the **Workflow** section for the exact commands.

Good use cases:
- Find one class of bug across several files.
- Summarize a subsystem flow before targeted edits.
- Compare a small group of implementations for one behavior.
- Identify obvious test coverage gaps from source plus tests.

Read files directly instead when exact line-level editing decisions are needed immediately.

### Delegate generation
Use a coworker generation helper when generating boilerplate, tests, configs, docs, or repetitive scaffolding. Refer to the **Workflow** section for the exact commands.

Good use cases:
- Write tests matching an existing local style.
- Generate repetitive config or documentation from one reference file.
- Scaffold a small helper or CLI from a narrow spec.

Review the generated output and edit only what needs fixing.

## Do Not Delegate
- Tiny tasks where reading locally is cheaper than delegation overhead.
- Architectural decisions, debugging strategy, or behavior tradeoffs.
- Safety-critical, security-critical, or hardware-risky reasoning.
- Exact patch construction when the next action depends on close local inspection first.

## Failure Handling
- If `opencode` or `goose` fails before analysis or generation starts because of sandbox, logging, DB, session, or permission errors, retry the same helper with escalated permissions first.
- **Escalation:** Retry with `sudo` or an elevated shell if the failure is a local file permission, log-file creation, or DB checkpoint error.
- **Verification Failure:** If generated code fails the **Verification Gate** (see below), do not present it as a success. Rerun generation with the error feedback or fall back to local implementation.
- Only fall back to another runner or to direct local reading if the escalated retry also fails.

## Blocking Rule
- When this skill is invoked, treat the coworker wrapper as a blocking step.
- Do not continue with local file inspection, local comparison, or implementation while the wrapper is still running.
- Wait for the wrapper to exit and inspect its output first.

## Verification Gate (The Iron Law)
**No generation claim is valid without fresh verification evidence.** 
- If a coworker generates code (tests, boilerplate, etc.), the output MUST include a **Verification Transcript**:
  1. The command used to verify the code (e.g., `pytest`, `tsc`, `gcc`).
  2. The exact output showing 0 failures.
- If the coworker cannot run the code, the primary agent MUST run it locally before presenting the result to the user.

## Stop-Gate Verification
Verification MUST specifically challenge the **latest changes**:
- **Design Challenge**: Do the new design choices introduce second-order failures (e.g., race conditions, stale state, rollback risk)?
- **Grounding Rule**: Every claim in the verification must be grounded in the actual output or tool results. Do not assume older code remains unchanged; verify the current state.
- **Empty-State Check**: Challenging how the new logic handles empty inputs, nulls, or degraded dependency behavior.

## File Selection Rule
- If the user asks for coworker analysis or generation but does not provide an explicit file list or reference file, resolve a small bounded file set locally before invoking the wrapper.
- Prefer:
  - files explicitly named by the user
  - files matched by the subsystem, feature, or path named in the request
  - if still ambiguous, 1 to 5 highly relevant files rather than a repo-wide sweep
- Do not pass an open-ended repo-wide file set to the coworker wrapper by default.
- State briefly which files were selected and why when the selection was inferred locally.

## Workflow
1. Resolve the exact files to analyze or the exact output to generate.
2. Write one narrow prompt.
3. Choose the runner:
   - `opencode` for larger/easier tasks
   - `goose` or `gemini` for medium/harder tasks
   - `ollama` for offline tasks
4. For analysis with `opencode`, run:

```bash
python3 skills/coworker-task/scripts/ask-opencode.py --paths <files...> --question "<question>" [--dir <working-dir>]
```

5. For analysis with `goose`, run:

```bash
python3 skills/coworker-task/scripts/ask-goose.py --paths <files...> --question "<question>"
```

6. For file generation with `opencode`, run:

```bash
python3 skills/coworker-task/scripts/generate-opencode.py --spec "<what to write>" --target <output-file> [--context <reference-file>] [--dir <working-dir>]
```

7. For file generation with `goose`, run:

```bash
python3 skills/coworker-task/scripts/generate-goose.py --spec "<what to write>" --target <output-file> [--context <reference-file>]
```

8. For analysis with `ollama`, run:

```bash
python3 skills/coworker-task/scripts/ask-ollama.py --paths <files...> --question "<question>" [--model <model>]
```

9. For file generation with `ollama`, run:

```bash
python3 skills/coworker-task/scripts/generate-ollama.py --spec "<what to write>" --target <output-file> [--context <reference-file>] [--model <model>]
```

10. For analysis with `gemini`, run:

```bash
python3 skills/coworker-task/scripts/ask-gemini.py --paths <files...> --question "<question>" [--model <model>]
```

11. For file generation with `gemini`, run:

```bash
python3 skills/coworker-task/scripts/generate-gemini.py --spec "<what to write>" --target <output-file> [--context <reference-file>] [--model <model>]
```

12. Wait for the helper to complete before doing local analysis or implementation.
13. **Verify (The Gate)**: If code was generated, run it locally or inspect the coworker's verification transcript.
   - **RED**: If it fails, treat as a task failure.
   - **GREEN**: If it passes, proceed to synthesis.
14. Read the coworker output, reason locally, and verify any doubtful or high-risk claims against the live file before editing.

## Workflow Pattern

### Bulk analysis plus local reasoning
Phase 1: coworker gathers data.

```bash
python3 skills/coworker-task/scripts/ask-opencode.py \
  --paths file1 file2 file3 \
  --question "List all unvalidated user inputs with file and line references."
```

Phase 2: read the summary locally, reason about the findings, then make targeted edits.

### Boilerplate generation plus local cleanup
Phase 1: coworker writes the first draft.

```bash
python3 skills/coworker-task/scripts/generate-goose.py \
  --spec "Write pytest tests for the parser module." \
  --context tests/test_existing_style.py \
  --target workbench/test_parser_generated.py
```

Phase 2: review, trim, and integrate only the parts that are actually useful.

## Notes
- The analysis helper now prefers `opencode run --file` attachments so the prompt stays small; `--inline-corpus` remains available when numbered inline context is needed.
- The helper scripts only send the files passed via `--paths` or `--context`; they do not let `opencode` wander the repo on its own.
- The generation helper writes one explicit target file and is intended for manual invocation only.
- The Goose helpers use one-shot `goose run --no-session -q --system ... --text ...` calls and inline the provided corpus or reference file into the prompt.
- Known local CLI failures such as log-file creation errors, local DB checkpoint errors, or similar permission problems should be treated as retry-with-escalation cases, not as task-level failures.
