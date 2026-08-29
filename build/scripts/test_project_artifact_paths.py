#!/usr/bin/env python3
"""Regression tests for project-scoped creative dictionary paths."""

from __future__ import annotations

import os
import json
import tempfile
from pathlib import Path

from project_artifact_paths import creative_artifact_path


def test_legacy_paths_remain_compatible() -> None:
    old_root = os.environ.get("NOVEL_PROJECT_ROOT")
    old_id = os.environ.get("NOVEL_PROJECT_ID")
    try:
        os.environ.pop("NOVEL_PROJECT_ROOT", None)
        os.environ.pop("NOVEL_PROJECT_ID", None)
        assert creative_artifact_path("meme_bank.json", "meme_bank").as_posix().endswith(
            "/build/dict/meme_bank.json"
        )
    finally:
        if old_root is None:
            os.environ.pop("NOVEL_PROJECT_ROOT", None)
        else:
            os.environ["NOVEL_PROJECT_ROOT"] = old_root
        if old_id is None:
            os.environ.pop("NOVEL_PROJECT_ID", None)
        else:
            os.environ["NOVEL_PROJECT_ID"] = old_id


def test_project_v2_paths_never_fall_back_to_legacy_root() -> None:
    old_root = os.environ.get("NOVEL_PROJECT_ROOT")
    old_id = os.environ.get("NOVEL_PROJECT_ID")
    with tempfile.TemporaryDirectory() as temp:
        try:
            os.environ["NOVEL_PROJECT_ROOT"] = str(Path(temp) / "projects" / "alpha")
            os.environ["NOVEL_PROJECT_ID"] = "alpha"
            path = creative_artifact_path("name_registry.json", "name-registry")
            assert path == Path(temp).resolve() / "projects" / "alpha" / "world" / "alpha__name-registry.json"
            assert "build" not in path.parts
        finally:
            if old_root is None:
                os.environ.pop("NOVEL_PROJECT_ROOT", None)
            else:
                os.environ["NOVEL_PROJECT_ROOT"] = old_root
            if old_id is None:
                os.environ.pop("NOVEL_PROJECT_ID", None)
            else:
                os.environ["NOVEL_PROJECT_ID"] = old_id


def test_loaders_follow_runtime_project_context() -> None:
    old_root = os.environ.get("NOVEL_PROJECT_ROOT")
    old_id = os.environ.get("NOVEL_PROJECT_ID")
    with tempfile.TemporaryDirectory() as temp:
        try:
            project_root = Path(temp) / "projects" / "alpha"
            world = project_root / "world"
            world.mkdir(parents=True)
            (world / "alpha__meme_bank.json").write_text(
                json.dumps({"entries": [{"id": "alpha-meme"}]}), encoding="utf-8"
            )
            (world / "alpha__name-registry.json").write_text(
                json.dumps({"schema_version": "name-registry-v1", "entities": [], "audit_log": []}),
                encoding="utf-8",
            )
            os.environ["NOVEL_PROJECT_ROOT"] = str(project_root)
            os.environ["NOVEL_PROJECT_ID"] = "alpha"
            from meme_association import load_meme_entries
            from name_registry import load_name_registry

            assert load_meme_entries()[0]["id"] == "alpha-meme"
            assert load_name_registry()["entities"] == []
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
    test_legacy_paths_remain_compatible()
    test_project_v2_paths_never_fall_back_to_legacy_root()
    test_loaders_follow_runtime_project_context()
    print("project_artifact_paths=PASS")
