---
name: coworker-main
description: Core engine and Python scripts for the coworker skill ecosystem.
disable-model-invocation: true
---

# Coworker Main

## Purpose
This directory contains the shared library (`coworker_lib.py`) and the executable Python wrappers used by all other `coworker-*` skills. 

## Structure
- `coworker_lib.py`: Shared logic for project discovery, config loading, and subprocess execution.
- `ask-*.py`: Analysis wrappers for Gemini, Ollama, Opencode, and Goose.
- `task-*.py`: Boilerplate generation wrappers.
- `coworker-decide.py`: Record formal decisions in the consensus ledger.
- `coworker-search.py`: Search the .cowork vault using SQLite FTS5.
- `brainstorm-coworkers.py`: Orchestrator for parallel multi-provider brainstorming.

## Installation
To use these tools globally, copy this `coworker-main` folder and any specific `coworker-<task>` folders into your global skills directory (e.g., `~/.gemini/skills/`). The skills are designed to find each other as siblings.
