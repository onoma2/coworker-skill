# Session: 2026-05-07-0548-brainstorm-3480bf

- Date: 2026-05-07-0548
- Schema: brainstorm

---

=== GOOSE ===
[status=success exit_code=0]
- **VISION.md manifest design** (`.cowork/VISION.md`):
  - **Structure**: YAML frontmatter + markdown body. Frontmatter contains machine-readable invariants; body contains human-readable narrative.
  - **Frontmatter fields**:
    - `version`: semantic version of the vision
    - `created_by`: session_id from `log_session()` (`coworker_lib.py:142`)
    - `invariants`: list of `<invariant id="..." type="must|should|must_not" check="regex|test|manual">` — machine-checkable constraints
    - `metrics`: `{parity_threshold: 0.85, drift_threshold: 0.15, scope_creep_threshold: 0.10}` — tunable via `config.json` (`.cowork/config.json:1`)
    - `supersedes`: list of previous vision version hashes (enables chain-of-custody)
  - **Body**: freeform markdown describing product intent, success criteria, anti-goals (what the product explicitly does NOT do)

- **`cowork-grill-me` building block architecture**:
  - **Input**: `--vision .cowork/VISION.md --room <room_dir> --output-format {human,machine}`
  - **Data flow**:
    1. Read VISION.md frontmatter via `parse_structured_tags()` (`coworker_lib.py:518`) for invariants
    2. Read room state via `read_room_state()` (`coworker_lib.py:569`) to get all turns
    3. For each invariant, check against room corpus using `check_similarity()` (`coworker_lib.py:525`) between invariant text and turn content
    4. Compute three metrics:
       - **Parity** = avg(`check_similarity(invariant, best_matching_turn)`) across all invariants
       - **Drift** = 1.0 - Parity (normalized to [0,1])
       - **Scope Creep** = count of turn topics with no matching invariant / total turn topics (extracted via `parse_structured_tags` for `<topic>` tags in turns)
  - **Output**: writes `grill-report.md` to room dir via `write_atomic_turn()` (`coworker_lib.py:550`) with `<grill metrics='...'>` metadata

- **Human consumption (markdown reports)**:
  - `grill-report.md` contains:
    - Executive summary: "Parity: 73% (below 85% threshold) → FLAG"
    - Per-invariant breakdown: which invariants are satisfied, which are at risk
    - Drift timeline: graph of Parity over turns (extracted from `state.json` history)
    - Scope creep inventory: list of topics introduced without invariant coverage
  - Uses `format_result_section()` (`coworker_lib.py:533`) for consistent formatting

- **Coworker consumption (machine-readable state)**:
  - `grill-state.json` in room root:
    ```json
    {
      "parity": 0.73,
      "drift": 0.27,
      "scope_creep": 0.15,
      "flagged_invariants": ["inv-003-auth"],
      "new_topics": ["blockchain-integration", "ai-agent-marketplace"],
      "recommendation": "ESCALATE"
    }
    ```
  - Consumed by `coworker-meeting.py` moderator agent to trigger re-alignment turns
  - Logged via `log_session(schema="grill-me", state={...})` (`coworker_lib.py:142`) for trend analysis

- **Adversarial — Vision manipulation to justify creep**:
  - **Attack**: Agent edits VISION.md to add new invariants that legitimize previously-creeped scope ("we always wanted blockchain")
  - **Detection**:
    - `version` field must monotonically increase; `supersedes` chain must be unbroken (hash chain verified via `hashlib.sha256`, `coworker_lib.py:5`)
    - Any VISION.md edit triggers `check_similarity()` between old and new invariants — if similarity < 0.50, flag as "potential manipulation"
    - `created_by` field references session_id — `get_recent_history()` (`coworker_lib.py:212`) can retrieve the session that authored the change; if no session exists or the session schema wasn't `vision-update`, reject
    - `update_consensus()` (`coworker_lib.py:193`) logs all vision changes with `confidence` < 0.5 for unverified edits
  - **Mitigation**: VISION.md is append-only for invariants; edits require a `vision-update` session with at least 2 agent approvals (using the meeting pattern, `coworker-meeting.py:96-106`)

