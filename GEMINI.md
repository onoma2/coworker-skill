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
...

- `skills/`: Contains the definition of each skill (as `SKILL.md`).
- `skills/coworker-main/scripts/`: Contains the centralized wrapper scripts (Python) and shared library.
- `AGENTS-coworker.md`: Contains the master copy of reusable instructions for other repositories.

## Development Guidelines

- When adding a new skill, create a new subdirectory in `skills/`.
- Each skill must have a `SKILL.md` file following the established pattern (see `skills/coworker-task/SKILL.md`).
- Use wrapper scripts in the `scripts/` directory of the skill to handle interactions with external tools.
- Keep the `AGENTS-coworker.md` file updated with any changes to the delegation rules.

### Reusable Worker Delegation Rules (Modular Interface Contracts)

The following block should be included in the `AGENTS.md` of any repository using these coworker skills:

```md
### 1. Global Constraints & Safety (The Iron Laws)
- **Search First:** ALWAYS search the vault (`coworker-search.py`) for relevant past decisions before delegating to a coworker. If no local matches are found, use `coworker-sync.py` to pull technical memory from sibling repositories or git remotes. Ground the coworker's prompt in the retrieved architectural "ground truth."
- **User Independence:** The user NEVER runs scripts directly. All functionality must be exposed through agent tools or automated skills. Do not propose manual script execution as a verification or testing step.
- **Mandatory Decision Recording:** The primary agent MUST formalize all architectural and high-level technical decisions in the consensus ledger (`coworker-decide.py`). Technical conclusions reached in chat are not "ground truth" until they are committed to the vault.
- **Recursion Guard:** Do not allow self-recursive agent calls. Every coworker wrapper must increment and check the `COWORKER_LEVEL` environment variable. Abort if depth > 1.
- **Primary Agent Ownership:** Do not delegate architecture decisions, high-level debugging strategy, behavioral tradeoffs, or safety-critical reasoning. Use coworkers only for bulk work, exploration, or draft generation.
- **Adversarial Stance:** When auditing or designing, always adopt a skeptical stance. Prioritize the **Attack Surface** (auth, data loss, race conditions, partial failure). Assume the change can fail in subtle, user-visible ways.
- **Escalated Recovery:** If a runner fails due to sandbox, logging, or permission issues, retry with `sudo` or an elevated shell before switching runners or falling back to local reading.
- **Context Preservation:** Always resolve a small, bounded file set (1-5 files) locally before delegating. Do not pass repo-wide context to coworkers.
- **Cross-OS Integrity:** All paths recorded in the vault MUST be POSIX-style (forward slashes) to ensure consensus synchronization works across Mac, Linux, and Windows.

### 2. Runner Selection Protocol
- **Prefer `codex`**: For harder decisions, architecture audit, and high-rigor debugging where project-aware indexing is critical. (Note: use pure-Python stdin flow for universal portability).
- **Prefer `opencode`**: For bulk reading, narrative exploration, and easier bounded tasks where explicit file attachment helps.
- **Prefer `goose`, `gemini`, or `ollama`**: For medium bounded design tasks where a tighter one-shot prompt is preferable. (Note: Ollama in this repo is configured for `:cloud` models).
- **Secondary `codex` usage**: Low-cost rote generation (tests, documentation).

### 3. Modular Skill Contracts

#### [Execution] `coworker-task`
- **Input:** Task spec + explicit reference file.
- **Output:** Code artifact (tests, boilerplate, config).
- **Gate (Stop-Gate Verification):** Mandate a **Verification Transcript** (commands used + success output). Specifically challenge the latest changes for second-order failures (e.g., race conditions, stale state) and empty-state behavior.

#### [Discovery] `coworker` (Ultra-Easy Mode)
- **Input:** Single-line prompt.
- **Output:** Immediate analysis or code generation.
- **Constraint:** Use ONLY for discovery, one-offs, or low-risk analysis. Production-grade codebase modifications MUST use the rigorous `coworker-task` flow with session logging and consensus appends.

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
- **Output:** Exhaustive matrix of test cases and boundary analysis.
- **Gate (Test Boundaries):** Merge unique cases from both agents; ensure assertions follow project conventions.

### 4. Synchronization Protocol
- **Blocking Mode:** Treat all coworker runs as blocking steps. Do not start local implementation or deep inspection while wrappers are active.
- **Parallel Isolation:** All multi-provider swarms (`brainstorm`, `vote`) MUST use automated git-worktree isolation (`--use-worktrees`) to prevent file-system collisions and ensure safe convergence.
- **Brainstorm Wait:** When using `coworker-brainstorm`, wait for BOTH runs to reach a terminal state before synthesizing.
- **Single-Agent Fallback:** If one agent in a dual-run fails after escalation, report the failure and synthesize from the survivor.
```

---

*This file provides workspace-wide mandates and supersedes global preferences. Sub-directory instructions (if any) supersede these rules.*
