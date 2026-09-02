#!/usr/bin/env python3
"""Build transparent candidate Readiness briefs from a selected-volume rough outline.

This utility intentionally does not call an external model, confirm a brief, lock
writing detection, create prose, or promote canon.  It gives a human reviewer a
complete per-chapter candidate packet to inspect before any writing workflow runs.
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from human_writing_readiness import REQUIRED_FIELDS, _load, _save, brief_hash, readiness_path
from initial_book_blueprint import get_writing_plan
from project_context import resolve_context


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _read(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def _write(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", suffix=".tmp", delete=False) as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        temporary = Path(handle.name)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def candidate_summary_path(context: Any) -> Path:
    return context.workspace_dir / f"{context.project_id}__volume-readiness-candidates.json"


def _creation_brief(context: Any) -> dict[str, Any]:
    return _read(context.pages_dir / f"{context.project_id}__creation-brief.json")


def _brief_for_chapter(plan: dict[str, Any], chapter: dict[str, Any], creation: dict[str, Any]) -> dict[str, str]:
    seed = creation.get("story_seed", {}) if isinstance(creation.get("story_seed"), dict) else {}
    targets = creation.get("construction_targets", {}) if isinstance(creation.get("construction_targets"), dict) else {}
    volume = plan.get("volume", {})
    protagonist = str(seed.get("protagonist_name") or "主角")
    chapter_no = int(chapter["chapter"])
    phase = int(chapter.get("phase") or 1)
    purpose = str(volume.get("candidate_purpose") or "推进本卷阶段目标")
    conflict = str(chapter.get("candidate_conflict") or volume.get("candidate_conflict") or "承担选择后果")
    hook = str(chapter.get("candidate_hook") or volume.get("end_hook") or "留下可回收线索")
    return {
        "who": f"{protagonist}与本章冲突相关人物（姓名和关系由人工审阅补全）",
        "what": str(chapter.get("candidate_goal") or purpose),
        "when": f"{volume.get('title', f'第{plan.get("selected_volume")}卷')}·第{chapter_no}章·阶段{phase}",
        "where": "遵循候选世界观与当前卷场景；具体地点由人工确认",
        "why": f"服务于本卷目标：{purpose}",
        "how": f"围绕“{conflict}”安排可逆的选择、代价与信息差，章末落到“{hook}”。",
        "pov_voice": str(targets.get("pov") or "第三人称限知") + "；保持候选设定的叙事边界",
        "emotional_shift": "从当前困境/误判推进到更明确的选择压力",
        "canon_constraints": "仅引用 candidate/not_canon 世界观、力量体系、粗纲和伏笔；不得擅自确认事实或角色关系。",
        "decision_stakes": f"选择将影响后续善恶/代价结算，并留下可回收后果：{hook}",
        "output_boundary": "仅作为正文前 Readiness 候选；不生成正文、不定稿、不发布、不转正 canon。",
        "human_review_target": "人工核对人物、地点、因果、世界规则、力量代价与章节钩子后，才可确认并锁定。",
        "style_guidance": str(targets.get("tone") or "保持人物驱动与中快节奏"),
        "audience_hook": hook,
        "research_boundaries": "不新增未经人工确认的现实资料、世界规则或力量等级。",
        "risk_flags": "候选章纲为模板化推导，必须防止跨章重复、设定漂移和未审阅事实进入正文。",
    }


def build_volume_readiness_candidates(project_id: str) -> dict[str, Any]:
    context = resolve_context(project_id)
    if context.layout != "project-v2":
        raise ValueError("candidate readiness builder requires a project-v2 novel")
    plan = get_writing_plan(project_id)
    creation = _creation_brief(context)
    database_path = readiness_path(context)
    database = _load(database_path)
    records = database.setdefault("chapters", {})
    generated = 0
    preserved = 0
    now = _now()
    requester = str((plan.get("selection") or {}).get("reviewer_id") or "human-reviewer")
    for chapter in plan["chapters"]:
        number = int(chapter["chapter"])
        existing = records.get(str(number), {})
        locked = existing.get("writing_detection") if isinstance(existing, dict) else None
        if isinstance(locked, dict) and locked.get("state") == "locked":
            preserved += 1
            continue
        candidate = _brief_for_chapter(plan, chapter, creation)
        missing = [key for key in REQUIRED_FIELDS if not candidate.get(key)]
        if missing:
            raise ValueError(f"candidate readiness missing required fields for chapter {number}: {', '.join(missing)}")
        records[str(number)] = {
            "chapter": number,
            "generation": {
                "status": "candidate_generated",
                "generated_at": now,
                "source": "candidate-rough-outline-template-v1",
                "candidate_only": True,
                "canon_status": "not_canon",
                "message": "由已选卷候选粗纲推导；等待具名人工审阅与确认。",
            },
            "proposal": {
                "source": "candidate-rough-outline-template-v1",
                "requested_by": requester,
                "intent": str(chapter.get("candidate_goal") or "推进候选章节目标"),
                "model": "local-candidate-template-v1",
                "proposed_at": now,
                "brief": candidate,
                "human_input": {},
                "brief_sha256": brief_hash(candidate),
                "candidate_only": True,
                "canon_status": "not_canon",
                "source_chapter": number,
                "source_volume": plan["selected_volume"],
            },
            "human_confirmation": None,
            "writing_detection": None,
        }
        generated += 1
    database["schema_version"] = "human-writing-readiness-v3"
    _save(database_path, database)
    summary = {
        "schema_version": "volume-readiness-candidates-v1",
        "project_id": context.project_id,
        "selected_volume": plan["selected_volume"],
        "chapter_range": plan["volume"].get("chapter_range", []),
        "generated_at": now,
        "status": "candidate",
        "canon_status": "not_canon",
        "candidate_count": len(plan["chapters"]),
        "generated": generated,
        "preserved_locked": preserved,
        "readiness_path": str(database_path),
        "review_gate": "Each chapter requires explicit named human confirmation before writing_detection can be locked.",
    }
    _write(candidate_summary_path(context), summary)
    return summary


def readiness_summary(project_id: str) -> dict[str, Any]:
    context = resolve_context(project_id)
    data = _load(readiness_path(context))
    records = data.get("chapters", {}) if isinstance(data.get("chapters"), dict) else {}
    plan = get_writing_plan(project_id)
    selected = {int(item["chapter"]) for item in plan["chapters"]}
    relevant = [record for key, record in records.items() if key.isdigit() and int(key) in selected and isinstance(record, dict)]
    generated = sum(1 for record in relevant if record.get("generation", {}).get("status") == "candidate_generated")
    confirmed = sum(
        1 for record in relevant
        if isinstance(record.get("human_confirmation"), dict) and record["human_confirmation"].get("confirmed")
    )
    locked = sum(
        1 for record in relevant
        if isinstance(record.get("writing_detection"), dict) and record["writing_detection"].get("state") == "locked"
    )
    return {
        "project_id": context.project_id,
        "selected_volume": plan["selected_volume"],
        "status": "candidate",
        "canon_status": "not_canon",
        "chapters": len(relevant),
        "candidate_generated": generated,
        "human_confirmed": confirmed,
        "writing_detection_locked": locked,
        "review_required": max(0, len(relevant) - confirmed),
        "summary_path": str(candidate_summary_path(context)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="从已选卷候选粗纲建立 Readiness 候选")
    parser.add_argument("--project-id", required=True)
    args = parser.parse_args()
    print(json.dumps(build_volume_readiness_candidates(args.project_id), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
