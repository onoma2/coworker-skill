# Bandai Ideas — Patterns from Reference Projects

59 patterns extracted from `ref/` for building bandai-tool: an agentic
development framework covering brainstorming through iteration.

> **ref/ structure:** Repos are working-tree only (no `.git/`). To restore
> git history or re-clone, run `ref/pull.sh <path>` (see `ref/manifest.json`).

---

## Section Guide

| Section | Name | Patterns | Focus |
|---------|------|----------|-------|
| **A** | Agent Identity & Configuration | A1–A6 | Profiles, skills, worktrees, adapters, progressive loading |
| **B** | Execution Environment & Safety | B1–B8 | tmux, process mgmt, output, paths, stdout, container isolation |
| **C** | Project State & Workflow | C1–C12 | Markdown state, phases, artifacts, planning, diffs, kanban |
| **D** | Multi-Agent Orchestration & Decision-Making | D1–D11 | Supervisor, drafting, critique, voting, ADRs, autopilot |
| **E** | Quality Gates & Human Oversight | E1–E6 | Preflight, gates, HITL, threat models, security scanning |
| **F** | Observability & Control | F1–F15 | Plugins, control planes, themes, memory, RAG, cross-harness |

---

### Implementation Status Scale (5-Level)

| Level | Badge | Meaning |
|-------|-------|---------|
| 1 | ❌ Not Started | No implementation exists. |
| 2 | 📝 Spike / Draft | Explored in design docs or rough prototype; not integrated. |
| 3 | 🔧 MVP / Basic | Core pieces exist but gaps remain against the full pattern. |
| 4 | ✅ Working / In Use | Pattern is functional and actively used in flows. |
| 5 | 🏆 Mature / Refined | Fully implemented with tests, edge cases handled, no significant gaps. |

# A. Agent Identity & Configuration

---

## A1. Agent Profiles as Markdown + YAML Frontmatter

> **Rank:** Effort: Low | Impact: High | Order: 2 | Status: 🏆 Mature / Refined

Define agent identity, capabilities, tool restrictions, and MCP server config
in a single `.md` file. The markdown body is the system prompt.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/orchestration/cli-agent-orchestrator/src/cli_agent_orchestrator/agent_store/code_supervisor.md` | 1–7 | Frontmatter: `name`, `description`, `role`, `mcpServers` |
| `ref/orchestration/cli-agent-orchestrator/src/cli_agent_orchestrator/agent_store/code_supervisor.md` | 9–55 | System prompt as markdown body |
| `ref/orchestration/cli-agent-orchestrator/src/cli_agent_orchestrator/agent_store/developer.md` | 1–17 | Developer profile with `allowedTools` whitelist |
| `ref/orchestration/cli-agent-orchestrator/docs/agent-profile.md` | 1–103 | Full profile format reference |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/SKILL.md` | 1–3 | Skill entry point uses same frontmatter pattern |

**Key insight:** One file = one agent. Frontmatter is machine-parseable;
body is human-readable prompt. No separate config files.

---


---

## A2. Supervisor-Worker Orchestration with Review Loops

> **Rank:** Effort: Medium | Impact: High | Order: 5 | Status: 🔧 MVP / Basic

A supervisor agent **never writes code**. It delegates to specialized workers
and iterates until the reviewer approves.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/orchestration/cli-agent-orchestrator/src/cli_agent_orchestrator/agent_store/code_supervisor.md` | 31 | `NEVER write code directly yourself` |
| `ref/orchestration/cli-agent-orchestrator/src/cli_agent_orchestrator/agent_store/code_supervisor.md` | 32–33 | `ALWAYS assign coding work` / `ALWAYS assign code reviews` |
| `ref/orchestration/cli-agent-orchestrator/src/cli_agent_orchestrator/agent_store/code_supervisor.md` | 40–49 | Review cycle: Developer → Reviewer → feedback → iterate until approved |
| `ref/orchestration/cli-agent-orchestrator/src/cli_agent_orchestrator/skills/cao-supervisor-protocols/SKILL.md` | 16–18 | Three primitives: `assign`, `handoff`, `send_message` |
| `ref/orchestration/cli-agent-orchestrator/src/cli_agent_orchestrator/skills/cao-supervisor-protocols/SKILL.md` | 24–31 | When to use `assign` (async) vs `handoff` (sync) |
| `ref/orchestration/cli-agent-orchestrator/src/cli_agent_orchestrator/skills/cao-worker-protocols/SKILL.md` | 1–55 | Worker-side callback rules for assigned vs handed-off tasks |

**Key insight:** The review loop is mandatory, not optional. Every piece of
code must pass through the reviewer before completion.

---


---

## A3. Skills as Lazy-Loaded Knowledge Blocks

> **Rank:** Effort: Medium | Impact: High | Order: 6 | Status: 🔧 MVP / Basic

Skills are `SKILL.md` files. Agents see only name + description at launch;
full content loads on demand. Deterministic operations use bash scripts,
not LLM calls.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/orchestration/cli-agent-orchestrator/docs/skills.md` | 1–10 | Skills = reusable instructional content, loaded lazily |
| `ref/orchestration/cli-agent-orchestrator/docs/skills.md` | 14–22 | File structure: folder + `SKILL.md` with `name`/`description` frontmatter |
| `ref/orchestration/cli-agent-orchestrator/docs/skills.md` | 76–95 | How agents discover skills: catalog appended to prompt, `load_skill` MCP tool |
| `ref/orchestration/cli-agent-orchestrator/src/cli_agent_orchestrator/skills/cao-supervisor-protocols/SKILL.md` | 1–55 | Supervisor protocols as a skill |
| `ref/orchestration/cli-agent-orchestrator/src/cli_agent_orchestrator/skills/cao-worker-protocols/SKILL.md` | 1–55 | Worker protocols as a skill |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/SKILL.md` | 1–81 | CCPM skill entry point with phase routing |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/scripts/` | — | 14 bash scripts for deterministic ops (status, standup, search, etc.) |

**Key insight:** Separate *what agents know* (skills) from *who agents are*
(profiles). Bash scripts handle read-only tracking instantly with zero
token cost.


---

## A4. Adapter Pattern for Multi-Provider Support

> **Rank:** Effort: Medium | Impact: Medium | Order: 16

Each AI CLI provider needs: install detection, launch command, prompt
injection method, and permission flags. Adapters load as file override →
registry → generic PATH fallback.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/isolation/git-worktree/git-worktree-runner/lib/adapters.sh` | 6–7 | `_EDITOR_REGISTRY` — declarative editor adapters |
| `ref/isolation/git-worktree/git-worktree-runner/lib/adapters.sh` | 19–20 | Loading order: file override → registry → generic fallback |
| `ref/isolation/git-worktree/git-worktree-runner/lib/adapters.sh` | 36–46 | `_AI_REGISTRY` — declarative AI tool adapters |
| `ref/isolation/git-worktree/git-worktree-runner/lib/adapters.sh` | 74, 108 | Registry lookup functions for editor and AI adapters |
| `ref/isolation/git-worktree/git-worktree-runner/adapters/ai/claude.sh` | 41–42 | Custom adapter: `ai_start()` with subshell directory change |
| `ref/isolation/git-worktree/git-worktree-runner/.github/instructions/ai.instructions.md` | 1–33 | Adapter contract: `ai_can_start()`, `ai_start()`, quoting rules |
| `ref/isolation/git-worktree/dmux/AGENTS.md` | 76–83 | Agent registry: `AGENT_IDS`, `AGENT_REGISTRY` with metadata |
| `ref/isolation/git-worktree/workmux/README.md` | 302–315 | Built-in agents with auto-detection and prompt injection |

**Key insight:** Registry entries cover 90% of adapters (just a name +
command). Custom files only for tools needing special logic. This keeps
the adapter surface minimal.


---

# B. Execution Environment & Safety

---

## B1. tmux Session/Window per Agent with Status Tracking

> **Rank:** Effort: Medium | Impact: High | Order: 3 | Status: ✅ Working / In Use

Each agent runs in an isolated tmux session or window. Status is visible
in window names: 🤖 working, 💬 waiting, ✅ done.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/orchestration/cli-agent-orchestrator/CODEBASE.md` | 77 | `tmux.py — Tmux operations (sets CAO_TERMINAL_ID)` |
| `ref/orchestration/cli-agent-orchestrator/CODEBASE.md` | 112 | `tmux_client.create_session(terminal_id) # Sets CAO_TERMINAL_ID` |
| `ref/orchestration/cli-agent-orchestrator/docs/tmux.md` | 1–25 | tmux session management: attach, detach, switch windows |
| `ref/isolation/git-worktree/dmux/AGENTS.md` | 19–20 | `One worktree per work pane` / `Agent launch + prompt bootstrap` |
| `ref/isolation/git-worktree/workmux/README.md` | 420–423 | `status_icons: working: '🤖' / waiting: '💬' / done: '✅'` |
| `ref/isolation/git-worktree/workmux/README.md` | 75 | `Create git worktrees with matching tmux windows in a single command` |
| `ref/isolation/git-worktree/dmux/AGENTS.md` | 49–53 | macOS native helper for focus tracking and notifications |

**Key insight:** tmux provides real PTY access. Humans can `tmux attach`
to any agent to steer mid-task. Status icons in window names give
at-a-glance visibility across all agents.

---


---

## B2. File Mutation Queue — Serialize Concurrent Edits

> **Rank:** Effort: Medium | Impact: Medium | Order: 13

When multiple agents or tool calls target the same file, serialize operations
per-file. Different files still run in parallel.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/tools/file-mutation-queue.ts` | 1–39 | Full implementation: `withFileMutationQueue()` |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/tools/file-mutation-queue.ts` | 6–10 | `getMutationQueueKey()` — resolves symlinks via `realpathSync.native()` |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/tools/file-mutation-queue.ts` | 17–33 | Promise chaining: `currentQueue.then(() => nextQueue)` |

**Key insight:** `./foo.ts` and `../project/foo.ts` map to the same queue
key after realpath resolution. Two edits to the same file can never run
concurrently, but edits to different files are fully parallel.

---


---

## B3. Bash Execution — Process Tree Killing + Timeout + Abort

> **Rank:** Effort: Low | Impact: High | Order: 4 | Status: 🔧 MVP / Basic

Kill entire process groups, not just the shell. Escalate SIGTERM → SIGKILL.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/tools/bash.ts` | 13–15 | Imports: `killProcessTree`, `trackDetachedChildPid`, `untrackDetachedChildPid` |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/tools/bash.ts` | 80 | `trackDetachedChildPid(child.pid)` on spawn |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/tools/bash.ts` | 87 | `killProcessTree(child.pid)` on timeout |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/tools/bash.ts` | 95 | `killProcessTree(child.pid)` on abort signal |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/exec.ts` | 52–61 | SIGTERM → wait 5s → SIGKILL escalation |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/exec.ts` | 68–77 | Abort signal + timeout handlers |

**Key insight:** `killProcessTree` kills the entire process group, catching
backgrounded children that `proc.kill()` would miss. The SIGTERM → SIGKILL
escalation prevents zombie processes.

---


---

## B4. Output Truncation — Dual Limits (Lines + Bytes)

> **Rank:** Effort: Low | Impact: Medium | Order: 12

Two independent limits, whichever is hit first. Two strategies: head (file
reads) and tail (bash output).

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/tools/truncate.ts` | 11–12 | `DEFAULT_MAX_LINES = 2000`, `DEFAULT_MAX_BYTES = 50 * 1024` |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/tools/truncate.ts` | 67–69 | `truncateHead()` — keep first N lines/bytes |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/tools/truncate.ts` | 157–159 | `truncateTail()` — keep last N lines/bytes |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/tools/truncate.ts` | 185–194 | Partial first line at byte boundary edge case |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/tools/bash.ts` | 258–270 | Full output saved to temp file, path reported to agent |

