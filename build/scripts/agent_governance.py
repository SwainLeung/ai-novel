#!/usr/bin/env python3
"""Project-scoped governance primitives for AI operations.

This module deliberately records evidence and blocks unsafe operation states;
it never promotes creative output to canon or final by itself.
"""

from __future__ import annotations

import hashlib
import json
import os
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator
from uuid import uuid4

from human_writing_readiness import REQUIRED_FIELDS, brief_hash, readiness_path


SCHEMA_VERSION = "agent-governance-v1"
CANDIDATE_GENERATION_STATUSES = {"candidate_generated"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default
    except (OSError, json.JSONDecodeError):
        return default


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def governance_ledger_path(context: Any) -> Path:
    filename = f"{context.project_id}__agent-governance.jsonl" if getattr(context, "canonical_naming", False) else "agent-governance.jsonl"
    return Path(context.workspace_dir) / filename


def governance_status_path(context: Any) -> Path:
    filename = f"{context.project_id}__agent-governance-status.json" if getattr(context, "canonical_naming", False) else "agent-governance-status.json"
    return Path(context.workspace_dir) / filename


def governance_snapshot_path(context: Any) -> Path:
    filename = f"{context.project_id}__agent-governance-audit.json" if getattr(context, "canonical_naming", False) else "agent-governance-audit.json"
    return Path(context.workspace_dir) / filename


def append_event(context: Any, *, operation: str, status: str, run_id: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = {
        "schema_version": SCHEMA_VERSION,
        "event_id": f"governance_{uuid4().hex}",
        "recorded_at": _now(),
        "project_id": context.project_id,
        "operation": operation,
        "status": status,
        "run_id": run_id,
        "details": details or {},
        "reversible": True,
        "does_not_promote_canon": True,
    }
    path = governance_ledger_path(context)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
    return payload


def write_operation_status(context: Any, *, operation: str, run_id: str, status: str, progress: dict[str, Any]) -> Path:
    value = {
        "schema_version": SCHEMA_VERSION,
        "project_id": context.project_id,
        "operation": operation,
        "run_id": run_id,
        "status": status,
        "updated_at": _now(),
        "progress": progress,
    }
    path = governance_status_path(context)
    _write_json(path, value)
    return path


def _process_exists(pid: int) -> bool:
    """Return whether a PID is still live without treating permission denial as stale."""
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def recover_stale_operation_lock(context: Any, operation: str) -> dict[str, Any]:
    """Archive a verified stale lock so an interrupted build can resume.

    Recovery is deliberately explicit. A malformed lock, a project/operation
    mismatch, or a live (including permission-protected) PID remains blocking.
    """
    directory = Path(context.workspace_dir) / "agent-governance-locks"
    path = directory / f"{operation}.lock"
    if not path.exists():
        return {"recovered": False, "reason": "no_lock", "lock_path": str(path)}
    lock = _read_json(path, None)
    if not isinstance(lock, dict):
        raise RuntimeError(f"cannot recover malformed governed lock: {path}")
    if lock.get("operation") != operation or lock.get("project_id") != context.project_id:
        raise RuntimeError(f"cannot recover lock with a different project or operation: {path}")
    pid = lock.get("pid")
    if not isinstance(pid, int) or pid <= 0:
        raise RuntimeError(f"cannot recover lock without a valid pid: {path}")
    if _process_exists(pid):
        raise RuntimeError(f"governed operation is still active: {operation} (pid {pid})")

    archive = path.with_name(f"{path.name}.stale-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{uuid4().hex[:8]}.json")
    path.replace(archive)
    event = append_event(
        context,
        operation=operation,
        status="stale_lock_recovered",
        run_id=f"{operation}-lock-recovery",
        details={"stale_lock": lock, "archive": str(archive)},
    )
    return {"recovered": True, "lock_path": str(path), "archive": str(archive), "event": event}


@contextmanager
def operation_lock(context: Any, operation: str) -> Iterator[Path]:
    """Prevent two persistent writers from mutating the same operation state."""
    directory = Path(context.workspace_dir) / "agent-governance-locks"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{operation}.lock"
    try:
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as exc:
        raise RuntimeError(f"governed operation already active: {operation} ({path})") from exc
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump({"operation": operation, "project_id": context.project_id, "pid": os.getpid(), "created_at": _now()}, handle, ensure_ascii=False)
        yield path
    finally:
        try:
            path.unlink()
        except FileNotFoundError:
            pass


def _audit_readiness(context: Any) -> dict[str, Any]:
    path = readiness_path(context)
    data = _read_json(path, {"chapters": {}})
    chapters = data.get("chapters", {}) if isinstance(data, dict) else {}
    errors: list[dict[str, Any]] = []
    counts = {"pending": 0, "generated": 0, "failed": 0, "locked": 0}
    for key, record in chapters.items() if isinstance(chapters, dict) else []:
        if not isinstance(record, dict):
            errors.append({"chapter": key, "code": "invalid_readiness_record"})
            continue
        generation = record.get("generation") if isinstance(record.get("generation"), dict) else {}
        status = generation.get("status", "not_built")
        if status in counts:
            counts[status] += 1
        elif status in CANDIDATE_GENERATION_STATUSES:
            counts["generated"] += 1
        proposal = record.get("proposal") if isinstance(record.get("proposal"), dict) else None
        confirmation = record.get("human_confirmation") if isinstance(record.get("human_confirmation"), dict) else None
        detection = record.get("writing_detection") if isinstance(record.get("writing_detection"), dict) else None
        if status in {"generated", *CANDIDATE_GENERATION_STATUSES} and proposal is None:
            errors.append({"chapter": key, "code": "generated_without_proposal"})
        if proposal is None:
            continue
        candidate_only = bool(proposal.get("candidate_only")) and proposal.get("canon_status") == "not_canon"
        source = str(proposal.get("source") or "").strip()
        if candidate_only:
            if not source or source == "ai":
                errors.append({"chapter": key, "code": "candidate_proposal_not_governed_source"})
        elif source != "ai":
            errors.append({"chapter": key, "code": "proposal_not_governed_source"})
        missing = [field for field in REQUIRED_FIELDS if not str(proposal.get("brief", {}).get(field, "")).strip()]
        if missing:
            errors.append({"chapter": key, "code": "proposal_missing_required_fields", "fields": missing})
        if detection and detection.get("state") == "locked":
            counts["locked"] += 1
            digest = brief_hash(proposal.get("brief", {}))
            if not confirmation or not confirmation.get("confirmed"):
                errors.append({"chapter": key, "code": "locked_without_human_confirmation"})
            if detection.get("readiness_sha256") != digest or (confirmation or {}).get("proposal_sha256") != digest:
                errors.append({
                    "chapter": key,
                    "code": "locked_candidate_policy_revision_hash_mismatch" if candidate_only else "locked_detection_hash_mismatch",
                    "action": "named_human_reconfirmation_required" if candidate_only else "repair_locked_readiness_hash",
                })
    return {"path": str(path), "counts": counts, "errors": errors}


def _audit_candidate_registry(context: Any) -> dict[str, Any]:
    path = Path(context.workspace_dir) / (f"{context.project_id}__legacy-content-registry.json" if getattr(context, "canonical_naming", False) else "legacy-content-registry.json")
    data = _read_json(path, {"candidates": {}})
    candidates = data.get("candidates", {}) if isinstance(data, dict) else {}
    errors: list[dict[str, Any]] = []
    counts = {"candidate": 0, "retired": 0}
    for candidate_id, candidate in candidates.items() if isinstance(candidates, dict) else []:
        if not isinstance(candidate, dict):
            errors.append({"candidate_id": candidate_id, "code": "invalid_candidate_record"})
            continue
        status = candidate.get("status")
        if status in counts:
            counts[status] += 1
        if candidate.get("canon_status") != "not_canon":
            errors.append({"candidate_id": candidate_id, "code": "candidate_canon_violation"})
        if not isinstance(candidate.get("stage"), dict) or not candidate.get("stage", {}).get("chapter"):
            errors.append({"candidate_id": candidate_id, "code": "candidate_stage_missing"})
        if not isinstance(candidate.get("history"), list) or not candidate["history"]:
            errors.append({"candidate_id": candidate_id, "code": "candidate_history_missing"})
        if candidate.get("is_retired") and status != "retired":
            errors.append({"candidate_id": candidate_id, "code": "candidate_retirement_status_mismatch"})
    return {"path": str(path), "counts": counts, "errors": errors}


def audit_project_governance(context: Any) -> dict[str, Any]:
    readiness = _audit_readiness(context)
    candidates = _audit_candidate_registry(context)
    errors = [*readiness["errors"], *candidates["errors"]]
    policy_revision_only = bool(errors) and all(error.get("code") == "locked_candidate_policy_revision_hash_mismatch" for error in errors)
    status = "blocked" if errors and not policy_revision_only else "needs_attention" if policy_revision_only or readiness["counts"]["failed"] else "in_progress" if readiness["counts"]["pending"] else "ready"
    snapshot = {
        "schema_version": SCHEMA_VERSION,
        "project_id": context.project_id,
        "audited_at": _now(),
        "status": status,
        "readiness": readiness,
        "candidates": candidates,
        "errors": errors,
    }
    _write_json(governance_snapshot_path(context), snapshot)
    return snapshot
