"""Persist one human-reviewed branch decision for a new novel workspace.

This module intentionally models only the first vertical slice.  It neither
generates prose nor writes to canon: all resulting state remains a reversible
candidate until a later, separately governed workflow promotes it.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "interactive-construction-engine-v1"
STATE_FILENAME = "interactive-branch-state.json"
_WORKSPACE_ID = re.compile(r"^[a-z0-9][a-z0-9-]{1,62}$")


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _required_text(value: str, name: str) -> str:
    text = str(value).strip()
    if not text:
        raise ValueError(f"{name} is required")
    return text


def _workspace_path(workspace_root: Path | str, workspace_id: str) -> Path:
    if not _WORKSPACE_ID.fullmatch(workspace_id):
        raise ValueError("workspace_id must contain 2-63 lowercase letters, digits, or hyphens")
    return Path(workspace_root).resolve() / workspace_id


def _state_path(workspace: Path) -> Path:
    return workspace / STATE_FILENAME


def _atomic_write(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", suffix=".tmp", delete=False
    ) as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        temporary_path = Path(handle.name)
    try:
        os.replace(temporary_path, path)
    finally:
        temporary_path.unlink(missing_ok=True)


def _validate_state(state: dict[str, Any]) -> None:
    if state.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("unsupported interactive construction state schema")
    if state.get("canon_status") != "not_canon":
        raise ValueError("interactive construction state must remain not_canon")
    if state.get("status") not in {"awaiting_decision", "decision_recorded"}:
        raise ValueError("invalid interactive construction state status")
    decision = state.get("decision")
    if not isinstance(decision, dict) or not isinstance(decision.get("options"), list):
        raise ValueError("interactive construction state has no decision options")


def load_branch_state(workspace: Path | str) -> dict[str, Any]:
    """Load and validate the candidate branch state without mutating it."""
    path = _state_path(Path(workspace))
    if not path.is_file():
        raise FileNotFoundError(f"interactive branch state does not exist: {path}")
    state = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(state, dict):
        raise ValueError("interactive branch state must be a JSON object")
    _validate_state(state)
    return state


def create_workspace(
    workspace_root: Path | str,
    workspace_id: str,
    title: str,
    opening_prompt: str,
) -> dict[str, Any]:
    """Create an isolated candidate workspace with exactly one human decision."""
    workspace = _workspace_path(workspace_root, workspace_id)
    state_path = _state_path(workspace)
    if workspace.exists():
        raise FileExistsError(f"workspace already exists and will not be overwritten: {workspace}")

    now = _utc_now()
    state = {
        "schema_version": SCHEMA_VERSION,
        "workspace_id": workspace_id,
        "title": _required_text(title, "title"),
        "created_at": now,
        "updated_at": now,
        "revision": 1,
        "status": "awaiting_decision",
        "canon_status": "not_canon",
        "opening_prompt": _required_text(opening_prompt, "opening_prompt"),
        "decision": {
            "decision_id": "opening-direction",
            "question": "Which opening direction should this candidate workspace take?",
            "options": [
                {
                    "option_id": "investigate",
                    "label": "Investigate the immediate clue",
                    "next_branch": "opening/investigate",
                },
                {
                    "option_id": "protect",
                    "label": "Protect the vulnerable witness first",
                    "next_branch": "opening/protect",
                },
            ],
        },
        "decision_record": None,
        "branch": {"current": "opening", "history": ["opening"]},
    }
    _atomic_write(state_path, state)
    return {"workspace": workspace, "state_path": state_path, "state": state}


def record_decision(workspace: Path | str, option_id: str, reviewer_id: str) -> dict[str, Any]:
    """Record the one explicit human decision and persist its selected branch."""
    workspace_path = Path(workspace)
    state = load_branch_state(workspace_path)
    if state["status"] != "awaiting_decision" or state.get("decision_record") is not None:
        raise ValueError("the opening decision has already been recorded")

    selected_id = _required_text(option_id, "option_id")
    reviewer = _required_text(reviewer_id, "reviewer_id")
    selected = next(
        (option for option in state["decision"]["options"] if option.get("option_id") == selected_id), None
    )
    if selected is None:
        raise ValueError(f"unknown option_id: {selected_id}")

    now = _utc_now()
    next_branch = selected["next_branch"]
    state["decision_record"] = {
        "decision_id": state["decision"]["decision_id"],
        "selected_option_id": selected_id,
        "reviewer_id": reviewer,
        "recorded_at": now,
        "source": "human_interactive_decision",
    }
    state["branch"]["current"] = next_branch
    state["branch"]["history"].append(next_branch)
    state["status"] = "decision_recorded"
    state["updated_at"] = now
    state["revision"] += 1
    _atomic_write(_state_path(workspace_path), state)
    return state
