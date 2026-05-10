---
name: coworker-onboard
description: Generate contextual documentation, architecture overviews, or subsystem guides by having coworkers analyze code structure.
disable-model-invocation: true
---

# Coworker Onboard

## Purpose
Generate architectural overviews, subsystem explanations, or newcomer guides by delegating the narrative analysis of a code group to an external agent. This keeps the primary agent's context focused on high-level coordination.

## Prerequisites
- Python 3
- `coworker-ask` helpers (`ask-opencode.py` or `ask-goose.py`) available

## When To Use
- User asks "explain how this subsystem works" or "write an ARCHITECTURE.md for this."
- A newcomer needs a guide to a specific part of the codebase.
- You need to distill a complex 5-10 file flow into a concise 200-500 word summary.

## Do Not Use
- Simple "what does this line do" questions.
- Generating exact API documentation (use a standard tool or `coworker-task` for that).
- Decisions about project roadmap or business logic.

## Design for Isolation (Brainstorming Rigor)
To ensure the documentation is architecturally sound and maintainable:
- The analysis MUST identify **Component Boundaries** (what is inside vs. outside the module).
- The guide MUST explicitly define **Interfaces** (public methods, events, or APIs).
- The summary SHOULD highlight **Shared State** and how it is managed to prevent coupling.

## Blocking Rule
- Treat the coworker analysis as a blocking step.
- Wait for the coworker output before presenting the explanation.

## File Selection Rule
- Resolve the key entry points and core logic files for the subsystem (typically 3-7 files).
- Do not pass an entire repo; focus on one logical module.

## Workflow
1. Identify the subsystem or module to be explained.
2. **History Search**: Run `coworker-search.py` for the subsystem name or related tags to find relevant past decisions.
3. Choose a runner (`opencode` is preferred for narrative/exploration):

```bash
python3 ../coworker-main/scripts/ask-opencode.py \
  --paths <files...> \
  --question "Analyze these files and write an architecturally-focused guide. [CONTEXT: I found these relevant decisions in the vault: <search results>]. 1. Identify Component Boundaries. 2. Define Public Interfaces. 3. Trace Data Flow. 4. Explain Core Responsibility and manage Shared State. Use a professional, technical tone."
```

3. Wait for the helper to complete.
4. Review the generated documentation locally for accuracy.
5. Present the synthesized guide to the user.

## Output Rule
- Do not dump raw coworker output if it contains irrelevant metadata.
- **Structured Synthesis**: Follow these headers:
  - **Overview**: High-level purpose and core responsibility.
  - **Boundaries & Interfaces**: What this module exposes and what it depends on.
  - **Data Flow**: Sequence of operations and state management.
  - **Critical Entry Points**: Where to start reading or how to trigger the logic.
- If the agent missed a critical detail you know locally, append it to the summary.

## Notes
- `opencode` is often better at "narrative" tasks that involve connecting several files into a single story.
- If the subsystem is particularly large or controversial, use `coworker-brainstorm` instead to get two views.
