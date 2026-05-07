---
name: coworker-vision-check
description: Audit project health, drift, and scope creep against the project's .cowork/VISION.md manifest.
disable-model-invocation: true
---

# Coworker Vision Check

## Purpose
Use multiple coworkers (e.g., gemini, ollama) to detect deviation from the product's core intent. It computes Parity, Drift, and Scope Creep metrics to keep the project on track.

## Prerequisites
- Python 3
- `.cowork/VISION.md` exists and is updated.
- `../coworker-main/scripts/coworker-vision-check.py` exists.

## Workflow (Project Health / Vision Audit)
1. Ensure `.cowork/VISION.md` exists.
2. Run the specialized vision check script:

```bash
python3 ../coworker-main/scripts/coworker-vision-check.py \
  [--paths <files...>] \
  [--providers gemini ollama]
```

3. Review the generated metrics:
   - **Parity**: How well the implementation matches the vision.
   - **Drift**: How much the plan has deviated from the soul of the project.
   - **Creep**: Unplanned feature expansion.

4. If metrics are low (Parity < 0.85) or Drift is high (> 0.15), trigger a `coworker-meeting` to align the team.

## Output
- Human-readable report: `grill-report.md` in the session history.
- Machine-readable state: `grill-state.json` in the session history.
