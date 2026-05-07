# AGENTS Coworker Rules (Modular Interface Contracts)

Copy the block below into a repo's `AGENTS.md` when that repo should use the global coworker skills. These rules ensure external agent delegations follow high-rigor engineering patterns.

Assumptions:
- `~/.agent/skills/coworker-{task,brainstorm,grillme,audit,onboard,testmatrix}/` exist globally.
- The wrapper scripts inside those skills are working in the user's normal terminal.

---

## Reusable AGENTS.md Block

```md
### 1. Global Constraints & Safety (The Iron Laws)
- **Primary Agent Ownership:** Do not delegate architecture decisions, high-level debugging strategy, behavioral tradeoffs, or safety-critical reasoning. Use coworkers only for bulk work, exploration, or draft generation.
- **Adversarial Stance:** When auditing or designing, always adopt a skeptical stance. Prioritize the **Attack Surface** (auth, data loss, race conditions, partial failure). Assume the change can fail in subtle, user-visible ways.
- **Escalated Recovery:** If a runner fails due to sandbox, logging, or permission issues, retry with `sudo` or an elevated shell before switching runners or falling back to local reading.
- **Context Preservation:** Always resolve a small, bounded file set (1-5 files) locally before delegating. Do not pass repo-wide context to coworkers.

### 2. Runner Selection Protocol
- **Prefer `opencode`**: For bulk reading, narrative exploration, and easier bounded tasks where explicit file attachment helps.
- **Prefer `goose`, `gemini`, or `ollama`**: For medium/harder bounded design tasks where a tighter one-shot prompt is preferable. (Note: Ollama uses `:cloud` models).

### 3. Modular Skill Contracts

#### [Execution] `coworker-task`
- **Input:** Task spec + explicit reference file.
- **Output:** Code artifact (tests, boilerplate, config).
- **Gate (Stop-Gate Verification):** Mandate a **Verification Transcript** (commands used + success output). Specifically challenge the latest changes for second-order failures (e.g., race conditions, stale state) and empty-state behavior.

#### [Discovery] `coworker-brainstorm` (Design Synthesizer)
- **Input:** Interrogation question requiring 2-3 technical approaches + **Adversarial Pass**.
- **Output:** Analysis of Architecture, Data Flow, and potential failure modes.
- **Gate:** Synthesize into a formal **Design Doc** (Architecture, Data Flow, Error Handling). Do not dump raw agent output.

#### [Discovery] `coworker-grillme`
- **Input:** Plan/spec for interrogation.
- **Output:** Dependency-ordered question tree.
- **Gate (Evidence-First):** For bugs, prioritize root cause evidence (errors, logs, repro steps) before fix preferences. Ask only the distilled high-leverage questions locally.

#### [Validation] `coworker-audit`
- **Input:** Audit target (Security, Performance, Style) + 3-7 files.
- **Output:** Findings list with severity ratings and pattern deviations.
- **Gate (Pattern Analysis):** Coworkers MUST identify working examples of the same pattern in the codebase and explain deviations to reduce false positives.

#### [Onboarding] `coworker-onboard`
- **Input:** Subsystem entry points + core logic files.
- **Output:** Architecture summary / newcomer guide.
- **Gate (Design for Isolation):** Guides MUST identify Component Boundaries, Public Interfaces, and Shared State management.

#### [Validation] `coworker-testmatrix`
- **Input:** Source file + optional style reference file.
- **Output:** Exhaustive matrix of test cases and boundary conditions.
- **Gate (Test Boundaries):** Merge unique cases from both agents; ensure assertions follow project conventions.

### 4. Synchronization Protocol
- **Blocking Mode:** Treat all coworker runs as blocking steps. Do not start local implementation or deep inspection while wrappers are active.
- **Brainstorm Wait:** When using `coworker-brainstorm`, wait for BOTH runs to reach a terminal state before synthesizing.
- **Single-Agent Fallback:** If one agent in a dual-run fails after escalation, report the failure and synthesize from the survivor.
```

## Minimal Trigger Examples

- `Use coworker-task to draft boilerplate tests from this reference file. Mandate a verification transcript.`
- `Use coworker-brainstorm to propose 2-3 approaches for this refactor and synthesize into a design doc.`
- `Use coworker-grillme to interrogate this bug report. Prioritize root cause evidence.`
- `Use coworker-audit to check these files for security anti-patterns. Compare against working examples.`
- `Use coworker-onboard to explain this subsystem. Focus on boundaries and interfaces.`
- `Use coworker-testmatrix for this parser. Use this existing test as a style reference.`

## Implementation Notes

- **Interface Isolation:** These rules prevent "rule interleaving" by forcing the primary agent to follow a specific contract per skill.
- **Evidence-Based:** The gates (Verification Transcript, Pattern Analysis) shift coworker output from "speculative" to "verified."
- **Clean Fallback:** Escalation and survivor-synthesis rules ensure the workflow is robust to individual agent failures.
- **What Not To Copy Blindly:** Avoid hardcoding repo-specific paths or provider assumptions into the `AGENTS.md` block; keep it focused on the *interaction contract*.
