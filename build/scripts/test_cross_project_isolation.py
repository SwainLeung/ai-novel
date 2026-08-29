#!/usr/bin/env python3
"""Regression coverage for runtime project isolation across creative assets."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from chapter_lifecycle import append_lifecycle_event, lifecycle_log_path
from meme_association import load_association_registry, load_meme_entries, load_phonetic_entries
from meme_continuity import suggest_meme_usage_candidates
from name_registry import load_name_registry


def _write_project(root: Path, project_id: str, label: str) -> Path:
    project = root / project_id
    world = project / "world"
    world.mkdir(parents=True)
    (world / f"{project_id}__meme_bank.json").write_text(
        json.dumps({"entries": [{"id": f"{project_id}-meme", "label": label}]}, ensure_ascii=False),
        encoding="utf-8",
    )
    (world / f"{project_id}__phonetic_pun_bank.json").write_text(
        json.dumps({"entries": [{"id": f"{project_id}-pun", "label": f"{label}名"}]}, ensure_ascii=False),
        encoding="utf-8",
    )
    (world / f"{project_id}__meme_bindings.json").write_text(
        json.dumps({"character_bindings": [{"entity_key": f"character:{label}", "preferred_family_ids": [f"{project_id}-family"]}], "setting_bindings": []}, ensure_ascii=False),
        encoding="utf-8",
    )
    (world / f"{project_id}__name-registry.json").write_text(
        json.dumps({"schema_version": "name-registry-v1", "entities": [{"entity_id": f"{project_id}-hero"}], "audit_log": []}, ensure_ascii=False),
        encoding="utf-8",
    )
    return project


def test_runtime_switch_does_not_cross_contaminate_assets() -> None:
    old_root = os.environ.get("NOVEL_PROJECT_ROOT")
    old_id = os.environ.get("NOVEL_PROJECT_ID")
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        alpha = _write_project(root, "alpha", "甲梗")
        beta = _write_project(root, "beta", "乙梗")
        try:
            os.environ["NOVEL_PROJECT_ROOT"] = str(alpha)
            os.environ["NOVEL_PROJECT_ID"] = "alpha"
            assert load_meme_entries()[0]["id"] == "alpha-meme"
            assert load_phonetic_entries()[0]["id"] == "alpha-pun"
            assert load_association_registry()["character_bindings"][0]["entity_key"] == "character:甲梗"
            assert load_name_registry()["entities"][0]["entity_id"] == "alpha-hero"
            alpha_candidates = suggest_meme_usage_candidates(1, "甲梗")
            assert alpha_candidates["candidates"][0]["meme_id"] == "alpha-meme"

            os.environ["NOVEL_PROJECT_ROOT"] = str(beta)
            os.environ["NOVEL_PROJECT_ID"] = "beta"
            assert load_meme_entries()[0]["id"] == "beta-meme"
            assert load_phonetic_entries()[0]["id"] == "beta-pun"
            assert load_association_registry()["character_bindings"][0]["entity_key"] == "character:乙梗"
            assert load_name_registry()["entities"][0]["entity_id"] == "beta-hero"
            beta_candidates = suggest_meme_usage_candidates(1, "乙梗")
            assert beta_candidates["candidates"][0]["meme_id"] == "beta-meme"
            assert all(item["meme_id"] != "alpha-meme" for item in beta_candidates["candidates"])

            alpha_context = type("Context", (), {"project_id": "alpha", "canonical_naming": True, "workspace_dir": alpha / "workspace"})()
            beta_context = type("Context", (), {"project_id": "beta", "canonical_naming": True, "workspace_dir": beta / "workspace"})()
            alpha_log = append_lifecycle_event(alpha_context, {"chapter": 1, "to_state": "draft"})
            beta_log = append_lifecycle_event(beta_context, {"chapter": 1, "to_state": "draft"})
            assert alpha_log == lifecycle_log_path(alpha_context)
            assert beta_log == lifecycle_log_path(beta_context)
            assert alpha_log != beta_log
            assert alpha_log.exists() and beta_log.exists()
        finally:
            if old_root is None:
                os.environ.pop("NOVEL_PROJECT_ROOT", None)
            else:
                os.environ["NOVEL_PROJECT_ROOT"] = old_root
            if old_id is None:
                os.environ.pop("NOVEL_PROJECT_ID", None)
            else:
                os.environ["NOVEL_PROJECT_ID"] = old_id


if __name__ == "__main__":
    test_runtime_switch_does_not_cross_contaminate_assets()
    print("cross_project_isolation=PASS")