**Key insight:** Tail truncation for bash means you always see the error
at the end. When truncated, the full output goes to a temp file so nothing
is lost — the agent gets both the preview and the path.

---


---

## B5. Session CWD Validation

> **Rank:** Effort: Low | Impact: Low | Order: 24

Validate that the stored working directory actually exists before executing
anything. Return structured issue objects, not just booleans.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/session-cwd.ts` | 14–28 | `getMissingSessionCwdIssue()` — returns `SessionCwdIssue` or undefined |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/session-cwd.ts` | 35–42 | `formatMissingSessionCwdError()` — includes session file path |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/session-cwd.ts` | 44–51 | `MissingSessionCwdError` — typed error with `.issue` property |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/session-cwd.ts` | 54–58 | `assertSessionCwdExists()` — throws if missing |

**Key insight:** The issue object carries `sessionFile`, `sessionCwd`, and
`fallbackCwd` — enough context for the caller to prompt the user or fall
back gracefully. Never silently use a wrong directory.

---


---

## B6. Path Resolution — macOS Unicode Quirks

> **Rank:** Effort: Low | Impact: Low | Order: 27

Try four fallback variants when a file isn't found, handling macOS-specific
encoding differences.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/tools/path-utils.ts` | 11–13 | `tryMacOSScreenshotPath()` — narrow no-break space before AM/PM |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/tools/path-utils.ts` | 15–18 | `tryNFDVariant()` — macOS stores filenames in decomposed form |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/tools/path-utils.ts` | 20–23 | `tryCurlyQuoteVariant()` — `\u2019` vs straight `'` |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/tools/path-utils.ts` | 62–92 | `resolveReadPath()` — tries all four fallbacks in order |

**Key insight:** The LLM types straight quotes but macOS screenshot names
have smart quotes. Without these fallbacks, "file not found" errors would
drive users insane. Always normalize before failing.

---


---

## B7. Stdout Takeover — Prevent TUI Corruption

> **Rank:** Effort: Medium | Impact: Medium | Order: 26

Redirect `process.stdout.write` to stderr so child process output doesn't
corrupt the TUI's rendered frame.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/output-guard.ts` | 9–33 | `takeOverStdout()` — replaces stdout.write with stderr redirect |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/output-guard.ts` | 36–42 | `restoreStdout()` — restores original stdout |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/output-guard.ts` | 49–54 | `writeRawStdout()` — bypass for raw terminal escape sequences |

**Key insight:** Any code that does `console.log` during TUI rendering
corrupts the frame. The takeover is invisible to child processes — they
still write to fd 1, but it routes to stderr where the TUI can ignore it.

---


---

# C. Project State & Workflow

---

## C1. Git Worktrees as Isolation Boundaries

> **Rank:** Effort: Medium | Impact: Medium | Order: 34

Each parallel task gets its own worktree. New worktrees are bare checkouts
that need config files symlinked and dependencies installed.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/sync.md` | 93–95 | `git worktree add ../epic-<name> -b epic/<name>` |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/conventions.md` | 7–29 | Directory structure: `.claude/epics/<name>/` with task files |
| `ref/isolation/git-worktree/dmux/README.md` | 30–35 | One worktree per tmux pane, merge/close from TUI |
| `ref/isolation/git-worktree/workmux/README.md` | 75–76 | `Create git worktrees with matching tmux windows in a single command` |
| `ref/isolation/git-worktree/workmux/README.md` | 177–191 | `workmux add` flow: worktree → copy config → hooks → tmux window |
| `ref/isolation/git-worktree/git-worktree-runner/README.md` | 43–50 | `git gtr new` with `--editor`, `--ai`, file copying, hooks |
| `ref/isolation/git-worktree/git-worktree-runner/lib/core.sh` | — | `create_worktree()`, `remove_worktree()`, `list_worktrees()` |

**Key insight:** Worktrees are the fundamental isolation primitive for
parallel agent work. Every tool needs: create, merge, remove, list.

---


---

## C2. Markdown as Source of Truth (Project State in Files)

> **Rank:** Effort: Low | Impact: High | Order: 1 | Status: 🔧 MVP / Basic

All project state lives in markdown files with YAML frontmatter. Progress
is calculated from file state via grep/sed, not from a database.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/conventions.md` | 7–29 | Full directory structure: `prds/`, `epics/`, `updates/` |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/conventions.md` | 34–78 | Frontmatter schemas for PRD, Epic, Task, Progress |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/conventions.md` | 160–162 | Progress calculation: `grep -l '^status: closed'` |
| `ref/isolation/git-worktree/ccpm/README.md` | 111 | `CCPM uses GitHub Issues as the source of truth` |
| `ref/isolation/git-worktree/ccpm/README.md` | 320 | `Files are the source of truth — plain markdown` |
| `ref/planning-pm/md-projects/obsidian-pm/README.md` | 75–88 | Task file format with YAML frontmatter (status, priority, due, dependencies) |
| `ref/planning-pm/md-projects/obsidian-pm/README.md` | 117–129 | Task properties: 15+ fields all in frontmatter |

**Key insight:** "Requirements live in files, not heads." Every decision has
a file. Bash scripts can grep/sed for state without LLM overhead.

---


---

## C3. Five-Phase Workflow (Plan → Structure → Sync → Execute → Track)

> **Rank:** Effort: Medium | Impact: High | Order: 9 | Status: ❌ Not Started

Separate LLM reasoning from script operations. Deterministic work runs as
bash scripts; creative work uses the LLM.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/isolation/git-worktree/ccpm/skill/ccpm/SKILL.md` | 18–43 | Five phases: Plan, Structure, Sync, Execute, Track |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/SKILL.md` | 47–65 | Script-first rule: `bash references/scripts/<script>.sh` |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/plan.md` | 1–67 | Plan phase: guided brainstorming → PRD → technical epic |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/structure.md` | 1–73 | Structure phase: epic → numbered task files with dependencies |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/execute.md` | 1–120 | Execute phase: parallel stream analysis → launch agents |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/track.md` | 1–10 | `The LLM is not needed for these — just run the script` |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/track.md` | 9 | `Run the script; do not reconstruct the output manually` |

**Key insight:** The script-first rule cuts token usage dramatically.
14 bash scripts handle all read-only tracking operations.


---

## C4. Artifact — Structured Form Completion with Validation + Retry

> **Rank:** Effort: Medium | Impact: Medium | Order: 21

A Pydantic model defines a "form" the agent must complete during a
conversation. Failed validations trigger LLM-guided retry or conversation
resumption.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/plugins/artifact.py` | 59–79 | Constructor: `max_artifact_field_retries`, `failed_artifact_fields` dict |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/plugins/artifact.py` | 84–86 | `failed_artifact_fields: dict[str, list[tuple[str, str]]]` — attempt + error per field |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/plugins/artifact.py` | 147–162 | Retry loop: check max retries → attempt update → handle error |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/plugins/artifact.py` | 151 | `if len(failed) >= max_retries: skip field` |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/plugins/artifact.py` | 206–215 | `get_artifact_for_prompt()` — returns state excluding failed fields |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/plugins/artifact.py` | 272–281 | `_modify_base_artifact()` — sets all fields to `"Unanswered"` default |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/plugins/artifact.py` | 310–340 | `_handle_update_error()` — LLM decides: fix value or resume conversation |

**Key insight:** The artifact is both the goal and the working memory.
Every field starts as `"Unanswered"`. The retry/resume decision is made
by the LLM — if it can fix the format, it retries; if the user gave
bad data, it resumes the conversation. Hard cap prevents infinite loops.

---


---

## C5. Agenda — Turn-Based Resource Constraints with Planning

> **Rank:** Effort: Medium | Impact: Medium | Order: 28

An ordered agenda with per-item resource budgets. Two modes: MAXIMUM
(upper bound) and EXACT (must use all turns).

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/plugins/agenda.py` | 16 | `ResourceConstraintMode` import: MAXIMUM, EXACT |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/plugins/agenda.py` | 118 | `self._validate_agenda_update(items, remaining_turns)` |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/plugins/agenda.py` | 199–230 | `_validate_agenda_update()`: MAXIMUM → total ≤ remaining; EXACT → total == remaining; no zero-resource items |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/plugins/agenda.py` | 214 | `ResourceConstraintMode.MAXIMUM` — total must not exceed remaining |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/plugins/agenda.py` | 221 | `ResourceConstraintMode.EXACT` — total must equal remaining |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/utils/resources.py` | 74–80 | `GCResource`: `turn_number`, `remaining_units`, `elapsed_units` |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/utils/resources.py` | 90–101 | `increment_resource()`: real-time (seconds/minutes) or turn-based |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/utils/resources.py` | 119–140 | `estimate_remaining_turns()` — translates seconds/minutes to turns |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/utils/resources.py` | 142–195 | `get_resource_instructions()` — context-aware LLM instructions per mode |

**Key insight:** EXACT mode forces the agent to use ALL allocated turns —
it can't just "finish early and leave." This prevents the agent from
rushing through a checklist instead of having a real conversation. The
resource instructions are dynamically generated based on remaining budget.

---


---

## C6. Plan-Execute Loop with Retry Cap

> **Rank:** Effort: Medium | Impact: Medium | Order: 20

Each conversation step: plan → execute → if failure, retry up to N times.
Terminal plugins (send_message, end_conversation) end the step.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/plugins/guided_conversation_agent.py` | 28 | `MAX_DECISION_RETRIES = 2` |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/plugins/guided_conversation_agent.py` | 127–170 | `step_conversation()`: plan → execute → retry loop |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/plugins/guided_conversation_agent.py` | 132 | `self.current_failed_decision_attempts = 0` — reset per step |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/plugins/guided_conversation_agent.py` | 144–155 | `while failed < MAX_DECISION_RETRIES: plan → execute → if fail, increment` |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/plugins/guided_conversation_agent.py` | 145 | `plan = await self.kernel.invoke(self.kernel_function_generate_plan)` |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/plugins/guided_conversation_agent.py` | 147 | `executed_plan = await self.kernel.invoke(self.kernel_function_execute_plan)` |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/plugins/guided_conversation_agent.py` | 157–167 | Sort into regular plugins + terminal plugins; execute in priority order |

**Key insight:** The plan is explicit — the LLM writes out its reasoning
before selecting tools. This "think aloud" pattern increases reliability.
The retry cap prevents infinite loops when the LLM consistently picks
invalid tool calls.

---


---

## C7. "Think with the Model, Plan with the Code"

> **Rank:** Effort: Low | Impact: High | Order: 19

The core reliability principle: LLMs understand and decide; code
validates and constrains. Never let the LLM enforce its own rules.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/README.md` | 15 | `think with the model, plan with the code` — model understands, code constrains |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/plugins/artifact.py` | 272–281 | Code sets all fields to `"Unanswered"` — model can't skip fields |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/plugins/artifact.py` | 151 | Code enforces `max_artifact_field_retries` — model can't retry forever |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/plugins/agenda.py` | 199–230 | Code validates agenda: total ≤ remaining, no zero-resource items |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/utils/resources.py` | 142–195 | Code generates resource instructions — model sees the budget, code enforces it |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/guided_conversation/plugins/guided_conversation_agent.py` | 28 | `MAX_DECISION_RETRIES = 2` — code caps retries, not model |

