#!/usr/bin/env python3
"""Focused regression checks for the bounded interactive construction engine."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from interactive_engine import create_workspace, load_branch_state, record_decision


def test_workspace_creation_is_isolated_and_candidate_only() -> None:
    with tempfile.TemporaryDirectory() as temp:
        result = create_workspace(Path(temp), "demo-novel", "Demo Novel", "A sealed letter arrives at dawn.")
        state = load_branch_state(result["workspace"])
        assert result["workspace"] == Path(temp) / "demo-novel"
        assert state["status"] == "awaiting_decision"
        assert state["canon_status"] == "not_canon"
        assert state["decision"]["decision_id"] == "opening-direction"
        assert len(state["decision"]["options"]) == 2
        assert not list(result["workspace"].glob(".*.tmp"))


def test_human_decision_persists_selected_branch() -> None:
    with tempfile.TemporaryDirectory() as temp:
        workspace = create_workspace(temp, "demo-novel", "Demo Novel", "A sealed letter arrives at dawn.")["workspace"]
        state = record_decision(workspace, "investigate", "editor-42")
        reloaded = load_branch_state(workspace)
        assert state == reloaded
        assert reloaded["status"] == "decision_recorded"
        assert reloaded["revision"] == 2
        assert reloaded["branch"]["current"] == "opening/investigate"
        assert reloaded["decision_record"]["reviewer_id"] == "editor-42"
        assert reloaded["decision_record"]["source"] == "human_interactive_decision"
        assert not list(workspace.glob(".*.tmp"))


def test_existing_workspace_and_repeat_decision_are_rejected() -> None:
    with tempfile.TemporaryDirectory() as temp:
        create_workspace(temp, "demo-novel", "Demo Novel", "A sealed letter arrives at dawn.")
        try:
            create_workspace(temp, "demo-novel", "Replacement", "This must not overwrite anything.")
        except FileExistsError:
            pass
        else:
            raise AssertionError("existing workspace must not be overwritten")

        workspace = Path(temp) / "demo-novel"
        record_decision(workspace, "protect", "editor-42")
        try:
            record_decision(workspace, "investigate", "editor-99")
        except ValueError as exc:
            assert "already" in str(exc)
        else:
            raise AssertionError("a decision must not be replaced silently")


def test_invalid_workspace_id_and_option_are_rejected() -> None:
    with tempfile.TemporaryDirectory() as temp:
        try:
            create_workspace(temp, "../escape", "Demo Novel", "A sealed letter arrives at dawn.")
        except ValueError:
            pass
        else:
            raise AssertionError("unsafe workspace id must be rejected")

        workspace = create_workspace(temp, "demo-novel", "Demo Novel", "A sealed letter arrives at dawn.")["workspace"]
        try:
            record_decision(workspace, "unknown", "editor-42")
        except ValueError as exc:
            assert "unknown option_id" in str(exc)
        else:
            raise AssertionError("unknown option must be rejected")


if __name__ == "__main__":
    test_workspace_creation_is_isolated_and_candidate_only()
    test_human_decision_persists_selected_branch()
    test_existing_workspace_and_repeat_decision_are_rejected()
    test_invalid_workspace_id_and_option_are_rejected()
    print("interactive_engine=PASS")
