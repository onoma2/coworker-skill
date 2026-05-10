---
name: coworker-worktree
description: Manage git worktrees for isolated agent execution and safe convergence via a staging area.
disable-model-invocation: true
---

# Coworker Worktree

## Purpose
Provides environment isolation for multi-agent swarms using `git-worktree`. This ensures that each agent has its own working directory, preventing file-system collisions during parallel tasks. Changes are behaviorally verified in the worktree before being submitted to a central staging area for safe integration.

## Prerequisites
- Git 2.5+ (for worktree support)
- Python 3
- `../coworker-main/scripts/coworker-worktree.py` exists

## When To Use
- Running multi-agent swarms (`Star` or `Flat` topologies) where multiple agents might edit files simultaneously.
- Complex refactors where you want to keep the main branch clean until all changes are behaviorally verified.
- Parallelizing multiple independent tasks.

## Workflow

### 1. Initiation (Plan/Sync)
Create isolated worktrees for the swarm members:
```bash
python3 ../coworker-main/scripts/coworker-worktree.py new create <task-name> --branch coworker/<task-name>
```

### 2. Execution (Isolated)
Run the coworkers inside their respective worktrees. They write session logs and code changes to their local working directory.

### 3. Submission (Staging)
From within the worktree, submit the behaviorally verified changes to the main repository's staging area:
```bash
python3 ../coworker-main/scripts/coworker-worktree.py submit \
  --task-id <task-id> \
  --provider <agent-name> \
  --transcript-file .cowork/artifacts/<session-id>/verification_transcript.md \
  --files <files-touched...>
```

### 4. Integration (Convergence)
From the main repository, integrate the staged patches:
```bash
python3 ../coworker-main/scripts/coworker-worktree.py integrate <task-id>
```
The integration engine will:
1. Apply the patch using `git apply --3way`.
2. **Re-run all verification commands** from the transcript.
3. Stage/Commit on success, or Reject and record a gap in the ledger on failure.

### 5. Cleanup
Remove the worktrees after integration:
```bash
python3 ../coworker-main/scripts/coworker-worktree.py remove <task-name>
```

## Notes
- **Verification Transcript**: Mandatory for integration. Use the `<verification_command>` tag in agent output.
- **Divergence**: If the main branch advances, use `git rebase` in the worktree before submitting.