**Key insight:** Every constraint is enforced by code, not by prompt
engineering. The LLM is told the rules (via resource instructions,
schema, error messages) but cannot bypass them. This is the difference
between "the model usually follows the instructions" and "the system
cannot violate the constraints."

---


---

## C8. Edit Diff Safety — Fuzzy Matching + Validation

> **Rank:** Effort: Medium | Impact: High | Order: 10 | Status: ❌ Not Started

Exact match first, then fuzzy. Reject duplicates, overlaps, empty oldText,
and no-op replacements.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/tools/edit-diff.ts` | 34–55 | `normalizeForFuzzyMatch()` — strip trailing whitespace, normalize smart quotes/dashes |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/tools/edit-diff.ts` | 100–128 | `fuzzyFindText()` — exact match first, then fuzzy |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/tools/edit-diff.ts` | 147–156 | `getNotFoundError()` — descriptive error with path and edit index |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/tools/edit-diff.ts` | 158–167 | `getDuplicateError()` — tells you how many occurrences found |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/tools/edit-diff.ts` | 169–174 | `getEmptyOldTextError()` |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/tools/edit-diff.ts` | 176–182 | `getNoChangeError()` |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/tools/edit-diff.ts` | 237–242 | Overlap detection: rejects edits whose matched regions overlap |

**Key insight:** Fuzzy matching catches LLM formatting drift (smart quotes,
trailing spaces). But every failure mode has a specific, actionable error
message — never a generic "edit failed".

---


---

## C9. Diff Rendering — Line-Level + Word-Level Highlighting

> **Rank:** Effort: Medium | Impact: Medium | Order: 11

Color-coded diffs with intra-line word highlighting via `theme.inverse()`.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/components/diff.ts` | 26–62 | `renderIntraLineDiff()` — `Diff.diffWords()` + inverse on changed tokens |
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/components/diff.ts` | 45 | `removedLine += theme.inverse(value)` — highlight removed words |
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/components/diff.ts` | 57 | `addedLine += theme.inverse(value)` — highlight added words |
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/components/diff.ts` | 79–130 | `renderDiff()` — green added, red removed, dim context |
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/components/diff.ts` | 119–125 | Intra-line diff only when exactly 1 removed + 1 added line |

**Key insight:** Leading whitespace is excluded from inverse highlighting
to avoid noisy indentation changes. Word-level diff only activates for
single-line modifications — multi-line changes show line-level coloring.

---


---

# D. Multi-Agent Orchestration & Decision-Making

---

## D1. Supervisor-Worker Orchestration (Mandatory Review Cycle)

> **Rank:** Effort: Medium | Impact: High | Order: 17

Assign a dedicated reviewer agent. The review loop continues until the
reviewer approves. The coordinator never writes code — only routes
between writer and reviewer.

**Best practice:** Keep critique bilateral (writer ↔ reviewer), not a
free-for-all debate. The reviewer produces structured output with
severity levels (Critical / Warning / Suggestions). The loop is bounded
by approval, not by iteration count.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/orchestration/cli-agent-orchestrator/src/cli_agent_orchestrator/agent_store/code_supervisor.md` | 22 | `Code Reviewer Agent: Specializes in performing thorough code reviews` |
| `ref/orchestration/cli-agent-orchestrator/src/cli_agent_orchestrator/agent_store/code_supervisor.md` | 31–33 | `NEVER write code` / `ALWAYS assign coding work` / `ALWAYS assign code reviews` |
| `ref/orchestration/cli-agent-orchestrator/src/cli_agent_orchestrator/agent_store/code_supervisor.md` | 40–49 | Review cycle: Developer → Supervisor → Reviewer → feedback → iterate until approved |
| `ref/harnesses/pi-mono/packages/coding-agent/examples/extensions/subagent/agents/reviewer.md` | 1–25 | Reviewer agent: `git diff` → read files → check bugs/security/smells → structured output |
| `ref/harnesses/pi-mono/packages/coding-agent/examples/extensions/subagent/agents/reviewer.md` | 15–23 | Output format: Critical (must fix) / Warnings (should fix) / Suggestions (consider) / Summary |

**Key insight:** The CAO supervisor pattern separates concerns cleanly:
the supervisor coordinates, the developer writes, the reviewer critiques.
The review cycle is bounded by the reviewer's approval — not by a turn
count. The pi-mono reviewer's structured output (severity levels) prevents
vague feedback that's hard to act on.

---


---

## D2. Independent Drafting Before Discussion

> **Rank:** Effort: Medium | Impact: Medium | Order: 18

Give each agent the same task and collect their output before any agent
sees another's result. This preserves diversity and reduces convergence
bias.

**Best practice:** Use concurrent orchestration for tasks that benefit
from independent analysis. Each agent produces its answer in isolation.
Results are collected by a coordinator, not shared peer-to-peer.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-frameworks/semantic-kernel/docs/decisions/0071-multi-agent-orchestration.md` | 59 | `Concurrent — Useful for tasks that will benefit from independent analysis from multiple agents` |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/0071-multi-agent-orchestration.md` | 478–495 | Concurrent Orchestration: broadcast task → agents process independently → results collected |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_magentic_one/_prompts.py` | 6–24 | Fact-gathering pre-survey: agents classify knowledge into GIVEN, LOOK UP, DERIVE, GUESSES before acting |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_magentic_one/_magentic_one_orchestrator.py` | 160–190 | Outer loop: gather facts → create plan → broadcast → execute (plan before any agent acts) |

**Key insight:** The MagenticOne orchestrator's fact-gathering pre-survey
(classifying knowledge into 4 categories) forces structured independent
reasoning before agents interact. This is the "draft independently first"
pattern — agents reason about what they know, don't know, and need to
derive before seeing anyone else's work.


---

## D3. LLM-Based Speaker Selection (Structured Group Decision)

> **Rank:** Effort: High | Impact: Medium | Order: 29

Use an LLM to select the next speaker based on conversation history and
agent roles. Filter candidates, bound retries, prevent repeated speakers.

**Best practice:** This is a proxy for voting — the LLM reads the full
conversation and selects who should speak next, not what the answer
should be. Bounding retries prevents infinite selection loops. Filtering
the candidate set prevents dominance by a single agent.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_selector_group_chat.py` | 57–71 | Manager constructor: model_client, selector_prompt, allow_repeated_speaker, max_selector_attempts, candidate_func |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_selector_group_chat.py` | 607–614 | Default prompt: `Read the following conversation. Then select the next role from {participants} to play` |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_selector_group_chat.py` | 92–95 | `allow_repeated_speaker = False` — prevents convergence bias |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_selector_group_chat.py` | 95 | `max_selector_attempts = 3` — bounded retry if selection fails |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_selector_group_chat.py` | 93–94 | `selector_func` — override LLM selection with custom logic (e.g., round-robin for critique turns) |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_selector_group_chat.py` | 97–112 | `candidate_func` — filter eligible participants before LLM selection |

**Key insight:** `allow_repeated_speaker = False` is the diversity
preservation mechanism — it forces the system to cycle through agents.
The `candidate_func` can be used to enforce structured debate rules
(e.g., "only agents who haven't spoken yet are candidates"). The
`selector_func` can override the LLM entirely for deterministic flows.

---


---

## D4. Progress Ledger with Stall Detection (Diversity + Conflict Check)

> **Rank:** Effort: High | Impact: High | Order: 30

Maintain a structured ledger that checks: is the request satisfied? are
we in a loop? is progress being made? who should speak next?

**Best practice:** These are the pre-decision checks you described:
diversity check (is_in_loop), conflict check (is_progress_being_made),
scope check (is_request_satisfied). When stalling is detected, re-plan
— don't just retry.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_magentic_one/_prompts.py` | 79–80 | `is_request_satisfied: {reason, answer}` — scope check |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_magentic_one/_prompts.py` | 83–84 | `is_in_loop: {reason, answer}` — diversity check |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_magentic_one/_prompts.py` | 87–88 | `is_progress_being_made: {reason, answer}` — conflict check |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_magentic_one/_prompts.py` | 91–98 | `next_speaker` + `instruction_or_question` — structured next step |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_magentic_one/_prompts.py` | 114–118 | `LedgerEntry` Pydantic model: all 5 fields with reason + answer |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_magentic_one/_magentic_one_orchestrator.py` | 393–397 | Stall detection: `is_in_loop` OR `not is_progress_being_made` → increment `_n_stalls` |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_magentic_one/_magentic_one_orchestrator.py` | 402–405 | `if _n_stalls >= _max_stalls: re-plan with outer loop` |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_magentic_one/_magentic_one_orchestrator.py` | 262–270 | `_reenter_outer_loop()`: reset agents → update facts → update plan → restart |

**Key insight:** The progress ledger is the most sophisticated
pre-decision check pattern in ref/. It forces explicit structured
assessment at every step: "are we stuck?" gets a reason AND a boolean.
When stalling is detected, the system doesn't just retry — it re-enters
the outer loop with updated facts and a new plan. This is the
"escalation check" pattern: unresolved items get re-planned, not
retried.

---


---

## D5. Plan-Before-Execute (Reduces Noisy Agent Votes)

> **Rank:** Effort: Medium | Impact: High | Order: 15

Run a structured planning phase before any agent acts. The plan becomes
shared context that prevents agents from talking past each other.

**Best practice:** Planning has three stages: (1) classify what's known
vs unknown, (2) create a bullet-point plan based on team composition,
(3) broadcast the plan before execution begins. This is the
"independent drafting + structured critique" pattern — the plan is the
draft, the broadcast is the critique window.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_magentic_one/_prompts.py` | 6–24 | Fact-gathering: classify into GIVEN, LOOK UP, DERIVE, EDUCATED GUESSES |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_magentic_one/_prompts.py` | 26–30 | Plan prompt: `based on the team composition, and known and unknown facts, devise a short bullet-point plan` |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_magentic_one/_prompts.py` | 33–44 | Full task ledger: task + team + facts + plan (broadcast to all agents) |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_magentic_one/_magentic_one_orchestrator.py` | 160–190 | Outer loop: gather facts → create plan → broadcast → reset agents → execute |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_magentic_one/_prompts.py` | 47–76 | Progress ledger prompt: structured JSON assessment at every step |
| `ref/agent-frameworks/semantic-kernel/python/samples/demos/guided_conversations/README.md` | 15 | `think with the model, plan with the code` — model decides, code constrains |

**Key insight:** The MagenticOne orchestrator broadcasts a full task
ledger (task + team + facts + plan) to all agents before anyone acts.
This shared context is the equivalent of "everyone reads the brief
before the meeting." The progress ledger then checks at every step
whether the plan is working — if not, the plan is updated, not the
task.

---


---

## D6. ADR System — Architecture Decision Records with Status Lifecycle

> **Rank:** Effort: Low | Impact: Medium | Order: 31

Formal decision logging with sequential numbering, status tracking, and
supersession chains.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-frameworks/semantic-kernel/docs/decisions/adr-short-template.md` | 1–37 | MADR template: status, contact, date, deciders, consulted, informed |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/adr-short-template.md` | 3 | Status lifecycle: `proposed \| rejected \| accepted \| deprecated \| superseded by [ADR-NNNN]` |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/adr-short-template.md` | 6–8 | Three roles: deciders (approve), consulted (two-way), informed (one-way) |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/adr-short-template.md` | 13 | `## Context and Problem Statement` |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/adr-short-template.md` | 20 | `## Decision Drivers` |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/adr-short-template.md` | 26 | `## Considered Options` |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/adr-short-template.md` | 33 | `## Decision Outcome` with justification |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/0001-madr-architecture-decisions.md` | 1–57 | ADR-0001: the decision to use MADR format itself |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/0001-madr-architecture-decisions.md` | 56 | `Decisions can be changed later and superseded by a new ADR` |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/0032-agents.md` | 1–10 | ADR-0032: status `experimental`, deciders, consulted |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/0032-agents.md` | 12–20 | Context + problem statement for agent framework design |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/0032-agents.md` | 32–44 | 10 decision drivers |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/` | — | 81 ADR files total, sequential `NNNN-title.md` numbering |

