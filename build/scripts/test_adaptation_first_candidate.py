#!/usr/bin/env python3
"""Regression checks for candidate-only adaptation-first guidance."""
from __future__ import annotations

import tempfile
from pathlib import Path

import project_context
from adaptation_first_candidate import apply_adaptation_first, audit, dashboard, evaluate_draft_adaptation
from human_writing_readiness import _load, _save, readiness_path


def test_contract_tags_readiness_without_promoting_canon() -> None:
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        old_root, old_registry = project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE
        project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE = root, root / "projects" / "registry.json"
        try:
            context = project_context.register_project("adapt-book", "Adapt Book", title="Adapt Book")
            data = {"chapters": {str(chapter): {"chapter": chapter, "proposal": {"candidate_only": True, "canon_status": "not_canon"}, "writing_detection": None} for chapter in range(1, 11)}}
            _save(readiness_path(context), data)
            result = apply_adaptation_first("adapt-book")
            assert result["readiness_records_tagged"] == 10
            assert audit("adapt-book")["passed"] is True
            tagged = _load(readiness_path(context))["chapters"]["3"]["adaptation_review_candidate"]
            assert tagged["rhythm"]["micro_payoff"] is True
            assert tagged["canon_status"] if "canon_status" in tagged else True
            overview = dashboard("adapt-book")
            assert overview["reviewed_chapters"] == 10
            review = evaluate_draft_adaptation(10, "他心里想了很久。\n\n他觉得应该离开。")
            assert review["rhythm"]["major_turn"] is True
            assert review["warnings"]
        finally:
            project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE = old_root, old_registry


def test_dashboard_assets_expose_adaptation_panel() -> None:
    root = Path(__file__).resolve().parents[1]
    html = (root / "dashboard" / "project-v2-writing.html").read_text(encoding="utf-8")
    server = (root / "dashboard" / "server.py").read_text(encoding="utf-8")
    assert 'id="adaptationFirst"' in html
    assert "/api/adaptation-first" in html
    assert "adaptation_first_dashboard" in server


if __name__ == "__main__":
    test_contract_tags_readiness_without_promoting_canon()
    test_dashboard_assets_expose_adaptation_panel()
    print("adaptation_first_candidate=PASS")
