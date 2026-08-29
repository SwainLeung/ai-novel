"""Shared chapter lifecycle states, transitions and auditable events."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


LIFECYCLE_SCHEMA_VERSION = "chapter-lifecycle-v1"
STATES = {
    "draft",
    "review",
    "needs_human_review",
    "local_quality_debt",
    "blocked",
    "replan_required",
    "final",
    "published",
}


def transition_decision(
    current: str,
    target: str,
    *,
    quality_ready: bool = False,
    human_approved: bool = False,
) -> dict[str, Any]:
    """Return a deterministic decision; callers remain responsible for writes."""
    current = str(current or "draft")
    target = str(target or "draft")
    if target not in STATES:
        return {"allowed": False, "reason": f"未知生命周期状态：{target}"}
    if current not in STATES:
        return {"allowed": False, "reason": f"当前生命周期状态非法：{current}"}
    if target == current:
        return {"allowed": True, "reason": "状态未变化"}
    if target == "final" and (not quality_ready or not human_approved):
        return {"allowed": False, "reason": "final 必须同时满足质量门禁和人工确认"}
    if target == "published" and current != "final":
        return {"allowed": False, "reason": "published 只能从 final 推进"}
    if current == "published":
        return {"allowed": False, "reason": "published 是终态，不能直接回退"}
    return {"allowed": True, "reason": f"允许 {current} → {target}"}


def lifecycle_log_path(context: Any) -> Path:
    """Resolve a project-scoped JSONL event log from ProjectContext."""
    if getattr(context, "canonical_naming", False):
        return context.workspace_dir / f"{context.project_id}__chapter-lifecycle.jsonl"
    return context.workspace_dir / "chapter-lifecycle.jsonl"


def append_lifecycle_event(context: Any, event: dict[str, Any]) -> Path:
    path = lifecycle_log_path(context)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": LIFECYCLE_SCHEMA_VERSION,
        "event_id": f"{context.project_id}:{event.get('chapter')}:{datetime.now(timezone.utc).isoformat()}",
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "project_id": context.project_id,
        **event,
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
    return path


def status_from_workflow(step: int, status: str) -> str:
    if status in {
        "local_quality_debt",
        "defer_and_continue",
        "continue_with_warning",
        "patchable_obligation_gap",
        "draft_obligation_unmet",
    }:
        return "local_quality_debt"
    if status == "blocked":
        return "blocked"
    if status == "replan_required":
        return "replan_required"
    if status == "needs_human_review":
        return "needs_human_review"
    if status == "failed":
        return "needs_human_review"
    if step >= 6 and status == "completed":
        return "final"
    if step in {2, 5}:
        return "review"
    return "draft"