**Key insight:** ADRs are not documentation — they are **institutional
memory**. When someone asks "why did we do X?", the answer is a file,
not a Slack scroll. The supersession chain means you can trace the
evolution of a decision: ADR-015 → deprecated by → ADR-042.

---


---

## D7. Decision Drivers + Considered Options (Structured Comparison)

> **Rank:** Effort: Low | Impact: Medium | Order: 32

Every decision lists the forces/concerns that drove it, then compares
alternatives with good/neutral/bad aspects.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-frameworks/semantic-kernel/docs/decisions/adr-short-template.md` | 20–24 | `## Decision Drivers` — forces, facing concerns |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/adr-short-template.md` | 26–31 | `## Considered Options` — list of alternatives |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/adr-short-template.md` | 33–36 | `## Decision Outcome` — chosen option + justification |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/0001-madr-architecture-decisions.md` | 33–39 | Decision Drivers: transparency, discoverability |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/0001-madr-architecture-decisions.md` | 41–55 | Pros and Cons: lightweight, uses Git review, transparent |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/0032-agents.md` | 32–44 | 10 decision drivers for agent framework |

**Key insight:** "Why not X?" is the most common question about past
decisions. `Considered Options` answers it before it's asked. The
good/neutral/bad format forces honest assessment — no option is perfect.

---


---

## D8. Decision Logging with Status Lifecycle

> **Rank:** Effort: Low | Impact: Medium | Order: 33

Log every architectural decision as a file with status tracking,
stakeholder roles, and supersession chains.

**Best practice:** Three roles: deciders (approve), consulted (two-way),
informed (one-way). Status lifecycle: proposed → accepted → deprecated →
superseded. Each ADR lists Decision Drivers, Considered Options, and a
Decision Outcome with justification.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-frameworks/semantic-kernel/docs/decisions/adr-short-template.md` | 3 | Status: `proposed | rejected | accepted | deprecated | superseded by [ADR-NNNN]` |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/adr-short-template.md` | 6–8 | Three roles: deciders, consulted (two-way), informed (one-way) |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/adr-short-template.md` | 13 | `## Context and Problem Statement` |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/adr-short-template.md` | 20 | `## Decision Drivers` — forces, facing concerns |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/adr-short-template.md` | 26 | `## Considered Options` — list of alternatives |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/adr-short-template.md` | 33 | `## Decision Outcome` — chosen option + justification |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/0001-madr-architecture-decisions.md` | 1–57 | ADR-0001: the decision to use MADR format |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/0001-madr-architecture-decisions.md` | 56 | `Decisions can be changed later and superseded by a new ADR` |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/` | — | 81 ADR files total, sequential NNNN-title.md numbering |

**Key insight:** ADRs answer "why did we do X?" before anyone asks.
The supersession chain (ADR-015 → deprecated by → ADR-042) traces the
evolution of a decision. The deciders/consulted/informed distinction
maps to your escalation check — deciders must sign off, consulted are
asked for input, informed are notified.

---


---

## D9. Structured Termination Conditions (Gate Triggers)

> **Rank:** Effort: Low | Impact: Medium | Order: 14

Define explicit conditions that end a conversation or orchestration.
Use text mentions, message limits, handoffs, or human approval as
termination triggers.

**Best practice:** Termination conditions are composable — you can
chain TextMentionTermination("APPROVE") with MaxMessageTermination(50)
to create a gate that fires on human approval OR turn limit. This is
how you implement "escalate if the result is split or high-impact."

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/conditions/_terminations.py` | 24 | `StopMessageTermination` — ends on StopMessage |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/conditions/_terminations.py` | 62 | `MaxMessageTermination` — ends after N messages |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/conditions/_terminations.py` | 111 | `TextMentionTermination` — ends when specific text appears |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/conditions/__init__.py` | 10 | `HandoffTermination` — ends when an agent hands off to another |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/agents/_society_of_mind_agent.py` | 91 | `TextMentionTermination("APPROVE")` — human approval as gate |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_selector_group_chat.py` | 61–71 | `termination_condition` parameter — composable condition chain |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_magentic_one/_magentic_one_orchestrator.py` | 402–405 | `_n_stalls >= _max_stalls` — stall count as termination trigger |

**Key insight:** Termination conditions are the mechanism that implements
stage gates. `TextMentionTermination("APPROVE")` is the human gate.
`MaxMessageTermination(50)` is the budget gate. `HandoffTermination` is
the delegation gate. Composing them creates multi-condition gates:
"end when approved OR when 50 turns pass OR when the agent hands off
to a specialist."

---

# E. Quality Gates & Human Oversight

---

## E1. Quality Gates at Phase Transitions

> **Rank:** Effort: Low | Impact: High | Order: 7 | Status: ❌ Not Started

Explicit validation checks that must pass before a phase output is saved.
No placeholders, no "TBD" — every field must be substantive.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/plan.md` | 48–53 | Quality gates: no placeholder text, acceptance criteria, measurable success, explicit out-of-scope |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/plan.md` | 54 | After-creation confirmation + suggested next action |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/plan.md` | 100 | Same pattern for epic creation |

**Key insight:** Quality gates are not just lint — they enforce semantic
completeness. A PRD with placeholder text in Success Criteria is not a
PRD, it's a draft. The gate blocks saving until it's real.

---


---

## E2. Preflight Validation at Every Phase Boundary

> **Rank:** Effort: Low | Impact: High | Order: 8 | Status: ❌ Not Started

Every phase starts with a `### Preflight` block that verifies
preconditions before any work begins.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/plan.md` | 11 | Preflight: check if PRD exists, confirm overwrite |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/plan.md` | 62 | Preflight: verify PRD has valid frontmatter |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/structure.md` | 11 | Preflight: verify epic exists, check for existing task files |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/sync.md` | 27 | Preflight: verify epic + task files exist |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/sync.md` | 121 | Preflight: verify issue exists, check last_sync timestamp |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/sync.md` | 186 | Preflight: verify worktree exists, check for uncommitted changes |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/execute.md` | 11 | Preflight: find local task file, verify it exists |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/execute.md` | 83 | Preflight: verify issue exists and is open, check for analysis file, verify worktree |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/execute.md` | 176 | Preflight: verify epic has github field, check uncommitted changes, verify branch exists |

**Key insight:** Preflight catches the "I forgot to sync first" class of
errors. Each preflight is specific to the phase — not generic "is the
repo clean" checks, but targeted validations for what that phase needs.

---


---

## E3. Pre-Decision Validation (Quality Gates + Preflight)

> **Rank:** Effort: Low | Impact: Medium | Order: 22

Before any phase output is saved, validate semantic completeness. Before
any phase begins, verify preconditions. This maps to evidence check
and scope check.

**Best practice:** Quality gates check the *output* (no placeholders,
measurable criteria). Preflight checks verify *preconditions* (file
exists, frontmatter valid, dependencies met). Both are code-enforced,
not prompt-asked.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/plan.md` | 48–53 | Quality gates: no placeholders, acceptance criteria, measurable success, explicit out-of-scope |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/plan.md` | 11–12 | Preflight: check if PRD exists, confirm overwrite |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/plan.md` | 62–64 | Preflight: verify PRD has valid frontmatter (name, description, status, created) |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/structure.md` | 11 | Preflight: verify epic exists, check for existing task files |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/sync.md` | 27 | Preflight: verify epic + task files exist |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/sync.md` | 121 | Preflight: verify issue exists, check last_sync timestamp |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/sync.md` | 186 | Preflight: verify worktree exists, check for uncommitted changes |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/execute.md` | 11 | Preflight: find local task file, verify it exists |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/execute.md` | 83 | Preflight: verify issue exists and is open, check for analysis file |
| `ref/isolation/git-worktree/ccpm/skill/ccpm/references/execute.md` | 176 | Preflight: verify epic has github field, check uncommitted changes |

**Key insight:** CCPM has 9 preflight blocks across 5 phases — each one
is specific to what that phase needs. A generic "is the repo clean"
check isn't enough. The Execute phase preflight checks for the analysis
file (evidence check), the worktree (scope check), and uncommitted
changes (conflict check). Quality gates catch semantic incompleteness
before it propagates.

---


---

## E4. Human-in-the-Loop (Escalation Check)

> **Rank:** Effort: Medium | Impact: High | Order: 23

Support human input at any point in the orchestration. Let humans cancel,
inject input, and steer agents mid-task.

**Best practice:** HITL is not just a safety valve — it's a design
criterion. The GroupChatManager can request user input mid-conversation.
Humans can attach to tmux sessions to steer agents directly.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-frameworks/semantic-kernel/docs/decisions/0071-multi-agent-orchestration.md` | 423–427 | `Human-in-the-loop is a critical component` — cancellation, notification, distributed |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_base_group_chat_manager.py` | — | `user_input_func`, `should_request_user_input()` — interrupt flow for human input |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/agents/_society_of_mind_agent.py` | 91 | `inner_termination = TextMentionTermination("APPROVE")` — human approval as termination condition |
| `ref/orchestration/cli-agent-orchestrator/docs/tmux.md` | 1–25 | `tmux attach -t <session-name>` — humans watch and steer agents in real time |
| `ref/orchestration/cli-agent-orchestrator/src/cli_agent_orchestrator/agent_store/code_supervisor.md` | 31 | `NEVER write code directly yourself` — supervisor delegates, humans can override |

**Key insight:** The Society of Mind agent uses `TextMentionTermination("APPROVE")`
as its termination condition — the inner loop literally waits for a human
to type "APPROVE" before completing. This is the escalation check
implemented as a termination condition, not a post-hoc review.

---


---

## E5. Threat Model as Security Review Gate

> **Rank:** Effort: Medium | Impact: Low | Order: 57

Maintain a living threat model with components, data classification,
trust boundaries, data flows, and threats. Dismiss disproven threats
with evidence.

**Best practice:** The threat model is not a one-time audit — it's a
living document with a revision history. Each threat has severity,
validation status, and a code reference. Dismissed threats include the
full investigation and evidence, so the question isn't re-asked.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-frameworks/langgraph/.github/THREAT_MODEL.md` | 101–123 | Components table: 17 entries with trust level, default status, entry points |
| `ref/agent-frameworks/langgraph/.github/THREAT_MODEL.md` | 125–191 | Data Classification: 9 categories (Critical/High/Medium/Low) with fields, storage, encryption |
| `ref/agent-frameworks/langgraph/.github/THREAT_MODEL.md` | 193–313 | Trust Boundaries: 5 boundaries with inside/outside controls |
| `ref/agent-frameworks/langgraph/.github/THREAT_MODEL.md` | 315–401 | Threats: 11 threats with severity, validation status, code references |
| `ref/agent-frameworks/langgraph/.github/THREAT_MODEL.md` | 403–413 | Input Source Coverage: which inputs produce which threats |
| `ref/agent-frameworks/langgraph/.github/THREAT_MODEL.md` | 415–441 | Out-of-Scope Threats: threats that are valid but not the project's responsibility |
| `ref/agent-frameworks/langgraph/.github/THREAT_MODEL.md` | 443–468 | Investigated and Dismissed: 4 disproven threats with full evidence |
| `ref/agent-frameworks/langgraph/.github/THREAT_MODEL.md` | 471–480 | Revision History: dated entries with what changed |

