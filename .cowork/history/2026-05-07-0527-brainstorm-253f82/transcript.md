# Session: 2026-05-07-0527-brainstorm-253f82

- Date: 2026-05-07-0527
- Schema: brainstorm

---

=== GOOSE ===
[status=success exit_code=0]
- **Design Overview**
  - `coworker-iterate`: Single-agent multi-turn refinement. Primary agent and one coworker pass a draft back and forth via `.cowork/room/<session_id>/`.
  - `coworker-meeting`: Multi-agent dialogue. Multiple coworkers write turn-ordered files into the same room directory.
  - Both use a **Shared Blackboard** pattern: all state lives in files; no in-memory shared state between processes.

- **1. Turn-Ordering via File Naming**
  - Use zero-padded sequence prefixes: `001_agent_a.md`, `002_agent_b.md`, `003_agent_a.md`.
  - Enforce strict monotonicity: each writer must read the directory, find `max(seq)`, and write `max(seq)+1`.
  - Reserve `000_system.md` for the initial prompt / problem statement.
  - File format:
    ```markdown
    <!-- 001_agent_a.md -->
    <turn seq="001" agent="agent_a" timestamp="...">
    Content here...
    </turn>
    ```

- **2. Prompt Injection of Room Context**
  - Reuse existing lib primitives from `coworker_lib.py`:
    - `read_corpus()` (line 459): Collect all `.md` files in the room directory into a single XML-structured corpus.
    - `get_recent_history()` (line 212): Can be extended with a `room_id` parameter to read only that room's history.
    - `get_consensus_summary()` (line 263): Inject prior decisions relevant to the room topic.
  - Build room context string:
    ```python
    room_files = sorted(pathlib.Path(room_dir).glob("*.md"))
    context = read_corpus([str(f) for f in room_files])
    prompt = f"{system_prompt}\n\n<room_context>\n{context}\n</room_context>\n\nYour turn."
    ```
  - This leverages existing XML-wrapping and line-numbering conventions already in the codebase.

- **3. Detecting Convergence and Deadlock**
  - **Convergence**: Compare SHA-256 of the last N turns. If `hash(turn_K) == hash(turn_K-2)` (or semantic similarity via `check_similarity()`, line 525), signal convergence.
  - **Deadlock/Looping**: Maintain a `seen_hashes` set. If a hash repeats after a non-consecutive turn, detect a cycle. If the cycle persists for >2 iterations, raise deadlock.
  - Timeout: Use `run_with_preview()` (line 550) with a per-turn timeout; if total wall-clock exceeds a budget, force termination.

- **Adversarial Analysis: Race Conditions**
  - **Scenario**: Two providers finish nearly simultaneously and both read `max(seq)=005`, then both write `006_*.md`.
  - **Failure mode**: Lost turn, conflicting writes, or interleaved file content.
  - **Mitigation**:
    - Atomic writes: write to `006_agent_a.md.tmp`, then `os.rename()` to final name (atomic on POSIX).
    - File locking: use `fcntl.flock()` (Unix) or `msvcrt.locking()` (Windows) on a `.lock` file before reading the directory.
    - However, `coworker_lib.py` currently has **no file locking primitives** — this is a gap.
    - Fallback: primary agent acts as sequencer. Only the primary agent assigns turn numbers; coworkers must request a turn slot via a `NEXT_TURN` sentinel file. This serializes the race but creates a bottleneck.

- **Adversarial Analysis: State Corruption on Kill**
  - **Scenario**: Script is killed mid-write (after `open()`, before `close()`). File is truncated or half-written.
  - **Failure mode**: Next reader parses malformed XML, crashes, or propagates garbage.
  - **Mitigation**:
    - Atomic rename strategy (write to `.tmp`, then rename) ensures readers never see half-files.
    - Add a `checksum` attribute in the turn metadata:
      ```markdown
      <turn seq="001" agent="a" sha256="abc123...">
      ```
    - Reader validates SHA-256 of body against attribute; if mismatch, treat as corrupted and skip / request rewrite.
    - `coworker_lib.py` currently has `hashlib` imported (line 5) but no checksum validation wrapper — needs addition.

