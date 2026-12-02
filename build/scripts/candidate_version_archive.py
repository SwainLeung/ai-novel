#!/usr/bin/env python3
"""Candidate-only draft version archive, comparison, and rollback.

Every attributed human save archives the pre-edit candidate body under
``drafts/candidate-versions/<project_id>/`` before the draft is overwritten.
The Dashboard can list versions, compare any archived version with the current
draft, and restore a version through the normal save/sync chain.

Boundaries are unchanged: candidate/not_canon only; archive never touches
canon, formal chapters, publication state, or a locked Readiness brief.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from project_context import resolve_context

SAFE_TS_RE = re.compile(r"[^0-9A-Za-z.-]+")


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _now_ms() -> str:
    """ISO timestamp with microseconds for unique version ordering."""
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _compact_ts(value: str) -> str:
    """Filesystem-safe timestamp: 2026-09-07T10:20:30.123456Z -> 20260907T102030123456."""
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%S%f")


def versions_dir(context: Any) -> Path:
    return context.drafts_dir / "candidate-versions" / context.project_id


def _sha(value: str) -> str:
    import hashlib
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _version_path(context: Any, chapter: int, kind: str, archived_at: str) -> Path:
    stem = f"chapter-{int(chapter):04d}__{kind}__{_compact_ts(archived_at)}"
    return versions_dir(context) / f"{stem}.md"


def _parse_markdown(path: Path) -> tuple[dict[str, str], str, str]:
    """Return (metadata, body, raw frontmatter lines)."""
    raw = path.read_text(encoding="utf-8-sig")
    if not raw.startswith("---\n"):
        raise ValueError(f"frontmatter is missing: {path.name}")
    parts = raw.split("---\n", 2)
    if len(parts) != 3:
        raise ValueError(f"frontmatter is malformed: {path.name}")
    metadata: dict[str, str] = {}
    order: list[str] = []
    for line in parts[1].splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            key = key.strip()
            metadata[key] = value.strip()
            order.append(key)
    body = parts[2].strip()
    if body.startswith("# "):
        _, _, body = body.partition("\n")
    return metadata, body.strip(), parts[1]


def archive_candidate_draft(
    context: Any,
    chapter: int,
    *,
    previous_body: str,
    reviewer_id: str,
    note: str,
    edit_count: int,
    kind: str = "pre_edit",
    reason: str = "",
) -> dict[str, Any]:
    """Archive the pre-edit body of a candidate draft before it is overwritten.

    The archived copy keeps the original frontmatter plus archive stamps.
    """
    chapter = int(chapter)
    if not previous_body.strip():
        raise ValueError(f"nothing to archive for chapter {chapter}: pre-edit body is empty")
    archived_at = _now_ms()
    path = _version_path(context, chapter, kind, archived_at)
    path.parent.mkdir(parents=True, exist_ok=True)
    metadata: dict[str, str] = {
        "project_id": context.project_id,
        "chapter": str(chapter),
        "status": "candidate",
        "canon_status": "not_canon",
        "archived_kind": kind,
        "archived_at": archived_at,
        "archived_by": str(reviewer_id).strip(),
        "archived_note": " ".join(str(note).split()),
        "archived_reason": " ".join(str(reason).split()) if reason else ("编辑前自动归档" if kind == "pre_edit" else "人工回滚前归档"),
        "body_sha256": _sha(previous_body.strip()),
        "edit_index": str(max(0, int(edit_count) - 1)),
        "source": "candidate-version-archive-v1",
    }
    rendered = "---\n" + "\n".join(f"{key}: {value}" for key, value in metadata.items()) + f"\n---\n\n# 第{chapter}章 候选版本归档\n\n{previous_body.strip()}\n"
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", suffix=".tmp", delete=False) as handle:
        handle.write(rendered)
        temporary = Path(handle.name)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return {
        "chapter": chapter,
        "version_id": path.stem,
        "path": str(path),
        "archived_at": metadata["archived_at"],
        "edit_index": metadata["edit_index"],
        "cn_chars": len(re.findall(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]", previous_body)),
        "candidate_only": True,
        "canon_status": "not_canon",
    }


def list_candidate_versions(context: Any, chapter: int) -> list[dict[str, Any]]:
    chapter = int(chapter)
    directory = versions_dir(context)
    results: list[dict[str, Any]] = []
    if not directory.exists():
        return results
    for path in sorted(directory.glob(f"chapter-{chapter:04d}__*.md")):
        try:
            metadata, body, _ = _parse_markdown(path)
        except (ValueError, OSError):
            continue
        if str(metadata.get("chapter", "")) != str(chapter):
            continue
        results.append({
            "version_id": path.stem,
            "chapter": chapter,
            "path": str(path),
            "archived_at": metadata.get("archived_at", ""),
            "archived_by": metadata.get("archived_by", ""),
            "archived_note": metadata.get("archived_note", ""),
            "archived_kind": metadata.get("archived_kind", ""),
            "edit_index": metadata.get("edit_index", ""),
            "body_sha256": metadata.get("body_sha256", ""),
            "cn_chars": len(re.findall(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]", body)),
            "candidate_only": True,
            "canon_status": "not_canon",
        })
    return sorted(results, key=lambda item: str(item["archived_at"]))


def _resolve_version(context: Any, chapter: int, version_id: str) -> Path:
    chapter = int(chapter)
    prefix = f"chapter-{chapter:04d}__"
    if not version_id.startswith(prefix) or not re.fullmatch(r"[\w.\-]+", version_id or ""):
        raise ValueError(f"malformed version_id for chapter {chapter}: {version_id}")
    path = versions_dir(context) / f"{version_id}.md"
    if not path.exists():
        raise ValueError(f"version does not exist for chapter {chapter}: {version_id}")
    return path


def load_version(context: Any, chapter: int, version_id: str) -> dict[str, Any]:
    path = _resolve_version(context, chapter, version_id)
    metadata, body, _ = _parse_markdown(path)
    return {
        "chapter": int(chapter),
        "version_id": path.stem,
        "archived_at": metadata.get("archived_at", ""),
        "archived_by": metadata.get("archived_by", ""),
        "archived_kind": metadata.get("archived_kind", ""),
        "body": body,
        "body_sha256": _sha(body),
        "candidate_only": True,
        "canon_status": "not_canon",
    }


def _current_draft(context: Any, chapter: int) -> dict[str, Any] | None:
    matches = sorted((context.drafts_dir / "candidates").glob(f"chapter-{int(chapter):04d}__*.md"))
    if not matches:
        return None
    path = matches[0]
    try:
        metadata, body, _ = _parse_markdown(path)
    except (ValueError, OSError):
        return None
    return {
        "chapter": int(chapter),
        "version_id": "current",
        "path": str(path),
        "last_human_editor": metadata.get("last_human_editor", ""),
        "last_human_edit_at": metadata.get("last_human_edit_at", ""),
        "body": body,
        "body_sha256": _sha(body),
        "candidate_only": True,
        "canon_status": "not_canon",
    }


def compare_candidate_versions(context: Any, chapter: int, version_id: str, to_version_id: str = "current") -> dict[str, Any]:
    """Paragraph-level diff between an archived version and another version/current."""
    from difflib import SequenceMatcher
    chapter = int(chapter)
    if to_version_id == "current":
        left = load_version(context, chapter, version_id)
        right = _current_draft(context, chapter)
    else:
        left = load_version(context, chapter, version_id)
        right = load_version(context, chapter, to_version_id)
    if right is None:
        raise ValueError(f"current candidate draft does not exist for chapter {chapter}")
    left_paragraphs = [item.strip() for item in left["body"].split("\n\n") if item.strip()]
    right_paragraphs = [item.strip() for item in right["body"].split("\n\n") if item.strip()]
    matcher = SequenceMatcher(a=left_paragraphs, b=right_paragraphs, autojunk=False)
    removed: list[str] = []
    added: list[str] = []
    replaced: list[tuple[str, str]] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag in ("delete", "replace"):
            removed.extend(left_paragraphs[i1:i2])
        if tag in ("insert", "replace"):
            added.extend(right_paragraphs[j1:j2])
        if tag == "replace":
            replaced.extend((left_paragraphs[i], right_paragraphs[j]) for i in range(i1, i2) for j in range(j1, j2))
    clip = lambda values: [" ".join(item.split())[:160] + ("…" if len(" ".join(item.split())) > 160 else "") for item in values]
    removed_text = "\n".join(removed)
    added_text = "\n".join(added)
    cn = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
    return {
        "chapter": chapter,
        "from_version": {"version_id": left["version_id"], "archived_at": left["archived_at"], "archived_by": left["archived_by"]},
        "to_version": {"version_id": right["version_id"], "last_human_editor": right.get("last_human_editor", ""), "last_human_edit_at": right.get("last_human_edit_at", "")},
        "stats": {
            "removed_chars": len(removed_text),
            "added_chars": len(added_text),
            "net_chars": len(right["body"]) - len(left["body"]),
            "removed_cn_chars": len(cn.findall(removed_text)),
            "added_cn_chars": len(cn.findall(added_text)),
            "paragraphs_removed": len(removed),
            "paragraphs_added": len(added),
            "paragraphs_replaced": len(replaced),
            "same": left["body"] == right["body"],
        },
        "removed_paragraphs": clip(removed),
        "added_paragraphs": clip(added),
        "removed_paragraphs_full": removed,
        "added_paragraphs_full": added,
        "candidate_only": True,
        "canon_status": "not_canon",
    }


def restore_candidate_draft(project_id: str, chapter: int, version_id: str, reviewer_id: str, note: str) -> dict[str, Any]:
    """Restore an archived candidate body through the normal save/sync chain."""
    context = resolve_context(project_id)
    chapter = int(chapter)
    reviewer_id = str(reviewer_id or "").strip()
    note = " ".join(str(note or "").split())
    if len(reviewer_id) < 2 or not note:
        raise ValueError("candidate version restore requires a named reviewer and a restore note")
    version = load_version(context, chapter, version_id)
    if version.get("archived_kind") == "baseline":
        raise PermissionError("baseline versions are read-only; choose a manual pre-edit version")
    current = _current_draft(context, chapter)
    if current is None:
        raise ValueError(f"current candidate draft does not exist for chapter {chapter}")
    if current["body_sha256"] == version["body_sha256"]:
        raise ValueError("the chosen version is identical to the current draft; nothing to restore")
    # Go through the shared save path so md, edit audit, Readiness sync,
    # observation history, profile rebuild and downstream refresh stay aligned.
    from generate_volume_one_candidate_drafts import update_volume_one_candidate_draft
    result = update_volume_one_candidate_draft(
        project_id,
        chapter,
        version["body"],
        reviewer_id,
        f"{note}（回滚至版本 {version_id}）",
    )
    return {
        **result,
        "restored_version": {"version_id": version_id, "archived_at": version["archived_at"], "archived_by": version["archived_by"]},
        "boundary": "Candidate version restore only; no canon, formal prose, publication, or locked Readiness change.",
    }


def archive_baseline(project_id: str, reviewer_id: str, note: str = "") -> dict[str, Any]:
    """One-time baseline: archive every existing candidate draft body as kind=baseline."""
    context = resolve_context(project_id)
    reviewer_id = str(reviewer_id or "").strip()
    if len(reviewer_id) < 2:
        raise ValueError("baseline archive requires a named reviewer")
    archived: list[int] = []
    skipped: list[int] = []
    for path in sorted((context.drafts_dir / "candidates").glob("chapter-*.md")):
        try:
            metadata, body, _ = _parse_markdown(path)
            chapter = int(metadata.get("chapter", "0"))
        except (ValueError, OSError):
            continue
        if not chapter or not body:
            continue
        try:
            archive_candidate_draft(
                context,
                chapter,
                previous_body=body,
                reviewer_id=reviewer_id,
                note=note or "盘面基线归档",
                edit_count=0,
                kind="baseline",
                reason="把当前候选盘面固化为可回滚/可对比基线。",
            )
            archived.append(chapter)
        except (OSError, ValueError):
            skipped.append(chapter)
    return {
        "project_id": project_id,
        "status": "candidate",
        "canon_status": "not_canon",
        "archived_chapters": len(archived),
        "archived_range": [min(archived), max(archived)] if archived else [],
        "skipped": skipped,
        "versions_dir": str(versions_dir(context)),
        "boundary": "Baseline archive keeps candidate/not_canon; it never touches canon or locked Readiness.",
    }


def dashboard(context: Any, chapter: int | None = None) -> dict[str, Any]:
    """Read-only version dashboard for the active project (all chapters or one)."""
    result: dict[str, Any] = {
        "project_id": context.project_id,
        "status": "candidate",
        "canon_status": "not_canon",
        "versions_dir": str(versions_dir(context)),
    }
    if chapter is not None:
        result["chapter"] = int(chapter)
        result["versions"] = list_candidate_versions(context, int(chapter))
        result["boundary"] = "Read-only candidate version list."
        return result
    by_chapter: dict[int, list[dict[str, Any]]] = {}
    directory = versions_dir(context)
    if directory.exists():
        for path in sorted(directory.glob("chapter-*.md")):
            match = re.match(r"chapter-(\d{4})__", path.name)
            if not match:
                continue
            num = int(match.group(1))
            by_chapter.setdefault(num, []).append(path.stem)
    result["chapter_count"] = len(by_chapter)
    result["version_count"] = sum(len(items) for items in by_chapter.values())
    result["boundary"] = "Read-only candidate version counts."
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Candidate draft version archive, compare, and restore")
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--reviewer-id", default="")
    parser.add_argument("--chapter", type=int, default=None)
    parser.add_argument("--baseline", action="store_true", help="archive the current candidate surface as kind=baseline")
    parser.add_argument("--versions", action="store_true", help="list versions for --chapter")
    parser.add_argument("--compare", default="", help="compare archived version_id with current")
    parser.add_argument("--note", default="")
    args = parser.parse_args()
    context = resolve_context(args.project_id)
    if args.baseline:
        print(json.dumps(archive_baseline(args.project_id, args.reviewer_id, args.note), ensure_ascii=False, indent=2))
    elif args.versions:
        print(json.dumps(list_candidate_versions(context, args.chapter), ensure_ascii=False, indent=2))
    elif args.compare:
        print(json.dumps(compare_candidate_versions(context, args.chapter, args.compare), ensure_ascii=False, indent=2))
    else:
        print(json.dumps(dashboard(context, args.chapter), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