**Key insight:** The "Investigated and Dismissed" section is the most
valuable pattern — it records threats that were raised, investigated,
and disproven with evidence. This prevents re-investigation and builds
institutional knowledge. The Data Classification section (Critical →
Low) maps to your escalation check: Critical items always escalate to
a human.

---


---

# F. Observability & Control

---

## F1. Plugin System for Outbound Event Streaming

> **Rank:** Effort: High | Impact: Medium | Order: 36

Plugins are observer-only Python extensions that react to server-side
events. They run in-process, can query the DB directly, and cannot crash
the server.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/orchestration/cli-agent-orchestrator/docs/plugins.md` | 3 | `Plugins run inside the cao-server process` |
| `ref/orchestration/cli-agent-orchestrator/docs/plugins.md` | 11 | `plugins today are observers only` — cannot block/modify/reject |
| `ref/orchestration/cli-agent-orchestrator/docs/plugins.md` | 40 | `Plugins are standard Python packages with a cao.plugins entry point` |
| `ref/orchestration/cli-agent-orchestrator/docs/plugins.md` | 97–108 | `post_send_message` event: sender, receiver, message, orchestration_type |
| `ref/orchestration/cli-agent-orchestrator/docs/plugins.md` | 112–122 | `post_create_session` event |
| `ref/orchestration/cli-agent-orchestrator/docs/plugins.md` | 124–134 | `post_kill_session` event |
| `ref/orchestration/cli-agent-orchestrator/docs/plugins.md` | 136–148 | `post_create_terminal` event: terminal_id, agent_name, provider |
| `ref/orchestration/cli-agent-orchestrator/docs/plugins.md` | 150–160 | `post_kill_terminal` event |
| `ref/orchestration/cli-agent-orchestrator/docs/control-planes.md` | 48–56 | Why plugins instead of polling: no lag, pydantic models, in-process DB access |

**Key insight:** Plugins are the *outbound* surface. Events are dispatched
the moment they happen with typed payloads. Hook exceptions are caught
so a broken plugin cannot take the server down.

---


---

## F2. Multiple Control Planes (CLI, MCP, Web UI)

> **Rank:** Effort: High | Impact: Medium | Order: 41

Different callers need different interfaces. All three inbound surfaces
hit the same HTTP API — the difference is ergonomic, not functional.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/orchestration/cli-agent-orchestrator/docs/control-planes.md` | 1 | `Control Planes` — title |
| `ref/orchestration/cli-agent-orchestrator/docs/control-planes.md` | 11–14 | Four surfaces: Web UI (inbound), CLI (inbound), MCP (inbound), Plugins (outbound) |
| `ref/orchestration/cli-agent-orchestrator/docs/control-planes.md` | 20 | `Web UI, cao session, and cao-ops-mcp are all inbound` |
| `ref/orchestration/cli-agent-orchestrator/docs/control-planes.md` | 33–38 | Web UI: interactive, visual, human-only |
| `ref/orchestration/cli-agent-orchestrator/docs/control-planes.md` | 40–50 | CLI: universal — works from bash, Python, subprocess, any agent |
| `ref/orchestration/cli-agent-orchestrator/docs/control-planes.md` | 52–62 | MCP: structured tool calls for MCP-speaking agents |
| `ref/orchestration/cli-agent-orchestrator/docs/control-planes.md` | 64–72 | Decision table: shell script → CLI, MCP agent → MCP, browser → Web UI |
| `ref/orchestration/cli-agent-orchestrator/README.md` | 123–135 | `cao session` CLI commands: list, status, send, launch, shutdown |

**Key insight:** Separate inbound (control) from outbound (observe).
Multiple control planes are not redundant — they serve different callers.
Choose surface based on who is calling, not what they're doing.

---


---

## F3. JSON Theme System — 49 Tokens, Hot-Reload, 256-Color Fallback

> **Rank:** Effort: High | Impact: Low | Order: 53

Themes are JSON files with named color tokens. Hot-reload on file change.
Auto-detect truecolor vs 256color terminals.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/theme/theme.ts` | 23–96 | `ThemeJsonSchema` — 49 color tokens across 7 categories |
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/theme/theme.ts` | 100–157 | `ThemeColor` (42 fg tokens) + `ThemeBg` (6 bg tokens) types |
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/theme/theme.ts` | 161–190 | `detectColorMode()` — checks COLORTERM, WT_SESSION, TERM_PROGRAM |
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/theme/theme.ts` | 235–268 | `hexTo256()` — weighted Euclidean distance to closest 256-color |
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/theme/theme.ts` | 347–375 | `Theme` class: `fg()`, `bg()`, `bold()`, `inverse()`, `getThinkingBorderColor()` |
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/theme/theme.ts` | 485–530 | `initTheme()` + `setTheme()` — load, fallback to dark on error |
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/theme/theme.ts` | 537–585 | `startThemeWatcher()` — fs.watch with 100ms debounce |

**Key insight:** 7 token categories map to distinct UI concerns: core UI,
backgrounds, markdown, diffs, syntax highlighting, thinking levels, bash
mode. The 256-color fallback uses weighted Euclidean distance (human eye
is more sensitive to green) to find the closest match.

---


---

## F4. Tool Execution Component — State-Machine Rendering

> **Rank:** Effort: Medium | Impact: Medium | Order: 37

Background color encodes execution state. Each tool can define custom
`renderCall` and `renderResult` renderers.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/components/tool-execution.ts` | 68–69 | `toolPendingBg` — initial state |
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/components/tool-execution.ts` | 152–156 | `markExecutionStarted()` — transitions to pending |
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/components/tool-execution.ts` | 164–173 | `updateResult()` — transitions to success or error |
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/components/tool-execution.ts` | 230–233 | State → bg color mapping: pending / error / success |

**Key insight:** Three colors (pending/success/error) give instant visual
feedback without reading text. Tools with custom renderers (bash, edit,
diff) get rich inline output; unknown tools fall back to generic JSON.

---


---

## F5. Footer — Token Stats + Context Pressure

> **Rank:** Effort: Low | Impact: Low | Order: 38

Color-coded context usage percentage. Red at 90%, yellow at 70%.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/components/footer.ts` | 21–30 | `formatTokens()` — k/M suffixes |
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/components/footer.ts` | 89–90 | `contextPercentValue` calculation |
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/components/footer.ts` | 113–116 | Stats: `↑input ↓output RcacheRead WcacheWrite $cost` |
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/components/footer.ts` | 126–137 | Context pressure: `> 90%` → red, `> 70%` → yellow |

**Key insight:** The footer is the agent's dashboard. Token counts track
cost, context percentage tracks capacity. Color-coded pressure means you
know when compaction is coming before it hits.

---


---

## F6. Tree Selector — Conversation Branch Navigation

> **Rank:** Effort: High | Impact: Low | Order: 51

Navigate branching conversation history with ASCII art, filters, and search.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/components/tree-selector.ts` | 27–37 | `FlatNode` — indent, connectors (├─/└─), gutters |
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/components/tree-selector.ts` | 39 | `FilterMode`: default, no-tools, user-only, labeled-only, all |
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/components/tree-selector.ts` | 51–65 | State: flatNodes, filterMode, activePathIds, foldedNodes |
| `ref/harnesses/pi-mono/packages/coding-agent/src/modes/interactive/components/tree-selector.ts` | 76–82 | Constructor: flatten → build active path → apply filter |

**Key insight:** When the user edits a previous message, the conversation
branches. The tree selector lets you navigate these branches visually.
Filter modes let you skip tool calls and see only user/assistant turns.

---


---

## F7. HTML Export — Session as Shareable Document

> **Rank:** Effort: High | Impact: Low | Order: 52

Export full session to self-contained HTML with theme colors and syntax
highlighting.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/export-html/index.ts` | 110–136 | `generateThemeVars()` — theme → CSS custom properties |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/export-html/index.ts` | 142–178 | `generateHtml()` — template + CSS + JS + session data (base64) |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/export-html/index.ts` | 182–228 | `preRenderCustomTools()` — TUI renderers → HTML for extension tools |
| `ref/harnesses/pi-mono/packages/coding-agent/src/core/export-html/index.ts` | 235–277 | `exportSessionToHtml()` — from SessionManager |

**Key insight:** Session data is base64-encoded to avoid escaping issues.
Built-in tools (bash, read, write, edit, ls) are rendered by the HTML
template directly; extension tools are pre-rendered via the TUI pipeline.
The export is a single file — no external dependencies.

---

# New Patterns from dissolved ref/ directories

18 additional patterns from 18 repos not covered in the original 41.

---

## A5. Progressive Skill Loading

> **Rank:** Effort: Low | Impact: Medium | Order: 25

Skills load progressively: name + description (~100 tokens) at session
start; full SKILL.md body (~5000 tokens) loads only when the agent
decides it's relevant. Auxiliary files in scripts/ and references/ load
on demand.

**Best practice:** Skills are not MCP servers and not tools. MCP defines
how an agent connects to external systems. Tools are the individual
functions an agent invokes. Skills define the workflow — what to do, in
what order, with what guardrails. In production, all three layers run
together: MCP for access, tools for actions, skills for behavior.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/enhancements/awesome-claude-skills/README.md` | 100 | `Skills load progressively. At session start, the agent sees only each skill's name and description — roughly 100 tokens per skill` |
| `ref/enhancements/awesome-claude-skills/README.md` | 100 | `The full SKILL.md body (typically under 5,000 tokens) loads only when the agent decides the skill is relevant` |
| `ref/enhancements/awesome-claude-skills/README.md` | 102 | `Skills are not MCP servers and not tools... Skills define the workflow` |

**Key insight:** This is the context budget optimization pattern. A single
agent can host hundreds of skills without bloating its context window
because each skill costs ~100 tokens until it's actually needed. The
three-layer model (MCP for access, tools for actions, skills for
behavior) is the cleanest separation of concerns I've found.

---

## A6. Skills Over Features (Install on Demand)

> **Rank:** Effort: Low | Impact: Medium | Order: 35

Ship the registry and infrastructure, not specific features. Channels
and providers installed on demand with `/add-<channel>` skills. No
feature you didn't ask for.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-platforms/nanoclaw/README.md` | 77 | `Installed on demand with /add-<channel> skills` |
| `ref/agent-platforms/nanoclaw/README.md` | 145 | `trunk ships the registry and the Chat SDK bridge, while the adapters themselves are skill-installed per fork` |
| `ref/agent-platforms/nanoclaw/README.md` | 73 | `Other providers are drop-in options: /add-codex, /add-opencode, /add-ollama-provider` |

**Key insight:** This is the Unix philosophy applied to agent features.
The core is minimal; everything else is a skill you install. This keeps
the codebase small enough to understand and safe to modify.

---

## B8. Container Isolation for Agents

> **Rank:** Effort: High | Impact: Medium | Order: 42

