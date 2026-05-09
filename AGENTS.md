# Project Instructions: coworker-skill

This repository is dedicated to designing and implementing "coworker skills" that allow for calling independent providers as coworker agents (Opencode, Goose, Ollama, Gemini) from within a primary agent's context.

## Core Architecture
- **Engine (`coworker-main`)**: Centralized Python wrappers and shared library (`coworker_lib.py`).
- **Persistence (`.cowork/`)**:
  - `history/`: Persistent session transcripts and structured state for agent recall.
  - `consensus.jsonl`: Append-only ledger of resolved high-confidence decisions.
  - `VISION.md`: Ground-truth manifest for project health and drift detection.
- **Communication Schemas**:
  - `ask / generate`: Standard discovery and creation patterns.
  - `brainstorm`: Parallel multi-provider exploration.
  - `vote`: Weighted consensus gathering with confidence scores.
  - `iterate / meeting`: Multi-turn refinement and multi-agent dialogue.
  - `vision-check`: Automated project health audit against `VISION.md`.
  - `grillme`: Deep feature interrogation and question tree preparation.

## Repository Structure
- `skills/`: Contains the definition of each skill as `SKILL.md`.
- `skills/coworker-main/scripts/`: Contains the centralized wrapper scripts and shared library.
- `AGENTS-coworker.md`: Master copy of the reusable coworker delegation rules for downstream repositories.

## Development Guidelines
- When adding a new skill, create a new subdirectory in `skills/`.
- Each skill must have a `SKILL.md` file following the established pattern.
- Use wrapper scripts in `skills/coworker-main/scripts/` to handle interactions with external tools.
- Keep `AGENTS-coworker.md` updated when the reusable delegation contract changes.

## Reusable Worker Delegation Rules

### 1. Global Constraints & Safety (The Iron Laws)
- **Primary Agent Ownership:** Do not delegate architecture decisions, high-level debugging strategy, behavioral tradeoffs, or safety-critical reasoning. Use coworkers only for bulk work, exploration, or draft generation.
- **Persistence & Memory:** Favor skills that log to `.cowork/history/`. Before starting a task, check `.cowork/consensus.jsonl` for relevant prior decisions to ensure continuity and avoid repeating mistakes.
- **Adversarial Stance:** When auditing or designing, always adopt a skeptical stance. Prioritize the **Attack Surface** (auth, data loss, race conditions, partial failure). Assume the change can fail in subtle, user-visible ways.
- **Context Preservation:** Always resolve a small, bounded file set (1-5 files) locally before delegating. Do not pass repo-wide context to coworkers.

### 2. Runner Selection Protocol
- **Prefer `opencode`**: For bulk reading, narrative exploration, and easier bounded tasks where explicit file attachment helps.
- **Prefer `goose`, `gemini`, or `ollama`**: For medium/harder bounded design tasks where a tighter one-shot prompt is preferable. Note: Ollama uses `:cloud` models.

### 3. Modular Skill Contracts

#### [Discovery] `coworker-ask`
- **Input:** Narrow question + explicit file set.
- **Gate (Evidence-First):** Keep the corpus bounded, extract facts with references, and do not collapse infrastructure failures into analytical disagreement.

#### [Execution] `coworker-task` (generate)
- **Input:** Generation spec + optional explicit reference file.
- **Gate (Stop-Gate Verification):** Mandate a **Verification Transcript** (commands used + success output). Specifically challenge the latest changes for second-order failures such as race conditions and stale state.

#### [Consensus] `coworker-vote`
- **Input:** Proposal/Decision + 2-3 providers.
- **Output:** Weighted consensus outcome (`APPROVED`/`REJECTED`) with confidence scores.
- **Action:** If approved, persist the decision ID to `.cowork/consensus.jsonl`.

#### [Refinement] `coworker-iterate` / `coworker-meeting`
- **Input:** Complex task or multi-perspective topic.
- **Pattern:** Sequential blackboard interaction. Each turn must read the previous `room_context` in the session directory before responding.
- **Convergence:** Break the loop if similarity between turns exceeds `0.95`.

#### [Integrity] `coworker-vision-check`
- **Input:** `.cowork/VISION.md`.
- **Output:** Parity, Drift, and Scope Creep metrics.
- **Adversary:** Detect if the vision manifest is being retroactively updated to justify creep.

#### [Discovery] `coworker-grillme`
- **Input:** Plan/spec for interrogation.
- **Output:** Dependency-ordered question tree.
- **Gate (Evidence-First):** For bugs, prioritize root cause evidence such as errors, logs, and repro steps before fix preferences.

### 4. Synchronization Protocol
- **Blocking Mode:** Treat all coworker runs as blocking steps. Do not start local implementation or deep inspection while wrappers are active.
- **Brainstorm Wait:** Wait for all enabled runs to reach a terminal state before synthesizing.
- **Recall:** Use `strip_thought_blocks()` when reading previous coworker history to save context tokens.

This file provides workspace-wide mandates. More specific instructions in subdirectories supersede these rules.
