"""AI-proposed 5W1H readiness with human confirmation for writing assistance."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "human-writing-readiness-v3"
FIVE_W_ONE_H = ("who", "what", "when", "where", "why", "how")
HUMAN_LED_FIELDS = (
    "pov_voice",
    "emotional_shift",
    "canon_constraints",
    "decision_stakes",
    "output_boundary",
    "human_review_target",
)
REQUIRED_FIELDS = FIVE_W_ONE_H + HUMAN_LED_FIELDS
ADVISORY_FIELDS = ("style_guidance", "audience_hook", "research_boundaries", "risk_flags")


class ReadinessDatabaseBusy(RuntimeError):
    """The persisted Readiness database is being replaced by its writer."""


def readiness_path(context: Any) -> Path:
    filename = (
        f"{context.project_id}__human-writing-readiness.json"
        if getattr(context, "canonical_naming", False)
        else "human-writing-readiness.json"
    )
    return context.workspace_dir / filename


def _load(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"schema_version": SCHEMA_VERSION, "chapters": {}}
    # The current file may have been written by an older non-atomic builder.
    # Retry briefly instead of making the Dashboard mistake an in-progress
    # persisted update for a corrupt or absent Readiness record.
    last_error: json.JSONDecodeError | OSError | None = None
    for attempt in range(20):
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            return value if isinstance(value, dict) else {"schema_version": SCHEMA_VERSION, "chapters": {}}
        except (json.JSONDecodeError, OSError) as exc:
            last_error = exc
            if attempt < 19:
                time.sleep(0.025)
    raise ReadinessDatabaseBusy(f"Readiness database is being updated: {path}") from last_error


def _save(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent, text=True
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


def prepare_readiness_database(context: Any, source_contexts: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Create persistent pending records without invoking an AI model.

    The Dashboard reads these records only.  A separate batch builder later
    changes pending records to AI-generated proposals.
    """
    path = readiness_path(context)
    data = _load(path)
    chapters = data.setdefault("chapters", {})
    prepared = 0
    for chapter_key, source_context in source_contexts.items():
        if not isinstance(source_context, dict):
            continue
        chapter = int(source_context.get("chapter", chapter_key) or 0)
        if chapter <= 0:
            continue
        existing = chapters.get(str(chapter))
        if isinstance(existing, dict) and isinstance(existing.get("proposal"), dict):
            continue
        chapters[str(chapter)] = {
            "chapter": chapter,
            "generation": {
                "status": "pending",
                "source": "legacy-content-registry",
                "source_context_sha256": str(source_context.get("source_revision_sha256", "")),
                "prepared_at": datetime.now(timezone.utc).isoformat(),
                "message": "等待独立 AI 建库任务生成 Readiness。",
            },
            "human_confirmation": None,
            "writing_detection": None,
        }
        prepared += 1
    data["schema_version"] = SCHEMA_VERSION
    _save(path, data)
    return {"path": str(path), "prepared": prepared, "total": len(chapters)}


def mark_generation_failed(context: Any, chapter_num: int, error: str) -> None:
    path = readiness_path(context)
    data = _load(path)
    record = data.setdefault("chapters", {}).setdefault(str(chapter_num), {"chapter": chapter_num})
    record["generation"] = {
        "status": "failed",
        "failed_at": datetime.now(timezone.utc).isoformat(),
        "error": str(error)[-1000:],
    }
    _save(path, data)


def missing_five_w_one_h(brief: dict[str, Any]) -> list[str]:
    return [key for key in REQUIRED_FIELDS if not isinstance(brief, dict) or not str(brief.get(key, "")).strip()]


