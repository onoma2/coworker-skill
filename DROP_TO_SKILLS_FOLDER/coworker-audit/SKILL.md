---
name: coworker-audit
description: Delegate security, performance, or style audits across multiple files to external agents, then synthesize findings into actionable fix lists. Depends on coworker-brainstorm skill.
disable-model-invocation: true
---

# Coworker Audit

## Purpose
Delegate deep code audits to both `opencode` and `goose` to identify vulnerabilities, performance bottlenecks, or style violations without loading the entire code path into the primary agent's context.

## Prerequisites
- Python 3
- `coworker-brainstorm` skill available (standard location or relative paths)

## When To Use
- User asks "audit this module for security issues" or "check for memory leaks."
- Need to scan 3-7 files for a specific anti-pattern or bug class.
- Want a "second opinion" from two independent agents before a major refactor or release.

## Do Not Use
- Tiny audits where local reading is faster.
- Audits requiring live runtime data or complex environment state.
- Safety-critical decisions without subsequent local verification of the findings.

## Blocking Rule
- Treat the coworker run as a blocking step.
- Wait for both terminal outputs before reasoning locally.
- Do not start fixing bugs while `coworker-audit` is still active.

## Pattern Analysis (Systematic Debugging)
To reduce false positives and ensure high-rigor findings:
- Coworkers MUST identify **working examples** of the same pattern elsewhere in the codebase.
- Findings MUST explain exactly how the target code deviates from the "known good" pattern.
- If no working example exists, the coworker must reference a specific industry standard or official documentation.

## Structured Severity Taxonomy
All findings MUST be classified with one of the following severity levels:
- **Critical**: Exploitable security flaw, guaranteed data loss, or unrecoverable corruption.
- **High**: Likely failure under load, significant auth bypass, or major performance regression.
- **Warning**: Deviations from best practice, missing edge-case handling, or maintainability risk.
- **Suggestion**: Style nit, optional optimization, or minor readability improvement.
Findings without an explicit severity label are considered malformed and MUST be filtered out during synthesis.

| Severity | Meaning | Example |
|----------|---------|---------|
| **Critical** | Exploitable vulnerability, data loss, or guaranteed runtime crash in the default path | SQL injection, unhandled panic in request handler, credential leak |
| **High** | Bug or weakness likely to cause incorrect behavior under common conditions | Race condition on shared state, incorrect auth check, resource leak |
| **Warning** | Deviations from best practice, missing edge-case handling, or maintainability risk | Dead code, missing input validation on secondary paths, inconsistent error handling |
| **Suggestion** | Style nit, optional optimization, or minor readability improvement | Naming inconsistency, missing docstring, unused import |

Findings without a severity tag are considered ungraded and should be treated with low confidence.

## Adversarial Stance
Audits MUST be performed with a **skeptical stance**:
- Assume the change can fail in subtle, high-cost ways.
- Do not give credit for good intent or likely follow-up work.
- Prioritize the **Attack Surface**:
    - Auth, permissions, and trust boundaries.
    - Data loss, corruption, and state changes.
    - Rollback safety, retries, and idempotency.
    - Race conditions, stale state, and re-entrancy.
    - Observability gaps.

## File Selection Rule
...
## Workflow
1. Identify the audit target (Security, Performance, Style, or Bug Class).
2. Run the dual-coworker brainstorm script with a pattern-focused, adversarial prompt:

```bash
python3 ../coworker-main/scripts/brainstorm-coworkers.py \
  --paths <files...> \
  --question "Audit these files for <Type of Audit> with an ADVERSARIAL STANCE. 1. Locate working examples of this logic in the codebase for comparison. 2. Prioritize the ATTACK SURFACE (auth, data loss, race conditions, partial failure). 3. Identify specific issues with file and line references. 4. Explain impact and concrete recommendations. DO NOT invent files, lines, or code paths you cannot support from the context." \
  [--dir <working-dir>]
```

3. Wait for both coworker runs to complete or fail.
4. Read both sets of findings.
5. Synthesize locally:
   - **Deduplicate:** Merge identical findings from both agents.
   - **Cross-Validate:** Highlight issues identified by both agents as high-confidence.
   - **Filter:** Discard findings that lack a clear comparison to a working pattern or reference.
6. Present the synthesized audit report to the user.

## Output Rule
- Do not dump raw coworker output.
- Present findings in a structured table or list: `File:Line | Severity | Issue | Pattern Deviation | Recommendation`.
- Explicitly state if an agent failed, making the audit "one-sided."

## Notes
- This skill leverages the `coworker-brainstorm` infrastructure to ensure two independent perspectives.
- High-severity findings should be manually verified by the primary agent using `read_file` before suggesting a patch.
