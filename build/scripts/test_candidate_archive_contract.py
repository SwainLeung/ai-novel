#!/usr/bin/env python3
"""Contract tests for the candidate version archive (adoption patch).

These tests are black-box: they import the production module unchanged and
exercise archive/list/compare/baseline behaviour. No business code is modified.

The baseline-restore rule (baseline must never be restorable) is marked as an
expected failure on purpose: the current implementation does not distinguish
``baseline`` from ``pre_edit`` when restoring. Once the implementation rejects
baseline restores, remove the decorator so the rule is enforced by CI.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import project_context
from candidate_version_archive import (
    archive_baseline,
    archive_candidate_draft,
    compare_candidate_versions,
    list_candidate_versions,
    load_version,
    restore_candidate_draft,
)

BODY_A = "第一版候选稿。\n\n魏都的雨没停。"
BODY_B = "第二版候选稿。\n\n魏都的雨停了。\n\n檐角的灯还亮着。"


class ArchiveContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self._old = (project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE)
        project_context.REPOSITORY_ROOT = root
        project_context.REGISTRY_FILE = root / "projects" / "registry.json"
        self.context = project_context.register_project(
            "contract-book", "Contract Book", title="Contract Book"
        )
        candidates = self.context.drafts_dir / "candidates"
        candidates.mkdir(parents=True, exist_ok=True)
        (candidates / "chapter-0007__volume-one-candidate.md").write_text(
            "---\nproject_id: contract-book\nchapter: 7\nstatus: candidate\n"
            "canon_status: not_canon\nsource: contract-test\n---\n\n# 第七章\n\n"
            + BODY_B
            + "\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE = self._old
        self._tmp.cleanup()

    def _archive(self, body: str, kind: str = "pre_edit") -> dict:
        return archive_candidate_draft(
            self.context,
            7,
            previous_body=body,
            reviewer_id="editor-1",
            note="contract test",
            edit_count=1,
            kind=kind,
        )

    def test_archive_and_list_roundtrip(self) -> None:
        self._archive(BODY_A)
        self._archive(BODY_A + "\n\n第三段。")
        versions = list_candidate_versions(self.context, 7)
        self.assertEqual(len(versions), 2, versions)
        self.assertEqual({item["archived_kind"] for item in versions}, {"pre_edit"})
        self.assertEqual(len({item["version_id"] for item in versions}), 2)
        ordered = [item["archived_at"] for item in versions]
        self.assertEqual(ordered, sorted(ordered), "版本必须按 archived_at 升序")
        self.assertEqual(load_version(self.context, 7, versions[0]["version_id"])["body"], BODY_A)

    def test_compare_reports_added_paragraphs_and_boundary(self) -> None:
        self._archive(BODY_A)
        version_id = list_candidate_versions(self.context, 7)[0]["version_id"]
        comparison = compare_candidate_versions(self.context, 7, version_id, "current")
        self.assertFalse(comparison["stats"]["same"])
        self.assertGreater(comparison["stats"]["added_cn_chars"], 0)
        self.assertTrue(comparison["candidate_only"])
        self.assertEqual(comparison["canon_status"], "not_canon")

    def test_baseline_archive_is_listed_as_baseline(self) -> None:
        self._archive(BODY_A)
        result = archive_baseline("contract-book", "editor-1", "contract baseline")
        self.assertEqual(result["archived_chapters"], 1)
        versions = list_candidate_versions(self.context, 7)
        self.assertEqual(versions[-1]["archived_kind"], "baseline")

    def test_list_skips_chapter_mismatch(self) -> None:
        """REQ-004: frontmatter 章节与文件名不一致的版本不得混入列表。"""
        from candidate_version_archive import versions_dir

        directory = versions_dir(self.context)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "chapter-0007__manual__20261202T090000Z.md").write_text(
            "---\nproject_id: contract-book\nchapter: 8\nstatus: candidate\n"
            "canon_status: not_canon\narchived_kind: manual\narchived_at: 2026-12-02T09:00:00Z\n"
            "archived_by: editor-1\narchived_note: mismatch\nbody_sha256: deadbeef\n---\n\n# 第八章\n\n正文\n",
            encoding="utf-8",
        )
        self.assertEqual(list_candidate_versions(self.context, 7), [])

    def test_restore_requires_named_reviewer(self) -> None:
        """恢复必须有具名复核人；空 reviewer 必须拒绝。"""
        self._archive(BODY_A)
        version_id = list_candidate_versions(self.context, 7)[0]["version_id"]
        with self.assertRaises(ValueError) as error:
            restore_candidate_draft("contract-book", 7, version_id, "x", "missing reviewer")
        self.assertIn("named reviewer", str(error.exception))

    def test_baseline_requires_named_reviewer(self) -> None:
        self._archive(BODY_A)
        with self.assertRaises(ValueError) as error:
            archive_baseline("contract-book", "x", "missing reviewer")
        self.assertIn("named reviewer", str(error.exception))

    def test_restore_identical_version_is_rejected(self) -> None:
        """当前稿与目标版本相同则拒绝恢复，避免无意义覆盖。"""
        self._archive(BODY_B)
        version_id = list_candidate_versions(self.context, 7)[0]["version_id"]
        with self.assertRaises(ValueError):
            restore_candidate_draft("contract-book", 7, version_id, "editor-1", "no-op restore")

    def test_baseline_version_is_not_restorable(self) -> None:
        """REQ-002: baseline 是不可恢复的。"""
        archive_baseline("contract-book", "editor-1", "contract baseline")
        baseline_id = list_candidate_versions(self.context, 7)[-1]["version_id"]
        with self.assertRaises(PermissionError):
            restore_candidate_draft(
                "contract-book", 7, baseline_id, "editor-1", "should be rejected"
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