- **Adversarial — Consensus-led drift (all agents agree to abandon goal)**:
  - **Attack**: All agents in a meeting jointly decide the original goal is wrong and write turns that collectively drift; Parity drops but no single agent is at fault
  - **Detection**:
    - `check_similarity()` between current turns and original VISION.md invariants drops below threshold, but `check_similarity()` *between agents' turns* remains high (>0.90) — indicates groupthink, not individual deviation
    - `get_consensus_summary()` (`coworker_lib.py:263`) reveals if recent decisions have `supersedes` pointing to original vision invariants — if agents are collectively superseding without escalation, flag
  - **Mitigation**:
    - Hard floor on Parity: if Parity < 0.50, `coworker-grill-me` automatically injects a "devil's advocate" turn into the room (via `write_atomic_turn()`) that restates the original invariants and demands justification for drift
    - Escalation to human: if Parity < 0.30, halt the room and require human approval via `state.json` `"halted": true` flag
    - `update_consensus()` with `supersedes` field populated — forces explicit chain of custody for goal abandonment

- **Grounding in existing patterns**:
  - Uses `.cowork/` directory for config (`config.json`), guidelines (`AGENTS.md`), and history (`history/`) — VISION.md is a natural extension
  - `write_atomic_turn()` ensures grill reports are atomically written without corrupting room state
  - `read_room_state()` provides the corpus for metric computation
  - `check_similarity()` is the core primitive for all three metrics
  - `log_session()` persists grill results for cross-session trend analysis
  - `update_consensus()` / `get_consensus_summary()` track vision changes and drift decisions
  - `parse_structured_tags()` extracts invariant and topic tags from mixed markdown/XML content

=== OLLAMA ===
[status=success exit_code=0]
Thinking...
The user wants me to propose a technical design for a '.cowork/VISION.md' manifest and a 'cowork-grill-me' building block. Let me ground this in the existing codebase patterns from the corpus.

Let me analyze the existing patterns:
1. `.cowork/` directory structure with `config.json`, `AGENTS.md`, `consensus.jsonl`, `history/`
2. `coworker_lib.py` primitives: `read_corpus()`, `write_atomic_turn()`, `read_room_state()`, `check_similarity()`, `update_consensus()`, `get_consensus_summary()`, `log_session()`, `parse_structured_tags()`, `strip_thought_blocks()`
3. Room-based patterns from the brainstorm (meeting and iterate schemas)
4. The `numbered_text()` function that line-numbers files
5. The `read_reference()` function for referencing paths

I need to design:
1. The VISION.md manifest format
2. The 'cowork-grill-me' building block that computes Parity, Drift, Scope Creep
3. Dual representation: human-readable markdown + machine-readable state
4. Adversarial analysis: vision manipulation, consensus-led drift

Let me think about the technical design:

**VISION.md format**: Following the existing `.cowork` file patterns (AGENTS.md is markdown, config.json is JSON). I think a YAML-frontmatter markdown file would work well, but since the codebase uses JSON for config and markdown for AGENTS.md, I'll use a structured markdown format with tagged sections that can be parsed by `parse_structured_tags()` and also read by humans.

**cowork-grill-me building block**: Uses the meeting schema pattern with specialized agents. It reads VISION.md, project state (from room dirs), and computes metrics.

**Parity**: How well current implementation matches the original vision. Use `check_similarity()` between vision requirements and implementation artifacts.
**Drift**: Deviation from the plan. Track via consensus ledger changes and compare current trajectory to vision milestones.
**Scope Creep**: Features/decisions not authorized by the vision. Detect via consensus entries that reference no vision requirement.

**Adversarial stance**:
- Vision manipulation: If the vision file itself is modified to justify creep, the system needs to detect changes (hash tracking in state.json, similar to `config_hash` in log_session)
- Consensus-led drift: All agents agree to deviate from vision. Detection via `check_similarity()` between vision and consensus decisions dropping below threshold.

Let me write this up.
...done thinking.



