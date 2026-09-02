#!/usr/bin/env python3
"""Replace unedited repeated nd260830 candidate assets with guarded variants.

Human-edited drafts are never overwritten.  The original generated candidates
remain recoverable from Git history; this command records no canon, final, or
publication transition and leaves locked Readiness briefs unchanged.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from candidate_content_quality import audit_candidate_assets, read_draft
from generate_volume_one_candidate_drafts import _draft as volume_one_draft
from generate_volume_one_candidate_drafts import _outline as volume_one_outline
from generate_volume_one_candidate_drafts import _write_json as write_json
from generate_volume_one_candidate_drafts import _write_text as write_text
from generate_volume_two_candidate_assets import CHAPTERS as VOLUME_TWO_CHAPTERS
from generate_volume_two_candidate_assets import draft as volume_two_draft
from generate_volume_two_candidate_assets import outline as volume_two_outline
from project_context import resolve_context


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _read(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def _human_edited(path: Path) -> bool:
    draft = read_draft(path)
    return bool(draft and draft["metadata"].get("last_human_editor"))


def remediate(project_id: str) -> dict[str, Any]:
    context = resolve_context(project_id)
    if context.project_id != "nd260830" or context.layout != "project-v2":
        raise ValueError("repetition remediation is restricted to project-v2 nd260830 candidates")

    volume_one_path = context.pages_dir / f"{context.project_id}__volume-1-detailed-outline-candidates.json"
    volume_two_path = context.pages_dir / f"{context.project_id}__volume-2-detailed-outline-candidates.json"
    existing_one = {
        int(item["chapter"]): item
        for item in _read(volume_one_path).get("chapters", [])
        if isinstance(item, dict) and str(item.get("chapter", "")).isdigit()
    }
    volume_one = [existing_one[chapter] if chapter <= 4 and chapter in existing_one else volume_one_outline(chapter) for chapter in range(1, 101)]
    volume_two = [volume_two_outline(chapter) for chapter in VOLUME_TWO_CHAPTERS]

    write_json(volume_one_path, {
        "schema_version": "volume-1-detailed-outline-candidates-v2",
        "project_id": context.project_id,
        "selected_volume": 1,
        "generated_at": _now(),
        "status": "candidate",
        "canon_status": "not_canon",
        "chapter_count": 100,
        "chapters": volume_one,
        "remediation": "repetition-guard-v1; chapters with human-edited draft content were preserved",
        "review_boundary": "Candidate-only revision; no Readiness confirmation, canon, final, or publication transition.",
    })
    write_json(volume_two_path, {
        "schema_version": "volume-2-detailed-outline-candidates-v2",
        "project_id": context.project_id,
        "selected_volume": 2,
        "chapter_range": [101, 200],
        "generated_at": _now(),
        "status": "candidate",
        "canon_status": "not_canon",
        "chapter_count": 100,
        "chapters": volume_two,
        "remediation": "repetition-guard-v1",
        "review_boundary": "Candidate-only revision; no Readiness confirmation, canon, final, or publication transition.",
    })

    rewritten: list[int] = []
    preserved: list[int] = []
    by_chapter = {item["chapter"]: item for item in [*volume_one, *volume_two]}
    for chapter in range(1, 201):
        if chapter <= 3:
            preserved.append(chapter)
            continue
        suffix = "volume-one-candidate" if chapter <= 100 else "volume-two-candidate"
        path = context.drafts_dir / "candidates" / f"chapter-{chapter:04d}__{suffix}.md"
        if _human_edited(path):
            preserved.append(chapter)
            continue
        item = by_chapter[chapter]
        rendered = volume_one_draft(context.project_id, chapter, item) if chapter <= 100 else volume_two_draft(context.project_id, chapter, item)
        write_text(path, rendered)
        rewritten.append(chapter)

    quality_one = audit_candidate_assets(context.project_id, volume_one_path, {
        chapter: context.drafts_dir / "candidates" / (f"chapter-{chapter:04d}__golden-three-candidate.md" if chapter <= 3 else f"chapter-{chapter:04d}__volume-one-candidate.md")
        for chapter in range(1, 101)
    })
    quality_two = audit_candidate_assets(context.project_id, volume_two_path, {
        chapter: context.drafts_dir / "candidates" / f"chapter-{chapter:04d}__volume-two-candidate.md"
        for chapter in VOLUME_TWO_CHAPTERS
    })
    if quality_one["status"] != "ready" or quality_two["status"] != "ready":
        raise RuntimeError(f"content remediation did not satisfy quality gate: v1={len(quality_one['issues'])}, v2={len(quality_two['issues'])}")
    return {
        "project_id": context.project_id,
        "status": "candidate",
        "canon_status": "not_canon",
        "rewritten_chapters": rewritten,
        "preserved_human_or_golden_chapters": preserved,
        "volume_one_quality": quality_one,
        "volume_two_quality": quality_two,
        "rollback": "Git revision before this remediation retains every replaced generated candidate asset.",
        "boundary": "No locked Readiness brief, canon, final prose, or publication state was changed.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Remediate repeated nd260830 candidate assets")
    parser.add_argument("--project-id", required=True)
    args = parser.parse_args()
    print(json.dumps(remediate(args.project_id), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
