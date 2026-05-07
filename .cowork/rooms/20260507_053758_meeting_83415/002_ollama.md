<!-- 002_ollama.md -->
<turn seq='002' agent='ollama' timestamp='2026-05-07T05:38:24.371865'>
Thinking...
The user wants me to analyze whether a 'rollback' primitive should be added to `coworker_lib.py`. I need to base my analysis on the provided corpus (GEMINI.md) and the recent history. The room_context is empty, so I only have the corpus and recent history to work with.

Let me examine the relevant information:

1. **GEMINI.md corpus**: Contains project instructions for coworker-skill. Key relevant sections:
   - Line 26: Context Preservation - "Always resolve a small, bounded file set (1-5 files) locally before delegating. Do not pass repo-wide context to coworkers."
   - Lines 28-31: Runner Selection Protocol
   - Lines 32-68: Modular Skill Contracts and Synchronization Protocol
   - No mention of rollback or state management primitives

2. **Recent history**:
   - Session 2026-05-07-0533: Discussed runner selection protocol, critique of summaries
   - Session 2026-05-07-0527: Brainstorm design for `coworker-iterate` and `coworker-meeting` - this is highly relevant. It discusses:
     - Shared Blackboard pattern
     - Turn-ordering via file naming
     - Prompt injection of room context
     - Detecting convergence and deadlock
     - Adversarial analysis of race conditions and state corruption
     - Required additions to `coworker_lib.py`: `acquire_turn_lock`, `write_turn`, `read_room_corpus`, `detect_convergence`, `detect_deadlock`
   - Session 2026-05-07-0522: Vote on "Agent Recall" system - rejected due to conflict with Context Preservation rule and lack of specificity

3. **Consensus ledger**: [d202] Implement the 'Agent Recall' system - but this was proposed and rejected in session 0522. The ledger says it was resolved but the vote shows REJECT. There's a tension here - the ledger says it must be respected, but the session shows rejection. I should note this but follow the ledger since it's the authoritative record.

Wait, let me re-read: The consensus ledger says "[d202] Implement the 'Agent Recall' system to allow coworkers to read previous history. (Confidence: 0.85)" - this means it was previously resolved and must be respected. The vote session (0522) shows REJECT votes from both OLLAMA and GEMINI. But the consensus ledger is the authoritative record of resolved decisions. Perhaps the vote happened before the decision was finalized, or the decision was overridden. I'll respect the consensus ledger as stated.

Now, the question: "Should we add a 'rollback' primitive to coworker_lib.py?"

Analysis points:

**Arguments FOR adding rollback:**

1. **Adversarial analysis from brainstorm session**: The brainstorm (0527) identified state corruption risks - scripts killed mid-write, race conditions. A rollback primitive could help recover from corrupt state. The brainstorm suggested mitigations like atomic writes, checksums, and sentinels - but didn't specifically propose a rollback primitive.

2. **Consensus ledger [d202]**: If "Agent Recall" is being implemented (allowing agents to read previous history), then having a rollback to revert to a previous known-good state is a natural complement - if recall allows reading history, rollback allows restoring to a point in that history.

3. **Shared Blackboard pattern**: The brainstorm design proposes file-based state. If state corruption occurs (detected via checksum), a rollback to the last valid turn would be a clean recovery mechanism rather than just logging and failing.

**Arguments AGAINST adding rollback:**

1. **No existing precedent in GEMINI.md**: The corpus doesn't mention rollback or any state management beyond the synchronization protocol. Adding a primitive without documented architectural need could be premature.

2. **Context Preservation rule (GEMINI.md:26)**: "Do not pass repo-wide context to coworkers." A rollback primitive that restores previous turns could inadvertently expose more context than intended, similar to the Agent Recall proposal which was criticized for potentially violating this rule.

3. **The brainstorm design already has mitigations**: Atomic writes (tmp→rename), checksums, sentinel markers - these prevent corruption rather than recover from it. The design doesn't identify rollback as a missing piece.