- **VISION.md format** (`.cowork/VISION.md`): Structured markdown with tagged sections, parseable via `parse_structured_tags()` (`coworker_lib.py:518-522`) and human-readable directly. Each requirement gets a `<!-- req-<id> -->` anchor. Example:

```markdown
# Product Vision

<intent id='v1' priority='P0'>
Build a task management API with CRUD operations.
</intent>

<intent id='v2' priority='P1'>
Support user authentication via JWT.
</intent>

<constraint id='c1'>
No external payment processing dependencies.
</constraint>

<success_criteria>
- All P0 intents verified by passing integration tests.
- API response time < 200ms at 100 req/s.
</success_criteria>
```

- **State hash**: `state.json` in the room root tracks `vision_hash` (SHA-256 of VISION.md content, computed via `hashlib.sha256` — reuse pattern from `log_session()` line 155). Also track `vision_history` as array of previous hashes with timestamps (appended on each VISION.md write) to detect manipulation.

---

- **`cowork-grill-me` building block**: Uses the meeting schema (`coworker-meeting.py` pattern) with three roles: `grill-parity`, `grill-drift`, `grill-scope`. Room dir: `.cowork/rooms/<session_id>/grill/`. Turns: `001_grill-parity.md`, `002_grill-drift.md`, `003_grill-scope.md`, `004_grill-report.md`. Moderator agent reads all three and synthesizes final report.

**Data flow**:
1. **Phase 1 (Parallel)**: Each agent reads VISION.md via `read_reference('.cowork/VISION.md')` (`coworker_lib.py:476-479`) and room state via `read_room_state()` (`coworker_lib.py:569-579`). Writes its metric turn.
2. **Phase 2 (Moderator synthesis)**: Moderator reads all three turns via `read_room_state()`, aggregates metrics, writes `004_grill-report.md`.
3. **Output**: Human report (markdown) written as artifact via `log_session(artifacts={'grill-report.md': ...})` (`coworker_lib.py:183-188`). Machine-readable state written to `state.json` in the room.

**Parity metric** (`001_grill-parity.md`):
- Compute `check_similarity()` (`coworker_lib.py:525-530`) between each `<intent>` block and the corpus of spec/implementation files in the room.
- Score per intent: `parity_i = check_similarity(intent_text, implementation_text)`.
- Aggregate: **Parity = mean(parity_i)** for active intents (P0 and P1).
- Human representation: table `| Intent | Priority | Score | Status |`
- Machine representation: `{ "parity": { "v1": 0.92, "v2": 0.45 }, "aggregate": 0.685 }` in `state.json`.

**Drift metric** (`002_grill-drift.md`):
- Read `get_consensus_summary()` (`coworker_lib.py:263-297`) to get resolved decisions.
- For each decision, check if it references a vision intent ID (via `parse_structured_tags('xref')` in decision text). If no xref, it's unanchored drift.
- Compute: **Drift = (decisions_without_xref) / (total_decisions) * 100%**.
- Also track: **Trajectory Angle** = cosine similarity between vision milestone sequence and actual turn sequence (use `check_similarity` on milestone order vs. decision order).
- Human: `| Decision | Xref Intent | Drift Flag |`
- Machine: `{ "drift": 0.15, "unanchored_decisions": ["d204"], "trajectory_similarity": 0.72 }`

**Scope Creep metric** (`003_grill-scope.md`):
- Compare all files in `.cowork/rooms/<session_id>/` against the `<constraint>` blocks in VISION.md.
- A feature file is "creep" if it implements functionality that has no matching `<intent>` and violates a `<constraint>`.
- Use `check_similarity()` between file content and constraint text; if similarity > 0.90 for a constraint-match, but no intent-match, flag as creep.
- **Scope Creep = (creep_files) / (total_implementation_files) * 100%**.
- Also flag **intent-creep**: decisions that add new intents not in VISION.md (detected via `update_consensus()` entries with `decision` containing "vision:add:" but no matching VISION.md `id`).
- Human: `| File | Matched Constraint | Matched Intent | Creep? |`
- Machine: `{ "scope_creep": 0.08, "new_intents": ["v3"], "constraint_violations": [] }`

