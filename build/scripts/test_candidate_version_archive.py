#!/usr/bin/env python3
"""Regression checks for the candidate draft version archive (archive/compare/restore)."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import project_context
from candidate_version_archive import (
    archive_baseline,
    compare_candidate_versions,
    dashboard,
    list_candidate_versions,
    load_version,
    restore_candidate_draft,
)
from generate_volume_one_candidate_drafts import update_volume_one_candidate_draft
from human_writing_readiness import _load, _save, readiness_path


def _seed(context) -> None:
    directory = context.drafts_dir / "candidates"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "chapter-0007__volume-one-candidate.md").write_text(
        "---\nproject_id: archive-book\nchapter: 7\nstatus: candidate\ncanon_status: not_canon\n"
        "source: volume-one-candidate-generator + repetition-guard-v1\n---\n\n# 第7章 旧印\n\n"
        "魏都的雨没停。梁飞凡把灯芯拨亮，等一个该来的人。\n\n“殿下，廷尉府有人递话。”福伯立在门边。\n\n"
        "梁飞凡没有回头：“让他们等着。”\n",
        encoding="utf-8",
    )
    data = _load(readiness_path(context))
    data.setdefault("chapters", {})["7"] = {
        "chapter": 7,
        "proposal": {"canon_status": "not_canon"},
        "writing_detection": {"state": "locked"},
    }
    _save(readiness_path(context), data)


def test_archive_compare_and_restore_roundtrip() -> None:
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        old_root, old_registry = project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE
        project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE = root, root / "projects" / "registry.json"
        try:
            context = project_context.register_project("archive-book", "Archive Book", title="Archive Book")
            _seed(context)
            version_a = "魏都的雨没停。梁飞凡把灯芯拨亮，等一个该来的人。\n\n“殿下，廷尉府有人递话。”福伯立在门边。\n\n梁飞凡没有回头：“让他们等着。”"
            version_b = "魏都的雨没停。梁飞凡把灯芯拨亮，等一个该来的人。\n\n“殿下，廷尉府有人递话。”福伯立在门边。\n\n“让他们等着。”梁飞凡把灯芯又压低一线。"
            version_c = "魏都的雨停了。梁飞凡推开窗，檐角还在滴水。\n\n福伯送走廷尉府的人，回身低声说：“他们留了话，明晚还来。”\n\n梁飞凡把窗合上：“那就让他们明晚扑个空。”"

            # save 1: original -> version_b ; pre-edit (version_a) must be archived
            first = update_volume_one_candidate_draft("archive-book", 7, version_b, "editor-1", "第一次改写。")
            versions = list_candidate_versions(context, 7)
            assert len(versions) == 1, versions
            assert versions[0]["archived_kind"] == "pre_edit"
            assert load_version(context, 7, versions[0]["version_id"])["body"] == version_a
            assert first["draft"]["body"] == version_b

            # save 2: version_b -> version_c
            update_volume_one_candidate_draft("archive-book", 7, version_c, "editor-1", "第二次改写。")
            versions = list_candidate_versions(context, 7)
            assert len(versions) == 2, versions
            v1, v2 = versions
            assert load_version(context, 7, v1["version_id"])["body"] == version_a
            assert load_version(context, 7, v2["version_id"])["body"] == version_b

            # compare v1 vs current
            comparison = compare_candidate_versions(context, 7, v1["version_id"], "current")
            stats = comparison["stats"]
            assert stats["same"] is False
            assert stats["added_cn_chars"] > 0
            assert stats["net_chars"] != 0
            assert any("明晚" in paragraph for paragraph in comparison["added_paragraphs_full"])

            # restore v1: current goes back to version_a through the save chain
            restored = restore_candidate_draft("archive-book", 7, v1["version_id"], "editor-1", "恢复到首版方向。")
            assert restored["draft"]["body"] == version_a
            assert "回滚" in restored["draft"]["human_edit_note"]
            # a third archive (pre-restore version_c) now exists
            assert len(list_candidate_versions(context, 7)) == 3
            # readiness observation refreshed to the restored body sha
            readiness = _load(readiness_path(context))["chapters"]["7"]
            observation = readiness["author_revision_observations"]
            assert observation["draft_sha256"]
            assert readiness["author_revision_history"][-1]["note"].endswith("（回滚至 " + v1["version_id"] + "）") or "回滚" in readiness["author_revision_history"][-1]["note"]
            # candidate boundaries hold
            assert not list(context.chapters_dir.glob("*"))
            assert restored["draft"]["status"] == "candidate"
            assert restored["draft"]["canon_status"] == "not_canon"
            assert "no canon" in restored["review_boundary"]

            # baseline archives the current surface once more as kind=baseline
            baseline = archive_baseline("archive-book", "editor-1", "测试基线。")
            assert baseline["archived_chapters"] == 1
            versions_after = list_candidate_versions(context, 7)
            assert versions_after[-1]["archived_kind"] == "baseline"
            assert dashboard(context, 7)["chapter"] == 7
            assert dashboard(context)["version_count"] == 4
        finally:
            project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE = old_root, old_registry


if __name__ == "__main__":
    test_archive_compare_and_restore_roundtrip()
    print("candidate_version_archive=PASS")
