#!/usr/bin/env python3
"""Regression checks for candidate-only author feedback and lead maintenance."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import project_context
from author_feedback_candidate_pipeline import author_feedback_status, confirm_human_candidate_draft
from candidate_volume_readiness import build_volume_readiness_candidates
from generate_volume_one_candidate_drafts import generate_volume_one_candidates, update_volume_one_candidate_draft
from golden_three_candidates import apply_golden_three_candidates, get_golden_three_candidates
from human_writing_readiness import _load, confirm_ai_proposal, readiness_path
from initial_book_blueprint import advance_to_rough_outline, generate_initial_blueprint, select_volume


def _seed_golden(context, cards: list[dict]) -> None:
    path = context.pages_dir / f"{context.project_id}__golden-three-detailed-outline-candidates.json"
    path.write_text(json.dumps({"project_id": context.project_id, "status": "candidate", "canon_status": "not_canon", "chapters": [{"chapter": card["chapter"], "title": card["title"], "goal": card["core_turn"], "scene_beats": [card["opening"]], "character_turn": "候选", "system_rule": "候选", "end_hook": card["end_hook"], "status": "candidate", "canon_status": "not_canon"} for card in cards]}, ensure_ascii=False), encoding="utf-8")
    directory = context.drafts_dir / "candidates"
    directory.mkdir(parents=True, exist_ok=True)
    for card in cards:
        (directory / f"chapter-{card['chapter']:04d}__golden-three-candidate.md").write_text(f"---\nproject_id: {context.project_id}\nchapter: {card['chapter']}\ntitle: {card['title']}\nstatus: candidate\ncanon_status: not_canon\nsource: test\n---\n\n# 第{card['chapter']}章 {card['title']}\n\n梁飞凡看着魏都夜雨，说：“线索还在。”\n", encoding="utf-8")


def test_human_revisions_update_profile_and_ten_confirmations_extend_lead() -> None:
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        old_root, old_registry = project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE
        project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE = root, root / "projects" / "registry.json"
        try:
            context = project_context.register_project("feedback-book", "Feedback Book", title="Feedback Book")
            generate_initial_blueprint("feedback-book")
            select_volume("feedback-book", 1, "editor-1")
            advance_to_rough_outline("feedback-book")
            build_volume_readiness_candidates("feedback-book")
            apply_golden_three_candidates("feedback-book")
            _seed_golden(context, get_golden_three_candidates("feedback-book")["chapters"])
            for chapter in range(1, 101):
                confirm_ai_proposal(context, chapter, "editor-1", "确认候选 Readiness。")
            generate_volume_one_candidates("feedback-book")
            for chapter in range(1, 11):
                body = f"梁飞凡站在魏都的雨里。\n\n“第{chapter}章，继续查。”\n\n他将恶名值兑换寿命，再在夜里以蒙面大侠积累善意值。"
                update_volume_one_candidate_draft("feedback-book", chapter, body, "editor-1", f"人工改写第{chapter}章。")
                result = confirm_human_candidate_draft("feedback-book", chapter, "editor-1", f"确认第{chapter}章人工改写。")
            assert result["lead"]["triggered"] is True
            assert result["lead"]["created_chapters"] == list(range(101, 111))
            status = author_feedback_status("feedback-book")
            assert status["style_profile"]["sample_count"] == 10
            assert status["style_profile"]["style"]["pov"] == "第三人称限知"
            assert status["lead"]["confirmed_draft_count"] == 10
            assert status["lead"]["highest_candidate_chapter"] >= 110
            readiness = _load(readiness_path(context))["chapters"]
            assert readiness["1"]["author_revision_observations"]["narrative_candidate"]["pov"] == "第三人称限知"
            assert readiness["101"]["proposal"]["candidate_only"] is True
            assert readiness["101"]["writing_detection"] is None
            auto_draft = context.drafts_dir / "candidates" / "chapter-0101__auto-lead-candidate.md"
            assert auto_draft.exists()
            text = auto_draft.read_text(encoding="utf-8")
            assert "canon_status: not_canon" in text
            assert not list(context.chapters_dir.glob("*"))
        finally:
            project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE = old_root, old_registry


def test_dashboard_exposes_author_feedback_controls() -> None:
    html = (Path(__file__).resolve().parents[1] / "dashboard" / "project-v2-writing.html").read_text(encoding="utf-8")
    server = (Path(__file__).resolve().parents[1] / "dashboard" / "server.py").read_text(encoding="utf-8")
    assert 'id="authorFeedback"' in html
    assert "确认本章人工改写" in html
    assert "/api/author-feedback/status" in html
    assert "/api/candidate-drafts/${packet.chapter}/confirm" in html
    assert "confirm_human_candidate_draft" in server
    assert "author_feedback_status" in server


if __name__ == "__main__":
    test_human_revisions_update_profile_and_ten_confirmations_extend_lead()
    test_dashboard_exposes_author_feedback_controls()
    print("author_feedback_candidate_pipeline=PASS")
