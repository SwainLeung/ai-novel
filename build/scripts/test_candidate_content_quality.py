#!/usr/bin/env python3
"""Regression checks for candidate repetition and placeholder prevention."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from candidate_content_quality import audit_candidate_assets


def _draft(chapter: int, body: str) -> str:
    return f"---\nproject_id: quality-test\nchapter: {chapter}\ntitle: 测试{chapter}\nstatus: candidate\ncanon_status: not_canon\n---\n\n# 第{chapter}章\n\n{body}\n"


def test_quality_gate_detects_short_placeholder_and_repeat() -> None:
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        outline = root / "outline.json"
        outline.write_text(json.dumps({"chapters": [
            {"chapter": 1, "goal": "repeated-outline-goal-" * 3, "character_turn": "变化一", "end_hook": "钩子一"},
            {"chapter": 2, "goal": "repeated-outline-goal-" * 3, "character_turn": "变化二", "end_hook": "钩子二"},
        ]}, ensure_ascii=False), encoding="utf-8")
        repeated = "\u6881\u98de\u51e1\u5728\u96e8\u5df7\u8ffd\u67e5\u94dc\u94b1\u80cc\u540e\u7684\u540d\u5b57\uff0c\u4ed6\u9009\u62e9\u5148\u6551\u4eba\u518d\u8ffd\u8bc1\u636e\uff0c\u96e8\u6c34\u6253\u6e7f\u6597\u7bf7\uff0c\u9b4f\u5352\u5728\u8fdc\u5904\u641c\u7d22\u3002" * 20
        first = root / "chapter-0001.md"
        second = root / "chapter-0002.md"
        first.write_text(_draft(1, repeated), encoding="utf-8")
        second.write_text(_draft(2, repeated + " TODO"), encoding="utf-8")
        result = audit_candidate_assets("quality-test", outline, {1: first, 2: second})
        codes = {issue["code"] for issue in result["issues"]}
        assert result["status"] == "needs_attention"
        assert "repeated_outline_goal" in codes
        assert "candidate_placeholder_term" in codes
        assert "adjacent_candidate_near_duplicate" in codes


if __name__ == "__main__":
    test_quality_gate_detects_short_placeholder_and_repeat()
    print("candidate_content_quality=PASS")
