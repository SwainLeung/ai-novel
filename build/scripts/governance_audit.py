#!/usr/bin/env python3
"""Run the non-mutating AI-agent governance audit for one novel project."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from agent_governance import append_event, audit_project_governance
from project_context import resolve_context


def main() -> int:
    parser = argparse.ArgumentParser(description="审计 AI 任务、Readiness 和候选梗的治理完整性")
    parser.add_argument("--project-id")
    parser.add_argument("--project-root", type=Path)
    args = parser.parse_args()
    context = resolve_context(args.project_id, project_root=args.project_root)
    run_id = "governance-audit"
    snapshot = audit_project_governance(context)
    append_event(context, operation="governance-audit", status=snapshot["status"], run_id=run_id, details={"error_count": len(snapshot["errors"])})
    print(json.dumps(snapshot, ensure_ascii=False, indent=2))
    return 0 if snapshot["status"] in {"ready", "in_progress"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
