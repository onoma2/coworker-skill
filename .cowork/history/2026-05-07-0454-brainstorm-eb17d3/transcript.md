# Session: 2026-05-07-0454-brainstorm-eb17d3

- Date: 2026-05-07-0454
- Schema: brainstorm

---

=== GEMINI ===
[status=success exit_code=0]
- The `coworker-skill` repository (GEMINI.md:1) focuses on implementing "coworker skills" for calling independent agents (Opencode, Goose, Ollama, Gemini) within a primary agent's context.
- Repository structure includes:
    - `skills/`: Contains `SKILL.md` definitions for each skill (GEMINI.md:7).
    - `skills/<skill-name>/scripts/`: Holds Python wrapper scripts for agent interaction (GEMINI.md:8).
    - `AGENTS-coworker.md`: Master copy of reusable delegation instructions (GEMINI.md:9).
- Development guidelines stipulate:
    - New skills require a new subdirectory in `skills/` (GEMINI.md:13).
    - Each skill must have a `SKILL.md` file (GEMINI.md:14).
    - Wrapper scripts in the skill's `scripts/` directory handle external tool interactions (GEMINI.md:15).
The Iron Laws)** (GEMINI.md:22): Primary agent owns architecture, high-level debugging, behavioral tradeoffs, and safety. Coworkers are for bulk work, exploration, or draft generation. An adversarial stance is adopted for auditing. Escalated recovery for runner failures. Context preservation requires resolving small file sets locally before delegation.
    - **Runner Selection Protocol** (GEMINI.md:28):
        - `opencode` is preferred for bulk reading, narrative exploration, and bounded tasks with explicit file attachment (GEMINI.md:29).
        - `goose`, `gemini`, or `ollama` are preferred for medium/harder bounded design tasks requiring tighter one-shot prompts (GEMINI.md:30).
    - **Modular Skill Contracts** (GEMINI.md:32):
        - `coworker-task` (Execution) (GEMINI.md:34): Takes task spec + reference file, outputs code artifacts, requires Verification Transcript.
        - `coworker-brainstorm` (Discovery) (GEMINI.md:39): Takes interrogation question + adversarial pass, outputs architecture, data flow, failure mode analysis, requires a formal Design Doc.
        - `coworker-grillme` (Discovery) (GEMINI.md:44): Takes plan/spec for interrogation, outputs a dependency-ordered question tree.
        - `coworker-audit` (Validation) (GEMINI.md:49): Takes audit target + files, outputs findings list, requires pattern analysis.
        - `coworker-onboard` (Onboarding) (GEMINI.md:54): Takes subsystem entry points + core logic files, outputs architecture summary, requires identifying component boundaries, interfaces, and state management.
        - `coworker-testmatrix` (Validation) (GEMINI.md:59): Takes source file + optional style reference, outputs exhaustive test cases, requires merging unique cases and ensuring assertion conventions.
    - **Synchronization Protocol** (GEMINI.md:64): All coworker runs are blocking steps. `coworker-brainstorm` waits for both runs to finish. Single-agent fallback if one agent fails after escalation.