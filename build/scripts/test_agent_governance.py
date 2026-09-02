#!/usr/bin/env python3
"""Governance ledger and integrity audit regression tests."""

from __future__ import annotations

import tempfile
from pathlib import Path
from types import SimpleNamespace

import json

from agent_governance import append_event, audit_project_governance, governance_ledger_path, operation_lock, recover_stale_operation_lock
from human_writing_readiness import confirm_ai_proposal, prepare_readiness_database, save_ai_proposal


def make_context(root: Path):
    return SimpleNamespace(project_id="governance-test", workspace_dir=root / "workspace", canonical_naming=False)


def complete_brief() -> dict[str, str]:
    return {
        "who": "主角", "what": "调查线索", "when": "本章", "where": "旧城区", "why": "避免风险扩大", "how": "先观察后行动",
        "pov_voice": "第三人称限知", "emotional_shift": "警觉升级", "canon_constraints": "不提前揭示", "decision_stakes": "错失线索或暴露身份",
        "output_boundary": "仅候选草稿", "human_review_target": "核对信息边界",
    }


def test_locked_readiness_and_ledger_pass_audit() -> None:
    with tempfile.TemporaryDirectory() as temp:
        context = make_context(Path(temp))
        prepare_readiness_database(context, {"1": {"chapter": 1, "source_revision_sha256": "source"}})
        save_ai_proposal(context, 1, "readiness-agent", "生成候选", complete_brief(), model="test")
        confirm_ai_proposal(context, 1, "editor", "批准并锁定")
        append_event(context, operation="test", status="completed", run_id="run-1")
        with operation_lock(context, "test-lock"):
            assert True
        snapshot = audit_project_governance(context)
        assert snapshot["status"] == "ready"
        assert snapshot["readiness"]["counts"]["locked"] == 1


def test_candidate_policy_revision_requires_named_reconfirmation_without_blocking_the_project() -> None:
    with tempfile.TemporaryDirectory() as temp:
        context = make_context(Path(temp))
        prepare_readiness_database(context, {"1": {"chapter": 1, "source_revision_sha256": "source"}})
        save_ai_proposal(context, 1, "candidate-template", "候选", complete_brief(), model="test")
        data = json.loads((context.workspace_dir / "human-writing-readiness.json").read_text(encoding="utf-8"))
        proposal = data["chapters"]["1"]["proposal"]
        proposal["candidate_only"] = True
        proposal["canon_status"] = "not_canon"
        proposal["source"] = "candidate-template"
        (context.workspace_dir / "human-writing-readiness.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        confirm_ai_proposal(context, 1, "editor", "具名确认")
        assert audit_project_governance(context)["status"] == "ready"
        data = json.loads((context.workspace_dir / "human-writing-readiness.json").read_text(encoding="utf-8"))
        data["chapters"]["1"]["proposal"]["brief"]["how"] = "政策迁移后的候选规则"
        (context.workspace_dir / "human-writing-readiness.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        snapshot = audit_project_governance(context)
        assert snapshot["status"] == "needs_attention"
        assert snapshot["errors"][0]["code"] == "locked_candidate_policy_revision_hash_mismatch"


def test_candidate_generated_record_requires_a_non_ai_attributed_source() -> None:
    with tempfile.TemporaryDirectory() as temp:
        context = make_context(Path(temp))
        prepare_readiness_database(context, {"1": {"chapter": 1, "source_revision_sha256": "source"}})
        save_ai_proposal(context, 1, "candidate-template", "候选", complete_brief(), model="test")
        data = json.loads((context.workspace_dir / "human-writing-readiness.json").read_text(encoding="utf-8"))
        record = data["chapters"]["1"]
        record["generation"]["status"] = "candidate_generated"
        record["proposal"]["candidate_only"] = True
        record["proposal"]["canon_status"] = "not_canon"
        record["proposal"]["source"] = ""
        (context.workspace_dir / "human-writing-readiness.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        snapshot = audit_project_governance(context)
        assert snapshot["status"] == "blocked"
        assert snapshot["readiness"]["counts"]["generated"] == 1
        assert snapshot["errors"][0]["code"] == "candidate_proposal_not_governed_source"


def test_explicit_stale_lock_recovery_archives_dead_owner_lock() -> None:
    with tempfile.TemporaryDirectory() as temp:
        context = make_context(Path(temp))
        lock_dir = context.workspace_dir / "agent-governance-locks"
        lock_dir.mkdir(parents=True)
        lock_path = lock_dir / "readiness-database-build.lock"
        lock_path.write_text(json.dumps({
            "operation": "readiness-database-build",
            "project_id": context.project_id,
            "pid": 99999999,
            "created_at": "2026-08-29T10:26:55Z",
        }), encoding="utf-8")
        recovered = recover_stale_operation_lock(context, "readiness-database-build")
        assert recovered["recovered"] is True
        assert not lock_path.exists()
        assert Path(recovered["archive"]).is_file()
        assert "stale_lock_recovered" in governance_ledger_path(context).read_text(encoding="utf-8")
        with operation_lock(context, "readiness-database-build"):
            assert True


if __name__ == "__main__":
    test_locked_readiness_and_ledger_pass_audit()
    test_candidate_policy_revision_requires_named_reconfirmation_without_blocking_the_project()
    test_candidate_generated_record_requires_a_non_ai_attributed_source()
    test_explicit_stale_lock_recovery_archives_dead_owner_lock()
    print("agent_governance=PASS")
