#!/usr/bin/env python3
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from project_naming import (
    chapter_filename,
    chapter_key,
    parse_chapter_filename,
    quality_filename,
    review_filename,
    validate_project_id,
)


class ProjectNamingTests(unittest.TestCase):
    def test_project_id_contract(self):
        self.assertEqual(validate_project_id("Alpha_Novel-01"), "alpha_novel-01")
        with self.assertRaises(ValueError):
            validate_project_id("bad id")

    def test_canonical_and_legacy_chapters(self):
        self.assertEqual(chapter_key(1), "chapter-0001")
        self.assertEqual(chapter_filename(12, "b"), "chapter-0012b.nwd")
        self.assertEqual(chapter_filename(12, "b", legacy=True), "ch012b.nwd")
        self.assertEqual(parse_chapter_filename("chapter-0012b.nwd"), (12, "b", "canonical"))
        self.assertEqual(parse_chapter_filename("ch012b.nwd"), (12, "b", "legacy"))

    def test_artifact_names_are_distinct(self):
        self.assertEqual(quality_filename(1), "chapter-0001.quality.json")
        self.assertEqual(review_filename(1), "chapter-0001.human-review.docx")
        self.assertNotEqual(quality_filename(1), quality_filename(1, legacy=True))


if __name__ == "__main__":
    unittest.main()
