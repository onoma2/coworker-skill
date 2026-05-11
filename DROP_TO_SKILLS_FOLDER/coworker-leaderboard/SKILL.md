---
name: coworker-leaderboard
description: Rank and evaluate locally available coworker models against public benchmarks.
disable-model-invocation: true
---

# Coworker Leaderboard

Rank and evaluate models available via your local providers based on public benchmarks.

## Instructions

1.  **Discovery**: Run `python3 skills/coworker-main/scripts/coworker-leaderboard.py`. This script automatically identifies models available on your system and cross-references them with the latest LMArena (LMSYS) Elo ratings.
2.  **Analysis**: Use the ranked list to identify high-capacity models for critical tasks (Elo > 1300) and efficient models for analysis.
3.  **Action**: If the ranking suggests better models are available than what is currently configured, use the `coworker-config` skill to update your project settings.

## Metadata
- **Rigor**: Fact-Based
- **Source**: LMArena (LMSYS)
- **Dependencies**: coworker-main, Internet access (for latest CSV)
