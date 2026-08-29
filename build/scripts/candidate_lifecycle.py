"""Shared review and promotion contract for creative candidates.

The contract is intentionally side-effect free: callers receive a proposed
candidate state and an auditable event, then decide when and where to persist
it. No candidate enters canon unless the caller supplies an explicit promotion
decision and reviewer identity.
"""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "candidate-lifecycle-v1"
CANDIDATE_KINDS = {"meme_usage", "phonetic_name", "idea_element", "name", "composition"}
DECISIONS = {"accept", "edit", "reject", "isolate", "revoke", "replace"}
REVIEWERS = {"ai", "human"}
EDITABLE_FIELDS = {
    "abstraction", "applicability", "forbidden_conditions", "canon_conflicts",
    "compatibility", "value", "layer", "pronunciation_note", "semantic_intent",
    "risk_level", "evidence", "surface_mode", "transform_mode", "character_id",
    "meme_family_id", "notes",
}


def _text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def _event_id(candidate_id: str, decision: str, reviewer_id: str, timestamp: str) -> str:
    raw = f"{candidate_id}:{decision}:{reviewer_id}:{timestamp}"
    return f"candidate_event_{hashlib.sha1(raw.encode('utf-8')).hexdigest()[:16]}"


def decide_candidate(
    candidate: dict[str, Any],
    *,
    candidate_kind: str,
    decision: str,
    reviewer_type: str,
    reviewer_id: str,
    rationale: str = "",
    edited_fields: dict[str, Any] | None = None,
    replacement_id: str = "",
    promote_to_canon: bool = False,
    now: str | None = None,
) -> dict[str, Any]:
    """Return a reviewed candidate plus an append-only audit event.

    ``promote_to_canon`` is never inferred from ``decision``. It must be an
    explicit request with a known reviewer, which prevents keyword matches or
    ordinary candidate acceptance from silently changing canon.
    """
    if not isinstance(candidate, dict):
        raise ValueError("candidate 必须是对象")
    if candidate_kind not in CANDIDATE_KINDS:
        raise ValueError(f"未知候选类型：{candidate_kind}")
    if decision not in DECISIONS:
        raise ValueError(f"未知候选决策：{decision}")
    if reviewer_type not in REVIEWERS or not _text(reviewer_id):
        raise ValueError("必须提供 ai 或 human 审核者标识")
    candidate_id = _text(candidate.get("candidate_id") or candidate.get("element_id") or candidate.get("meme_id") or candidate.get("name_id") or candidate.get("id"))
    if not candidate_id:
        raise ValueError("candidate 缺少稳定 ID")
    if decision in {"accept", "edit", "replace"} and not _text(rationale):
        raise ValueError("接受、编辑或替换候选必须记录理由")
    if decision == "replace" and not _text(replacement_id):
        raise ValueError("replace 必须提供 replacement_id")
    if promote_to_canon and decision not in {"accept", "edit", "replace"}:
        raise ValueError("只有 accept/edit/replace 可以显式进入 canon")

    timestamp = _text(now) or datetime.now(timezone.utc).isoformat()
    reviewed = deepcopy(candidate)
    reviewed.update({
        "candidate_kind": candidate_kind,
        "review_status": {"accept": "accepted", "edit": "edited", "replace": "accepted", "reject": "rejected", "isolate": "isolated", "revoke": "revoked"}[decision],
        "canon_status": "canon" if promote_to_canon else "not_canon",
        "review_required": False if promote_to_canon else True,
        "reversible": True,
        "last_review": {
            "decision": decision,
            "reviewer_type": reviewer_type,
            "reviewer_id": _text(reviewer_id),
            "rationale": _text(rationale),
            "at": timestamp,
        },
    })
    if isinstance(edited_fields, dict) and decision == "edit":
        reviewed.update({key: deepcopy(value) for key, value in edited_fields.items() if key in EDITABLE_FIELDS})
        reviewed.update({
            "candidate_kind": candidate_kind,
            "review_status": "edited",
            "canon_status": "canon" if promote_to_canon else "not_canon",
            "review_required": False if promote_to_canon else True,
            "reversible": True,
        })
    if replacement_id:
        reviewed["replacement_id"] = _text(replacement_id)
    event = {
        "schema_version": SCHEMA_VERSION,
        "event_id": _event_id(candidate_id, decision, _text(reviewer_id), timestamp),
        "recorded_at": timestamp,
        "candidate_id": candidate_id,
        "candidate_kind": candidate_kind,
        "decision": decision,
        "reviewer_type": reviewer_type,
        "reviewer_id": _text(reviewer_id),
        "rationale": _text(rationale),
        "replacement_id": _text(replacement_id),
        "from_canon_status": _text(candidate.get("canon_status")) or "not_canon",
        "to_canon_status": reviewed["canon_status"],
        "reversible": True,
        "do_not_auto_promote": True,
    }
    return {"candidate": reviewed, "event": event, "status": "accepted" if promote_to_canon else "reviewed"}


def append_candidate_event(context: Any, event: dict[str, Any]) -> Path:
    """Append a candidate decision to a project-scoped JSONL audit log."""
    if not getattr(context, "project_id", "") or not getattr(context, "workspace_dir", None):
        raise ValueError("候选审计事件必须绑定项目上下文")
    path = context.workspace_dir / (
        f"{context.project_id}__candidate-lifecycle.jsonl"
        if getattr(context, "canonical_naming", False)
        else "candidate-lifecycle.jsonl"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"schema_version": SCHEMA_VERSION, "project_id": context.project_id, **event}
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
    return path
