#!/usr/bin/env python3
"""manifest 范式合同回归测试。"""

from __future__ import annotations

import unittest

from manifest_contract import (
    ENTITY_OUTLINE_SCHEMA_VERSION,
    MANIFEST_SCHEMA_VERSION,
    PARADIGM_ID,
    PARADIGM_VERSION,
    build_manifest_contract,
    is_compatible_manifest,
)


class ManifestContractTests(unittest.TestCase):
    def test_manifest_declares_entity_state_graph_paradigm(self) -> None:
        manifest = build_manifest_contract({"trial_range": {"start": 301, "end": 350}})
        self.assertEqual(manifest["schema_version"], MANIFEST_SCHEMA_VERSION)
        self.assertEqual(manifest["paradigm"]["id"], PARADIGM_ID)
        self.assertEqual(manifest["paradigm"]["version"], PARADIGM_VERSION)
        self.assertEqual(manifest["paradigm"]["chapter_schema"], ENTITY_OUTLINE_SCHEMA_VERSION)
        self.assertIn("apply_allowed_entity_changes", manifest["paradigm"]["execution_order"])
        self.assertTrue(is_compatible_manifest(manifest))

    def test_old_linear_manifest_is_rejected(self) -> None:
        old = {"schema_version": "v1.1.0", "planning_contract": {"must_have_before_writing": ["core"]}}
        self.assertFalse(is_compatible_manifest(old))


if __name__ == "__main__":
    unittest.main()