- **Required Additions to `coworker_lib.py`**
  - `acquire_turn_lock(room_dir: pathlib.Path) -> contextmanager`: File-based locking.
  - `write_turn(room_dir, agent, content) -> str`: Atomic write with embedded checksum.
  - `read_room_corpus(room_dir) -> str`: Sorted, validated turn collection.
  - `detect_convergence(room_dir, window=3) -> bool`: Hash/s similarity comparison.
  - `detect_deadlock(room_dir, max_cycles=2) -> bool`: Cycle detection in turn hashes.

- **Synthesis**
  - The Shared Blackboard pattern is viable but **not safe as currently implemented** in `coworker_lib.py` because it lacks file locking and atomic write guarantees.
  - The adversarial stance reveals that without a centralized sequencer or OS-level locks, simultaneous multi-agent writes will corrupt state.
  - Recommendation: implement atomic writes + checksum validation immediately; add optional file locking or designate the primary agent as the sole turn allocator.

=== OLLAMA ===
[status=success exit_code=0]
Thinking...
The user wants me to propose a technical design for two new coworker skills: 'coworker-iterate' (multi-turn feedback) and 'coworker-meeting' (multi-agent dialogue). They want me to focus on a 'Shared Blackboard' pattern using files in `.cowork/room/`. I need to address:

1. Turn-ordering via file naming
2. Prompt injection of 'room context' using current lib primitives
3. Detecting convergence or deadlock
4. Adversarial stance: race conditions, state corruption

I need to base my answer on the provided corpus (the two Python files). I should quote file paths and line numbers when relevant.

Let me analyze the corpus:

- `coworker_lib.py` provides primitives like `log_session`, `get_recent_history`, `get_consensus_summary`, `run_with_preview`, `parse_structured_tags`, etc.
- `coworker-vote.py` shows the pattern of running multiple providers in parallel, collecting results, and aggregating.
- The code uses `get_recent_history()` (line 212-260) to read previous sessions from `.cowork/history/`
- The code uses `get_consensus_summary()` (line 263-297) to read from `.cowork/consensus.jsonl`
- The code uses `ensure_cowork_init()` (line 103) to set up `.cowork/` directory

I need to propose a design using a `Shared Blackboard` pattern with `.cowork/room/` directory.

Key constraints from existing code:
- `get_recent_history()` reads transcripts from `.cowork/history/` sorted by directory name (line 2220-2224), with a limit parameter
- `run_with_preview()` handles concurrent execution
- `format_result_section()` formats results
- `parse_structured_tags()` extracts XML-style tags

Let me think about the design:

**Shared Blackboard Pattern:**
- Uses `.cowork/room/<session>/` as the persistent file directory
- Each turn is a numbered file: `001_agent_a.md`, `002_agent_b.md`, etc.
- A `state.json` tracks metadata

**Turn-ordering via file naming:**
- Use zero-padded sequence numbers (001, 002, ...) for deterministic ordering
- Agent writes to file, then next agent reads the directory and sees the latest state
- Can use file system timestamps as a fallback but naming is primary

**Prompt injection of 'room context':**
- Use `get_recent_history()` style loading - read all files in the room directory
- Wrap in XML tags like `<room_context>`
- Use `read_corpus()` or similar to load and number lines

**Detecting convergence:**
- Convergence: if N consecutive turns from all agents produce no changes to a "proposal" or if all agents vote "done"
- Deadlock: if turns are cycling without progress (same content repeated) - use `check_similarity()` from line 525-530

**Race conditions:**
- Two providers finishing simultaneously could write to the same turn number
- Solution: use atomic writes (write to temp file, then rename), use per-turn lock files
- Or use a "turn token" - a file that agents must acquire before writing

**State corruption:**
- Script killed mid-write leaves partial file
- Solution: write to temp file in same directory, then os.rename() (atomic on POSIX)
- Also use checksums in state.json for integrity verification

Let me structure my response as structured bullets as requested.
...done thinking.

- **Turn-ordering via file naming**:
  - Files named `{seq:03d}_{agent}.md` (e.g., `001_opencode.md`) in `.cowork/room/<session>/`
  - Sequence is global counter; agent writes next file after reading all existing files sorted by name (lexicographic sort → deterministic order, see `sorted()` at `coworker_lib.py:2220-2224`)
  - `state.json` at room root records current turn number and agent order to bootstrap sequencing
  - File creation is the turn-passing signal – the next agent reads newest file to know it's their turn

