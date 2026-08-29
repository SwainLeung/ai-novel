"""Resolve project-scoped creative artifacts without import-time path capture.

The legacy project keeps its historical files under ``build/dict``.  A
registered project-v2 novel keeps project-owned creative dictionaries under
``world`` with a project-prefixed filename.  Callers resolve these paths at
use time so a long-lived process can switch contexts safely in tests and in
the dashboard.
"""

from __future__ import annotations

import os
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
LEGACY_PROJECT_ID = "legacy-current"
WORKSPACE_PROJECT_ID = "workspace-default"


def current_project_root() -> Path:
    raw = os.environ.get("NOVEL_PROJECT_ROOT", "").strip()
    return Path(raw).expanduser().resolve() if raw else REPOSITORY_ROOT


def current_project_id() -> str:
    return os.environ.get("NOVEL_PROJECT_ID", "").strip() or LEGACY_PROJECT_ID


def is_legacy_context() -> bool:
    root = current_project_root()
    project_id = current_project_id()
    return root == REPOSITORY_ROOT and project_id == LEGACY_PROJECT_ID


def creative_artifact_path(legacy_name: str, project_stem: str) -> Path:
    """Return a project-safe path for a creative dictionary artifact.

    ``project_stem`` must not include an extension.  Unconfigured project
    contexts receive their own path instead of silently falling back to the
    legacy novel's data.
    """

    if is_legacy_context():
        return current_project_root() / "build" / "dict" / legacy_name
    project_id = current_project_id()
    return current_project_root() / "world" / f"{project_id}__{project_stem}.json"

