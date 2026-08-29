#!/usr/bin/env python3
"""Regression tests for isolated multi-novel project contexts."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import project_context as pc


class ProjectContextIsolationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.old_repo = pc.REPOSITORY_ROOT
        self.old_registry = pc.REGISTRY_FILE
        pc.REPOSITORY_ROOT = self.root
        pc.REGISTRY_FILE = self.root / "projects" / "registry.json"

    def tearDown(self):
        pc.REPOSITORY_ROOT = self.old_repo
        pc.REGISTRY_FILE = self.old_registry
        self.temp.cleanup()

    def test_two_projects_are_fully_isolated(self):
        alpha = pc.register_project(
            "alpha-novel", "Alpha", title="Alpha Title", genre="悬疑", theme="identity",
            style_profile={"voice": "冷峻", "taboos": ["仙侠词汇"]},
        )
        beta = pc.register_project(
            "beta-novel", "Beta", title="Beta Title", genre="科幻", theme="memory",
            style_profile={"voice": "明快", "taboos": ["古风腔"]},
        )

        self.assertNotEqual(alpha.project_root, beta.project_root)
        self.assertNotEqual(alpha.chapters_dir, beta.chapters_dir)
        self.assertNotEqual(alpha.memory_dir, beta.memory_dir)
        self.assertNotEqual(alpha.stats_dir, beta.stats_dir)
        self.assertNotEqual(alpha.drafts_dir, beta.drafts_dir)
        self.assertEqual(alpha.chapter_file(1).name, "chapter-0001.nwd")
        self.assertEqual(alpha.quality_file(1).name, "chapter-0001.quality.json")
        self.assertEqual(alpha.review_file(1).name, "chapter-0001.human-review.docx")
        self.assertEqual(
            alpha.version_file(1, "optimized", "20260812_120000").name,
            "chapter-0001__optimized-20260812_120000.nwd",
        )
        self.assertEqual(alpha.comparison_file(1).name, "chapter-0001__comparison.json")
        self.assertEqual(pc.resolve_context("alpha-novel").title, "Alpha Title")
        self.assertEqual(pc.resolve_context("beta-novel").genre, "科幻")

        alpha_payload = json.loads(alpha.profile_file.read_text(encoding="utf-8"))
        beta_payload = json.loads(beta.profile_file.read_text(encoding="utf-8"))
        self.assertNotIn("Beta Title", json.dumps(alpha_payload, ensure_ascii=False))
        self.assertNotIn("Alpha Title", json.dumps(beta_payload, ensure_ascii=False))

    def test_root_and_id_conflict_is_rejected(self):
        alpha = pc.register_project("alpha-novel", "Alpha")
        with self.assertRaises(ValueError):
            pc.resolve_context("alpha-novel", project_root=alpha.project_root.parent / "other")

    def test_legacy_is_explicit_and_unknown_ids_fail(self):
        legacy = pc._context_from_record("legacy-current", {
            "project_id": "legacy-current", "display_name": "legacy",
            "root": str(self.root / "legacy"), "layout": "legacy-root",
        })
        self.assertEqual(legacy.layout, "legacy-root")
        with self.assertRaises(KeyError):
            pc.resolve_context("does-not-exist")


if __name__ == "__main__":
    unittest.main()
