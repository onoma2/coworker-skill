---
name: coworker-config
description: Configure AI provider models and role mappings for the current project.
disable-model-invocation: true
---

# Coworker Config

Configure AI provider models and roles for the project.

## Instructions

1.  **Discovery**: Run `python3 skills/coworker-main/scripts/coworker-config-helper.py` to identify currently configured models and discover available models from providers like Ollama and Opencode.
2.  **Selection**: Use the `ask_user` tool to present the available models to the user. Organize the configuration by provider.
3.  **Role Mapping**: Let the user assign specific models to roles like `ask-gemini`, `task-codex`, etc.
4.  **Persistence**: Update the `.cowork/config.json` file in the project root with the new model assignments and role mappings.
5.  **Verification**: Confirm the new configuration by calling `load_config()` from `coworker_lib.py`.

## Metadata
- **Rigor**: High (Vault configuration)
- **Dependencies**: coworker-main, AI provider CLIs