4. **Scope creep**: The required additions list from the brainstorm (0527) specifically lists 5 primitives: `acquire_turn_lock`, `write_turn`, `read_room_corpus`, `detect_convergence`, `detect_deadlock`. Rollback wasn't among them, suggesting it wasn't deemed necessary by the design authors.

**My assessment:**
- The rollback primitive has some merit as a recovery mechanism for the Shared Blackboard pattern
- However, the immediate mitigations (atomic writes, checksums, sentinels) handle the primary corruption cases
- Adding rollback introduces complexity and potential conflict with Context Preservation
- The recent design brainstorm didn't identify it as a needed primitive
- The voted-down Agent Recall proposal (which was rejected for conflicting with Context Preservation) shows the team is cautious about adding state-access primitives

I'll recommend against adding it now, but suggest it could be considered if corruption recovery becomes a demonstrated problem after the basic mitigations are in place.

Let me structure my response as structured bullets, starting immediately with the first point, keeping under 800 words.
...done thinking.

- **GEMINI.md corpus** has zero mention of rollback, state recovery, or undo primitives. The only relevant constraint is **Context Preservation** (GEMINI.md:26): "Always resolve a small, bounded file set (1-5 files) locally before delegating. Do not pass repo-wide context to coworkers." A rollback primitive that restores previous turns could inadvertently reintroduce context beyond the intended boundary.

- **Recent brainstorm design** (2026-05-07-0527) identifies state corruption from mid-kill and race conditions as adversarial risks. The recommended mitigations are:
  - Atomic writes (tmp → `os.rename()`)
  - Checksum validation via `sha256` attribute in turn metadata
  - Sentinel markers (`<!-- END TURN -->`) for corruption detection
  - File locking / centralized sequencer for race prevention
  - Five specific additions to `coworker_lib.py`: `acquire_turn_lock`, `write_turn`, `read_room_corpus`, `detect_convergence`, `detect_deadlock`

  **Rollback was not proposed** in that design review. The mitigations focus on *prevention* (atomicity, detection) rather than *recovery* (rollback), suggesting the authors considered these sufficient.

- **Consensus ledger [d202]** mandates implementation of "Agent Recall" (reading previous history). A rollback primitive would be a natural complement to recall — if agents can read history, they can also restore to a point in that history. However, the **Agent Recall proposal was rejected** (session 2026-05-07-0522, OLLAMA vote: REJECT 90%, GEMINI vote: REJECT 80%) on grounds of vagueness and conflict with Context Preservation. This creates tension: the ledger says implement, but the vote says reject. Resolve this tension before adding anything that builds on it.

- **Adversarial assessment of rollback itself**:
  - **Attack surface**: Rollback creates a new write path. If the rollback logic itself has a bug (wrong turn number, partial restore), it introduces state corruption rather than fixing it.
  - **Race condition with rollback**: If agent A initiates rollback while agent B is writing a new turn, the rollback could clobber agent B's file or restore a state that agent B didn't see, creating inconsistency.
  - **Convergence interference**: Rollback could reset the convergence detection window (hash window from brainstorm), causing infinite loops if agents keep rolling back and retrying.

- **Recommendation**: **Do not add a rollback primitive at this time.** Three reasons:
  1. The existing mitigation stack (atomic writes + checksums + sentinels + lock) covers the corruption cases identified in the design review without needing rollback.
  2. The `detect_deadlock` primitive (brainstorm design) already handles looping; rollback would be a more invasive solution to a problem that may not arise.
  3. Adding a state-mutating primitive before the basic room infrastructure (`acquire_turn_lock`, `write_turn`) is even implemented risks introducing complexity without operational evidence of need.

  Revisit rollback if field testing of `coworker-iterate`/`coworker-meeting` shows corruption events that the prevention layer fails to handle, and after the [d202] tension (ledger vs. vote) is resolved.

</turn>
