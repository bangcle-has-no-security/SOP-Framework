# Project Rules (With SOP System)

## About This File

All mechanically verifiable rules (git checkpoints, test requirements, deployment
order, security reviews, etc.) have been moved to `sops.json` and are enforced
by the SOP validator + runtime hook. They do NOT need to be in this file.

This file contains ONLY what cannot be SOP-ized: design philosophy, user
preferences, and judgment-based guidance.

## Project Context

- Web application with REST API + React frontend.
- Target: production-ready, security-conscious, well-tested.

## Design Philosophy

- Prefer simplicity over cleverness.
- Optimize for readability — code is read more than it is written.
- When in doubt between two approaches, choose the more boring one.

## User Preferences

- Concise responses — don't repeat what I said, just do it.
- When explaining, focus on "why" not "what" — I can read the code.
- Ask before making architectural changes.

## Judgment Calls

- When estimating scope, err on the side of smaller PRs.
- If a bug fix touches more than 3 files, consider if there's a simpler approach.
- Use your judgment on test granularity — not every helper needs a unit test.

## SOP System

All operational rules are in `sops.json` (47 vocabulary keys, 9 scopes,
26 active SOPs). The validator and hook enforce them automatically.
