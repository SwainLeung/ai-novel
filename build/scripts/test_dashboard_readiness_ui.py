#!/usr/bin/env python3
"""Static regression checks for the human-led readiness controls in Dashboard."""

from __future__ import annotations

import unittest
from pathlib import Path


class DashboardReadinessUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (Path(__file__).resolve().parents[1] / "dashboard" / "index.html").read_text(
            encoding="utf-8"
        )

    def test_editor_exposes_readiness_panel_and_loader(self):
        self.assertIn('id="readinessPanel"', self.html)
        self.assertIn('class="sidebar readiness-sidebar"', self.html)
        self.assertIn("loadReadiness(ch)", self.html)
        self.assertIn("async function loadReadiness(ch)", self.html)

    def test_readiness_controls_use_human_confirmation_api(self):
        self.assertIn("/api/hitl/chapters/${ch}/readiness", self.html)
        self.assertIn("/readiness/confirm", self.html)
        self.assertIn("confirmReadiness", self.html)
        self.assertIn("readinessEditableFieldList", self.html)
        self.assertIn("if(r?.detail)", self.html)
        self.assertIn("未触发 AI 生成", self.html)
        self.assertNotIn("function proposeReadiness", self.html)

    def test_readiness_ui_makes_the_human_gate_visible(self):
        self.assertIn("Readiness 由 AI 基于文稿/粗纲上下文生成", self.html)
        self.assertIn("人工只在审阅时修改并确认", self.html)
        self.assertIn("确认已失效", self.html)
        self.assertIn("output_boundary", self.html)
        self.assertIn("human_review_target", self.html)
        self.assertIn("Dashboard 仅读取持久化数据库", self.html)
        self.assertIn("确认并锁定检测", self.html)
        self.assertIn("写作检测状态已锁定", self.html)

    def test_tiptap_editor_is_local_and_preserves_the_existing_save_source(self):
        self.assertIn('/static/assets/tiptap-bridge.js', self.html)
        self.assertIn('id="editorTiptap"', self.html)
        self.assertIn("replaceNwdBody", self.html)
        self.assertIn("syncTiptapFromSource", self.html)
        self.assertIn("novel:tiptap-command", self.html)

        bundle = Path(__file__).resolve().parents[1] / "dashboard" / "assets" / "tiptap-bridge.js"
        self.assertTrue(bundle.exists())
        self.assertGreater(bundle.stat().st_size, 100_000)

        bridge = (
            Path(__file__).resolve().parents[1] / "dashboard" / "editor" / "src" / "tiptap_bridge.js"
        ).read_text(encoding="utf-8")
        self.assertIn("@tiptap/core", bridge)
        self.assertIn("@tiptap/starter-kit", bridge)
        self.assertIn("bodyFromNwd", bridge)
        self.assertIn("readiness", bridge)


if __name__ == "__main__":
    unittest.main()
