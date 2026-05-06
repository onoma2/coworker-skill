---
name: coworker-testmatrix
description: Generate comprehensive test cases and boundary analysis for a function or module by delegating to external agents.
disable-model-invocation: true
---

# Coworker Test Matrix

## Purpose
Generate a thorough matrix of test cases, boundary conditions, and error paths for a specific module by delegating the exhaustive analysis to both `opencode` and `goose`. This ensures high coverage without manual brainstorming of every edge case.

## Prerequisites
- Python 3
- `coworker-brainstorm` skill available

## When To Use
- Need to test a complex function with many inputs or states.
- User wants "exhaustive test coverage" for a new feature.
- You want to compare two independent test strategies for the same code.

## Do Not Use
- Simple UI component testing that requires a browser.
- Integration tests requiring a full database or network stack.
- When existing tests are already exhaustive.

## Blocking Rule
- Treat the coworker run as a blocking step.
- Wait for both coworker outputs before reasoning locally.

## File Selection Rule
- Provide the source file being tested and optionally one existing test file as a "style reference."

## Workflow
1. Identify the target function or module.
2. Run the dual-coworker brainstorm script with a test-focused question:

```bash
python3 skills/coworker-brainstorm/scripts/brainstorm-coworkers.py \
  --paths <source-file> [<style-ref-file>] \
  --question "Identify all boundary conditions, error paths, and invariants for the code in <source-file>. For each case, draft a test case description and provide a Python/Pytest implementation matching the style in <style-ref-file> if provided."
```

3. Wait for both runs to complete.
4. Synthesize locally:
   - Merge unique test cases from both agents.
   - Discard redundant or invalid cases.
   - Ensure the code follows the project's testing conventions.
5. Create a new test file or append to an existing one via `write_file` or `replace`.

## Output Rule
- Do not dump raw coworker output.
- Present a summary of the *coverage matrix* first (what cases were identified).
- Then present the code for the selected test cases.

## Notes
- This skill is particularly effective for algorithmic code or data processing modules.
- Using a `style-ref-file` significantly improves the usability of the generated test code.
