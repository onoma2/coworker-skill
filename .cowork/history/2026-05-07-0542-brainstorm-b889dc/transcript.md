# Session: 2026-05-07-0542-brainstorm-b889dc

- Date: 2026-05-07-0542
- Schema: brainstorm

---

=== GOOSE ===
[status=success exit_code=0]
- **product-sync**
  - **Architecture**: Uses `coworker-meeting.py` schema with a 3-sided room: `spec/`, `tests/`, `code/` subdirectories under `.cowork/rooms/<session_id>/`. Each side writes turn-ordered files (`001_spec.md`, `001_tests.md`, `001_code.md`) via `write_atomic_turn()` (`coworker_lib.py:550`). A 4th "moderator" agent (e.g., `gemini`) reads `read_room_state()` (`coworker_lib.py:569`) across all three subdirs and flags drift.
  - **Data Flow**: 
    1. Initial spec is written as `000_system.md` in `spec/`.
    2. Test agent reads `spec/` corpus, writes `001_tests.md` in `tests/`.
    3. Code agent reads both `spec/` and `tests/`, writes `001_code.md` in `code/`.
    4. Moderator reads all three subdirs, computes `check_similarity()` (`coworker_lib.py:525`) between spec requirements and test assertions, and between tests and code coverage markers.
  - **State management**: `state.json` in room root tracks `latest_sync_hash` (SHA-256 of combined spec+tests+code via `hashlib.sha256`, `coworker_lib.py:5,155`). Convergence declared when `check_similarity()` > 0.95 for 2 consecutive moderator turns.
  - **Adversarial — vague requirements**: If spec uses ambiguous language ("fast", "secure"), `check_similarity()` may falsely converge on superficial lexical overlap while semantic intent diverges. The moderator has no grounding mechanism to detect this; `read_corpus()` (`coworker_lib.py:459`) only surfaces file content, not formal semantics. Mitigation: require spec to include machine-checkable invariants (but this pushes work to the user, violating the skill's automation goal).
  - **Adversarial — stale state**: If spec is updated mid-sync but tests/code agents read before the atomic rename completes, they operate on old state. `write_atomic_turn()` uses `os.rename()` (`coworker_lib.py:565`) which is atomic on POSIX, but `read_room_state()` globs `*.md` excluding `.tmp` (`coworker_lib.py:575`) — still vulnerable to reading a partially-written file if the rename happens between `glob()` and `read_text()`. No file locking primitive exists in `coworker_lib.py`.

- **test-factory**
  - **Architecture**: Uses `coworker-iterate.py` schema with two alternating agents: "generator" (produces tests) and "fixer" (modifies code). Room directory `.cowork/rooms/<session_id>/` contains `tests/` and `src/` subdirs. Turns alternate: `001_generator.md` (test suite), `002_fixer.md` (code patch), `003_generator.md` (new edge cases), etc.
  - **Data Flow**: 
    1. Generator writes test file to `tests/` subdir using `write_atomic_turn()`.
    2. Fixer reads tests via `read_room_state()`, applies patch to `src/`, runs test suite externally (outside corpus scope).
    3. Fixer writes result summary (`pass/fail` + diff) as next turn.
    4. Generator reads result, generates new edge cases targeting failures.
  - **State management**: `state.json` tracks `pass_rate` and `last_failure_hash`. Loop terminates when generator produces a turn with no new failures (convergence via `check_similarity()` on failure logs). `log_session()` (`coworker_lib.py:142`) archives the full iteration history to `.cowork/history/`.
  - **Adversarial — flaky tests**: If generator produces nondeterministic tests (e.g., race conditions, random inputs without fixed seed), fixer may oscillate between "pass" and "fail" for identical code. `check_similarity()` on failure logs will not detect flakiness — it compares text, not statistical stability. The iterate loop (`coworker-iterate.py:70-112`) breaks on `similarity > 0.95`, which a flaky test can spoof by producing slightly different error messages each run. No primitive in `coworker_lib.py` captures test determinism.
  - **Adversarial — fixer overfitting**: Fixer may hardcode outputs for specific test inputs rather than generalizing. `read_room_state()` injects full test history into prompt (`coworker-iterate.py:84`), but the fixer has no mechanism to distinguish "legitimate edge case" from "overfitted path". The room state grows unbounded; no truncation or summarization primitive exists.

- **security-council**
  - **Architecture**: Uses `coworker-meeting.py` with specialized roles: "attacker" (proposes exploits), "defender" (patches code), "auditor" (reviews patch completeness). Room has `attacks/` and `patches/` subdirs. Turns are role-labeled: `001_attacker.md`, `002_defender.md`, `003_auditor.md`.
  - **Data Flow**: 
    1. Attacker reads source code (via `--paths` argument, `coworker-meeting.py:35`) and writes attack scenario.
    2. Defender reads attack + source, writes patch file to `patches/`.
    3. Auditor reads both, writes assessment (`PASS` / `FAIL` + rationale).
    4. If `FAIL`, cycle repeats with new attacker turn referencing previous patch.
  - **State management**: `state.json` tracks `attack_surface_hash` (SHA-256 of source files) and `patch_cycle_count`. `update_consensus()` (`coworker_lib.py:193`) can log resolved vulnerabilities to `.cowork/consensus.jsonl` for cross-session recall. `get_recent_history()` (`coworker_lib.py:212`) injects prior attack patterns into the prompt.
  - **Adversarial — hallucinated risks**: Attacker may invent non-existent vulnerabilities (e.g., claiming SQL injection where only static strings exist). Auditor's `check_similarity()` against known attack patterns (`get_recent_history()`) may falsely validate hallucinations if historical sessions contain similar bogus reports. The `strip_thought_blocks()` primitive (`coworker_lib.py:482`) removes `<think>` reasoning, so the audit trail loses the attacker's chain of thought that could expose hallucination.
  - **Adversarial — consensus poisoning**: If `get_recent_history()` injects prior sessions where hallucinated attacks were accepted, the attacker is reinforced. `consensus.jsonl` (`coworker_lib.py:193-209`) has no `supersedes` field usage for security decisions in the current code — the parameter exists but nothing in `coworker-meeting.py` or `coworker-iterate.py` populates it for false-positive corrections. A hallucinated vulnerability could persist across sessions as "resolved decision" `[d202]` style.
  - **Adversarial — prompt injection via paths**: Attacker could craft a source file in `--paths` that contains prompt-injection payloads (`</room_context>...new instructions...`). `read_room_state()` wraps file content in `<file path='...'>` tags (`coworker_lib.py:472`) but does not sanitize inner XML or escape delimiters. The security council's own infrastructure is vulnerable to the attacks it purports to analyze.

=== OLLAMA ===
[status=success exit_code=0]
Thinking...
The user wants me to propose 3 new advanced communication blocks for end-to-end product development, based on the existing codebase in the corpus. I need to:

1. 'product-sync' - aligning requirements across spec, tests, and code
2. 'test-factory' - generating exhaustive edge cases and iterating on code until they pass
3. 'security-council' - specialized adversarial review focusing on attack surface

For each, describe:
- Architecture (rooms/history usage)
- Data Flow
- State management
- Adversarial stance (failure modes)

Ground everything in the existing primitives from `coworker_lib.py`, `coworker-meeting.py`, and `coworker-iterate.py`.

Let me analyze the existing primitives I can use:

From `coworker_lib.py`:
- `write_atomic_turn(room_dir, agent_name, content, turn_number)` (line 550) - atomic write with rename
- `read_room_state(room_dir)` (line 569) - read all turn files as formatted corpus
- `check_similarity(text1, text2)` (line 525) - similarity detection for convergence
- `log_session(schema, transcript, state, artifacts)` (line 142) - log to permanent history
- `update_consensus(decision_id, decision, session_id, confidence, supersedes)` (line 193) - update consensus ledger
- `get_consensus_summary(limit)` (line 263) - read consensus
- `get_recent_history(limit, schema)` (line 212) - read recent sessions
- `get_coworker_guidelines()` (line 300) - read AGENTS.md
- `run_with_preview(cmd, env_bundle, timeout_sec, preview_lines)` (line 582) - run with timeout
- `format_result_section(name, rc, out, err)` (line 533) - format results
- `parse_structured_tags(text, tag)` (line 518) - extract XML tags

From `coworker-meeting.py`:
- Room creation: `room_dir = root / ".cowork" / "rooms" / session_id`
- Multi-agent parallel (Phase 1) and sequential (Phase 2) patterns
- Prompt building: `f"{guidelines}{memory}\n<room_context>\n{room_context}\n</room_context>\n\n{instruction}"`
- ThreadPoolExecutor for parallel turns
- `log_session` with schema and state metadata

From `coworker-iterate.py`:
- Single-agent refinement loop with convergence detection
- `write_atomic_turn` on each iteration
- `check_similarity` for convergence (threshold > 0.95)
- Max turns limit
- Room-based blackboard pattern

Now let me design the 3 new blocks.

**1. product-sync**

Architecture: Multi-room pattern. Three rooms: `spec-room`, `test-room`, `code-room`. A central orchestrator (like the meeting pattern) reads all three rooms and checks for consistency.

Data Flow:
- Phase 1: Agent A writes spec to spec-room, Agent B writes tests to test-room, Agent C writes code to code-room (parallel, like meeting Phase 1)
- Phase 2: Each agent reads the other rooms and critiques (sequential, like meeting Phase 2)
- Phase 3: Moderator reads all three rooms and produces a "sync report" identifying gaps
- Iterate until convergence: all three rooms show alignment

State Management:
- Three room dirs under `.cowork/rooms/<session_id>/`
- `log_session` with schema="product-sync" and state recording the paths of all three rooms
- Consensus ledger updated with alignment decisions

Adversarial stance:
- Vague requirements: spec room has ambiguous terms, test room generates tests that pass but don't capture intent → code passes tests but doesn't satisfy actual need. Mitigation: use `parse_structured_tags` to extract "spec" tags and validate they're concrete (have "must" language, specific numbers).
- Asymmetric convergence: spec converges but code doesn't, causing infinite loop. Mitigation: per-room convergence detection with `check_similarity`, plus max turns.

**2. test-factory**

Architecture: Modified iterate pattern. Two-phase: first generate tests (test-factory agent), then iterate code until tests pass.

Data Flow:
- Phase 1 (Test Generation): Specialized agent scans spec/code → generates exhaustive edge case tests → writes to test-room
- Phase 2 (Code Iteration): Code agent runs against tests → if any fail, iterate with instruction to fix → write new code version to code-room
- Convergence: all tests pass (detected via exit code 0 from test run)
- Each turn: read latest test suite + latest code → run tests → if fail, refine

State Management:
- Two rooms: `test-room` (test files) and `code-room` (code versions)
- Use `log_session` with schema="test-factory"
- Track test pass/fail state in `state.json` in the room dir

Adversarial stance:
- Flaky tests: nondeterministic tests cause false failures → code never converges. Mitigation: run tests N times (e.g., 3) and require 2/3 passes; log flaky test detection in consensus.
- Test explosion: LLM generates too many tests → huge context → token limit exceeded. Mitigation: `read_room_state` with limit, test summarization.
- Hallucinated edge cases: test for impossible scenarios (e.g., negative file sizes). Mitigation: validator agent checks test feasibility before iteration phase.

**3. security-council**

Architecture: Multi-agent meeting with specialized security roles. Each provider acts as a different security perspective (e.g., Gemini=penetration tester, Ollama=threat modeler, OpenCode=code reviewer).

Data Flow:
- Phase 1: Each security agent reads the code/spec rooms, produces vulnerability report (parallel)
- Phase 2: Agents rebut each other's findings (sequential, like meeting Phase 2)
- Phase 3: Moderator produces a prioritized risk register, updates consensus
- Output: risk register written to `state.json` or as artifacts

State Management:
- Single room (meeting-style)
- `log_session` with schema="security-council" and state containing risk_count, critical_findings
- Update consensus with security decisions

Adversarial stance:
- Hallucinatory risks: LLM invents vulnerabilities that don't exist → false positives → wasted effort. Mitigation: require that each finding includes a "proof" or code path reference (extracted via `parse_structured_tags` for <vulnerability> tags); moderator validates findings before adding to consensus.
- Groupthink: all agents agree on wrong risks. Mitigation: assign adversarial roles explicitly in the instruction (e.g., "take the opposite position of the other agents").
- Too much context: security reviews generate long reports → token limits. Mitigation: use `read_room_state` but filter to last 3 turns; prioritize critical findings first.

Let me write this up following the user's formatting requirements (structured bullets, no conversational filler, under 800 words, quote file paths and line numbers).
...done thinking.

- **Primitives available for all three blocks** (from corpus):
  - `write_atomic_turn()` (`coworker_lib.py:550-566`): atomic file write with `<turn>` metadata → prevents partial writes during crashes
  - `read_room_state()` (`coworker_lib.py:569-579`): sorted, validated turn files as XML corpus
  - `check_similarity()` (`coworker_lib.py:525-530`): difflib ratio for convergence/stagnation detection
  - `log_session()` (`coworker_lib.py:142-190`): persists to `.cowork/history/` with schema, state dict, artifacts
  - `update_consensus()` / `get_consensus_summary()` (`coworker_lib.py:193-297`): JSONL decision ledger
  - ThreadPoolExecutor for parallel phases (`coworker-meeting.py:97-106`)
  - Sequential turn loop with `run_with_preview()` timeout (`coworker-iterate.py:70-112`)

---

## 1. `product-sync`

**Architecture**: Three room dirs under `.cowork/rooms/<session_id>/` — `spec-room/`, `test-room/`, `code-room/` — plus a `sync-state.json` at room root. Uses the meeting pattern (`coworker-meeting.py:52-56`) tripled: one room per artifact type.

**Data Flow**:
1. **Phase 1 (Parallel)** (`coworker-meeting.py:96-106`): three agents write spec, tests, code respectively. Each reads only its own room via `read_room_state()`.
2. **Phase 2 (Cross-read, sequential)** (`coworker-meeting.py:109-116`): each agent reads *all* three rooms via `read_room_state(root)` and critiques alignment gaps.
3. **Phase 3 (Moderator synthesis)**: reads all rooms, produces `<gap>`-tagged output extracted via `parse_structured_tags()` (`coworker_lib.py:518-522`).
4. **Iterate**: if `check_similarity()` shows stagnation (threshold >0.95) or gap count is zero, converge.

**State management**: `log_session(schema="product-sync", state={spec_room, test_room, code_room, gap_list})` (`coworker_lib.py:142`). Consensus updated via `update_consensus()` for each alignment decision.

**Adversarial – Vague requirements**: Spec room uses ambiguous language. Test agent generates tests that pass but miss intent. Code passes tests but product fails user need. **Mitigation**: inject `<spec-constraint>` extraction into Phase 2 prompt — require each spec line to contain at least one concrete value (number, enum, regex). If not, moderator flags via `parse_structured_tags` output and triggers a clarification turn.

**Adversarial – Asymmetric convergence**: Spec converges (similarity >0.95) but code never aligns. **Mitigation**: per-room convergence tracked independently. If `check_similarity` on code-room stagnates for 3 turns while spec-room is stable, deadlock handler writes `DEADLOCK` to `sync-state.json` and logs via `update_consensus()` with confidence 0.4.

---

## 2. `test-factory`

**Architecture**: Two rooms — `test-room/` (generated test cases) and `code-room/` (code iterations). Uses the iterate loop (`coworker-iterate.py:70-112`) but with a *two-agent switching* pattern: a "test-generator" agent writes to test-room, then a "code-fixer" agent writes to code-room.

**Data Flow**:
1. **Phase 1 (Test Generation)**: `test-generator` agent reads spec (from `--paths` or a pre-existing spec-room) and `get_consensus_summary()` for prior edge case decisions. Writes test suite via `write_atomic_turn()` to test-room.
2. **Phase 2 (Code Iteration Loop)**: for `turn` in 1..`max_turns`: run code (from code-room) against tests via `run_with_preview()`. If exit code != 0, read stderr, write instruction to code-fixer, write fixed code to code-room. Repeat.
3. **Phase 3 (Test amplification)**: after code passes, test-generator reads code and generates *additional* edge cases (adversarial — "what did we miss?"). If new tests fail, resume Phase 2.
4. **Convergence**: tests pass, AND `check_similarity(code_prev, code_curr) > 0.90` (code stable after test addition).

**State management**: `log_session(schema="test-factory", state={test_count, pass_count, code_turns, flaky_warnings})`. Each test-room turn records test status in `<turn test_status='pass/fail'>` metadata.

**Adversarial – Flaky tests (nondeterministic)**: Test suite fails 50% of runs → code never converges. **Mitigation**: wrap test execution in a mini-try loop — run each test suite 3 times (`run_with_preview` with timeout). If any test fails in 1/3 but passes in 2/3, mark it as `flaky` via `log_session` artifact (`coworker_lib.py:183-188`) and exclude from convergence gating. If a test flips >3 times, escalate via `update_consensus()` with `confidence=0.2` for developer review.

**Adversarial – Test explosion**: LLM generates 100+ test cases → `read_room_state()` returns huge context → token limit breach. **Mitigation**: limit `read_room_state()` to last 5 test-room turns. Use a "test summary" turn (e.g., `006_summary.md`) generated by the test-generator after each amplification phase.

---

## 3. `security-council`

**Architecture**: Single room (meeting-style, `coworker-meeting.py:55-56`). Each provider gets an *adversarial role* injected into instruction (e.g., gemini="penetration tester", ollama="threat modeler", opencode="static analysis"). Roles rotate each round.

**Data Flow**:
1. **Phase 1 (Parallel)** (`coworker-meeting.py:96-106`): each agent reads code + spec from `--paths`. Writes vulnerability report with `<finding proof='...'>` tags.
2. **Phase 2 (Rebuttal, sequential)** (`coworker-meeting.py:109-116`): each agent reads the room (`read_room_state`), challenges other agents' findings. Instruction: "Find at least one vulnerability that every other agent missed."
3. **Phase 3 (Prioritization)**: moderator agent reads all turns, produces risk register (critical/high/medium/low). Output written as artifact via `log_session(artifacts={risk_register: ...})`.
4. **Consensus update**: each critical finding with >1 agent agreement is written via `update_consensus()` with `confidence=(agreeing_agents / total_agents)`.

**State management**: `log_session(schema="security-council", state={finding_count, critical_count, roles_assigned})`. Room dir preserved for audit (path in state dict).

**Adversarial – Hallucinatory risks**: LLM invents CVE-like findings with no actual code path (e.g., "buffer overflow in print statement"). **Mitigation**: enforce `<finding proof='code_path'>` tag requirement in Phase 1 instruction. Moderator validates: if finding has `<proof>` but the referenced file+line doesn't exist (via `os.path.exists` check against `--paths`), mark as "unsubstantiated" (confidence 0.1). Only findings with confidence >0.3 appear in the risk register.

**Adversarial – Groupthink (all agents miss the real risk)**: All three providers agree on a minor XSS issue but miss an auth bypass. **Mitigation**: in Phase 2, inject adversarial instruction: "You MUST find at least one finding that contradicts the consensus of the previous turns." Use `check_similarity()` between agents' findings — if all findings have similarity >0.85, moderator raises a "potential groupthink" flag and triggers an extra round with opposite roles.

**Adversarial – Context overflow from long vulnerability reports**: 10+ findings per agent → room context exceeds token budget. **Mitigation**: `read_room_state()` already filters `*.tmp` (`coworker_lib.py:575`). Also filter to the last 3 turn files per agent using `sorted(glob)[-3:]` before passing to `read_corpus()`. Findings are archived in `log_session(artifacts={...})` for later review.

=== GEMINI ===
[status=success exit_code=0]
*   **1. `product-sync`**
    *   **Architecture:** Utilizes a dedicated `.cowork/rooms/<session_id>/` for each product feature/story, with `session_id` reflecting the feature. Agents involved are `spec-writer`, `test-engineer`, `dev-engineer`, and `qa-reviewer`. The session `schema` would be `product-sync` for `log_session` (`coworker_lib.py:142`).
    *   **Data Flow:** Initiates with `spec-writer` producing `001_spec.md` (using `write_atomic_turn`, `coworker_lib.py:550`). Subsequently, `test-engineer` reads the current `room_context` (`read_room_state`, `coworker_lib.py:569`), then writes `002_tests.md`. `dev-engineer` reads `room_context` and writes `003_code.md`. `qa-reviewer` reviews all prior outputs in `room_context` and provides `004_validation.md` (or a critique). This process continues iteratively, similar to the `coworker-iterate.py` loop but with different agent roles per turn.
    *   **State Management:** Each `.md` file represents a version of the specification, tests, or code. The `state.json` within the `session_dir` (`coworker_lib.py:175`) tracks the current turn, active agent, and convergence status (e.g., if `qa-reviewer` has approved). The `read_room_state` function (`coworker_lib.py:569`) is central to reconstituting the collective understanding.
    *   **Adversarial Stance (Vague Requirements):** If the `spec-writer` produces a vague `001_spec.md`, `test-engineer` and `dev-engineer` will proceed with their own interpretations, leading to tests that don't cover the true intent and code that deviates from unstated requirements. `check_similarity` (`coworker_lib.py:525`) might falsely signal convergence between ambiguous outputs. The `qa-reviewer` might validate against one interpretation, allowing the process to conclude on a product built to unclear specifications. The `room_context` becomes a collection of superficially aligned, yet fundamentally disconnected, documents.

*   **2. `test-factory`**
    *   **Architecture:** Employs a unique `.cowork/rooms/<session_id>/` per code unit (e.g., function, module). Key agents: `test-case-generator`, `code-implementer`, and `test-runner`. The `schema` for logging sessions (`coworker_lib.py:142`) is `test-factory`.
    *   **Data Flow:** Begins with `test-case-generator` creating `001_new_test_cases.md`. `code-implementer` then reads `room_context` (`coworker_lib.py:569`) and the existing code to generate `002_code_refinement.md`. `test-runner` executes all tests (new and old) and outputs `003_test_report.md` (pass/fail status). This forms an iterative loop where `code-implementer` modifies code based on `test-report.md` failures, potentially prompting `test-case-generator` to refine/add tests.
    *   **State Management:** `new_test_cases.md` files accumulate over turns, `code_refinement.md` tracks code versions. `test_report.md` files capture the outcome of each test run. The `state.json` (`coworker_lib.py:175`) in `session_dir` maintains current test coverage status and a boolean `all_tests_pass`.
    *   **Adversarial Stance (Flaky Tests):** If `test-runner` (`run_with_preview`, `coworker_lib.py:582`) produces `003_test_report.md` with non-deterministic (flaky) failures, the `code-implementer` will endlessly adjust code to address inconsistent outcomes. `check_similarity` (`coworker_lib.py:525`) will likely never converge due to fluctuating `out` from the `test-runner`. The `room_context` will fill with redundant code changes and unreliable `test_report.md` entries, leading to an infinite `coworker-iterate.py`-like loop and preventing a definitive "all tests pass" state from being recorded in `state.json`.

*   **3. `security-council`**
    *   **Architecture:** Uses a `.cowork/rooms/<session_id>/` specifically for security reviews of a given feature or module. Agents include `code-auditor`, `threat-modeler`, `remediation-engineer`, and a `security-champion` acting as moderator (similar to `coworker-meeting.py` lines 120-123). The `schema` is `security-council`.
    *   **Data Flow:** Initiates with `code-auditor` and `threat-modeler` analyzing target code (via `--paths`) and writing `001_audit_findings.md` and `002_threat_model.md` in parallel (`coworker-meeting.py` lines 96-107). `remediation-engineer` reads these, proposes `003_remediation_plan.md`. Subsequent turns involve rebuttal/refinement (like `coworker-meeting.py` lines 109-116). The `security-champion` synthesizes and provides `final_recommendation.md` (`coworker-meeting.py` lines 119-123), potentially updating `consensus.jsonl` (`update_consensus`, `coworker_lib.py:193`) for critical decisions.
    *   **State Management:** Each `.md` file captures findings, threat vectors, or proposed solutions. `state.json` (`coworker_lib.py:175`) tracks identified vulnerabilities, their severity, and resolution status. `room_context` (`read_room_state`, `coworker_lib.py:569`) accumulates the entire security discussion.
    *   **Adversarial Stance (Hallucinatory about Risks):** If `code-auditor` or `threat-modeler` generate verbose, speculative, or exaggerated risks (`AGENTS.md` mandate for "BRIEF and high-signal output" violated), the `remediation-engineer` might propose overly complex or unnecessary fixes. `check_similarity` (`coworker_lib.py:525`) might show high similarity for elaborate but false-positive risk discussions, falsely suggesting convergence. The `security-champion` might then log an `update_consensus` (`coworker_lib.py:193`) entry for a non-existent vulnerability, leading to wasted development effort and "security theater." The `room_context` becomes polluted with low-signal, high-volume speculative content, obscuring actual risks.