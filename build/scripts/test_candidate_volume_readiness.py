#!/usr/bin/env python3
"""Focused checks for candidate Readiness derived from a selected rough outline."""

import tempfile
from pathlib import Path

import project_context
from candidate_volume_readiness import build_volume_readiness_candidates, readiness_summary
from human_writing_readiness import readiness_for_ai
from initial_book_blueprint import advance_to_rough_outline, generate_initial_blueprint, select_volume


def test_selected_volume_generates_100_reviewable_candidates() -> None:
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        old_root, old_registry = project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE
        project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE = root, root / "projects" / "registry.json"
        try:
            context = project_context.register_project("readiness-book", "Readiness Book", title="Readiness Book")
            generate_initial_blueprint("readiness-book")
            select_volume("readiness-book", 1, "editor-1")
            advance_to_rough_outline("readiness-book")
            result = build_volume_readiness_candidates("readiness-book")
            assert result["candidate_count"] == 100
            assert result["status"] == "candidate"
            summary = readiness_summary("readiness-book")
            assert summary["chapters"] == 100
            assert summary["candidate_generated"] == 100
            assert summary["human_confirmed"] == 0
            assert summary["writing_detection_locked"] == 0
            readiness = readiness_for_ai(context, 1)
            assert readiness["ready"] is False
            assert "confirmation" in readiness["reason"]
        finally:
            project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE = old_root, old_registry


if __name__ == "__main__":
    test_selected_volume_generates_100_reviewable_candidates()
    print("candidate_volume_readiness=PASS")
