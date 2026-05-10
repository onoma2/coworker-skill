---
name: coworker-grillme
description: Use both coworker analysis paths to draft a dependency-ordered question tree, then ask the user only the distilled clarifying questions locally. Depends on coworker-brainstorm skill.
disable-model-invocation: true
---

# Coworker Grillme

## Purpose
Use `opencode` and `goose` to surface missing assumptions, blocked downstream decisions, and the smallest useful set of clarifying questions before questioning the user directly.

This is not a replacement for the standard `grillme` workflow (direct user-interrogation):
- `grillme` (direct mode) asks the user questions directly based on local reasoning.
- `coworker-grillme` uses coworkers to prepare a better question tree first, then asks the user the distilled questions locally.

## Prerequisites
- Python 3
- `coworker-brainstorm` skill available (standard location or relative paths)

## When To Use
- The user wants to brainstorm a plan or feature before implementation.
- The request is underspecified and has multiple valid branches.
- **Bug Reports**: Use to identify the root cause evidence needed (errors, logs, repro steps) before attempting a fix.
- You want a dependency-ordered interrogation pass rather than ad hoc clarifying questions.

## Do Not Use
- Tiny requests where one direct clarification question is enough.
- Cases where the live code already makes the implementation path unambiguous.
- Safety-critical or hardware-risky decisions that require direct local inspection before any coworker abstraction.

## Blocking Rule
- Treat the coworker run as a blocking step.
- Wait for the coworker output before questioning the user.
- Do not start implementation while `coworker-grillme` is still gathering the question tree.

## Evidence-First Interrogation (Systematic Debugging)
**For requests involving bugs or unexpected behavior:**
- Questions MUST prioritize **Phase 1: Root Cause Investigation**.
- Do NOT ask about fix preferences until the user has provided:
  1. Full error messages and stack traces.
  2. Consistent reproduction steps.
  3. Recent environmental or code changes.
  4. Data flow evidence (what entered/exited the failing component).

## File Selection Rule
- If the user asks for a coworker-backed questioning pass but does not provide explicit files, resolve a small bounded file set locally before invoking `coworker-brainstorm`.
- Prefer:
  - files explicitly named by the user
  - files matched by the subsystem, feature, or path named in the request
  - if still ambiguous, 1 to 5 highly relevant files rather than a repo-wide sweep
- Do not hand coworkers an open-ended repo-wide context by default.
- State briefly which files were selected and why when the selection was inferred locally.

## Workflow (Feature Interrogation)
1. Restate the user’s plan or task as one bounded coworker prompt.
2. Run the dual-coworker brainstorm script with a specific interrogation question:

```bash
python3 ../coworker-main/scripts/brainstorm-coworkers.py \
  --paths <files...> \
  --question "Interrogate this plan/spec. Identify missing assumptions, decision branches, blocked downstream choices, and the smallest ordered set of clarifying questions needed to reach implementation readiness. Return prioritized questions with brief rationale." \
  [--dir <working-dir>]
```

3. Wait for both coworker runs to complete or fail.
4. Synthesize the overlap locally.
5. **Apply Evidence Gate**: If the task is a bug fix, ensure the synthesized questions follow the **Evidence-First Interrogation** rules.
6. Ask the user only the highest-leverage questions, in dependency order.
7. Limit the first round to the minimum necessary questions.
8. If answers reveal new branches, run additional rounds with the same limit.

## Output Rule
- Do not dump raw coworker output.
- Ask at most 3 to 7 questions in one round.
- Prefer questions that unlock later decisions.
- Defer nice-to-have questions until the blocking questions are answered.
- If one coworker fails, use the surviving coworker result but say that the question tree is one-sided.

## Prompt Template

```text
Interrogate this plan/spec. Identify:
1. missing assumptions
2. decision branches
3. downstream choices blocked by unresolved decisions
4. the smallest ordered set of clarifying questions needed before implementation

Return only:
- prioritized questions
- one-line rationale for each question
- any dependency ordering between questions
```

## Notes
- This skill is global-ready: copy the folder under `~/.agent/skills/coworker-grillme/`.
- It assumes `coworker-brainstorm` is also available globally.
- The actual user interview should still happen locally through the primary agent, not through coworker raw output.
