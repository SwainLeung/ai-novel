#!/usr/bin/env python3
"""Regression tests for the human-in-the-loop planning layer."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dashboard"))

from hitl import CHAR_MAX, CHAR_MIN, HITLStore, budget_status, build_text_diff


class FakeDB:
    def __init__(self, root: Path):
        self.base = root
        self.context = None
        self.outline = {
            "volumes": [
                {
                    "volume_number": 1,
                    "title": "第一卷",
                    "chapter_range": [1, 200],
                    "parts": [{"title": "上篇", "chapter_range": [1, 100]}, {"title": "下篇", "chapter_range": [101, 200]}],
                }
            ]
        }
        self.chapters = {
            1: {"cn_chars": CHAR_MIN, "summary": {"chapter": 1, "status": "draft"}},
            21: {"cn_chars": CHAR_MAX + 1, "summary": {"chapter": 21, "status": "draft"}},
        }

    def _read_json(self, key, default=None):
        if key == "volume_outline":
            return self.outline
        return default or {}

    def get_chapter(self, chapter):
        return self.chapters.get(chapter)


class HitlTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = FakeDB(Path(self.temp.name))
        self.store = HITLStore(self.db)

    def tearDown(self):
        self.temp.cleanup()

    def test_budget_is_strictly_2000_to_3000(self):
        self.assertEqual(budget_status(CHAR_MIN - 1), "under")
        self.assertEqual(budget_status(CHAR_MIN), "ok")
        self.assertEqual(budget_status(CHAR_MAX), "ok")
        self.assertEqual(budget_status(CHAR_MAX + 1), "over")

    def test_book_dashboard_has_ten_parts_and_twenty_slots(self):
        dashboard = self.store.build_dashboard()
        self.assertEqual(len(dashboard["volumes"]), 1)
        volume = dashboard["volumes"][0]
        self.assertEqual(len(volume["parts"]), 10)
        self.assertTrue(all(len(part["chapters"]) == 20 for part in volume["parts"]))
        self.assertEqual(volume["parts"][0]["chapters"][0]["chapter"], 1)
        self.assertEqual(volume["parts"][9]["chapters"][-1]["chapter"], 200)
        self.assertEqual(dashboard["totals"]["over"], 1)

    def test_feedback_writes_event_and_global_variable(self):
        self.store.save_markers(1, [{"label": "推理词", "text": "这意味着"}])
        feedback = self.store.save_feedback(
            1,
            {
                "decision": "revise",
                "note": "保留事实，缩短解释段",
                "changed_variables": [{"name": "主角当前目标", "value": "查清编号来源", "scope": "volume-1"}],
            },
        )
        self.assertEqual(feedback["decision"], "revise")
        self.assertEqual(self.store.variables()["主角当前目标"]["value"], "查清编号来源")
        self.assertEqual(len(self.store.markers(1)), 1)
        self.assertTrue(self.store.events_file.exists())
        self.assertIn("human_feedback", self.store.events_file.read_text(encoding="utf-8"))

    def test_suggestions_are_multi_dimensional(self):
        self.store.save_markers(21, [{"label": "段落均匀", "text": ""}])
        suggestions = self.store.suggestions(21, refresh=True)
        dimensions = {item["dimension"] for item in suggestions}
        self.assertGreaterEqual(len(dimensions), 4)
        self.assertTrue(any(item["dimension"] == "节奏" for item in suggestions))

    def test_text_diff_marks_delete_insert_and_replace(self):
        result = build_text_diff(
            "[Body]\n他推开门。敌人突然出现。",
            "[Body]\n他没有推门，而是从窗边绕过。敌人已经离开。",
        )
        self.assertGreater(result["stats"]["deletions"], 0)
        self.assertGreater(result["stats"]["additions"], 0)
        self.assertTrue(any(item["type"] in {"delete", "replace"} for item in result["ai_segments"]))
        self.assertTrue(any(item["type"] in {"insert", "replace"} for item in result["human_segments"]))
        self.assertTrue(result["unified_segments"])


if __name__ == "__main__":
    unittest.main()
