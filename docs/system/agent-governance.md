# AI Agent Governance

## Safety boundary

AI may generate Readiness candidates, drafts, comparisons, repairs, and candidate ideas. None of these artifacts may independently alter canon, approve publication, or replace a human-approved working version.

## Persistent operations

Long-running AI tasks are built outside the Dashboard and persist their result before the UI reads it. The Readiness builder records a project-scoped operation lock, live status, append-only ledger events, retry outcomes, and the resulting database state.

Readiness persistence uses write-to-temp plus atomic replacement. Readers briefly retry a legacy direct-write window and otherwise report a retryable database-update response; they never start, infer, or substitute an AI generation during a Dashboard request.

After a computer restart, a build may leave a lock whose recorded PID no longer exists. Recovery is explicit: `--recover-stale-lock` verifies that the lock belongs to the requested project and operation and that its PID is absent, archives the lock for forensics, and writes a `stale_lock_recovered` ledger event. Malformed, mismatched, or live-PID locks remain blocking.

## Required checks

- An AI-generated Readiness proposal must contain every 5W1H and human-led field.
- Human confirmation binds to the exact proposal hash and locks the writing-detection state.
- Candidate hooks remain `not_canon`, carry a stage and history, and use soft retirement.
- A governance audit blocks a clean status if generated records lack AI proposals or locked Readiness has mismatched approval/detection hashes.
- An active persistent build is reported as `in_progress`; a failed generation is `needs_attention`; only an error-free, fully generated database is `ready`.

## Commands

```powershell
python build/scripts/governance_audit.py --project-id legacy-current
python build/scripts/build_readiness_database.py --project-id legacy-current --generate
python build/scripts/build_readiness_database.py --project-id legacy-current --recover-stale-lock --chapters 79,82,158 --generate
```
