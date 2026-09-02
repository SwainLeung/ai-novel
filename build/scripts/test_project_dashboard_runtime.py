#!/usr/bin/env python3
"""Focused checks for peer project Dashboard runtime isolation."""

from __future__ import annotations

import tempfile
from pathlib import Path

import project_context
from project_dashboard_runtime import database_path, prepare_project_dashboard, runtime_path


def test_project_dashboard_runtime_uses_project_v2_stores_only() -> None:
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        original_root = project_context.REPOSITORY_ROOT
        original_registry = project_context.REGISTRY_FILE
        project_context.REPOSITORY_ROOT = root
        project_context.REGISTRY_FILE = root / "projects" / "registry.json"
        try:
            first = project_context.register_project("book-one", "Book One", title="Book One")
            second = project_context.register_project("book-two", "Book Two", title="Book Two")
            one = prepare_project_dashboard("book-one")
            two = prepare_project_dashboard("book-two")
            assert one["runtime"]["port"] != two["runtime"]["port"]
            assert Path(one["runtime"]["database_ref"]) == database_path(first)
            assert runtime_path(first).is_file()
            assert database_path(second).is_file()
            assert one["database"]["stores"]["world"].startswith(str(first.project_root))
            assert two["database"]["stores"]["world"].startswith(str(second.project_root))
            assert one["database"]["stores"]["world"] != two["database"]["stores"]["world"]
        finally:
            project_context.REPOSITORY_ROOT = original_root
            project_context.REGISTRY_FILE = original_registry


if __name__ == "__main__":
    test_project_dashboard_runtime_uses_project_v2_stores_only()
    print("project_dashboard_runtime=PASS")