Agents run in Linux containers with filesystem isolation. Each agent
group has its own CLAUDE.md, its own memory, its own container, and
only the mounts you allow.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-platforms/nanoclaw/README.md` | 6 | `An AI assistant that runs agents securely in their own containers` |
| `ref/agent-platforms/nanoclaw/README.md` | 24 | `Claude agents run in their own Linux containers with filesystem isolation, not merely behind permission checks` |
| `ref/agent-platforms/nanoclaw/README.md` | 63 | `Agents run in Linux containers and they can only see what's explicitly mounted` |
| `ref/agent-platforms/nanoclaw/README.md` | 79 | `Per-agent workspace — each agent group has its own CLAUDE.md, its own memory, its own container` |
| `ref/agent-platforms/nanoclaw/README.md` | 82 | `Container isolation — agents are sandboxed in Docker, with optional micro-VM isolation or Apple Container` |

**Key insight:** Application-level security (allowlists, pairing codes) is
not enough. OS-level container isolation means bash commands run inside
the container, not on the host. This is the difference between "we
can't accidentally delete your files" and "we physically can't access
your files."

---

## C10. Kanban Board for Agent Work Planning

> **Rank:** Effort: High | Impact: Medium | Order: 44

Plan with kanban issues. Each workspace gives an agent a branch, a
terminal, and a dev server. Review diffs with inline comments. Switch
between 10+ coding agents.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/planning-pm/vibe-kanban/README.md` | 30–31 | `Plan with kanban issues — create, prioritise, and assign issues on a kanban board` |
| `ref/planning-pm/vibe-kanban/README.md` | 32 | `Run coding agents in workspaces — each workspace gives an agent a branch, a terminal, and a dev server` |
| `ref/planning-pm/vibe-kanban/README.md` | 33 | `Review diffs and leave inline comments — send feedback directly to the agent without leaving the UI` |
| `ref/planning-pm/vibe-kanban/README.md` | 35 | `Switch between 10+ coding agents — Claude Code, Codex, Gemini CLI, GitHub Copilot, Amp, Cursor, OpenCode` |

**Key insight:** The kanban board is the planning surface, the workspace
is the execution surface, and the diff review is the feedback surface.
This three-surface model (plan → execute → review) maps directly to the
"think with the model, plan with the code" principle.

---

## C11. Workspace Tool with Permission Modes

> **Rank:** Effort: Medium | Impact: Medium | Order: 39

Scope the agent to a directory with explicit permission lists. Read,
list, and search run freely; write, edit, delete, and shell require
human approval.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-frameworks/agno/README.md` | 67 | `Workspace(".") scopes the agent to the current directory. read, list, and search run freely; write, edit, move, delete, and shell require human approval` |
| `ref/agent-frameworks/agno/README.md` | 80 | `permission_mode="acceptEdits"` |

**Key insight:** This is the read/write permission split applied to agent
tools. Read-only operations are safe and fast; write operations need
human confirmation. The permission mode is per-tool, not per-agent,
so you can have fine-grained control without blocking the agent's
research phase.

---

## C12. One-Line Agent Setup

> **Rank:** Effort: Low | Impact: Low | Order: 40

A single prompt to a coding agent to bootstrap an entire project.
The agent clones, configures, and starts the dev environment.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/orchestration/deer-flow/README.md` | 88–91 | `Help me clone DeerFlow if needed, then bootstrap it for local development by following Install.md` |
| `ref/orchestration/deer-flow/README.md` | 52 | `One-Line Agent Setup` section header |

**Key insight:** The setup instructions are written for coding agents,
not humans. The agent handles platform detection, dependency
installation, and configuration. This is the "AI-native" setup
pattern — the first user of the documentation is an AI.

---

## D10. Autopilot Mode (Full Autonomous Execution)

> **Rank:** Effort: High | Impact: High | Order: 49

High-level task description, agent plans and executes autonomously
with subagent delegation.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/enhancements/oh-my-claudecode/README.md` | 97 | `/autopilot "build a REST API for managing tasks"` |
| `ref/enhancements/oh-my-claudecode/README.md` | 100 | `autopilot: build a REST API for managing tasks` — natural language shortcut |
| `ref/enhancements/oh-my-claudecode/README.md` | 314 | `/autopilot — Full autonomous execution` |

**Key insight:** Autopilot mode is the "fire and forget" pattern. The
user describes the goal; the agent plans, delegates to subagents,
and reports back. This is the highest-level abstraction over the
supervisor-worker pattern.

---

## D11. Self-Improving Agent Loop

> **Rank:** Effort: High | Impact: Medium | Order: 50

Agent creates skills from experience, improves them during use, nudges
itself to persist knowledge, and searches its own past conversations.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-platforms/hermes-agent/README.md` | 14 | `The self-improving AI agent... It creates skills from experience, improves them during use, nudges itself to persist knowledge` |
| `ref/agent-platforms/hermes-agent/README.md` | 21 | `Agent-curated memory with periodic nudges. Autonomous skill creation after complex tasks. Skills self-improve during use. FTS5 session search with LLM summarization for cross-session recall` |
| `ref/enhancements/everything-claude-code/README.md` | 162 | `Continuous learning v2 — Instinct-based learning with confidence scoring, import/export, evolution` |
| `ref/enhancements/everything-claude-code/README.md` | 563 | `/evolve — Cluster instincts into skills` |

**Key insight:** The learning loop has three stages: (1) extract patterns
from sessions into instincts, (2) cluster related instincts into skills,
(3) skills self-improve during use. The confidence scoring prevents
low-quality patterns from becoming skills. This is the continuous
improvement pattern applied to agent knowledge.

---

## E6. Agent Config Security Scanning

> **Rank:** Effort: Medium | Impact: Low | Order: 58

Scan CLAUDE.md, settings.json, MCP configs, hooks, and agent
definitions for vulnerabilities, misconfigurations, and injection risks.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/enhancements/everything-claude-code/README.md` | 686–690 | `AgentShield — Security Auditor... Scan your Claude Code configuration for vulnerabilities, misconfigurations, and injection risks` |
| `ref/enhancements/everything-claude-code/README.md` | 706 | `What it scans: CLAUDE.md, settings.json, MCP configs, hooks, agent definitions, and skills across 5 categories` |
| `ref/enhancements/everything-claude-code/README.md` | 708 | `The --opus flag runs three Claude Opus 4.6 agents in a red-team/blue-team/auditor pipeline` |

**Key insight:** The red-team/blue-team/auditor pipeline is the most
sophisticated security scanning pattern. The attacker finds exploit
chains, the defender evaluates protections, and the auditor synthesizes
both into a prioritized risk assessment. Adversarial reasoning, not
just pattern matching.

---

## F8. Multi-Channel Messaging Gateway

> **Rank:** Effort: High | Impact: Low | Order: 56

Single gateway process serving 20+ messaging platforms. Route
inbound channels to isolated agents. Cross-platform conversation
continuity.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-platforms/openclaw/README.md` | 26 | `Supported channels include: WhatsApp, Telegram, Slack, Discord, Google Chat, Signal, iMessage, BlueBubbles, IRC, Microsoft Teams, Matrix, Feishu, LINE, Mattermost, Nextcloud Talk, Nostr, Synology Chat, Tlon, Twitch, Zalo, Zalo Personal, WeChat, QQ, WebChat` |
| `ref/agent-platforms/openclaw/README.md` | 148 | `Local-first Gateway — single control plane for sessions, channels, tools, and events` |
| `ref/agent-platforms/openclaw/README.md` | 149 | `Multi-channel inbox — 20+ platforms` |
| `ref/agent-platforms/openclaw/README.md` | 150 | `Multi-agent routing — route inbound channels/accounts/peers to isolated agents` |
| `ref/agent-platforms/hermes-agent/README.md` | 14 | `talk to it from Telegram while it works on a cloud VM` |

**Key insight:** The gateway is the control plane, not the product. The
product is the assistant. This separation means you can add new channels
without changing the agent, and the agent can work across channels
with conversation continuity.

---

## F9. Agents as Production Services

> **Rank:** Effort: High | Impact: Low | Order: 54

Runtime with sessions, tracing, scheduling, and RBAC. Stateless,
session-scoped FastAPI backend. Manage from a single control plane.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-frameworks/agno/README.md` | 26 | `Agno is the runtime for agentic software. Use it to run agents as a production service` |
| `ref/agent-frameworks/agno/README.md` | 28 | `Build agents using any framework. Run them as production services with sessions, tracing, scheduling, and RBAC` |
| `ref/agent-frameworks/agno/README.md` | 33 | `Runtime — Serve agents in production via a stateless, session-scoped FastAPI backend` |
| `ref/agent-frameworks/agno/README.md` | 34 | `Control Plane — Test, monitor, and manage your system from the AgentOS UI` |
| `ref/agent-frameworks/agno/README.md` | 63 | `Serve via AgentOS → streaming, auth, session isolation, API endpoints` |

**Key insight:** The three-layer model (SDK → Runtime → Control Plane)
separates agent construction from agent operation. The runtime is
stateless and session-scoped, so it scales horizontally. The control
plane is the single pane of glass for monitoring and management.

---

## F10. Scheduled Automations

> **Rank:** Effort: High | Impact: Low | Order: 55

Built-in cron scheduler with delivery to any platform. Daily reports,
nightly backups, weekly audits — all in natural language, running
unattended.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-platforms/hermes-agent/README.md` | 22 | `Built-in cron scheduler with delivery to any platform. Daily reports, nightly backups, weekly audits — all in natural language, running unattended` |
| `ref/agent-platforms/hermes-agent/README.md` | 102 | `Cron Scheduling — Scheduled tasks with platform delivery` |

**Key insight:** The scheduler is part of the agent, not an external
cron job. The agent can message you on Telegram when a scheduled task
completes. Natural language scheduling means you say "every morning
at 9am" instead of writing a crontab.

---

## F11. Memory Compression

> **Rank:** Effort: High | Impact: Medium | Order: 45

Persistent memory compression system for context window optimization.
Save and load context across sessions automatically.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/memory-knowledge/claude-mem/README.md` | 48 | `Persistent memory compression system built for Claude Code` |
| `ref/enhancements/everything-claude-code/README.md` | 491 | `continuous-learning — Legacy v1 Stop-hook pattern extraction` |
| `ref/enhancements/everything-claude-code/README.md` | 492 | `continuous-learning-v2 — Instinct-based learning with confidence scoring` |

**Key insight:** Memory compression is the bridge between "the agent
remembers everything" and "the agent fits in the context window."
The compression happens at session boundaries, not mid-conversation,
so it doesn't disrupt the agent's reasoning.

---

## F12. Multi-Signal Memory Retrieval

> **Rank:** Effort: High | Impact: Medium | Order: 46

Semantic + BM25 keyword + entity matching scored in parallel and
fused. Single-pass ADD-only extraction — memories accumulate, nothing
is overwritten.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/memory-knowledge/mem0/README.md` | 57 | `Single-pass ADD-only extraction — one LLM call, no UPDATE/DELETE. Memories accumulate; nothing is overwritten` |
| `ref/memory-knowledge/mem0/README.md` | 60 | `Multi-signal retrieval — semantic, BM25 keyword, and entity matching scored in parallel and fused` |

**Key insight:** ADD-only means the memory is append-only — you never
lose information by overwriting. The multi-signal retrieval combines
three independent scoring methods, so even if semantic search misses
a keyword match, BM25 catches it. This is the "ensemble retrieval"
pattern.

---

## F13. Cross-Harness Parity

> **Rank:** Effort: Medium | Impact: Low | Order: 43

Same skills, agents, and configs work across Claude Code, Codex,
Cursor, Gemini CLI, and other agent harnesses.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/enhancements/everything-claude-code/README.md` | 41 | `Works across Claude Code, Codex, Cursor, OpenCode, Gemini, and other AI agent harnesses` |
| `ref/enhancements/everything-claude-code/README.md` | 118 | `Cross-harness parity — behavior tightened across Claude Code, Cursor, OpenCode, and Codex app/CLI` |
| `ref/enhancements/everything-claude-code/README.md` | 1461 | `Skills format (SKILL.md with YAML frontmatter) works across Claude Code, Codex, and OpenCode` |