---

**Adversarial – Vision manipulation to justify creep**:
- **Attack**: Developer edits VISION.md to add a new `<intent>` that retroactively justifies existing code. The system sees parity increase even though intent is post-hoc.
- **Mitigation**: `vision_hash` in state.json is compared against the archived `vision_history[0]` (original hash from first log_session). The `grill-parity` agent reads **both** the current VISION.md and the original via `read_reference()` on the history archive (`get_recent_history()` with schema='vision-init'). If `current_hash != original_hash`, compute parity against **both** and report delta. A positive delta (>0.1) in parity that correlates with a new intent suggests manipulation. Flag in `state.json` as `"vision_manipulation_warning": true`.
- **Detection code logic**: `check_similarity(current_intent_set, original_intent_set)` (`coworker_lib.py:525`). If similarity < 0.95, trigger adversarial review turn.

**Adversarial – Consensus-led drift (all agents agree to deviate)**:
- **Attack**: All agents in a meeting agree on a decision that violates VISION.md constraints. No agent detects it because they all converge on the same path.
- **Mitigation**: The `grill-drift` agent is instructed to compute `check_similarity()` between the consensus decision text and the `<constraint>` blocks from VISION.md. If similarity > 0.85 for any constraint, the decision is marked as **consensus-drift** regardless of agent agreement level. Additionally, inject an **adversarial role** into the `grill-scope` agent instruction: "Assume the vision is being violated. Find at least one decision that conflicts with a constraint." This forces diversity of perspective — reuse the adversarial pattern from the security-council design (`coworker-meeting.py` role instructions).
- **Escalation**: If `grill-scope` finds consensus-drift and `grill-parity` confirms the drift reduces parity, the moderator writes a `CONFLICT` entry via `update_consensus()` with `confidence=0.1` and `supersedes=<decision_id>` (`coworker_lib.py:193-209`). This overrides the false-positive consensus entry.

**Adversarial – Stale vision reference (vision updated but agents read old version)**:
- **Attack**: Agent A reads VISION.md before B edits it. Agent A's parity computation uses stale intent set.
- **Mitigation**: Reuse atomic read pattern from `write_atomic_turn()` (`coworker_lib.py:550-566`): read VISION.md, write a snapshot copy to `state.vision_snapshot.md` at session start via `re`, then agents must read the snapshot, not live file. The snapshot filename is recorded in `state.json`. This is analogous to the room-based `read_room_state()` pattern — agents always operate on a frozen frame of the vision.

=== GEMINI ===
[status=success exit_code=0]
- **`VISION.md` Technical Design (Located in `.cowork/VISION.md`)**:
    *   **Structure**: A Markdown file for human readability, incorporating structured XML-like tags for machine parsing using `parse_structured_tags` (`coworker_lib.py:518`).
    *   **Core Elements**:
        *   `<original_intent>`: Detailed prose describing the problem, initial goals, and user value proposition.
        *   `<key_features>`: A markdown list of core functionalities, each extractable as a separate item.
        *   `<initial_scope>`: A markdown list differentiating "IN SCOPE" and "OUT OF SCOPE" items.
        *   `<success_metrics>`: Quantifiable objectives and target values (e.g., performance, adoption, specific outcomes).
        *   `<version>`: Semantic versioning for the vision document itself.
        *   `<last_updated>`: ISO 8601 timestamp of the last modification.
        *   `<checksum>`: SHA256 hash of the entire `VISION.md` content (excluding the `<checksum>` tag) to detect unauthorized alterations, similar to `hashlib.sha256` logic in `coworker_lib.py:155`.

- **`cowork-grill-me` Building Block Design**:
    *   **Functionality**: A Python script (e.g., `skills/coworker-grillme/scripts/grill_vision.py`) that reads `.cowork/VISION.md`, then compares it against the project's `recent_history` (`coworker_lib.py:212`) and `consensus_ledger` (`coworker_lib.py:263`) to compute metrics.
    *   **Execution**: Invoked similar to other `coworker-` scripts, likely within a `coworker-meeting.py` or `coworker-iterate.py` context, with `--paths .cowork/VISION.md` and potentially `--history-schema-filter` for relevant session types.
    *   **Prerequisites**: Requires `VISION.md` to be stable and properly formatted.

