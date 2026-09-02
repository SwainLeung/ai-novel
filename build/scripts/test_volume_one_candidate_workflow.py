#!/usr/bin/env python3
"""Regression checks for the complete project-v2 volume-one candidate chain."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import project_context
from candidate_volume_readiness import build_volume_readiness_candidates
from generate_volume_one_candidate_drafts import (
    audit_volume_one_candidate_workflow,
    generate_volume_one_candidates,
    get_volume_one_workflow_dashboard,
    update_volume_one_candidate_draft,
)
from golden_three_candidates import apply_golden_three_candidates, get_golden_three_candidates
from human_writing_readiness import confirm_ai_proposal
from initial_book_blueprint import advance_to_rough_outline, generate_initial_blueprint, select_volume


def _seed_golden_assets(context, cards: list[dict]) -> None:
    outline_path = context.pages_dir / f"{context.project_id}__golden-three-detailed-outline-candidates.json"
    outline_path.write_text(json.dumps({
        "project_id": context.project_id,
        "status": "candidate",
        "canon_status": "not_canon",
        "chapters": [{
            "chapter": card["chapter"],
            "title": card["title"],
            "goal": card["core_turn"],
            "scene_beats": [card["opening"], card["core_turn"], card["system_beat"], card["end_hook"]],
            "character_turn": "候选人物变化",
            "system_rule": "候选系统规则",
            "end_hook": card["end_hook"],
            "status": "candidate",
            "canon_status": "not_canon",
        } for card in cards],
    }, ensure_ascii=False), encoding="utf-8")
    drafts_dir = context.drafts_dir / "candidates"
    drafts_dir.mkdir(parents=True, exist_ok=True)
    for card in cards:
        path = drafts_dir / f"chapter-{card['chapter']:04d}__golden-three-candidate.md"
        path.write_text(
            f"---\nproject_id: {context.project_id}\nchapter: {card['chapter']}\ntitle: {card['title']}\nstatus: candidate\ncanon_status: not_canon\nsource: test\nreviewer_id: editor-1\n---\n\n# 第{card['chapter']}章 {card['title']}\n\n候选草稿正文。\n",
            encoding="utf-8",
        )


def test_volume_one_workflow_links_every_candidate_asset() -> None:
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        old_root, old_registry = project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE
        project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE = root, root / "projects" / "registry.json"
        try:
            context = project_context.register_project("workflow-book", "Workflow Book", title="Workflow Book")
            generate_initial_blueprint("workflow-book")
            select_volume("workflow-book", 1, "editor-1")
            advance_to_rough_outline("workflow-book")
            build_volume_readiness_candidates("workflow-book")
            golden = apply_golden_three_candidates("workflow-book")
            _seed_golden_assets(context, get_golden_three_candidates("workflow-book")["chapters"])
            for chapter in range(1, 101):
                confirm_ai_proposal(context, chapter, "editor-1", "已核对候选写作前提。")
            generate_volume_one_candidates("workflow-book")
            dashboard = get_volume_one_workflow_dashboard("workflow-book")
            assert dashboard["chapter_count"] == 100
            assert len(dashboard["chapters"]) == 100
            chapter_four = dashboard["chapters"][3]
            assert chapter_four["readiness"]["brief"]["who"]
            assert chapter_four["readiness"]["writing_detection"]["locked"] is True
            assert chapter_four["outline"]["chapter"] == 4
            assert chapter_four["draft"]["body"]
            assert audit_volume_one_candidate_workflow("workflow-book")["passed"] is True
            edited = update_volume_one_candidate_draft(
                "workflow-book", 4, "人工按 Readiness 和详细粗纲改写后的候选正文，仍然只属于候选草稿。", "editor-1", "补足人物选择与章节钩子。"
            )
            assert edited["draft"]["last_human_editor"] == "editor-1"
            assert edited["draft"]["canon_status"] == "not_canon"
            assert "人工按 Readiness" in edited["draft"]["body"]
            assert edited["readiness_sync"]["status"] == "needs_human_readiness_review"
            assert audit_volume_one_candidate_workflow("workflow-book")["passed"] is True
            regenerated = generate_volume_one_candidates("workflow-book")
            assert regenerated["drafts_preserved"] >= 4
            preserved = get_volume_one_workflow_dashboard("workflow-book")["chapters"][3]["draft"]
            assert "人工按 Readiness" in preserved["body"]
            draft_path = context.drafts_dir / "candidates" / "chapter-0004__volume-one-candidate.md"
            draft_path.write_text(draft_path.read_text(encoding="utf-8").replace("canon_status: not_canon", "canon_status: canon"), encoding="utf-8")
            audit = audit_volume_one_candidate_workflow("workflow-book")
            assert audit["passed"] is False
            assert any("outside candidate/not_canon boundary" in error for error in audit["errors"])
        finally:
            project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE = old_root, old_registry


if __name__ == "__main__":
    test_volume_one_workflow_links_every_candidate_asset()
    print("volume_one_candidate_workflow=PASS")
