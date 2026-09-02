#!/usr/bin/env python3
"""Regression tests for the human 5W1H AI-readiness gate."""

from __future__ import annotations

import tempfile
from pathlib import Path
from types import SimpleNamespace

from human_writing_readiness import _load, _save, confirm_ai_proposal, prepare_readiness_database, readiness_for_ai, save_ai_proposal


def make_context(root: Path):
    return SimpleNamespace(project_id="test-project", workspace_dir=root / "workspace", canonical_naming=False)


def test_missing_brief_blocks_ai() -> None:
    with tempfile.TemporaryDirectory() as temp:
        result = readiness_for_ai(make_context(Path(temp)), 1)
        assert result["ready"] is False
        assert result["missing"] == [
            "who", "what", "when", "where", "why", "how",
            "pov_voice", "emotional_shift", "canon_constraints", "decision_stakes",
            "output_boundary", "human_review_target",
        ]


def test_pending_database_record_does_not_call_or_unlock_ai() -> None:
    with tempfile.TemporaryDirectory() as temp:
        context = make_context(Path(temp))
        prepared = prepare_readiness_database(context, {"1": {"chapter": 1, "source_revision_sha256": "source-1"}})
        assert prepared["prepared"] == 1
        result = readiness_for_ai(context, 1)
        assert result["ready"] is False
        assert result["generation"]["status"] == "pending"


def test_readiness_database_save_is_atomic_and_readable() -> None:
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "workspace" / "human-writing-readiness.json"
        _save(path, {"schema_version": "human-writing-readiness-v3", "chapters": {"1": {"chapter": 1}}})
        assert _load(path)["chapters"]["1"]["chapter"] == 1
        assert not list(path.parent.glob(f".{path.name}.*.tmp"))


def test_ai_proposal_requires_human_confirmation() -> None:
    with tempfile.TemporaryDirectory() as temp:
        context = make_context(Path(temp))
        brief = {
            "who": "林尘与苏清雪",
            "what": "决定是否公开玉佩线索",
            "when": "宗门考核前夜",
            "where": "天剑宗外门藏书阁",
            "why": "让主角承担信息不对称带来的关系代价",
            "how": "克制对话、可逆选择和一条可追踪伏笔",
            "pov_voice": "林尘限知第三人称，克制、带行动细节",
            "emotional_shift": "从试探性的信任转为带代价的怀疑",
            "canon_constraints": "玉佩不能公开其完整来历；苏清雪尚未知晓真相",
            "decision_stakes": "是否公开线索；公开会失去盟友信任，隐瞒会错失求证窗口",
            "output_boundary": "2000-3000 中文字符；只生成候选，不写入 canon 或 final",
            "human_review_target": "确认角色动机、信息差和伏笔回收窗口",
            "style_guidance": "避免旁白解释，优先具体动作和对话",
        }
        saved = save_ai_proposal(
            context,
            1,
            "author-1",
            "prepare a tense reveal",
            brief,
            model="test-model",
            human_input={"who": "林尘与苏清雪", "what": "决定是否公开玉佩线索"},
        )
        assert saved["ready"] is True
        assert saved["record"]["proposal"]["human_input"] == {
            "who": "林尘与苏清雪",
            "what": "决定是否公开玉佩线索",
        }
        result = readiness_for_ai(context, 1)
        assert result["ready"] is False
        assert "confirmation" in result["reason"]
        edited = dict(brief)
        edited["how"] = "先以旁观与试探推进，再让选择产生可追踪后果"
        confirmed = confirm_ai_proposal(
            context,
            1,
            "editor-1",
            "use this brief as the writing target",
            edited_brief=edited,
        )
        assert confirmed["ready"] is True
        assert confirmed["writing_detection"]["state"] == "locked"
        assert confirmed["record"]["proposal"]["source"] == "ai"
        assert confirmed["record"]["proposal"]["brief"]["how"] == edited["how"]
        assert confirmed["record"]["proposal"]["human_edits"][0]["editor_id"] == "editor-1"
        result = readiness_for_ai(context, 1)
        assert result["ready"] is True
        assert result["writing_detection"]["locked"] is True
        assert result["record"]["proposal"]["source"] == "ai"
        try:
            save_ai_proposal(context, 1, "author-1", "replace it", brief, model="test-model")
        except ValueError as exc:
            assert "writing-detection" in str(exc)
        else:
            raise AssertionError("locked Readiness must not be silently replaced")
        readiness_file = context.workspace_dir / "human-writing-readiness.json"
        payload = __import__("json").loads(readiness_file.read_text(encoding="utf-8"))
        payload["chapters"]["1"]["proposal"]["brief"]["how"] = "a changed approach"
        readiness_file.write_text(__import__("json").dumps(payload, ensure_ascii=False), encoding="utf-8")
        result = readiness_for_ai(context, 1)
        assert result["ready"] is False
        assert "changed" in result["reason"]


if __name__ == "__main__":
    test_missing_brief_blocks_ai()
    test_pending_database_record_does_not_call_or_unlock_ai()
    test_readiness_database_save_is_atomic_and_readable()
    test_ai_proposal_requires_human_confirmation()
    print("human_writing_readiness=PASS")
