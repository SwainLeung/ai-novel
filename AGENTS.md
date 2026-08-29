---
project: "ai-novel"
type: "interactive-novel-construction"
last_modified: "2026-08-29"
---

# AI Novel Agent Contract

## Scope

This repository builds local tooling and content workflows for interactive novels. Work may modify project code, documentation, tests, and local project state only after the governance preflight for `ai-novel` is ready.

## Operating rules

- Read `README.md`, `novel.SOUL.md`, and the active `CHECKLIST.md` before implementation.
- Treat `config/governance-checklist.json` as the machine-readable source for goal selection; keep `CHECKLIST.md` synchronized as its human-readable projection.
- Keep generated drafts, local runtime records, traces, and credentials out of versioned source unless a project-specific contract explicitly says otherwise.
- Do not overwrite existing manuscripts, canon, or human-review artifacts. Create new engine artifacts in a dedicated, documented location.
- For the interactive construction engine, begin with a bounded vertical slice, add automated checks, and record blockers instead of silently widening into production deployment or publication.

## Verification

- Run the focused tests or syntax checks for changed code.
- Run the applicable project test command documented in `README.md` when the change is broad enough.
- Update `CHECKLIST.md`, `config/governance-checklist.json`, and `STATUS.json` when task state changes.
