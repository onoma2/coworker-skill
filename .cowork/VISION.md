# Product Vision: Coworker Skill Ecosystem

<intent id='v1' priority='P0'>
Enable calling independent AI providers (Opencode, Goose, Ollama, Gemini) as headless coworkers with zero-setup portability (drop-in folders).
</intent>

<intent id='v2' priority='P0'>
Maintain a persistent communication history and consensus ledger within the repository (.cowork/) for human review and agent recall.
</intent>

<intent id='v3' priority='P1'>
Implement advanced multi-agent communication schemas (Vote, Iterate, Meeting) to reach high-rigor technical decisions.
</intent>

<intent id='v4' priority='P1'>
Implement project health auditing (Grill Me) to detect drift, creep, and goal alignment using the product vision as ground truth.
</intent>

<constraint id='c1'>
No external databases or complex server-side infrastructure; persistence must be local filesystem-based.
</constraint>

<constraint id='c2'>
Maintain "drop-folder" portability; adding a skill should never require a complex installation script or global configuration.
</constraint>

<metrics_thresholds>
- Parity Min: 0.85
- Drift Max: 0.15
- Scope Creep Max: 0.10
</metrics_thresholds>