- **Metrics Calculation and Representation**:
    *   **Parity (Matching Original Goal)**:
        *   **Calculation**: Extracts `<key_features>` and `<initial_scope>` from `VISION.md`. Compares these against feature implementations and tasks documented in `recent_history` sessions and decisions in `consensus_ledger`. Uses `check_similarity` (`coworker_lib.py:525`) between extracted vision text blocks and summaries from relevant `transcript.md` files. High similarity indicates high parity.
        *   **Human Representation**: Percentage score (e.g., "Parity: 90%"), along with a bulleted list of features/scope items from `VISION.md` that have clear corresponding implementations/decisions.
        *   **Coworker Representation**: A floating-point `parity_score` (0.0-1.0) stored in the `state.json` of the `grill_vision.py` session, and potentially as a key-value pair artifact (`coworker_lib.py:183`).
    *   **Drift (Deviation from the Plan)**:
        *   **Calculation**: Compares the `<original_intent>` and `<success_metrics>` of `VISION.md` against the overall direction and outcomes observed in `recent_history` and `consensus_ledger`. It quantifies how many high-level decisions or implemented features steer away from the initial strategic direction. This requires semantic analysis beyond simple string matching to identify conceptual shifts.
        *   **Human Representation**: Categorical (e.g., "Low," "Moderate," "High Drift") with specific `consensus_ledger` entries or `session_id`s (`coworker_lib.py:202`, `coworker_lib.py:249`) identified as contributing factors.
        *   **Coworker Representation**: An enumerated `drift_level` (0-2) and a list of `drift_culprits` (session IDs or decision IDs) in `state.json` or as artifacts.
    *   **Scope Creep (Unplanned Feature Expansion)**:
        *   **Calculation**: Identifies tasks or features implemented/decided in `recent_history` or `consensus_ledger` that are not explicitly present in the `<initial_scope>` of `VISION.md`. This is a direct comparison of itemized lists.
        *   **Human Representation**: A count of "unscoped features" and a list of their names, referencing originating `session_id`s or `decision_id`s.
        *   **Coworker Representation**: An integer `scope_creep_count` and a `scope_creep_items` list (strings) in `state.json` or as artifacts.

- **Adversarial Stance - Vision Manipulation Detection**:
    *   **Mechanism**: The `grill_vision.py` script will compute the SHA256 checksum of the `VISION.md` (excluding its own `<checksum>` tag) and compare it against the `<checksum>` value within the `VISION.md` file itself.
    *   **Detection**: A mismatch indicates the `VISION.md` has been altered without a transparent version bump or acknowledgement. This flags a `VISION_FILE_TAMPERED` event.
    *   **Response**: This event should trigger an `update_consensus` entry (`coworker_lib.py:193`) with low `confidence` and a specific `decision_id` indicating the tampering, and result in a critical alert in the human-readable report. The script could also use `os.path.exists` checks on referenced file paths within the vision to ensure integrity.

- **Adversarial Stance - Consensus-Led Drift Handling**:
    *   **Detection**: `grill_vision.py` compares `consensus_ledger` entries (`coworker_lib.py:263`) directly against the `<original_intent>` and `<initial_scope>` of `VISION.md`. If a high-confidence consensus decision (e.g., `confidence > 0.8`) significantly contradicts or expands upon the vision, it's flagged as "Consensus-Led Drift." `check_similarity` between the decision text and vision blocks could be used.
    *   **Response**: The human-readable report explicitly lists these `consensus_ledger` entries as drift points. To counteract, `VISION.md` must be explicitly updated to reflect the new consensus via a new `<approved_deviations>` section or a new version number (`<version>`). If not updated, the drift remains a persistent warning. This forces agents to explicitly acknowledge and document changes to the core vision, preventing "silent" collective deviations. The `get_consensus_summary` function can help collect the current consensus for this comparison.