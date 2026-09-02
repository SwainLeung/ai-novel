#!/usr/bin/env python3
"""Focused checks for human-directed Golden Three candidate planning."""

import tempfile
from pathlib import Path

import project_context
from candidate_volume_readiness import build_volume_readiness_candidates
from golden_three_candidates import apply_golden_three_candidates, get_golden_three_candidates
from human_writing_readiness import readiness_for_ai
from initial_book_blueprint import advance_to_rough_outline, generate_initial_blueprint, select_volume


def test_golden_three_updates_candidates_without_human_confirmation() -> None:
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        old_root, old_registry = project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE
        project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE = root, root / "projects" / "registry.json"
        try:
            context = project_context.register_project("golden-book", "Golden Book", title="Golden Book")
            generate_initial_blueprint("golden-book")
            select_volume("golden-book", 1, "editor-1")
            advance_to_rough_outline("golden-book")
            build_volume_readiness_candidates("golden-book")
            result = apply_golden_three_candidates("golden-book")
            assert result["readiness_updated"] == 3
            candidates = get_golden_three_candidates("golden-book")
            assert len(candidates["chapters"]) == 3
            assert candidates["canon_status"] == "not_canon"
            first = candidates["chapters"][0]
            assert "梁国恶质子" in first["opening"]
            readiness = readiness_for_ai(context, 1)
            assert readiness["ready"] is False
            assert "confirmation" in readiness["reason"]
        finally:
            project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE = old_root, old_registry


if __name__ == "__main__":
    test_golden_three_updates_candidates_without_human_confirmation()
    print("golden_three_candidates=PASS")
