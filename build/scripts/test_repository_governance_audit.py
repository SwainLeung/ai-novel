#!/usr/bin/env python3
"""Repository governance aggregation regression tests."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from types import SimpleNamespace

import repository_governance_audit as audit


def test_repository_audit_preserves_manual_actions_and_writes_only_runtime_report() -> None:
    original_root = audit.REPOSITORY_ROOT
    original_audit_all = audit.audit_all
    original_list_projects = audit.list_projects
    original_resolve_context = audit.resolve_context
    original_project_audit = audit.audit_project_governance
    original_append_event = audit.append_event
    try:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            contexts = {
                "legacy-current": SimpleNamespace(project_id="legacy-current", layout="legacy-root", workspace_dir=root / "legacy"),
                "nd260830": SimpleNamespace(project_id="nd260830", layout="project-v2", workspace_dir=root / "nd260830"),
            }
            snapshots = {
                "legacy-current": {
                    "status": "needs_attention",
                    "errors": [{"chapter": "9", "code": "failed_generation"}],
                    "readiness": {"counts": {"generated": 1979, "failed": 21, "locked": 0}},
                },
                "nd260830": {
                    "status": "needs_attention",
                    "errors": [{"chapter": "1", "code": "locked_candidate_policy_revision_hash_mismatch"}],
                    "readiness": {"counts": {"generated": 200, "failed": 0, "locked": 200}},
                },
            }
            events: list[dict] = []
            audit.REPOSITORY_ROOT = root
            audit.audit_all = lambda: {"projects": [], "orphaned": [{"project_id": "alpha-novel"}, {"project_id": "beta-novel"}]}
            audit.list_projects = lambda: [
                {"project_id": "workspace-default"},
                {"project_id": "legacy-current"},
                {"project_id": "nd260830"},
                {"project_id": "retired-story", "layout": "legacy-root", "status": "archived", "note": "history only"},
            ]
            audit.resolve_context = lambda project_id: contexts[project_id]
            audit.audit_project_governance = lambda context: snapshots[context.project_id]
            audit.append_event = lambda context, **kwargs: events.append({"project_id": context.project_id, **kwargs})

            payload = audit.audit_repository()

            assert payload["status"] == "needs_attention"
            assert [item["project_id"] for item in payload["projects"]] == ["legacy-current", "nd260830"]
            assert payload["archived_projects"] == [{"project_id": "retired-story", "layout": "legacy-root", "status": "archived", "note": "history only"}]
            assert payload["projects"][0]["readiness"]["failed"] == 21
            assert payload["projects"][1]["readiness"]["locked"] == 200
            assert payload["attention_summary"]["candidate_reconfirmations_required"] == 1
            assert payload["attention_summary"]["failed_readiness"] == 21
            assert payload["attention_summary"]["orphaned_project_directories"] == ["alpha-novel", "beta-novel"]
            assert any("named human reconfirmation" in action for action in payload["required_actions"])
            assert any("alpha-novel, beta-novel" in action for action in payload["required_actions"])
            report = root / "build" / "workspace" / "repository-governance-audit.json"
            assert json.loads(report.read_text(encoding="utf-8"))["status"] == "needs_attention"
            assert {event["project_id"] for event in events} == {"legacy-current", "nd260830"}
    finally:
        audit.REPOSITORY_ROOT = original_root
        audit.audit_all = original_audit_all
        audit.list_projects = original_list_projects
        audit.resolve_context = original_resolve_context
        audit.audit_project_governance = original_project_audit
        audit.append_event = original_append_event


if __name__ == "__main__":
    test_repository_audit_preserves_manual_actions_and_writes_only_runtime_report()
    print("repository_governance_audit=PASS")
