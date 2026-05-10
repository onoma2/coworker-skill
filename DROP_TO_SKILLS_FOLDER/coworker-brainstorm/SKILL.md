---
name: coworker-brainstorm
description: Run both opencode and goose coworker analysis independently for one bounded brainstorm task, then synthesize the results into a structured design doc. Use when the user asks to brainstorm with agents, compare technical approaches, or wants parallel delegated design thinking.
disable-model-invocation: true
---

# Coworker Brainstorm (Design Synthesizer)

## Purpose
Run both coworker analysis paths independently to generate competing technical designs, then review both outputs locally to synthesize a single, high-rigor design document.

## Prerequisites
- Python 3
- `../coworker-main/scripts/brainstorm-coworkers.py` exists
- `coworker-main` helpers available (standard location or relative paths)

## When To Use
- The user asks to brainstorm a new feature or structural change.
- You need to compare 2-3 technical approaches with explicit trade-offs.
- The task requires a "second opinion" on architecture, data flow, or error handling.
- The problem is bounded enough for all selected coworkers to answer from the same explicit file set.

## Do Not Use
- Tiny tasks where local reading is cheaper than delegation overhead.
- Exact patch construction that depends on close local inspection first.
- Safety-critical or hardware-risky reasoning without live verification.

## Failure Handling
- If either coworker helper fails before analysis starts because of sandbox, logging, DB, session, or permission errors, retry that same helper with escalated permissions first.
- **Escalation:** Retry with `sudo` or an elevated shell if the failure is a local file permission, log-file creation, or DB checkpoint error.
- Do not silently collapse to a single-run brainstorm because one helper hit a local CLI environment failure.
- Only proceed with a one-sided result or local fallback if the escalated retry also fails.

## Blocking Rule
- When this skill is invoked, wait for both coworker runs to finish (terminal state: success, failure, or timeout) before reasoning locally.
- Do not start local implementation or local deep inspection while either coworker run is still active.
- Only synthesize after both runs have reached a terminal state.

## Provider Selection Guidance
- **Prefer `opencode`**: For bulk reading, narrative exploration, and easier bounded tasks where explicit file attachment helps.
- **Prefer `goose`, `gemini`, or `ollama`**: For medium/harder bounded design tasks where a tighter one-shot prompt is preferable. (Note: Ollama in this repo is configured for `:cloud` models).
- **Do not mix providers with incompatible output formats** in the same synthesis unless you have a normalization step.
- If one provider is known to hallucinate on the target file type (e.g., large binary configs), bias toward the other.

| Task Type | Recommended Providers | Rationale |
|-----------|---------------------|-----------|
| Architecture / data-flow design | `opencode` + `gemini` | Complementary reasoning styles: opencode is thorough with file attachments, gemini provides tighter one-shot synthesis |
| Security audit | `opencode` + `goose` | opencode excels at pattern scanning across files; goose provides adversarial second opinion |
| Performance analysis | `opencode` + `ollama` | opencode for structural analysis, ollama for algorithmic / complexity assessment |
| API / interface design | `opencode` + `gemini` | opencode tests attachments; gemini produces clean interface specs |
| Quick exploration | `opencode` alone | Fastest path, single output to synthesize |
| Maximum rigor | All available | Full 4-way comparison; use `--max-parallel 2` to avoid rate limits |

## File Selection Rule
- Resolve a small bounded file set (1-5 files) locally before invoking the dual-coworker script.
- Focus on entry points, core logic, and interface definitions.

## Workflow
1. **Identify the Core Problem**: Define the specific technical goal or challenge.
2. **Draft the Interrogation Question**: The question MUST force the coworkers into structural design thinking and an **Adversarial Stance**.
   - *Example:* "Propose 2-3 technical approaches for [Goal]. For each, describe Architecture and Data Flow. Then, adopt an ADVERSARIAL STANCE and identify how each approach could fail (auth, data loss, race conditions). Design for system isolation and ground all claims in the context."
3. **Run the Brainstorm Script**:

```bash
python3 ../coworker-main/scripts/brainstorm-coworkers.py --paths <files...> --question "<structured adversarial question>" [--providers opencode goose ollama] [--max-parallel 2] [--timeout-sec 180]
```

4. **Wait for All Runs**: Ensure all agents reach a terminal state.
5. **Phase 1: Local Analysis**:
   - Read all provider outputs (e.g., `=== OPENCODE ===`, `=== GOOSE ===`, `=== OLLAMA ===`).
   - Identify consensus (where they agree) and conflicts (where they diverge).
   - Evaluate each approach against **Design for Isolation** (clear purpose, defined interfaces, independent units).
6. **Phase 2: Self-Review**:
   - Scan both outputs for "TBD," placeholders, vague requirements, or hallucinations.
   - Pick the best elements from each or choose the superior overall approach.
7. **Phase 3: Synthesis**:
   - Write the final **Design Doc** (see Synthesis Format).

## Output Rule
- Do not dump raw coworker output.
- **Synthesis Format**: Present the final design in the following sections:
  - **Proposed Approach**: A concise summary of the chosen path and why it was selected over alternatives.
  - **Architecture**: Structural overview (components and their boundaries).
  - **Data Flow**: How information moves through the new units.
  - **Error Handling**: How the design handles failures and boundary conditions.
  - **Test Strategy**: How the change will be verified.
- **Ambiguity Callout**: Explicitly list any remaining placeholders or interpretations that need user confirmation.

## Notes
- This skill is global-ready: the folder can be copied directly under `~/.agent/skills/coworker-brainstorm/`.
- The script calls the repo-local coworker helpers by default; if copied globally, update the helper paths inside the script or keep matching helpers available under `~/.agent/skills/coworker-task/`.
- Known local CLI failures such as log-file creation errors, local DB checkpoint errors, or similar permission problems should be treated as retry-with-escalation cases, not as task-level disagreements.
- The underlying `opencode` helper pins `opencode-go/deepseek-v4-flash`; do not use `--pure` here because it would break the opencode side.
de.
 underlying `opencode` helper pins `opencode-go/deepseek-v4-flash`; do not use `--pure` here because it would break the opencode side.
de.
