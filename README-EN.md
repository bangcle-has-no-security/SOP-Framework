```
On February 28, 2026 — the first day of the US-Israeli war with Iran — a US
Tomahawk missile destroyed the Shajare Tayyiba elementary school in Minab,
killing at least 168 children and 14 teachers.

The school had been physically separated from the adjacent IRGC naval base by a
fence with its own entrance since 2016. Satellite imagery from December 2025
clearly showed dozens of children in the school's courtyard. But the Defense
Intelligence Agency (DIA) provided CENTCOM with long-outdated coordinates that
still treated the school as part of the military compound.

The rules existed. The Pentagon's CHMR (Civilian Harm Mitigation and Response)
program, established in 2022 with ~200 dedicated personnel, maintained no-strike
lists identifying protected civilian facilities, conducted real-time civilian
environment mapping, and embedded harm-mitigation teams with regional commands.
Had CHMR been operational, the school — separated since 2016 — would have been
flagged as a civilian facility months before the campaign began.

But the rules were dismantled. By early 2025, ~90% of the CHMR mission had been
eliminated. CENTCOM's 10-person team was cut to one adviser. Former Pentagon
targeting analyst Wes J. Bryant: "It has no mission or mandate or budget."

This is not an isolated case. A 2021 NYT investigation of hundreds of classified
Pentagon assessments revealed a systemic pattern across Iraq, Syria, and
Afghanistan: "deeply flawed intelligence, rushed and often imprecise targeting,
and the deaths of thousands of civilians."

Rules that exist as documents can be shelved, defunded, or forgotten.
Rules that exist as machine-verified constraints are like a compiler's type
system — they cannot be defunded, cannot be forgotten, because they do not
depend on human attention, budgets, or political will. They are classical
computation, not probability.
```

