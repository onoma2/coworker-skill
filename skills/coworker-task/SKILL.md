---
name: coworker-task
description: Offload bounded file generation tasks such as boilerplate, tests, docs, configs, and scaffolding to coworker CLI wrappers backed by opencode, goose, ollama, or gemini.
disable-model-invocation: true
---

# Coworker Task

## Purpose
Delegate bounded file generation tasks to `opencode run`, `goose run`, `ollama run`, or `gemini` while keeping the spec and optional reference context explicit and reproducible.

## Prerequisites
- Python 3
- Sibling helper scripts in `../coworker-main/scripts/`
- `opencode`, `goose`, `ollama`, or `gemini` CLI installed and configured

## Tool Choice
- Prefer `opencode` for larger or easier tasks where explicit file attachments are helpful and session-style tool use is acceptable.
- Prefer `goose`, `gemini`, or `ollama` for medium or harder bounded tasks where a tighter one-shot prompt is preferable. (Note: Ollama uses `:cloud` models). Default models can be configured via environment variables or `.cowork/config.json`.
- **Constraints:** The `opencode` helpers pin the model to `opencode-go/deepseek-v4-flash`; do not use `--pure` with them because that provider is unavailable in pure mode.

## When To Delegate

### Trigger Phrases
Treat short user phrasings like these as direct triggers for this skill:
- `use coworker-task ...`
- `have coworker draft ...`
- `generate with coworker ...`
- `write tests with coworker ...`

### Delegate generation
Use a coworker generation helper when generating boilerplate, tests, configs, docs, or repetitive scaffolding. Refer to the **Workflow** section for the exact commands.

Good use cases:
- Write tests matching an existing local style.
- Generate repetitive config or documentation from one reference file.
- Scaffold a small helper or CLI from a narrow spec.

Review the generated output and edit only what needs fixing.

## Do Not Delegate
- Tiny tasks where writing locally is cheaper than delegation overhead.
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

## RED-GREEN-IMPROVE Verification Gate (The Iron Law)

**No generation claim is valid without fresh verification evidence.** All generated code MUST pass through the following cycle:

### RED (Fail)
The generated code fails verification (test failure, type error, lint violation, or runtime crash). Do NOT present it to the user. Either:
- **Loop**: Feed the error output back to the coworker for a fix iteration, or
- **Fall back**: Implement locally.

### GREEN (Pass)
Verification passes cleanly (0 failures, clean typecheck, clean lint). Proceed to IMPROVE.

### IMPROVE (Refine)
After GREEN, challenge the generated code with:
- **Design Challenge**: Do the new design choices introduce second-order failures (e.g., race conditions, stale state, rollback risk)?
- **Grounding Rule**: Every claim must be grounded in the actual output or tool results. Do not assume older code remains unchanged; verify the current state.
- **Empty-State Check**: How does the new logic handle empty inputs, nulls, or degraded dependency behavior?
- **Boundary Check**: What happens at the edges of the input domain?

If IMPROVE surfaces issues, treat as RED and re-enter the cycle. Only present code to the user after it exits GREEN → IMPROVE cleanly.

### Verification Transcript
All behavioral evidence MUST be captured in a **Verification Transcript** markdown file and attached to the session as an artifact. The transcript should follow this structure:

1. **Status**: Clearly labeled as RED (Fail), GREEN (Pass), or IMPROVE (Refine).
2. **Verification Command**: The exact command used (e.g., `pytest tests/test_feature.py`). Use the `<verification_command>` tag in your thought blocks or output so the primary agent can extract it easily.
3. **Verification Output**: The raw output showing the test results.
4. **Design Challenge**: A brief analysis of race conditions, boundary cases, or empty-state behavior.

If the coworker cannot run the code, the primary agent MUST run it locally, create the transcript, and record it in the vault before presenting the result to the user.

## Context Selection Rule
- If the user asks for coworker generation but does not provide an explicit reference file, resolve a small bounded context locally before invoking the wrapper.
- Prefer:
  - a style-reference file explicitly named by the user
  - a nearby file that shows the desired imports, format, or test style
  - if still ambiguous, 1 highly relevant reference file rather than a repo-wide sweep
- Do not pass an open-ended repo-wide file set to the coworker wrapper by default.
- State briefly which context file was selected and why when the selection was inferred locally.

## Workflow
1. Resolve the exact output to generate.
2. Write one narrow prompt.
3. Choose the runner:
   - `opencode` for larger/easier tasks
   - `goose`, `gemini`, or `ollama` for medium/harder tasks
4. For file generation with `opencode`, run:

```bash
python3 ../coworker-main/scripts/task-opencode.py --spec "<what to write>" --target <output-file> [--context <reference-file>] [--dir <working-dir>]
```

5. For file generation with `goose`, run:

```bash
python3 ../coworker-main/scripts/task-goose.py --spec "<what to write>" --target <output-file> [--context <reference-file>]
```

6. For file generation with `ollama`, run:

```bash
python3 ../coworker-main/scripts/task-ollama.py --spec "<what to write>" --target <output-file> [--context <reference-file>] [--model <model>]
```

7. For file generation with `gemini`, run:

```bash
python3 ../coworker-main/scripts/task-gemini.py --spec "<what to write>" --target <output-file> [--context <reference-file>] [--model <model>]
```

8. Wait for the helper to complete before doing local analysis or implementation.
9. **Verify (The Gate)**: If code was generated, it MUST pass the **RED-GREEN-IMPROVE Verification Gate**.
10. Read the coworker output, reason locally, and verify any doubtful or high-risk claims against the live file before editing.

## Workflow Pattern

### Boilerplate generation plus local cleanup
Phase 1: coworker writes the first draft.

```bash
python3 ../coworker-main/scripts/task-goose.py \
  --spec "Write pytest tests for the parser module." \
  --context tests/test_existing_style.py \
  --target workbench/test_parser_generated.py
```

Phase 2: review, trim, and integrate only the parts that are actually useful.

## Notes
- The helper scripts only send the spec plus any explicit `--context`; they do not let `opencode` wander the repo on its own.
- The generation helper writes one explicit target file and is intended for manual invocation only.
- The Goose helpers use one-shot `goose run --no-session -q --system ... --text ...` calls and inline the provided corpus or reference file into the prompt.
- Known local CLI failures such as log-file creation errors, local DB checkpoint errors, or similar permission problems should be treated as retry-with-escalation cases, not as task-level failures.
