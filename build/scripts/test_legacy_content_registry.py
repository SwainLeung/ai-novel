#!/usr/bin/env python3
"""Regression tests for legacy Readiness extraction and story-hook registration."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from types import SimpleNamespace

from legacy_content_registry import chapter_source_context, list_story_candidates, retire_story_candidate, sync_legacy_content_registry


def make_context(root: Path):
    pages = root / "pages"
    chapters = root / "content" / "chapters"
    return SimpleNamespace(
        project_id="legacy-test",
        canonical_naming=False,
        workspace_dir=root / "workspace",
        pages_dir=pages,
        full_plan_file=pages / "full-book-chapter-plan.json",
        chapters_dir=chapters,
    )


def test_extracts_manuscript_and_infers_missing_chapter() -> None:
    with tempfile.TemporaryDirectory() as temp:
        context = make_context(Path(temp))
        context.chapters_dir.mkdir(parents=True)
        context.chapters_dir.joinpath("ch001.nwd").write_text(
            "[StoryBoard]\n主角接下匿名任务，并在名单里发现异常。\n\n[Scenes]\nScene 1: 接单。\nScene 2: 发现名单。\n\n[Location]\n烬城外环\n\n[Body]\n季爽在黑市接单。",
            encoding="utf-8",
        )
        context.pages_dir.mkdir(parents=True)
        context.full_plan_file.write_text(json.dumps({"chapters": [
            {"chapter": 1, "core": "接匿名任务", "hook": "死亡名单出现活人", "key_tropes": ["身份谜团"], "volume_title": "第一卷", "part_title": "第一篇", "character_choice": "先查名单", "causal_result": "卷入异常"},
            {"chapter": 2, "core": "追查名单来源", "hook": "下一份任务点名异常", "key_tropes": ["信息差"], "volume_title": "第一卷", "part_title": "第一篇", "character_choice": "放弃快收益", "causal_result": "风险升级"},
        ]}, ensure_ascii=False), encoding="utf-8")

        result = sync_legacy_content_registry(context, [1, 2])
        assert result["source_contexts_indexed"] == 2
        assert result["candidates_registered"] >= 4
        first = chapter_source_context(context, 1)["record"]
        second = chapter_source_context(context, 2)["record"]
        assert first["source_mode"] == "manuscript_extracted"
        assert second["source_mode"] == "outline_inferred"
        assert first["not_readiness"] is True
        assert first["review_required"] is True
        candidates = list_story_candidates(context, chapter=1)
        assert candidates and candidates[0]["status"] == "candidate"
        assert candidates[0]["stage"]["label"] == "第一卷 / 第一篇"
        assert candidates[0]["history"][0]["event"] == "registered"

        retired = retire_story_candidate(context, candidates[0]["candidate_id"], "author", "与主线不再兼容")["candidate"]
        assert retired["is_retired"] is True
        assert retired["history"][-1]["event"] == "retired"
        sync_legacy_content_registry(context, [1])
        assert list_story_candidates(context, chapter=1, include_retired=True)[0]["is_retired"] is True


if __name__ == "__main__":
    test_extracts_manuscript_and_infers_missing_chapter()
    print("legacy_content_registry=PASS")