**Key insight:** The SKILL.md format with YAML frontmatter is the
cross-harness standard. Skills are portable across all major agent
platforms. This is the "write once, run anywhere" pattern for agent
skills.

---

## F14. Continuous Learning / Instincts

> **Rank:** Effort: High | Impact: Medium | Order: 47

Auto-extract patterns from sessions into reusable instincts. Cluster
related instincts into skills. Confidence scoring prevents low-quality
patterns from becoming skills.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/enhancements/everything-claude-code/README.md` | 162 | `Continuous learning v2 — Instinct-based learning with confidence scoring, import/export, evolution` |
| `ref/enhancements/everything-claude-code/README.md` | 560 | `/instinct-status — View learned instincts` |
| `ref/enhancements/everything-claude-code/README.md` | 563 | `/evolve — Cluster instincts into skills` |
| `ref/agent-platforms/hermes-agent/README.md` | 21 | `Autonomous skill creation after complex tasks. Skills self-improve during use` |

**Key insight:** Instincts are the intermediate representation between
raw experience and polished skills. The evolution pipeline
(extract → score → cluster → skill) is the knowledge maturation
pattern. Confidence scoring is the quality gate that prevents noise
from becoming knowledge.

---

## F15. Tree Search Retrieval (Reasoning-based RAG)

> **Rank:** Effort: High | Impact: Medium | Order: 48

Hierarchical tree index + reasoning-based retrieval. No vector DB,
no chunking. Simulates how human experts navigate documents.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/memory-knowledge/PageIndex/README.md` | 50 | `A vectorless, reasoning-based RAG system that builds a hierarchical tree index from long documents` |
| `ref/memory-knowledge/PageIndex/README.md` | 51 | `It simulates how human experts navigate and extract knowledge from complex documents through tree search` |
| `ref/memory-knowledge/PageIndex/README.md` | 53–54 | `1. Generate a Table-of-Contents tree structure index 2. Perform reasoning-based retrieval through tree search` |
| `ref/memory-knowledge/PageIndex/README.md` | 39 | `No vectors, no chunking, and human-like retrieval` |

**Key insight:** Similarity ≠ relevance. Vector search finds documents
that are semantically similar; tree search finds documents that are
actually relevant. The tree index is the table of contents that an
LLM can reason over, not just match against.

---

## A7. AGENTS.md as Behavioral Contract

> **Rank:** Effort: Low | Impact: High | Order: 59

The `AGENTS.md` file IS the behavioral ruleset, not just documentation.
Every agent reads it first. It encodes the division of labor, command
reference, workflow rules, and anti-patterns in a single canonical file
that agents use as their executable spec.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-platforms/ruflo/AGENTS.md` | 8–18 | TL;DR box: orchestrator vs executor, search-before-start, store-after-success, never-stop-after-calling-orchestrator |
| `ref/agent-platforms/ruflo/AGENTS.md` | 29–36 | Critical rule: orchestrator tracks state, agent does the work — diagrammed as ASCII box |
| `ref/agent-platforms/ruflo/AGENTS.md` | 306–316 | Behavioral rules: 10-item list separating orchestrator vs executor responsibilities |
| `ref/agent-platforms/ruflo/AGENTS.md` | 328–342 | Decision criteria: when to use swarm vs skip swarm |
| `ref/enhancements/everything-claude-code/AGENTS.md` | 8–13 | Core Principles — Agent-First, Test-Driven, Security-First, Immutability, Plan Before Execute |
| `ref/enhancements/everything-claude-code/AGENTS.md` | 59–73 | Security Guidelines: `NEVER hardcode secrets`, 8-item pre-commit checklist |
| `ref/enhancements/everything-claude-code/AGENTS.md` | 100–105 | Mandatory TDD workflow — RED → GREEN → IMPROVE |
| `ref/agent-platforms/nanoclaw/CLAUDE.md` | 1–11 | STOP directive: conditional halt on merge conflict — behavioral interrupt pattern |
| `ref/agent-frameworks/agno/AGENTS.md` | 147–151 | "Never" directives: never create agents in loops, PostgreSQL in production |
| `ref/agent-frameworks/agno/AGENTS.md` | 234–243 | Explicit 6-item "Don't" list: design docs, f-strings, emojis, async, format/validate, PR descriptions |
| `ref/orchestration/cli-agent-orchestrator/examples/assign/analysis_supervisor.md` | 30–32 | DO / DO NOT for agent behavior: DO NOT run shell commands to wait, DO finish turn by stating dispatch |
| `ref/architecture-patterns/claude-coworker-model/codex-version/AGENTS.md` | 15–31 | Delegation rules: DO delegate analysis/generation; DO NOT delegate architecture/security decisions |
| `ref/agent-platforms/hermes-agent/AGENTS.md` | 804–823 | Multiple DO NOT directives: hardcoded paths, simple_term_menu, ANSI codes, cross-tool references |
| `ref/agent-frameworks/openai-agents-python/AGENTS.md` | 9–56 | Policies & Mandatory Rules with `$skill` invocation requirements |
| `ref/agent-frameworks/pydantic-ai/AGENTS.md` | 3–11 | Agent role/identity mandate: primary responsibility to project and users |
| `ref/agent-frameworks/adk-python/AGENTS.md` | 278–303 | DO / DON'T import rules, autoformat required before committing |

**Key insight:** AGENTS.md is executable documentation. The agent reads the
rules before any tool call. Behavioral rules (NEVER wait for orchestrator,
ALWAYS search memory before starting, ALWAYS store after success) are not
prompts — they're in a file the agent reads directly, making them auditable
and changeable without modifying agent code.

---

## A8. Two-Tier Install Model (Opt Into Complexity)

> **Rank:** Effort: Low | Impact: Medium | Order: 60

Ship a lite mode with zero filesystem footprint (slash commands only) and
a full mode with MCP server, hooks, daemon, and all features. Users opt
into complexity; the default path is zero-friction.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-platforms/ruflo/README.md` | 48–56 | Two-tier comparison table: Plugin mode (zero files, slash commands) vs CLI install (MCP server, hooks, daemon, 98 agents) |
| `ref/agent-platforms/ruflo/README.md` | 58–68 | Plugin path: marketplace add → slash commands only, no files in workspace |
| `ref/agent-platforms/ruflo/README.md` | 155–169 | CLI install path: full loop, 98 agents, 60+ commands, hooks, daemon |
| `ref/agent-platforms/ruflo/v3/docs/adr/ADR-100-cli-core-split-lazy-load.md` | 107 | Future "lite vs full" install differentiation becomes a real package boundary, not a documentation distinction |
| `ref/agent-frameworks/PraisonAI/README.md` | — | Python extras: `praisonai[claw]`, `[flow]`, `[ui]`, `[langfuse]`, `[acp]` — each adds capability group |
| `ref/agent-frameworks/openai-agents-python/README.md` | — | Optional extras: `openai-agents[voice]`, `[redis]` |
| `ref/agent-platforms/nanoclaw/README.md` | 71 | Skills over features: trunk = registry + infra only; channels and providers installed on demand via skills |
| `ref/agent-platforms/hermes-agent/README.md` | — | `optional-skills/` directory: heavier/niche skills NOT active by default |

**Key insight:** The plugin mode is a try-before-you-buy — users get value
instantly with no commitment. The full install is one command away. This
prevents the "I installed it and it changed my workspace" surprise that
drives uninstalls. Zero files = zero fear.

---

## D12. Orchestrator-Never-Executes (Ledger vs Executor)

> **Rank:** Effort: Medium | Impact: High | Order: 61

The coordinator agent is pure ledger — it tracks state, stores memory,
and routes coordination commands. It NEVER writes code, runs commands,
or creates files. The worker agent (Codex) does ALL execution. After
any coordination command, the agent MUST immediately continue working.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-platforms/ruflo/AGENTS.md` | 11–13 | `claude-flow = LEDGER (tracks state, stores memory, coordinates) / Codex = EXECUTOR (writes code, runs commands, creates files)` |
| `ref/agent-platforms/ruflo/AGENTS.md` | 29–36 | ASCII diagram: orchestrator vs executor role separation |
| `ref/agent-platforms/ruflo/AGENTS.md` | 70–100 | Anti-pattern: calling orchestrator then stopping; correct pattern: call → immediately continue working |
| `ref/agent-platforms/ruflo/AGENTS.md` | 306–316 | `NEVER wait for claude-flow to "do work" - it doesn't execute, YOU do` |
| `ref/orchestration/cli-agent-orchestrator/src/cli_agent_orchestrator/agent_store/code_supervisor.md` | 31 | `NEVER write code directly yourself. Your role is strictly coordination and supervision.` |
| `ref/orchestration/cli-agent-orchestrator/src/cli_agent_orchestrator/agent_store/code_supervisor.md` | 38–50 | Code Iteration Workflow: Supervisor assigns to Developer → passes to Reviewer → iterates until approved — never participates |
| `ref/agent-frameworks/autogen/python/packages/autogen-ext/src/autogen_ext/teams/magentic_one.py` | 58–62 | Orchestrator leads: high-level planning, directing agents, tracking progress — never executes |
| `ref/agent-frameworks/langgraph/libs/langgraph/langgraph/graph/state.py` | 891–939 | `add_conditional_edges()` — nodes act as pure routers returning next node name based on state, doing no work themselves |

**Key insight:** This is a stronger version of the supervisor pattern (D1).
The orchestrator's only job is coordination records — it returns instantly.
The agent must treat orchestrator calls as async fire-and-forget and
continue working immediately. This prevents the "orchestrator bottleneck"
where agents wait for coordination before proceeding.

---

## D13. Swarm Topology Selection (Use-Case-Driven Coordination)

> **Rank:** Effort: Medium | Impact: Medium | Order: 62

Explicit topology-to-use-case mapping: hierarchical (anti-drift), mesh
(peer-to-peer), star (central coordinator), ring (sequential), adaptive
(dynamic switching). Plus explicit "when to swarm" decision criteria.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-platforms/ruflo/AGENTS.md` | 412–421 | 6 topologies with use-case descriptions |
| `ref/agent-platforms/ruflo/AGENTS.md` | 328–342 | Decision criteria: swarm for multi-file/features/refactors; skip for single edits/simple fixes/docs |
| `ref/agent-platforms/ruflo/AGENTS.md` | 146–176 | Common swarm patterns by task type |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_round_robin_group_chat.py` | 16–17 | RoundRobin topology — sequential index-based speaker selection |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_selector_group_chat.py` | 50–52 | Selector topology — LLM-based next-speaker with retry |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_swarm_group_chat.py` | 15, 126 | Swarm topology — handoff-based routing between agents |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_magentic_one/_magentic_one_group_chat.py` | 36–44 | MagenticOne — planner-based topology with ledgers |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/0071-multi-agent-orchestration.md` | 55–64 | 5 orchestration types: Concurrent, Sequential, Handoff, GroupChat, MagenticOne |
| `ref/agent-frameworks-ts/voltagent/packages/core/src/workflow/chain.ts` | 111–117 | 13 step types in WorkflowChain: andThen, andAgent, andWhen, andAll, andRace, andBranch, andForEach, andDoWhile, andGuardrail, andSleep, andTap, andWorkflow |

