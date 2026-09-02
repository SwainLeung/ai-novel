#!/usr/bin/env python3
"""Index legacy manuscripts into review-only Readiness and story-hook candidates.

The importer never writes canon and never marks a chapter AI-ready.  It extracts
what the existing manuscript already says, then uses the chapter outline only
to fill gaps.  Both the resulting Readiness brief and every extracted ``梗``
remain auditable, review-required records.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from nwd_utils import atomic_write_json
from project_context import resolve_context


SCHEMA_VERSION = "legacy-content-registry-v2"
_SECTION = re.compile(r"(?ms)^\[(?P<name>[^\]]+)\]\s*$\s*(?P<value>.*?)(?=^\[|\Z)")
_CHAPTER_FILE = re.compile(r"^ch0*(\d+)(?:[a-z])?\.nwd$", re.IGNORECASE)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def _id(prefix: str, *parts: Any) -> str:
    digest = hashlib.sha1(":".join(_text(part) for part in parts).encode("utf-8")).hexdigest()[:16]
    return f"{prefix}_{digest}"


def registry_path(context: Any) -> Path:
    filename = (
        f"{context.project_id}__legacy-content-registry.json"
        if getattr(context, "canonical_naming", False)
        else "legacy-content-registry.json"
    )
    return Path(context.workspace_dir) / filename


def _default_registry(context: Any) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "project_id": context.project_id,
        "created_at": _now(),
        "updated_at": _now(),
        "source_contexts": {},
        "candidates": {},
    }


def load_registry(context: Any) -> dict[str, Any]:
    path = registry_path(context)
    if not path.exists():
        return _default_registry(context)
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return _default_registry(context)
    if not isinstance(value, dict):
        return _default_registry(context)
    value.setdefault("schema_version", SCHEMA_VERSION)
    value.setdefault("project_id", context.project_id)
    # v1 incorrectly represented extracted source material as Readiness itself.
    # The corrected model keeps it only as context for AI proposal generation.
    value.pop("readiness", None)
    value.setdefault("source_contexts", {})
    value.setdefault("candidates", {})
    return value


def _save_registry(context: Any, registry: dict[str, Any]) -> Path:
    registry["schema_version"] = SCHEMA_VERSION
    registry["project_id"] = context.project_id
    registry["updated_at"] = _now()
    path = registry_path(context)
    atomic_write_json(path, registry)
    return path


def _sections(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    raw = path.read_text(encoding="utf-8", errors="replace")
    return {match.group("name").strip(): match.group("value").strip() for match in _SECTION.finditer(raw)}


def _outline_rows(context: Any) -> dict[int, dict[str, Any]]:
    path = getattr(context, "full_plan_file", None) or (Path(context.pages_dir) / "full-book-chapter-plan.json")
    path = Path(path)
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    rows = payload.get("chapters", []) if isinstance(payload, dict) else []
    return {
        int(row["chapter"]): row
        for row in rows
        if isinstance(row, dict) and str(row.get("chapter", "")).isdigit()
    }


def _stage(row: dict[str, Any], chapter: int) -> dict[str, Any]:
    volume = int(row.get("volume_number", 0) or 0)
    part = int(row.get("part_number", 0) or 0)
    volume_title = _text(row.get("volume_title"))
    part_title = _text(row.get("part_title"))
    label = " / ".join(item for item in (volume_title, part_title) if item) or f"第{chapter}章"
    return {
        "chapter": chapter,
        "volume_number": volume or None,
        "volume_title": volume_title,
        "part_number": part or None,
        "part_title": part_title,
        "chapter_in_part": row.get("chapter_in_part"),
        "chapter_range": row.get("part_range", []),
        "label": label,
    }


def _source_ref(kind: str, locator: str, content: str) -> dict[str, Any]:
    return {
        "source_kind": kind,
        "locator": locator,
        "content_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
    }


def _first_nonempty(*values: Any, default: str) -> str:
    for value in values:
        text = _text(value)
        if text:
            return text
    return default


def _source_context(chapter: int, sections: dict[str, str], row: dict[str, Any]) -> dict[str, Any]:
    storyboard = _text(sections.get("StoryBoard"))
    scenes = _text(sections.get("Scenes"))
    body = _text(sections.get("Body"))
    description = _text(sections.get("description"))
    outline_core = _text(row.get("core"))
    choice = _text(row.get("character_choice"))
    result = _text(row.get("causal_result"))
    hook = _text(row.get("hook"))
    location = _first_nonempty(sections.get("Location"), row.get("location"), default="以正文场景为准")
    stage = _stage(row, chapter)
    has_manuscript = bool(storyboard or scenes or body)
    source_mode = "manuscript_extracted" if has_manuscript else "outline_inferred"
    intent = _first_nonempty(storyboard, description, outline_core, default=f"整理第{chapter}章的写作目标")
    chapter_context = _first_nonempty(storyboard, outline_core, scenes, default=f"第{chapter}章既有创作上下文")
    provenance: list[dict[str, Any]] = []
    if has_manuscript:
        provenance.append(_source_ref("legacy_manuscript", f"ch{chapter:03d}.nwd", body or storyboard or scenes))
    if row:
        provenance.append(_source_ref("chapter_outline", f"chapter:{chapter}", json.dumps(row, ensure_ascii=False, sort_keys=True)))
    return {
        "chapter": chapter,
        "intent": intent,
        "summary": chapter_context,
        "source_mode": source_mode,
        "confidence": 0.82 if has_manuscript else 0.56,
        "stage": stage,
        "manuscript_evidence": {
            "storyboard": storyboard,
            "scenes": scenes,
            "location": location,
            "body_excerpt": body[:1800],
        },
        "outline_evidence": {
            "core": outline_core,
            "character_choice": choice,
            "causal_result": result,
            "hook": hook,
            "type": _text(row.get("type")),
        },
        "provenance": provenance,
        "review_required": True,
        "not_readiness": True,
        "purpose": "AI 生成 Readiness 的上下文，不是已批准的 Readiness。",
    }


def _candidate_specs(chapter: int, sections: dict[str, str], row: dict[str, Any]) -> list[tuple[str, str, str]]:
    specs: list[tuple[str, str, str]] = []
    hook = _text(row.get("hook"))
    if hook:
        specs.append(("hook", hook, "chapter_outline"))
    for trope in row.get("key_tropes", []) if isinstance(row.get("key_tropes"), list) else []:
        if _text(trope):
            specs.append(("trope", _text(trope), "chapter_outline"))
    for thread in row.get("thread_obligations", []) if isinstance(row.get("thread_obligations"), list) else []:
        if not isinstance(thread, dict):
            continue
        content = _first_nonempty(thread.get("expected_twist"), thread.get("thread_name"), default="")
        if content:
            specs.append(("foreshadowing", content, "chapter_outline"))
    storyboard = _text(sections.get("StoryBoard"))
    if storyboard and not hook:
        specs.append(("scene_premise", storyboard, "legacy_manuscript"))
    return specs


def _merge_source_refs(existing: list[dict[str, Any]], incoming: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: dict[tuple[str, str, str], dict[str, Any]] = {}
    for ref in [*existing, *incoming]:
        if isinstance(ref, dict):
            key = (_text(ref.get("source_kind")), _text(ref.get("locator")), _text(ref.get("content_sha256")))
            merged[key] = ref
    return list(merged.values())


def _register_candidate(
    registry: dict[str, Any],
    *,
    chapter: int,
    category: str,
    content: str,
    stage: dict[str, Any],
    source_refs: list[dict[str, Any]],
    recorded_at: str,
) -> bool:
    candidate_id = _id("story_candidate", chapter, category, content)
    candidates = registry.setdefault("candidates", {})
    existing = candidates.get(candidate_id)
    if isinstance(existing, dict):
        existing["stage"] = stage
        existing["source_refs"] = _merge_source_refs(existing.get("source_refs", []), source_refs)
        existing["updated_at"] = recorded_at
        return False
    candidates[candidate_id] = {
        "candidate_id": candidate_id,
        "candidate_kind": "story_hook",
        "category": category,
        "content": content,
        "stage": stage,
        "source_refs": source_refs,
        "status": "candidate",
        "is_retired": False,
        "canon_status": "not_canon",
        "review_required": True,
        "reversible": True,
        "registered_at": recorded_at,
        "updated_at": recorded_at,
        "history": [{
            "event": "registered",
            "at": recorded_at,
            "actor": "legacy-content-importer",
            "from_status": None,
            "to_status": "candidate",
            "reason": "从既有文稿或粗纲登记为备选梗；未进入 canon。",
        }],
    }
    return True


def _chapter_numbers(context: Any, requested: Iterable[int] | None) -> list[int]:
    if requested is not None:
        return sorted({int(item) for item in requested if int(item) > 0})
    numbers: set[int] = set()
    for path in Path(context.chapters_dir).glob("*.nwd"):
        match = _CHAPTER_FILE.match(path.name)
        if match:
            numbers.add(int(match.group(1)))
    return sorted(numbers)


def sync_legacy_content_registry(context: Any, chapters: Iterable[int] | None = None) -> dict[str, Any]:
    """Extract historical records for selected chapters and persist a safe registry."""
    registry = load_registry(context)
    rows = _outline_rows(context)
    indexed_contexts = 0
    registered_candidates = 0
    now = _now()
    numbers = _chapter_numbers(context, chapters)
    for chapter in numbers:
        path = Path(context.chapters_dir) / f"ch{chapter:03d}.nwd"
        sections = _sections(path)
        row = rows.get(chapter, {})
        if not sections and not row:
            continue
        source_context = _source_context(chapter, sections, row)
        source_hash = hashlib.sha256(json.dumps({"sections": sections, "outline": row}, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
        source_context.update({
            "source_revision_sha256": source_hash,
            "updated_at": now,
        })
        registry.setdefault("source_contexts", {})[str(chapter)] = source_context
        indexed_contexts += 1
        refs = source_context["provenance"] or [_source_ref("chapter_outline", f"chapter:{chapter}", json.dumps(row, ensure_ascii=False))]
        for category, content, _source_kind in _candidate_specs(chapter, sections, row):
            if _register_candidate(
                registry,
                chapter=chapter,
                category=category,
                content=content,
                stage=_stage(row, chapter),
                source_refs=refs,
                recorded_at=now,
            ):
                registered_candidates += 1
    path = _save_registry(context, registry)
    return {
        "path": str(path),
        "chapters": numbers,
        "source_contexts_indexed": indexed_contexts,
        "candidates_registered": registered_candidates,
        "candidate_total": len(registry.get("candidates", {})),
    }


def chapter_source_context(context: Any, chapter: int) -> dict[str, Any]:
    record = load_registry(context).get("source_contexts", {}).get(str(chapter))
    return {"found": isinstance(record, dict), "record": record if isinstance(record, dict) else None}


def list_story_candidates(context: Any, *, chapter: int | None = None, include_retired: bool = False) -> list[dict[str, Any]]:
    values = load_registry(context).get("candidates", {}).values()
    result = []
    for candidate in values:
        if not isinstance(candidate, dict):
            continue
        if chapter is not None and candidate.get("stage", {}).get("chapter") != chapter:
            continue
        if not include_retired and candidate.get("is_retired"):
            continue
        result.append(candidate)
    return sorted(result, key=lambda item: (item.get("stage", {}).get("chapter", 0), item.get("candidate_id", "")))


def retire_story_candidate(context: Any, candidate_id: str, reviewer_id: str, reason: str) -> dict[str, Any]:
    reviewer_id, reason = _text(reviewer_id), _text(reason)
    if len(reviewer_id) < 2 or not reason:
        raise ValueError("注销备选梗必须提供具名审核者和原因")
    registry = load_registry(context)
    candidate = registry.get("candidates", {}).get(candidate_id)
    if not isinstance(candidate, dict):
        raise ValueError("备选梗不存在")
    if candidate.get("is_retired"):
        raise ValueError("备选梗已经注销")
    timestamp = _now()
    candidate.update({
        "status": "retired",
        "is_retired": True,
        "retired_at": timestamp,
        "retired_by": reviewer_id,
        "retirement_reason": reason,
        "updated_at": timestamp,
    })
    candidate.setdefault("history", []).append({
        "event": "retired",
        "at": timestamp,
        "actor": reviewer_id,
        "from_status": "candidate",
        "to_status": "retired",
        "reason": reason,
    })
    path = _save_registry(context, registry)
    return {"candidate": candidate, "path": str(path)}


def _parse_chapter_spec(value: str) -> list[int]:
    result: set[int] = set()
    for item in _text(value).split(","):
        if not item:
            continue
        if "-" in item:
            start, end = (int(part) for part in item.split("-", 1))
            result.update(range(min(start, end), max(start, end) + 1))
        else:
            result.add(int(item))
    return sorted(result)


def main() -> int:
    parser = argparse.ArgumentParser(description="提取既有文稿的 Readiness，并将梗登记为可追溯备选")
    parser.add_argument("--chapters", help="章节范围，例如 1-30,42；省略时仅处理已有 .nwd 文稿")
    parser.add_argument("--project-id")
    parser.add_argument("--project-root", type=Path)
    args = parser.parse_args()
    context = resolve_context(args.project_id, project_root=args.project_root)
    chapters = _parse_chapter_spec(args.chapters) if args.chapters else None
    print(json.dumps(sync_legacy_content_registry(context, chapters), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
