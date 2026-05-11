![Coworker logo](assets/coworkers-logo.png)

# Coworker Skill Ecosystem

This repository contains reusable coworker skills for multi-provider agent workflows.

The main pieces are:
- `skills/coworker-main/`: shared Python wrappers and library code
- `skills/`: installable skills built on top of the shared engine
- `.cowork/`: local project state, memory, and decision records
- `AGENTS-coworker.md`: reusable instructions for repositories that adopt these skills

## What It Does

The skills in this repo let a primary agent call other providers for bounded work such as:
- targeted code analysis
- code generation
- multi-provider brainstorming
- structured voting
- iterative refinement
- project health checks against a local vision document

The design goal is straightforward:
- keep delegated work bounded
- preserve local project memory
- make decisions traceable
- keep provider-specific wrapper logic in one place

## Setup Prompt

If you want an agent to do the initial project setup, give it a direct prompt like this:

> Initialize Coworker for this repository. Use the shared runtime in `skills/coworker-main/scripts/` to create the local `.cowork/` state, start the background worker, and then configure the providers we actually plan to use.

That is intentionally plain:
- initialize local coworker state
- start the worker
- configure providers
- avoid unnecessary repo-wide changes

## Common Use Cases

- Add a bounded feature and have `coworker-task` generate tests, docs, or scaffolding with verification output.
- Run `coworker-ask` over a few files when you want a second pass on a bug, refactor, or behavior question.
- Use `coworker-brainstorm` when you need two or more technical approaches compared before implementation.
- Use `coworker-vote` when you want explicit provider ballots on a proposal or design choice.
- Use `coworker-grillme` to turn a vague request into a short dependency-ordered set of clarifying questions.
- Use `coworker-vision-check` to compare current repo state against `.cowork/VISION.md`.
- Use `coworker-meeting` or `coworker-iterate` when one-shot delegation is not enough and you need multi-round refinement.

## Included Skills

| Skill | Purpose |
| :--- | :--- |
| `coworker-ask` | Targeted analysis over a bounded set of files. |
| `coworker-task` | Bounded file generation such as tests, docs, configs, and scaffolding. |
| `coworker-brainstorm` | Parallel design exploration across multiple providers. |
| `coworker-vote` | Weighted approval or rejection ballots with rationale. |
| `coworker-vision-check` | Audit current repo state against `.cowork/VISION.md`. |
| `coworker-grillme` | Turn a vague task into a dependency-ordered question tree. |
| `coworker-iterate` | Repeat a bounded task across multiple rounds. |
| `coworker-meeting` | Structured multi-agent dialogue. |
| `coworker-search` | Search the local coworker memory store. |

## Install

### Drop Folder

`DROP_TO_SKILLS_FOLDER/` is the portable distribution directory.

Copy its contents into your global agent skills directory, for example:
- `~/.gemini/skills/`
- `~/.codex/skills/`
- another tool-specific skills directory with the same layout

### Optional Global Installers

If you want the helper install scripts:
- macOS/Linux: `bash install.sh`
- Windows PowerShell: `.\install.ps1`

## Provider Requirements

Install at least one supported backend and make sure it is available on `PATH`:
- Gemini: `npm install -g @google/gemini-cli`
- Codex: `npm install -g @openai/codex-cli`
- Opencode: `brew install opencode-go/tap/opencode`
- Ollama: install from `https://ollama.com`

## Using It In A Project

1. Add the skill bundle to your agent's skills directory.
2. Copy the reusable policy block from `AGENTS-coworker.md` into the target repository's `AGENTS.md`.
3. Initialize `.cowork/` for that repository.
4. Configure the providers you want to use.

In this repo, the shared runtime lives under `skills/coworker-main/scripts/`.

## Development Notes

- Add new skills under `skills/<skill-name>/`.
- Keep provider wrapper logic in `skills/coworker-main/scripts/`.
- Follow the established `SKILL.md` format used in the existing skill directories.
- Keep `AGENTS-coworker.md` aligned with any delegation-rule changes.

## Status

This is an actively developed skill bundle. The repo includes both the reusable drop-folder payload and the source used to build and test it.