**Key insight:** Topology selection is a cost-benefit decision, not a
one-size-fits-all. Hierarchical prevents agent drift (each agent has a
clear parent), mesh enables equal collaboration. The "when to swarm"
criteria prevents overhead for trivial tasks — a concrete heuristic that
agents can apply autonomously.

---

## D14. Consensus Mechanisms for Multi-Agent Decisions

> **Rank:** Effort: High | Impact: Medium | Order: 63

Byzantine, Raft, and Gossip consensus primitives for multi-agent
coordination. Each provides different guarantees: Raft for leader-based
decisions, Byzantine for fault-tolerant agreement, Gossip for epidemic
propagation.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-platforms/ruflo/AGENTS.md` | 434–435 | `byzantine-coordinator`, `raft-manager`, `gossip-coordinator` agent types |
| `ref/agent-platforms/ruflo/AGENTS.md` | 441–446 | Default config: `consensus: raft` |
| `ref/agent-platforms/ruflo/AGENTS.md` | 523–528 | Hive mind MCP tools: `hive-mind_init`, `hive-mind_spawn`, `hive-mind_broadcast` |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_selector_group_chat.py` | 232–308 | LLM-based speaker selection with iterative retry/correction loop — up to max_selector_attempts, fallback logic |
| `ref/agent-frameworks/autogen/python/packages/autogen-agentchat/src/autogen_agentchat/teams/_group_chat/_magentic_one/_magentic_one_orchestrator.py` | 300–400+ | Progress-ledger-based orchestration: stall tracking, self-reflection, re-plan on stall count exceed |
| `ref/agent-frameworks/langgraph/libs/langgraph/langgraph/graph/state.py` | 891–939 | `add_conditional_edges()` — state-based routing: path function reads state → returns next node(s) |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/0071-multi-agent-orchestration.md` | 605–626 | Abstract `GroupChatManager` with 4 decision hooks: should_request_user_input, should_terminate, select_next_agent, filter_results |

**Key insight:** Consensus mechanisms are the multi-agent equivalent of
voting (D3) but with formal guarantees. Raft gives you a single leader
that makes decisions — simple and fast. Byzantine consensus tolerates
untrusted/malicious agents. Gossip propagates information without a
central coordinator. Pick the right one based on trust level and
coordination frequency.

---

## D15. Agent Federation (Cross-Machine Zero-Trust)

> **Rank:** Effort: High | Impact: High | Order: 64

Agents on different machines, orgs, or cloud regions discover each other,
authenticate via mTLS + ed25519, and collaborate securely. PII stripped
before anything leaves the node. Behavioral trust scoring upgrades/
downgrades peers automatically.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-platforms/ruflo/README.md` | 244–264 | Federation concept: "Slack for agents" — shared workspaces across trust boundaries |
| `ref/agent-platforms/ruflo/README.md` | 269–275 | Capability table: zero-trust, PII gating, behavioral trust scoring |
| `ref/agent-platforms/ruflo/README.md` | 282–296 | Example: two teams sharing fraud signals without sharing customer data |
| `ref/agent-platforms/ruflo/README.md` | 312–322 | Claude Code vs +Ruflo comparison table |
| `ref/infrastructure/solace-agent-mesh/docs/docs/documentation/getting-started/architecture.md` | 8–10, 17–19 | Event broker routes A2A messages between components — no knowledge of each other's network location, language, or internal logic |
| `ref/infrastructure/solace-agent-mesh/docs/docs/documentation/getting-started/architecture.md` | 128–159 | A2A delegation flow: PeerAgentTool constructs task request with scope propagation; AgentCards for discovery; 6 topic patterns |
| `ref/infrastructure/solace-agent-mesh/docs/docs/documentation/components/proxies.md` | 8–13 | Proxy bridges: protocol translation between A2A over Solace mesh and A2A over HTTPS for cross-cloud/org federation |
| `ref/agent-platforms/nanoclaw/docs/isolation-model.md` | 3–68 | Three isolation levels for multi-agent wiring: shared session, same-agent-separate-sessions, separate-agents |
| `ref/agent-frameworks/semantic-kernel/docs/decisions/0071-multi-agent-orchestration.md` | 49–50, 442–449 | Runtime-agnostic design: actors can be local or distributed; Orleans/Dapr support for distributed deployment |

**Key insight:** Federation is A2A protocol taken to production — agents
don't just talk, they build trust over time via a scoring formula
(`0.4×success + 0.2×uptime + 0.2×threat + 0.2×integrity`). Untrusted
agents see discovery info only; trust upgrades require history, but
downgrades are instant.

---

## F16. Self-Learning MCP Protocol (Search-Execute-Store Loop)

> **Rank:** Effort: Medium | Impact: High | Order: 65

Before every task: `memory_search` (score > 0.7 = use pattern, 0.5–0.7 =
adapt). After every success: `memory_store`. The learning loop is embedded
as MCP tools, not an afterthought.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-platforms/ruflo/AGENTS.md` | 14–18 | TL;DR rules: `ALWAYS search memory BEFORE starting` / `ALWAYS store patterns AFTER success` |
| `ref/agent-platforms/ruflo/AGENTS.md` | 530–547 | Self-learning workflow: search before → store after, with scoring thresholds |
| `ref/agent-platforms/ruflo/AGENTS.md` | 549–561 | Full MCP learning workflow: Learn → Coordinate → Execute → Remember |
| `ref/agent-platforms/ruflo/AGENTS.md` | 598–602 | Vector search tips: score > 0.7 = strong match, 0.5–0.7 = partial, store DETAILED values |
| `ref/enhancements/everything-claude-code/README.md` | 162–163 | Continuous learning v2 — Instinct-based learning with confidence scoring, import/export, evolution |
| `ref/enhancements/everything-claude-code/README.md` | 716–728 | CLI commands: /instinct-status, /instinct-import, /instinct-export, /evolve |
| `ref/agent-platforms/hermes-agent/README.md` | 14 | Self-improving agent: creates skills from experience, improves during use, searches past conversations |
| `ref/agent-platforms/hermes-agent/README.md` | 21 | Agent-curated memory with periodic nudges — FTS5 session search with LLM summarization |
| `ref/agent-platforms/hermes-agent/website/docs/user-guide/features/curator.md` | 9, 19–24 | Curator: background maintenance for agent-created skills, auto-transitions (active → stale → archived), LLM review |
| `ref/memory-knowledge/mem0/README.md` | 56–61 | Single-pass ADD-only extraction: one LLM call, no UPDATE/DELETE. Multi-signal retrieval (semantic + BM25 + entity) |
| `ref/memory-knowledge/mem0/mem0/memory/main.py` | 609–610, 706 | `add()` stores new memories; `search()` searches before generating |

**Key insight:** The learning loop is a protocol, not a feature. It has
four phases — LEARN (search with scoring), COORDINATE (set up swarm),
EXECUTE (do the work), REMEMBER (store with key+value+namespace). The
scoring threshold is a concrete heuristic the agent uses autonomously.
This makes learning deterministic and auditable, not stochastic.

---

## F17. Background Workers (Auto-Triggered Autonomous Tasks)

> **Rank:** Effort: High | Impact: Medium | Order: 66

12 auto-triggered workers (audit, optimize, test-gap detection, security
scan) that run autonomously without human initiation. Triggered by hooks,
cron, or event conditions.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-platforms/ruflo/README.md` | 189 | `12 auto-triggered workers (audit, optimize, testgaps, etc.)` |
| `ref/agent-platforms/ruflo/AGENTS.md` | 388–396 | Hook commands: pre-task, post-task, route, session-start, session-end, worker dispatch |
| `ref/agent-platforms/hermes-agent/cron/scheduler.py` | 856–870, 975–1018 | Full cron scheduler: isolated cron sessions, toolset resolution, 3-minute hard interrupt, 600-second timeout |
| `ref/agent-platforms/hermes-agent/cron/jobs.py` | 124–170 | Schedule parser: duration ("30m"), "every" phrases, cron expressions ("0 9 * * *"), ISO timestamps |
| `ref/agent-platforms/nanoclaw/src/modules/scheduling/index.ts` | 1–30 | Scheduling module: one-shot and recurring tasks, DB-backed, sweep-based execution |
| `ref/agent-platforms/nanoclaw/src/host-sweep.ts` | — | 60s sweep: stale detection, due-message wake, recurrence processing |
| `ref/agent-platforms/nanoclaw/README.md` | 80 | Scheduled tasks — recurring jobs that run Claude and message you back |
| `ref/orchestration/cli-agent-orchestrator/README.md` | 320–332 | Flow scheduling: `cao flow add` with cron expressions, conditional gating scripts |
| `ref/agent-platforms/openclaw/src/tasks/task-registry.maintenance.ts` | 24–67, 1069–1094 | Background sweeper: 60s interval, concurrent-sweep guard, expired state pruning |

**Key insight:** Background workers are the cron pattern (F10) generalized
to event-driven triggers. Workers fire on hooks (pre-task, post-task,
session events), not just time. Each worker has a specific trigger
condition — no polling, no manual invocation.

---

## F18. Plugin Taxonomy (Domain-Organized Plugin Registry)

> **Rank:** Effort: Low | Impact: Medium | Order: 67

32 plugins organized by functional domain: Core & Orchestration, Memory &
Knowledge, Intelligence & Learning, Code Quality & Testing, Security &
Compliance, Architecture & Methodology, DevOps & Observability, Extensibility,
Domain-Specific.

**References:**

| File | Lines | What |
|------|-------|------|
| `ref/agent-platforms/ruflo/README.md` | 74–153 | 32 plugins across 8 domains with descriptions |
| `ref/agent-platforms/ruflo/README.md` | 76–85 | Core & Orchestration: swarm, autopilot, loop-workers, workflows, federation |
| `ref/agent-platforms/ruflo/README.md` | 88–96 | Memory & Knowledge: agentdb, rag-memory, rvf, ruvector, knowledge-graph |
| `ref/agent-platforms/ruflo/README.md` | 124–128 | Architecture & Methodology: adr, ddd, sparc |
| `ref/agent-platforms/openclaw/extensions/` | — | 132 extension entries across channel, provider, memory, tool plugin types — full SDK boundary at `src/plugin-sdk/` (462 files) |
| `ref/agent-platforms/openclaw/src/plugin-sdk/AGENTS.md` | 3–4 | Plugin SDK is the public contract between plugins and core: channel-contract, provider-entry, memory-backend contracts |
| `ref/orchestration/cli-agent-orchestrator/src/cli_agent_orchestrator/plugins/` | — | CaoPlugin base class + @hook decorator + registry. Single plugin type: observer-only Python extensions |
| `ref/agent-platforms/hermes-agent/plugins/` | — | General plugins (lifecycle hooks, tools, CLI) + memory-provider plugins (8 backends: honcho, mem0, supermemory, etc.) |
| `ref/agent-platforms/hermes-agent/skills/` | — | 25 skill categories: apple, autonomous-ai-agents, creative, devops, email, github, mcp, mlops, research, security, etc. |
| `ref/agent-platforms/nanoclaw/CONTRIBUTING.md` | 24–95 | 4 skill types: feature (branch-based), utility (with code), operational (instruction-only), container (agent runtime) |

**Key insight:** A flat plugin list is hard to browse. Domain organization
lets users discover plugins by job-to-be-done, not by name. The taxonomy
itself is a design tool — if a new plugin doesn't fit an existing domain,
it highlights a capability gap. This is the Unix philosophy applied to
plugin organization: do one thing well, and organize by what that thing is.