> Sources: [CNN](https://edition.cnn.com/2026/03/06/middleeast/iran-minab-elementary-school-investigation-us-strike-intl) · [The Intercept](https://theintercept.com/2026/03/11/iran-school-missile-investigation/) · [ProPublica](https://www.propublica.org/article/trump-defense-department-iran-hegseth-civilian-casualties) · [NYT (2021)](https://www.nytimes.com/interactive/2021/12/18/us/airstrikes-pentagon-records-civilian-deaths.html)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.18972954.svg)](https://doi.org/10.5281/zenodo.18972954)

# SOP Framework: Deterministic Governance for AI Agents

**From probabilistic compliance to deterministic enforcement.**

AI coding agents (Claude Code, Cursor, Codex, etc.) rely on prompt rules and
system instructions to govern behavior. These "soft controls" fail systematically:
rules fade as context grows, vanish after compaction, and compliance is
probabilistic — a 90% per-step rate becomes 35% over 10 steps.

The SOP Framework replaces prompt-based rules with **machine-verified constraints**.
Rules live in a structured JSON file (`sops.json`), not in the AI's context window.
A validator checks every plan before execution. A runtime hook blocks non-compliant
actions. The AI retains full autonomy — but every action must pass verification.

## Key Insight

> **If a rule can be mechanically verified, it should NOT live in the AI's context.**

Result: CLAUDE.md shrinks from 84 lines to 38 lines (-55%), while compliance
goes from ~65% (soft control) to 100% (hard control).

## Architecture: Three Layers

```
┌─────────────────────────────────────────────────────┐
│                  SOP Rules (26)                      │
│  requires_before, requires_after, ordered, self      │
│  "deploy-prod needs tests + staging + smoke first"   │
├─────────────────────────────────────────────────────┤
│                 Scope Graph (9)                       │
│  Hierarchical grouping with cascading rules          │
│  source-code, test-suite, deployment, ...            │
│  release-process = [source + tests + docs + deploy]  │
├─────────────────────────────────────────────────────┤
│                Vocabulary (47 keys)                   │
│  One key per atomic operation, no parameters          │
│  modify-source, run-tests, deploy-production, ...    │
└─────────────────────────────────────────────────────┘
```

## Quick Start

```bash
# 1. Verify sops.json integrity
python3 validate_plan.py --dry-run

# 2. Validate a compliant plan
python3 validate_plan.py examples/pass/basic-source-modify.steps.json

# 3. See a non-compliant plan get rejected
python3 validate_plan.py examples/reject/missing-tests.steps.json

# 4. Run all demos
bash demo/run_demo.sh
```

## What the Validator Checks

For each step in a plan:

1. **Vocabulary** — Is the action key valid?
2. **Anti-bypass** — Is the agent using a generic key (`modify-file`) on a
   target that belongs to a specific scope (`src/**` → `source-code`)?
   If so, reject and suggest the specific key.
3. **SOP matching** — Find all applicable SOPs via:
   - Direct match (key-level SOP)
   - Scope graph traversal (scope-level SOP with optional `scope_filter`)
4. **Requirements** — For each matched SOP:
   - `requires_before`: action X must appear before this step
   - `requires_after`: action Y must appear after this step
   - `requires_before_ordered`: actions must appear in strict order
   - `self_constraints`: step must declare specific constraints

## Features

| Feature | Description |
|---------|-------------|
| **Scope cascading** | Rules on parent scopes automatically apply to all children |
| **Anti-bypass** | `target_scope_map` prevents using generic keys on scoped targets |
| **Ordered dependencies** | `requires_before_ordered` enforces strict step ordering |
| **Conflict detection** | `--dry-run` detects contradictory rules (requires vs forbids) |
| **Lifecycle management** | Rules can be `active`, `deprecated`, or `disabled` |
| **Break-glass repair** | Controlled self-repair path when rules themselves need fixing |
| **100% coverage** | Generic fallback keys ensure no operation escapes SOP |

## Comparison: With vs Without SOP

| Metric | Without SOP | With SOP |
|--------|-------------|----------|
| CLAUDE.md size | 84 lines | 38 lines (-55%) |
| Rule enforcement | Probabilistic (~65%) | Deterministic (100%) |
| Context window cost | ~2000 tokens | ~800 tokens (-60%) |
| Adding new rules | Edit prose, hope AI reads it | Add JSON entry, machine enforces |
| Scaling to 100+ rules | Context window overflow | JSON file grows, context unchanged |
| Multi-agent consistency | Each agent may interpret differently | All agents validated identically |

## File Structure

```
sop-framework/
├── sops.json              # Three-layer SOP definition
├── validate_plan.py       # Static plan validator (CLI + library)
├── gate.py                # Runtime PreToolUse hook
├── examples/
│   ├── pass/              # 8 compliant plan examples
│   ├── reject/            # 6 non-compliant plan examples
│   └── conflict/          # 2 conflicting rule set examples
├── demo/
│   └── run_demo.sh        # Interactive demo script
├── tests/
│   └── test_validator.py  # Automated tests (pytest)
├── comparison/
│   ├── without_sop/       # CLAUDE.md with all rules inline (84 lines)
│   └── with_sop/          # CLAUDE.md with SOP system (38 lines)
└── paper/                 # Academic paper (LaTeX)
```

## Why "Inflated Vocabulary" Instead of Parameters?

We tried parameterized keys (e.g., `modify(target=src/main.py, type=function)`) in an earlier iteration.
It was rejected: parameter combinations explode, and the validator must understand
parameter semantics. With inflated vocabulary (one key per operation), the
validator does pure set matching — trivially correct, trivially extensible.

| Approach | Vocabulary Size | Validator Complexity |
|----------|----------------|---------------------|
| Parameterized | 19 keys | High (parse params) |
| Inflated (current) | 47 keys | Trivial (exact match) |

More keys, simpler validator, easier maintenance.

## Multi-Agent Governance

When multiple AI agents work on the same project:
- All agents share the same `sops.json`
- Each agent's plan is validated independently
- Team-level consistency is guaranteed by the shared rule set
- No agent can bypass rules that other agents must follow

## License

Code: [GPL v2](LICENSE)
Paper: [CC BY 4.0](paper/LICENSE)
