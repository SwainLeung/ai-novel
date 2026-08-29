#!/usr/bin/env python3
"""Regression tests for explicit candidate review and promotion decisions."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from types import SimpleNamespace

from candidate_lifecycle import append_candidate_event, decide_candidate


def test_accept_does_not_promote_without_explicit_flag() -> None:
    result = decide_candidate(
        {"candidate_id": "idea-1", "canon_status": "not_canon"},
        candidate_kind="idea_element",
        decision="accept",
        reviewer_type="ai",
        reviewer_id="reviewer-a",
        rationale="与当前冲突线兼容",
        now="2026-08-28T00:00:00+00:00",
    )
    assert result["candidate"]["review_status"] == "accepted"
    assert result["candidate"]["canon_status"] == "not_canon"
    assert result["event"]["do_not_auto_promote"] is True


def test_explicit_human_promotion_is_reversible_and_audited() -> None:
    result = decide_candidate(
        {"candidate_id": "name-1", "canon_status": "not_canon"},
        candidate_kind="name",
        decision="accept",
        reviewer_type="human",
        reviewer_id="author",
        rationale="作者确认正式名",
        promote_to_canon=True,
        now="2026-08-28T00:00:00+00:00",
    )
    assert result["candidate"]["canon_status"] == "canon"
    assert result["candidate"]["reversible"] is True
    with tempfile.TemporaryDirectory() as temp:
        context = SimpleNamespace(project_id="alpha", canonical_naming=True, workspace_dir=Path(temp) / "workspace")
        path = append_candidate_event(context, result["event"])
        row = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
        assert row["project_id"] == "alpha"
        assert row["candidate_id"] == "name-1"


def test_invalid_implicit_promotion_is_rejected() -> None:
    try:
        decide_candidate(
            {"candidate_id": "meme-1"},
            candidate_kind="meme_usage",
            decision="reject",
            reviewer_type="human",
            reviewer_id="author",
            promote_to_canon=True,
        )
    except ValueError as exc:
        assert "只有 accept/edit/replace" in str(exc)
    else:
        raise AssertionError("reject 不应进入 canon")


def test_edit_cannot_override_controlled_fields() -> None:
    result = decide_candidate(
        {"candidate_id": "meme-2", "canon_status": "not_canon"},
        candidate_kind="meme_usage",
        decision="edit",
        reviewer_type="ai",
        reviewer_id="reviewer-a",
        rationale="确认表达载体后再使用",
        edited_fields={"notes": "改为角色动作", "canon_status": "canon", "review_status": "accepted", "reversible": False},
    )
    assert result["candidate"]["notes"] == "改为角色动作"
    assert result["candidate"]["review_status"] == "edited"
    assert result["candidate"]["canon_status"] == "not_canon"
    assert result["candidate"]["reversible"] is True


if __name__ == "__main__":
    test_accept_does_not_promote_without_explicit_flag()
    test_explicit_human_promotion_is_reversible_and_audited()
    test_invalid_implicit_promotion_is_rejected()
    test_edit_cannot_override_controlled_fields()
    print("candidate_lifecycle=PASS")
