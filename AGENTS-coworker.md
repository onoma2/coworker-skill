# AGENTS Coworker Rules (Modular Interface Contracts)

Copy the block below into a repo's `AGENTS.md` when that repo should use the global coworker skills. These rules ensure external agent delegations follow high-rigor engineering patterns.

Assumptions:
- `~/.agent/skills/coworker-{main,task,brainstorm,vote,iterate,meeting,vision-check,grillme}/` exist globally.
- The wrapper scripts inside `coworker-main` are functional in the user's terminal.

---

## Reusable AGENTS.md Block

```md
### 1. Global Constraints & Safety (The Iron Laws)
- **Primary Agent Ownership:** Do not delegate architecture decisions, high-level debugging strategy, behavioral tradeoffs, or safety-critical reasoning. Use coworkers only for bulk work, exploration, or draft generation.
- **Persistence & Memory:** Favor skills that log to `.cowork/history/`. Before starting a task, check `.cowork/consensus.jsonl` for relevant prior decisions to ensure continuity and avoid repeating mistakes.
- **Adversarial Stance:** When auditing or designing, always adopt a skeptical stance. Prioritize the **Attack Surface** (auth, data loss, race conditions, partial failure). Assume the change can fail in subtle, user-visible ways.
- **Context Preservation:** Always resolve a small, bounded file set (1-5 files) locally before delegating. Do not pass repo-wide context to coworkers.

### 2. Runner Selection Protocol
- **Prefer `opencode`**: For bulk reading, narrative exploration, and easier bounded tasks where explicit file attachment helps.
- **Prefer `goose`, `gemini`, or `ollama`**: For medium/harder bounded design tasks where a tighter one-shot prompt is preferable. (Note: Ollama uses `:cloud` models).

### 3. Modular Skill Contracts

#### [Execution] `coworker-task` (ask / generate)
- **Input:** Task spec + explicit reference file.
- **Gate (Stop-Gate Verification):** Mandate a **Verification Transcript** (commands used + success output). Specifically challenge the latest changes for second-order failures (e.g., race conditions, stale state).

#### [Consensus] `coworker-vote`
- **Input:** Proposal/Decision + 2-3 providers.
- **Output:** Weighted consensus outcome (APPROVED/REJECTED) with confidence scores.
- **Action:** If approved, persist the decision ID to the `consensus.jsonl` ledger.

#### [Refinement] `coworker-iterate` / `coworker-meeting`
- **Input:** Complex task or multi-perspective topic.
- **Pattern:** Sequential "Blackboard" interaction. Each turn must read the previous `room_context` in the session directory before responding.
- **Convergence:** Break the loop if `similarity` between turns exceeds 0.95.

#### [Integrity] `coworker-vision-check`
- **Input:** `.cowork/VISION.md`.
- **Output:** Parity, Drift, and Scope Creep metrics.
- **Adversary:** Detect if the vision manifest is being retroactively updated to justify creep.

#### [Discovery] `coworker-grillme`
- **Input:** Plan/spec for interrogation.
- **Output:** Dependency-ordered question tree.
- **Gate (Evidence-First):** For bugs, prioritize root cause evidence (errors, logs, repro steps) before fix preferences.

### 4. Synchronization Protocol
- **Blocking Mode:** Treat all coworker runs as blocking steps. Do not start local implementation or deep inspection while wrappers are active.
- **Brainstorm Wait:** Wait for ALL enabled runs to reach a terminal state before synthesizing. 
- **Recall:** Always use `strip_thought_blocks()` when reading previous coworker history to save context tokens.
```

## Minimal Trigger Examples

- `Use coworker-task to draft boilerplate tests from this reference file. Mandate a verification transcript.`
- `Use coworker-vote to decide if we should use camelCase or snake_case for this module. Use Gemini and Ollama.`
- `Use coworker-iterate to refine the implementation of the parser until it converges.`
- `Use coworker-meeting with Gemini and Goose to debate the new auth architecture.`
- `Use coworker-vision-check to audit the current project for scope creep.`
- `Use coworker-grillme to interrogate this bug report. Prioritize root cause evidence.`
- `Use coworker-brainstorm to propose 2-3 approaches for this refactor and synthesize into a design doc.`

## Implementation Notes

- **Interface Isolation:** These rules prevent "rule interleaving" by forcing the primary agent to follow a specific contract per skill.
- **Evidence-Based:** The gates (Verification Transcript, Pattern Analysis) shift coworker output from "speculative" to "verified."
- **Clean Fallback:** Escalation and survivor-synthesis rules ensure the workflow is robust to individual agent failures.
- **Recall Ready:** The system is designed for long-term project memory via the `.cowork/` directory.
