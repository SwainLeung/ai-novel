#!/usr/bin/env python3
"""Read-only quality gate for candidate outlines and drafts.

This gate is intentionally separate from Readiness approval: a locked
Readiness record remains human-approved, while generated candidate assets must
also be long enough, non-placeholder, and sufficiently distinct before they
are treated as usable Dashboard material.
"""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path
from typing import Any


MIN_CANDIDATE_CN_CHARS = 650
NEAR_DUPLICATE_THRESHOLD = 0.65
PLACEHOLDER_TERMS = ("TODO", "TBD", "FIXME", "待补", "待写", "待定", "占位", "此处补", "后续补", "样例文本", "示例文本")
META_NARRATION_TERMS = ("本章的核心是", "结果落地：", "承接 ch", "章末压力已经具体化")


def _normalize(value: str) -> str:
    return re.sub(r"[\s\W_]+", "", value or "")


def _count_cn_chars(value: str) -> int:
    return len(re.findall(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]", value or ""))


def read_draft(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    raw = path.read_text(encoding="utf-8-sig")
    if not raw.startswith("---\n"):
        return None
    parts = raw.split("---\n", 2)
    if len(parts) != 3:
        return None
    metadata = {
        key.strip(): value.strip()
        for line in parts[1].splitlines()
        if ":" in line
        for key, value in [line.split(":", 1)]
    }
    body = re.sub(r"(?m)^#.*\n?", "", parts[2]).strip()
    return {"metadata": metadata, "body": body, "path": str(path)}


def _shingles(value: str) -> set[str]:
    value = _normalize(value)
    return {value[index:index + 5] for index in range(max(0, len(value) - 4))}


def _similarity(left: str, right: str) -> float:
    a, b = _shingles(left), _shingles(right)
    return len(a & b) / len(a | b) if a and b else 0.0


def audit_candidate_assets(project_id: str, outline_path: Path, drafts: dict[int, Path]) -> dict[str, Any]:
    """Audit a batch without changing its outlines, drafts, or Readiness."""
    import json

    document = json.loads(outline_path.read_text(encoding="utf-8-sig")) if outline_path.exists() else {}
    outlines = {int(item["chapter"]): item for item in document.get("chapters", []) if isinstance(item, dict) and str(item.get("chapter", "")).isdigit()}
    issues: list[dict[str, Any]] = []
    draft_rows: dict[int, dict[str, Any]] = {}
    for chapter, path in sorted(drafts.items()):
        draft = read_draft(path)
        if not draft:
            issues.append({"chapter": chapter, "code": "candidate_draft_missing_or_malformed", "severity": "error"})
            continue
        draft_rows[chapter] = draft
        body = draft["body"]
        chars = _count_cn_chars(body)
        if chars < MIN_CANDIDATE_CN_CHARS:
            issues.append({"chapter": chapter, "code": "candidate_draft_too_short", "severity": "error", "characters": chars, "minimum": MIN_CANDIDATE_CN_CHARS})
        for term in PLACEHOLDER_TERMS:
            if term.lower() in body.lower():
                issues.append({"chapter": chapter, "code": "candidate_placeholder_term", "severity": "error", "term": term})
        for term in META_NARRATION_TERMS:
            if term.lower() in body.lower():
                issues.append({"chapter": chapter, "code": "candidate_meta_narration_leak", "severity": "error", "term": term})

    for field in ("goal", "character_turn", "end_hook"):
        seen: dict[str, list[int]] = defaultdict(list)
        for chapter, outline in outlines.items():
            value = _normalize(str(outline.get(field, "")))
            if len(value) >= 30:
                seen[value].append(chapter)
        for chapters in seen.values():
            if len(chapters) > 1:
                issues.append({"chapters": chapters, "code": f"repeated_outline_{field}", "severity": "error"})

    chapters = sorted(draft_rows)
    for left, right in zip(chapters, chapters[1:]):
        score = _similarity(draft_rows[left]["body"], draft_rows[right]["body"])
        if score >= NEAR_DUPLICATE_THRESHOLD:
            issues.append({"chapters": [left, right], "code": "adjacent_candidate_near_duplicate", "severity": "error", "similarity": round(score, 3)})

    paragraph_index: dict[str, list[int]] = defaultdict(list)
    for chapter, draft in draft_rows.items():
        for paragraph in re.split(r"\n\s*\n", draft["body"]):
            normalized = _normalize(paragraph)
            if len(normalized) >= 100:
                paragraph_index[normalized].append(chapter)
    for chapters in paragraph_index.values():
        if len(chapters) > 1:
            issues.append({"chapters": chapters, "code": "repeated_candidate_long_paragraph", "severity": "error"})

    by_chapter: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for issue in issues:
        for chapter in issue.get("chapters", [issue.get("chapter")]):
            if isinstance(chapter, int):
                by_chapter[chapter].append(issue)
    return {
        "project_id": project_id,
        "status": "ready" if not issues else "needs_attention",
        "outline_path": str(outline_path),
        "chapter_count": len(drafts),
        "issues": issues,
        "issues_by_chapter": {str(chapter): entries for chapter, entries in sorted(by_chapter.items())},
        "policy": {
            "minimum_candidate_cn_chars": MIN_CANDIDATE_CN_CHARS,
            "near_duplicate_threshold": NEAR_DUPLICATE_THRESHOLD,
            "placeholder_terms": list(PLACEHOLDER_TERMS),
            "meta_narration_terms": list(META_NARRATION_TERMS),
        },
        "boundary": "Read-only candidate quality gate; no canon, finalization, publication, or Readiness confirmation change.",
    }
