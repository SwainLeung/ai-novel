#!/usr/bin/env python3
"""Regression tests for lifecycle decisions and project event logs."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from types import SimpleNamespace

from chapter_lifecycle import STATES, append_lifecycle_event, lifecycle_log_path, status_from_workflow, transition_decision


def test_final_requires_quality_and_human_approval() -> None:
    assert transition_decision("review", "final")["allowed"] is False
    assert transition_decision("review", "final", quality_ready=True, human_approved=True)["allowed"] is True


def test_published_requires_final() -> None:
    assert transition_decision("review", "published")["allowed"] is False
    assert transition_decision("final", "published")["allowed"] is True


def test_local_quality_debt_is_non_blocking_and_distinct() -> None:
    assert "local_quality_debt" in STATES
    assert status_from_workflow(4, "continue_with_warning") == "local_quality_debt"
    assert status_from_workflow(4, "patchable_obligation_gap") == "local_quality_debt"
    assert status_from_workflow(4, "replan_required") == "replan_required"
    assert status_from_workflow(4, "blocked") == "blocked"


def test_event_log_is_project_scoped() -> None:
    with tempfile.TemporaryDirectory() as temp:
        context = SimpleNamespace(project_id="alpha", canonical_naming=True, workspace_dir=Path(temp) / "workspace")
        path = append_lifecycle_event(context, {"chapter": 7, "from_state": "review", "to_state": "final"})
        assert path == lifecycle_log_path(context)
        row = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
        assert row["project_id"] == "alpha"
        assert row["schema_version"] == "chapter-lifecycle-v1"


if __name__ == "__main__":
    test_final_requires_quality_and_human_approval()
    test_published_requires_final()
    test_event_log_is_project_scoped()
    print("chapter_lifecycle=PASS")