- **Prompt injection of room context using current lib primitives**:
  - Reuse `read_corpus()` (`coworker_lib.py:459-473`) with paths pointing to all `.md` files in `.cowork/room/<session>/` → produces `<file path=...>` blocks
  - Wrap in `<room_context>` tag similar to `get_recent_history()` (`coworker_lib.py:212-260`) format
  - Append to prompt: `f"{guidelines}{memory}<room_context>\n{read_corpus(room_files)}\n</room_context>\n{task}"`
  - Use `get_coworker_guidelines()` (line 300-317) and `get_consensus_summary()` (line 263-297) for ledger/guidelines injection – no new infra needed

- **Detecting convergence or deadlock**:
  - **Convergence**: after each new turn file is written, compare its content to the previous turn using `check_similarity()` (`coworker_lib.py:525-530`). If similarity > 0.95 for all agents in a round → convergence → write `CONVERGED` to `state.json` and stop
  - **Deadlock**: track a moving window of last N turn content hashes (`hashlib.sha256` at line 155). If the same hash repeats ≥ 3 times (cycling), increment a deadlock counter. If counter exceeds threshold (e.g., 5), write `DEADLOCK` to `state.json` and log via `update_consensus()` (line 193-209) with a `supersedes` note
  - Both checks happen in the orchestrator (wrapper script), not inside the agent

- **Adversarial – race conditions with near-simultaneous writes**:
  - **Problem**: two providers finish at same time → both read the same last turn file, both generate the same next sequence number (e.g., both write `003_*.md`) → one file silently overwrites the other → lost turn
  - **Mitigation**: use **atomic rename** – write to a temp file `<seq>_<agent>_<pid>.tmp` then `os.rename(tmp, final)` (POSIX atomic). Rename fails if target exists → agent must re-read and retry with new sequence number
  - **Fallback**: include process PID in temp filename to avoid collisions even if rename fails
  - **Turn reservation**: before writing, create a `.lock` file per turn number (e.g., `003.lock`). Use `os.mkdir()` for exclusive create (atomic directory creation). If `mkdir` fails, another agent already reserved that turn → re-read and retry

- **Adversarial – state corruption from mid-kill**:
  - **Problem**: script killed after `open()` but before `write()` → partial or zero-length file in room directory → `read_corpus()` captures truncated content → agents see garbage
  - **Mitigation 1**: always write to temp file in same directory, then `os.rename()` (atomic). A kill before rename leaves only the temp file, which can be ignored (filter out `*.tmp` in `read_corpus()`)
  - **Mitigation 2**: include a trailing `<!-- END TURN -->` sentinel in every turn file. On read, verify sentinel exists. If missing, treat file as corrupt → skip it and log warning via `log_session()` (line 142-190)
  - **Mitigation 3**: write a checksum file (`<seq>.sha256`) alongside each turn file. Validate on read using `hashlib.sha256` (pattern at line 155). Mismatch → discard and escalate via `update_consensus()`

