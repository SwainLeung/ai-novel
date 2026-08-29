#!/usr/bin/env python3
"""Audit project directories and artifact naming without mutating user data."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from project_context import REPOSITORY_ROOT, list_projects, resolve_context
from project_naming import is_canonical_chapter, parse_chapter_filename


PROJECT_DIRS = {"config", "content", "planning", "world", "memory", "workspace", "output", "drafts"}


def audit_project(project_id: str) -> dict:
    context = resolve_context(project_id)
    issues: list[dict] = []
    if context.layout == "legacy-root":
        return {
            "project_id": project_id,
            "status": "compatibility",
            "layout": context.layout,
            "canonical_naming": False,
            "issues": [],
        }
    if project_id == "workspace-default":
        return {
            "project_id": project_id,
            "status": "safe-empty-workspace",
            "layout": context.layout,
            "canonical_naming": context.canonical_naming,
            "issues": [],
        }

    required = [context.profile_file, context.soul_file, context.chapters_dir, context.pages_dir,
                context.dict_dir, context.memory_dir, context.workspace_dir, context.output_dir,
                context.drafts_dir]
    for path in required:
        if not path.exists():
            issues.append({"code": "missing_required_path", "path": str(path)})

    for path in context.chapters_dir.glob("*.nwd"):
        parsed = parse_chapter_filename(path)
        if not parsed:
            issues.append({"code": "invalid_chapter_filename", "path": str(path)})
        elif not is_canonical_chapter(path):
            issues.append({"code": "legacy_chapter_name_in_v2", "path": str(path)})
        else:
            try:
                raw = path.read_text(encoding="utf-8", errors="replace")
                match = re.search(r"(?m)^project_id:(.+)$", raw)
                if not match or match.group(1).strip() != context.project_id:
                    issues.append({"code": "chapter_project_id_mismatch", "path": str(path)})
            except OSError as exc:
                issues.append({"code": "chapter_read_error", "path": str(path), "error": str(exc)})

    for path in context.stats_dir.glob("*.json"):
        if not path.name.endswith(".quality.json") and path.name != "export_stats.json":
            issues.append({"code": "ambiguous_stats_filename", "path": str(path)})

    for path in context.human_review_dir.glob("*.docx"):
        if ".human-review.docx" not in path.name:
            issues.append({"code": "ambiguous_review_filename", "path": str(path)})

    return {
        "project_id": project_id,
        "status": "ready" if not issues else "needs_attention",
        "layout": context.layout,
        "canonical_naming": context.canonical_naming,
        "root": str(context.project_root),
        "issues": issues,
    }


def audit_all() -> dict:
    registered = {item["project_id"] for item in list_projects()}
    orphaned = []
    projects_root = REPOSITORY_ROOT / "projects"
    if projects_root.exists():
        for path in projects_root.iterdir():
            if path.is_dir() and path.name not in registered and path.name != "_workspace":
                orphaned.append({"project_id": path.name, "path": str(path), "code": "orphan_project_directory"})
    projects = [audit_project(project_id) for project_id in sorted(registered)]
    return {"schema_version": "project-structure-audit-v1", "projects": projects, "orphaned": orphaned}


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit project structure and naming")
    parser.add_argument("command", choices=["audit", "audit-all"], nargs="?", default="audit-all")
    parser.add_argument("--project-id")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = audit_project(args.project_id) if args.command == "audit" else audit_all()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not result.get("issues") and not result.get("orphaned") else 1


if __name__ == "__main__":
    raise SystemExit(main())
