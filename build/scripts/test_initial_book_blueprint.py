#!/usr/bin/env python3
"""Focused contract checks for candidate-only initial book generation."""

import tempfile
from pathlib import Path

import project_context
from initial_book_blueprint import advance_to_rough_outline, generate_initial_blueprint, get_writing_plan, select_volume


def test_blueprint_requires_human_selection_before_advance() -> None:
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        old_root, old_registry = project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE
        project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE = root, root / "projects" / "registry.json"
        try:
            context = project_context.register_project("seed-book", "Seed Book", title="Seed Book")
            blueprint = generate_initial_blueprint("seed-book")
            assert blueprint["volume_count"] == 10 and blueprint["total_chapters"] == 1000
            assert all(row["canon_status"] == "not_canon" for row in blueprint["volumes"])
            assert blueprint["world_building"]["canon_status"] == "not_canon"
            try:
                advance_to_rough_outline("seed-book")
            except ValueError:
                pass
            else:
                raise AssertionError("advance must require explicit human selection")
            selected = select_volume("seed-book", 1, "editor-1")
            assert selected["writing_access"]["status"] == "human_selected"
            try:
                generate_initial_blueprint("seed-book")
            except ValueError:
                pass
            else:
                raise AssertionError("regeneration must not erase a human selection")
            advanced = advance_to_rough_outline("seed-book")
            assert advanced["outline"]["chapter_count"] == 1000
            assert len(advanced["foreshadows"]["items"]) == 20
            assert advanced["outline"]["canon_status"] == "not_canon"
            assert advanced["blueprint"]["advance"]["selected_volume"] == 1
            writing_plan = get_writing_plan("seed-book")
            assert writing_plan["selected_volume"] == 1
            assert writing_plan["chapter_count"] == 100
            assert writing_plan["canon_status"] == "not_canon"
            try:
                select_volume("seed-book", 2, "editor-2")
            except ValueError:
                pass
            else:
                raise AssertionError("selection must not drift after rough outline generation")
            assert context.pages_dir.joinpath("seed-book__rough-outline-candidates.json").is_file()
        finally:
            project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE = old_root, old_registry


if __name__ == "__main__":
    test_blueprint_requires_human_selection_before_advance()
    print("initial_book_blueprint=PASS")
