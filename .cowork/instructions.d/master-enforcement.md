---
id: master-enforcement
schema: instruction
title: "Mandatory Vault Enforcement"
status: active
tags: [self-learning, sentinel]
---
### Primary Agent (Master) Vault Enforcement
- You MUST never call internal library mutation functions (`update_consensus`, `safe_file_write`) without an active session.
- If no session is active, you MUST start one using `log_session` or the `activate_session` context manager before proceeding.
- You MUST always perform a `CoworkSearch` before any code generation or design task to ground your work in the latest 'Ground Truth'.
- Failure to follow these rules will result in a `SessionEnforcementError` at runtime.
