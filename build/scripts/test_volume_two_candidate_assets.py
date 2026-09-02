#!/usr/bin/env python3
"""Focused regression check for the chapters 101-200 candidate batch."""
import tempfile
from pathlib import Path

import project_context
from generate_volume_two_candidate_assets import audit, generate
from initial_book_blueprint import advance_to_rough_outline, generate_initial_blueprint, select_volume


def test_volume_two_batch() -> None:
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        old_root, old_registry = project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE
        project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE = root, root / "projects" / "registry.json"
        try:
            context = project_context.register_project("volume-two-book", "Volume Two Book", title="Volume Two Book")
            generate_initial_blueprint("volume-two-book")
            select_volume("volume-two-book", 1, "editor-2")
            advance_to_rough_outline("volume-two-book")
            result = generate("volume-two-book", "editor-2")
            assert result["readiness_count"] == 100 and result["drafts_generated"] == 100
            assert audit("volume-two-book")["passed"] is True
            assert context.drafts_dir.joinpath("candidates", "chapter-0101__volume-two-candidate.md").is_file()
        finally:
            project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE = old_root, old_registry


if __name__ == "__main__":
    test_volume_two_batch()
    print("volume_two_candidate_assets=PASS")