=== GEMINI ===
[status=success exit_code=0]
*   **Technical Design for `coworker-iterate` and `coworker-meeting`**

    *   **Core Pattern: Shared Blackboard (`.cowork/history/{session_id}/room/`)**
        *   For each session of `coworker-iterate` or `coworker-meeting`, a unique subdirectory will be created under `.cowork/history/{session_id}/room/`. This directory will serve as the "shared blackboard."
        *   Agents will read the entire contents of this `room/` directory to understand the current state of the discussion or iteration.
        *   Agents will contribute their responses by writing new files into this `room/` directory.

    *   **1. Turn-ordering via File Naming**
        *   **File Naming Convention:** `[turn_number]_[agent_name]_[timestamp].[md|json|txt]`
            *   `turn_number`: A zero-padded integer (e.g., `001`, `002`, `010`) to establish a chronological order of contributions.
            *   `agent_name`: A short identifier for the agent (e.g., `gemini`, `ollama`, `user`).
            *   `timestamp`: (Optional, `YYYYMMDDHHMMSS` format) for fine-grained sorting in case of simultaneous writes or debugging.
            *   `extension`: `.md` for human-readable narrative, `.json` for structured data, `.txt` for raw output.
        *   **Orchestrator Role:** A central `coworker-orchestrator.py` script (or the `coworker-iterate`/`coworker-meeting` script itself) will manage turn numbers. Before an agent's turn, the orchestrator will determine the highest existing `turn_number` in the `room/` and assign the next sequential number.
        *   **Adversarial Stance - Race Conditions:**
            *   To prevent race conditions where multiple agents attempt to claim the same `turn_number` or write simultaneously:
                *   The orchestrator will acquire a lock file (`.cowork/history/{session_id}/room/.lock`) when determining the next `turn_number` and releasing it only after the agent's file has been atomically written and validated.
                *   The `[agent_name]_[timestamp]` suffix ensures unique filenames even if multiple agents happen to be assigned the same `turn_number` due to a race or if strict sequential turn-taking is not enforced by the orchestrator. The orchestrator can then resolve conflicts by timestamp or flag them for user review.

    *   **2. Prompt Injection of the 'Room Context'**
        *   **Leveraging `coworker_lib.py`:** The `read_corpus` function (skills/coworker-main/scripts/coworker_lib.py:459) is suitable for this.
        *   **Mechanism:**
            1.  The orchestrator identifies all relevant files within the `room/` directory.
            2.  It calls `read_corpus(list_of_room_files)` to generate a formatted string containing the contents of these files, wrapped in `<file path='...' >...</file>` XML tags.
            3.  This `room_context` string is then combined with existing context (e.g., `get_coworker_guidelines()`, `get_consensus_summary()`, `get_recent_history()`) and the agent's specific task instructions to form the complete prompt.
            4.  This comprehensive prompt is then passed to the target coworker agent (e.g., via `ask-gemini.py`).
        *   **Token Management:** The orchestrator can implement logic to filter which files from `room/` are included in the prompt (e.g., only the last `N` turns, or files categorized as "key decisions") to manage token limits effectively.

    *   **3. Detecting Convergence or Deadlock**
        *   **Convergence:**
            *   **Semantic Similarity:** The orchestrator will use `coworker_lib.check_similarity` (skills/coworker-main/scripts/coworker_lib.py:525) to compare the semantic content of new agent outputs with previous turns. High similarity over consecutive turns (e.g., >0.95 for 2-3 turns) could indicate convergence.
            *   **Explicit Tags:** Agents will be instructed to include specific XML tags (e.g., `<converged>`, `<resolution>`) in their output when they believe the task is complete. The orchestrator monitors for these tags.
            *   **User Confirmation:** The orchestrator can prompt the user for confirmation if convergence is suspected.
        *   **Deadlock/Looping:**
            *   **Repetitive Output:** Similar to convergence, if an agent repeatedly produces nearly identical or oscillating output over several turns (e.g., A says X, B says Y, A says X again), it signals a loop. The orchestrator can track hashes of turn content to detect such patterns.
            *   **Turn Limits:** A hard maximum number of turns for the session. If this limit is reached without convergence, the session is declared deadlocked.

    *   **Adversarial Stance - State Corruption**
        *   **Problem:** If a script is terminated mid-write, a file in `room/` could be incomplete or malformed, leading to corrupted state for subsequent agents.
        *   **Solution: Atomic Writes and Validation:**
            *   **Atomic Write:** Agents will initially write their output to a temporary file (e.g., `005_gemini_temp.md`) within the `room/` directory. Upon successful completion of the write, the temporary file will be atomically renamed to its final, ordered name (e.g., `005_gemini.md`). This ensures that other processes only ever see complete files.
            *   **Orchestrator Validation:** After an agent's turn, the orchestrator will explicitly read and validate the newly committed file. If the file is malformed (e.g., truncated, missing required XML tags), the orchestrator will:
                *   Log the error.
                *   Optionally remove the corrupt file.
                *   Potentially retry the agent's turn with a specific instruction to correct its output.
                *   Flag the issue for user intervention.
            *   **Robust Reading:** The `read_corpus` function is already somewhat robust (skills/coworker-main/scripts/coworker_lib.py:463-473), but further enhancements could include explicit content validation (e.g., checking for balanced XML tags) to prevent malformed inputs from propagating errors.