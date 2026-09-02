#!/usr/bin/env python3
"""Aggregate D:\\AI Agent Manager governance evidence across registered projects."""
from __future__ import annotations

import argparse
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agent_governance import audit_project_governance, append_event
from project_context import REPOSITORY_ROOT, list_projects, resolve_context
from project_structure import audit_all


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _write(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        temporary = Path(handle.name)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _attention_summary(projects: list[dict[str, Any]], orphaned: list[dict[str, Any]]) -> dict[str, Any]:
    candidate_reconfirmations = sum(
        1
        for project in projects
        for error in project.get("errors", [])
        if error.get("code") == "locked_candidate_policy_revision_hash_mismatch"
    )
    failed_readiness = sum(int(project["readiness"].get("failed", 0)) for project in projects)
    orphaned_ids = [str(item.get("project_id", "")) for item in orphaned if item.get("project_id")]
    actions: list[str] = []
    if candidate_reconfirmations:
        actions.append(
            f"Obtain named human reconfirmation for {candidate_reconfirmations} candidate Readiness records whose content changed after original lock."
        )
    if failed_readiness:
        actions.append(f"Resolve the {failed_readiness} failed Readiness records before clean governance status.")
    if orphaned_ids:
        actions.append(
            f"Manually register or archive {', '.join(orphaned_ids)}; governance does not auto-assign orphan directories."
        )
    return {
        "candidate_reconfirmations_required": candidate_reconfirmations,
        "failed_readiness": failed_readiness,
        "orphaned_project_directories": orphaned_ids,
        "required_actions": actions,
    }


def audit_repository() -> dict[str, Any]:
    structure = audit_all()
    projects: list[dict[str, Any]] = []
    archived_projects: list[dict[str, Any]] = []
    for item in list_projects():
        project_id = str(item["project_id"])
        if project_id == "workspace-default":
            continue
        if item.get("status") == "archived":
            archived_projects.append({
                "project_id": project_id,
                "layout": item.get("layout", ""),
                "status": "archived",
                "note": item.get("note", ""),
            })
            continue
        context = resolve_context(project_id)
        snapshot = audit_project_governance(context)
        append_event(context, operation="repository-governance-audit", status=snapshot["status"], run_id="repository-governance-audit", details={"repository_root": str(REPOSITORY_ROOT)})
        projects.append({
            "project_id": project_id,
            "layout": context.layout,
            "status": snapshot["status"],
            "error_count": len(snapshot["errors"]),
            "errors": snapshot["errors"],
            "readiness": snapshot["readiness"]["counts"],
        })
    statuses = {item["status"] for item in projects}
    overall = "blocked" if "blocked" in statuses else "needs_attention" if structure["orphaned"] or "needs_attention" in statuses else "in_progress" if "in_progress" in statuses else "ready"
    attention = _attention_summary(projects, structure["orphaned"])
    for project in projects:
        project.pop("errors", None)
    payload = {
        "schema_version": "repository-governance-audit-v1",
        "repository": "ai-novel",
        "audited_at": _now(),
        "status": overall,
        "agent_manager_control_plane": "D:\\AI Agent Manager",
        "projects": projects,
        "archived_projects": archived_projects,
        "structure": structure,
        "attention_summary": {key: value for key, value in attention.items() if key != "required_actions"},
        "required_actions": attention["required_actions"],
        "boundary": "Audit is read-only with respect to manuscripts, canon, and publication.",
    }
    _write(REPOSITORY_ROOT / "build" / "workspace" / "repository-governance-audit.json", payload)
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Aggregate repository governance audit")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    result = audit_repository()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not args.strict or result["status"] in {"ready", "in_progress"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
