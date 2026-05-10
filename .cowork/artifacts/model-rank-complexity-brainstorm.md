# Design Doc: Model Tier Selection by Task Complexity

## Proposed Approach

**Phase 1: Tiered Role Expansion** (immediate) + **Phase 2: Leaderboard-Guided Fallback** (next).

Codex analyzed the current static architecture (`detect_mode` → `get_model_for_role` → hardcoded model) and concluded the smallest, safest delta is to expand the role namespace from `ask-codex` / `task-codex` to `ask-codex-simple`, `ask-codex-medium`, `ask-codex-hard` (and likewise per provider). A new `classify_complexity(prompt, paths, mode)` function in `coworker_lib.py` sits between `detect_mode()` and `get_model_for_role()`, allowing existing wrappers to gain adaptive model selection without rewriting their provider-specific CLI logic.

Phase 2 layers `LeaderboardEngine` on top as an *optional fallback* when config does not define a concrete model for a tier, ensuring the system still improves as new models are installed or benchmarks shift, without letting stale ELO scores override explicit human policy.

---

## Architecture

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────────┐
│  Skill Wrapper  │────▶│  detect_mode()   │────▶│ classify_complexity │
│ (ask-/task-*)   │     │  (ask vs task)   │     │  (simple/medium/hard)│
└─────────────────┘     └──────────────────┘     └─────────────────────┘
                                                           │
                           ┌───────────────────────────────┘
                           ▼
              ┌────────────────────────┐
              │ get_model_for_role()   │
              │  role = f"{mode}-{provider}-{complexity}"
              └────────────────────────┘
                           │
           ┌───────────────┼───────────────┐
           ▼               ▼               ▼
    ┌────────────┐  ┌─────────────┐  ┌──────────────┐
    │  Explicit  │  │ Config JSON │  │ Leaderboard  │
    │   --model  │  │ / Profiles  │  │   Fallback   │
    │   (wins)   │  │  (default)  │  │  (optional)  │
    └────────────┘  └─────────────┘  └──────────────┘
