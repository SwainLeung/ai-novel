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
- Project-v2 candidate Readiness may use an attributed non-`ai` candidate source only when it is explicitly `candidate_only: true` and `canon_status: not_canon`; generated candidates without a proposal or an attributed source remain blocking.
- A normal locked-hash integrity error blocks the project. A locked `candidate / not_canon` record whose approved brief changed in a later candidate-policy migration is reported as `needs_attention` with `named_human_reconfirmation_required`; the audit never silently rewrites its confirmation or lock hash.
- An active persistent build is reported as `in_progress`; a failed generation is `needs_attention`; only an error-free, fully generated database is `ready`.

## Candidate content-quality gate

Candidate creation has a second, read-only quality gate after Readiness and before the Dashboard treats a batch as usable. It rejects short candidate drafts, placeholder markers, leaked generation/meta-narration phrases, duplicate detailed-outline goals/character turns/hooks, repeated long paragraphs, and high-similarity adjacent drafts. The gate does not change a locked Readiness brief, canon, final prose, or publication status.

Generated candidates that fail are revised as new candidate material. Drafts with `last_human_editor` are protected from automatic replacement and are surfaced as human-review work instead. The current Dashboard receives a per-chapter gate result through the Readiness → outline → draft packet.

## Repository aggregation

`repository_governance_audit.py` combines structure and project governance results across every registered project. It records a reversible project-level audit event and writes only the ignored runtime report `build/workspace/repository-governance-audit.json`; manuscripts, canon, publication state, Readiness confirmation hashes, and project registration are not mutated.

The aggregate status is `needs_attention` when a registered project needs attention or an orphan project directory exists. Orphan directories require a human register/archive decision. Use `--strict` only in automation that should fail until the aggregate state is `ready` or `in_progress`.

## Commands

```powershell
python build/scripts/governance_audit.py --project-id legacy-current
python build/scripts/build_readiness_database.py --project-id legacy-current --generate
python build/scripts/build_readiness_database.py --project-id legacy-current --recover-stale-lock --chapters 79,82,158 --generate
python build/scripts/repository_governance_audit.py
python build/scripts/audit_volume_one_candidate_workflow.py --project-id nd260830
python build/scripts/generate_volume_two_candidate_assets.py --project-id nd260830 --reviewer-id hao --audit
```
