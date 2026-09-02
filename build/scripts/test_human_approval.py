#!/usr/bin/env python3
"""Regression tests for the human-led finalization contract."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from types import SimpleNamespace

import workflow_pipeline as pipeline


def _quality_report(ai_approved: bool) -> dict:
    return {
        "preflight_process_returncode": 0,
        "workflow_status": "review",
        "style_consistency_gate": {"status": "PASS"},
        "word_count_gate": {"passed": True},
        "ai_readiness": {"ready": True, "missing": []},
        "ai_persona_review": {"approved": ai_approved},
        "remediation_plan": {"human_escalation_reasons": ["human taste decision"]},
    }


def test_ai_review_is_advisory_but_quality_still_blocks() -> None:
    allowed, reason = pipeline.preflight_allows_finalize(_quality_report(False))
    assert allowed is True
    assert "human" in reason
    blocked_report = _quality_report(True)
    blocked_report["word_count_gate"] = {"passed": False}
    allowed, _ = pipeline.preflight_allows_finalize(blocked_report)
    assert allowed is False
    readiness_missing = _quality_report(True)
    readiness_missing["ai_readiness"] = {"ready": False, "missing": ["why", "how"]}
    allowed, reason = pipeline.preflight_allows_finalize(readiness_missing)
    assert allowed is False
    assert "readiness" in reason


def test_named_approval_is_content_bound() -> None:
    original_context = pipeline.CONTEXT
    original_workflow = pipeline.WORKFLOW_DB
    try:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            chapter = root / "ch001.nwd"
            chapter.write_text("draft one", encoding="utf-8")
            workflow = root / "workflow.json"
            workflow.write_text(json.dumps({"1": {"step": 5, "status": "pending", "chapter_state": "review", "history": []}}), encoding="utf-8")
            pipeline.CONTEXT = SimpleNamespace(
                project_id="test-project",
                workspace_dir=root / "workspace",
                canonical_naming=False,
                existing_chapter_file=lambda _: chapter,
            )
            pipeline.WORKFLOW_DB = workflow
            approval = pipeline.record_human_approval(1, "editor-1", "approved after line edit")
            assert approval["reviewer_id"] == "editor-1"
            allowed, _, _ = pipeline.current_human_approval(1)
            assert allowed is True
            chapter.write_text("draft two", encoding="utf-8")
            allowed, reason, _ = pipeline.current_human_approval(1)
            assert allowed is False
            assert "changed" in reason
    finally:
        pipeline.CONTEXT = original_context
        pipeline.WORKFLOW_DB = original_workflow


if __name__ == "__main__":
    test_ai_review_is_advisory_but_quality_still_blocks()
    test_named_approval_is_content_bound()
    print("human_approval=PASS")