```

### Components & Boundaries

| Component | Responsibility | Isolation Rule |
|-----------|---------------|----------------|
| `classify_complexity` | Heuristic or prompt-based complexity scoring. Returns `simple` / `medium` / `hard`. | Lives in `coworker_lib.py`; knows nothing about providers. |
| `get_model_for_role` | Unchanged contract: `role → model_key → concrete model`. | Reads only config/profiles; no network calls. |
| `resolve_model_for_dispatch` *(Phase 2)* | Merges explicit override, config tier, and leaderboard discovery into an ordered candidate list. | Centralized in `coworker_lib.py`; provider-agnostic. |
| Skill Wrappers (`ask-*`, `task-*`) | Wire resolved model into provider-specific CLI (`-m`, `--model`). | Each wrapper handles its own flag syntax; never reaches into resolution logic. |

---

## Data Flow

1. **Prompt enters wrapper** → wrapper calls `detect_mode(prompt)` → returns `"ask"` or `"task"`.
2. **Complexity classification** → `classify_complexity(prompt, paths, mode)` inspects prompt length, verb intensity, file count, and any explicit user hints (e.g., `--complexity hard`) → returns tier string.
3. **Role resolution** → wrapper builds `role = f"{mode}-{provider}-{complexity}"` and calls `get_model_for_role(role, provider, default="")`.
4. **Config lookup** → `get_model_for_role` scans `.cowork/config.json` then global `config.json` for `roles[role]` → `models[provider][model_key]`.
5. **Phase 2 fallback** → If config returns empty, `resolve_model_for_dispatch` queries `LeaderboardEngine.discover_local_models()` → filters to provider → ranks by `get_model_score()` → picks highest-ranked model that matches the tier intent (e.g., `simple` → cheapest flash/mini variant, `hard` → top ELO).
6. **Dispatch** → wrapper receives final model string (or ordered fallback list) and appends it to the provider CLI command.

---

## Error Handling

| Failure Mode | Cause | Mitigation |
|--------------|-------|------------|
| **False complexity classification** | `detect_mode()` is shallow; a hard debugging prompt may lack task verbs and land in `ask-simple`. | Explicit `--model` always wins. Default unknown prompts to `medium`, not `simple`. Log chosen complexity in session artifacts so misclassifications are auditable. |
| **Config drift / missing tier role** | `roles` points at a `model_key` not present in `models`. | Add strict validation: if a resolved tier role has no concrete model and no leaderboard fallback is enabled, emit `[CONFIG ERROR]` with exit code `2` rather than silent fallback. |
| **Stale rankings** | `LeaderboardEngine` caches LMArena data; new/renamed models return baseline `1000`. | Treat leaderboard as tie-breaker, not source of truth. Prefer explicit config/profiles first. Refresh cache asynchronously, never block dispatch on it. |
| **Provider unavailability** | Discovery says a model exists, but runtime request fails (rate limit, deprecation). | `resolve_model_for_dispatch` returns an **ordered candidate list**, not a single model. On provider failure, retry once with next candidate before surfacing `[PROVIDER ERROR]`. |
| **Cost explosion** | Highest ELO is rarely cheapest; automatic "best" selection can burn budget. | Tier policy must encode *budget intent*, not just "best score". Config should map `simple → flash/mini`, `medium → balanced`, `hard → top-ranked`. Leaderboard filters by tier intent before scoring. |
| **Isolation breakage** | Over-unifying model dispatch into one generic layer leaks provider assumptions (e.g., `opencode` `-m` vs `codex` `--model` semantics). | Centralize only **model resolution** in `coworker_lib.py`. Keep provider-specific flag wiring in each wrapper. |

---

## Test Strategy

1. **Unit tests for `classify_complexity`**
   - Prompts with task verbs → `task` mode.
   - Long multi-file architecture prompts → `hard`.
   - One-line questions → `simple`.
   - Explicit `--complexity` override → respected regardless of heuristic.

2. **Unit tests for `get_model_for_role` with tiered roles**
   - Config defines `roles["ask-codex-hard"] = "o3"` → resolves correctly.
   - Missing tier role with fallback disabled → `[CONFIG ERROR]` exit 2.
   - Missing tier role with Phase 2 enabled → falls back to leaderboard-ranked candidate.

3. **Integration tests per wrapper**
   - Mock `classify_complexity` returning each tier; assert the correct `-m` / `--model` flag is passed to the provider CLI.
   - Assert `--model` explicit arg bypasses entire complexity pipeline.

4. **Regression test for `auto_swarm`**
   - Ensure `brainstorm-coworkers.py --auto-swarm` continues to use `LeaderboardEngine` for *provider selection*, while the new tier logic handles *model selection within* a provider.

---

## Ambiguity Callout

1. **Complexity classifier implementation**: The heuristic rules for `classify_complexity` are not yet defined. Should it be regex-based (prompt length, verb intensity), or should we eventually use a lightweight local model/embedding? *User confirmation needed on whether to ship a rule-based v0 or invest in a smarter classifier.*
2. **Tier-to-model mapping semantics**: The config schema currently has empty `models` and `roles`. We need to decide whether tier aliases (e.g., `simple`, `medium`, `hard`) are universal across all providers or per-provider. *Recommend universal alias keys with per-provider concrete mappings.*
3. **Profile-first vs JSON-first**: Decision [d210] (Agent Profiles as Markdown) is in flight. If profiles become the canonical config layer, Phase 2 should target frontmatter keys in `.cowork/profiles/*.md` rather than expanding `config.json`. *This design is compatible with either path, but implementation order should align with d210.*
4. **Cost/budget policy**: There is no existing cost-tracking infrastructure. "Budget intent" in tier policy is currently a logical concept, not enforced. *A future hardening mission should add token/cost estimates before auto-selecting expensive models.*

---

*Synthesized from codex analysis. Opencode run produced no actionable output (empty stdout after preview); per the Brainstorm skill's Single-Agent Fallback rule, synthesis proceeds from the survivor.*
