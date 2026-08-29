#!/usr/bin/env python3
"""Canonical file and artifact naming for isolated novel projects.

New project layouts use explicit, sortable names.  Legacy projects continue
to accept the historical ``ch001`` names, but new project outputs must use the
canonical forms defined here.
"""

from __future__ import annotations

import re
from pathlib import Path


PROJECT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{1,63}$")
CANONICAL_CHAPTER_RE = re.compile(r"^chapter-(\d{4})([ab])?\.nwd$", re.IGNORECASE)
LEGACY_CHAPTER_RE = re.compile(r"^ch(\d+)([ab])?\.nwd$", re.IGNORECASE)


def validate_project_id(project_id: str) -> str:
    value = str(project_id).strip().lower()
    if not PROJECT_ID_RE.fullmatch(value):
        raise ValueError(
            "project_id 必须是 2-64 位小写字母、数字、点、下划线或连字符，"
            "且不能以符号开头"
        )
    return value


def chapter_key(number: int, episode: str = "") -> str:
    if number < 1:
        raise ValueError("章节号必须大于 0")
    suffix = str(episode or "").lower()
    if suffix not in {"", "a", "b"}:
        raise ValueError("分集后缀只能是 a 或 b")
    return f"chapter-{number:04d}{suffix}"


def chapter_filename(number: int, episode: str = "", *, legacy: bool = False) -> str:
    if legacy:
        suffix = str(episode or "").lower()
        return f"ch{number:03d}{suffix}.nwd"
    return f"{chapter_key(number, episode)}.nwd"


def parse_chapter_filename(path: str | Path) -> tuple[int, str, str] | None:
    name = Path(path).name
    match = CANONICAL_CHAPTER_RE.fullmatch(name)
    if match:
        return int(match.group(1)), (match.group(2) or "").lower(), "canonical"
    match = LEGACY_CHAPTER_RE.fullmatch(name)
    if match:
        return int(match.group(1)), (match.group(2) or "").lower(), "legacy"
    return None


def quality_filename(number: int, episode: str = "", *, legacy: bool = False) -> str:
    key = chapter_key(number, episode)
    if legacy:
        return f"ch{number:03d}{episode}_quality.json" if episode else f"ch{number:03d}_quality.json"
    return f"{key}.quality.json"


def review_filename(number: int, episode: str = "", *, legacy: bool = False) -> str:
    key = chapter_key(number, episode)
    if legacy:
        return f"{key.replace('chapter-', 'ch')}_human_review.docx"
    return f"{key}.human-review.docx"


def context_manifest_filename(number: int, *, legacy: bool = False) -> str:
    if legacy:
        return f"ch{number:03d}_context.json"
    return f"{chapter_key(number)}.context.json"


def project_artifact_filename(project_id: str, stem: str, extension: str) -> str:
    """Return a portable filename that remains attributable after copying."""
    project_id = validate_project_id(project_id)
    stem = re.sub(r"[^a-z0-9._-]+", "-", str(stem).strip().lower()).strip(".-")
    extension = str(extension).lstrip(".").lower()
    if not stem or not extension:
        raise ValueError("artifact stem 和 extension 不能为空")
    return f"p-{project_id}__{stem}.{extension}"


def is_canonical_chapter(path: str | Path) -> bool:
    parsed = parse_chapter_filename(path)
    return bool(parsed and parsed[2] == "canonical")