def brief_hash(brief: dict[str, Any]) -> str:
    normalized = {
        key: str(brief.get(key, "")).strip()
        for key in REQUIRED_FIELDS + ADVISORY_FIELDS
        if str(brief.get(key, "")).strip()
    }
    return hashlib.sha256(json.dumps(normalized, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def validate_ai_proposal(brief: dict[str, Any], requested_by: str) -> dict[str, Any]:
    missing = missing_five_w_one_h(brief)
    if len(str(requested_by or "").strip()) < 2:
        return {"ready": False, "reason": "a named human requester is required", "missing": missing}
    if missing:
        return {"ready": False, "reason": "AI proposal has incomplete 5W1H or human-led constraints", "missing": missing}
    return {"ready": True, "reason": "AI readiness proposal is complete and awaiting human confirmation", "missing": []}


def save_ai_proposal(
    context: Any,
    chapter_num: int,
    requested_by: str,
    intent: str,
    brief: dict[str, Any],
    *,
    model: str = "",
    human_input: dict[str, Any] | None = None,
) -> dict[str, Any]:
    decision = validate_ai_proposal(brief, requested_by)
    if not decision["ready"]:
        raise ValueError(f"cannot save AI readiness proposal: {decision['reason']} ({', '.join(decision['missing'])})")
    path = readiness_path(context)
    data = _load(path)
    existing = data.get("chapters", {}).get(str(chapter_num))
    detection = existing.get("writing_detection") if isinstance(existing, dict) else None
    if isinstance(detection, dict) and detection.get("state") == "locked":
        raise ValueError("approved Readiness is locked in writing-detection state; create a new review cycle explicitly before replacing it")
    input_fields = {
        key: str((human_input or {}).get(key, "")).strip()
        for key in REQUIRED_FIELDS
        if str((human_input or {}).get(key, "")).strip()
    }
    record = {
        "chapter": chapter_num,
        "generation": {
            "status": "generated",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "source": "ai",
        },
        "proposal": {
            "source": "ai",
            "requested_by": str(requested_by).strip(),
            "intent": str(intent).strip(),
            "model": str(model).strip(),
            "proposed_at": datetime.now(timezone.utc).isoformat(),
            "brief": {
                key: str(brief[key]).strip()
                for key in REQUIRED_FIELDS + ADVISORY_FIELDS
                if str(brief.get(key, "")).strip()
            },
            "human_input": input_fields,
            "brief_sha256": brief_hash(brief),
        },
        "human_confirmation": None,
    }
    data.setdefault("chapters", {})[str(chapter_num)] = record
    data["schema_version"] = SCHEMA_VERSION
    _save(path, data)
    return {**decision, "record": record, "path": str(path)}


def confirm_ai_proposal(
    context: Any,
    chapter_num: int,
    reviewer_id: str,
    note: str,
    *,
    edited_brief: dict[str, Any] | None = None,
) -> dict[str, Any]:
    reviewer_id = str(reviewer_id or "").strip()
    note = str(note or "").strip()
    if len(reviewer_id) < 2 or not note:
        raise ValueError("human confirmation requires reviewer_id and note")
    path = readiness_path(context)
    data = _load(path)
    record = data.get("chapters", {}).get(str(chapter_num))
    if not isinstance(record, dict) or not isinstance(record.get("proposal"), dict):
        raise ValueError("an AI readiness proposal is required before confirmation")
    proposal = record["proposal"]
    if edited_brief is not None:
        if not isinstance(edited_brief, dict):
            raise ValueError("edited Readiness must be an object")
        previous = proposal.get("brief", {}) if isinstance(proposal.get("brief"), dict) else {}
        updated = {
            key: str(edited_brief.get(key, previous.get(key, ""))).strip()
            for key in REQUIRED_FIELDS + ADVISORY_FIELDS
            if str(edited_brief.get(key, previous.get(key, ""))).strip()
        }
        edited_decision = validate_ai_proposal(updated, proposal.get("requested_by", ""))
        if not edited_decision["ready"]:
            raise ValueError(edited_decision["reason"])
        if brief_hash(updated) != proposal.get("brief_sha256"):
            changed_fields = [key for key in REQUIRED_FIELDS + ADVISORY_FIELDS if updated.get(key, "") != previous.get(key, "")]
            proposal["brief"] = updated
            proposal["brief_sha256"] = brief_hash(updated)
            proposal.setdefault("human_edits", []).append({
                "editor_id": reviewer_id,
                "edited_at": datetime.now(timezone.utc).isoformat(),
                "changed_fields": changed_fields,
                "note": note,
            })
    decision = validate_ai_proposal(proposal.get("brief", {}), proposal.get("requested_by", ""))
    if not decision["ready"]:
        raise ValueError(decision["reason"])
    record["human_confirmation"] = {
        "confirmed": True,
        "reviewer_id": reviewer_id,
        "note": note,
        "confirmed_at": datetime.now(timezone.utc).isoformat(),
        "proposal_sha256": proposal.get("brief_sha256"),
    }
    record["writing_detection"] = {
        "state": "locked",
        "locked": True,
        "entered_at": datetime.now(timezone.utc).isoformat(),
        "entered_by": reviewer_id,
        "readiness_sha256": proposal.get("brief_sha256"),
        "rules": {
            key: proposal.get("brief", {}).get(key, "")
            for key in ("pov_voice", "canon_constraints", "output_boundary", "human_review_target")
        },
        "source": "human-approved-ai-readiness",
    }
    _save(path, data)
    return {
        "ready": True,
        "reason": "AI readiness proposal is human-confirmed and locked for writing detection",
        "record": record,
        "writing_detection": record["writing_detection"],
        "path": str(path),
    }


def readiness_for_ai(context: Any, chapter_num: int) -> dict[str, Any]:
    data = _load(readiness_path(context))
    record = data.get("chapters", {}).get(str(chapter_num))
    if not isinstance(record, dict) or not isinstance(record.get("proposal"), dict):
        generation = record.get("generation") if isinstance(record, dict) else {"status": "not_built"}
        return {
            "ready": False,
            "reason": "AI Readiness has not been generated in the persistent database",
            "missing": list(REQUIRED_FIELDS),
            "record": record if isinstance(record, dict) else None,
            "generation": generation,
        }
    proposal = record["proposal"]
    decision = validate_ai_proposal(proposal.get("brief", {}), proposal.get("requested_by", ""))
    if not decision["ready"]:
        return {**decision, "record": record}
    confirmation = record.get("human_confirmation")
    if not isinstance(confirmation, dict) or not confirmation.get("confirmed"):
        return {"ready": False, "reason": "AI readiness proposal requires human confirmation", "missing": [], "record": record}
    if confirmation.get("proposal_sha256") != brief_hash(proposal.get("brief", {})):
        return {"ready": False, "reason": "AI readiness proposal changed after human confirmation", "missing": [], "record": record}
    detection = record.get("writing_detection")
    if not isinstance(detection, dict) or detection.get("state") != "locked" or detection.get("readiness_sha256") != proposal.get("brief_sha256"):
        return {"ready": False, "reason": "human approval must enter the locked writing-detection state", "missing": [], "record": record}
    return {
        "ready": True,
        "reason": "AI readiness proposal is human-confirmed and locked for writing detection",
        "missing": [],
        "record": record,
        "writing_detection": detection,
    }


def writing_detection_state(context: Any, chapter_num: int) -> dict[str, Any]:
    """Expose the locked detection state without granting any approval itself."""
    result = readiness_for_ai(context, chapter_num)
    detection = result.get("writing_detection")
    return {
        "active": bool(result.get("ready") and isinstance(detection, dict) and detection.get("state") == "locked"),
        "state": detection.get("state") if isinstance(detection, dict) else "not_ready",
        "detection": detection if isinstance(detection, dict) else None,
        "reason": result.get("reason"),
    }
