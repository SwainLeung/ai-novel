#!/usr/bin/env python3
"""Candidate-only 10-volume initial blueprint, rough outline, and foreshadow generator."""

from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from project_context import resolve_context


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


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


def _read(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def _paths(context: Any) -> dict[str, Path]:
    prefix = context.project_id
    return {
        "brief": context.pages_dir / f"{prefix}__creation-brief.json",
        "blueprint": context.pages_dir / f"{prefix}__initial-blueprint-candidates.json",
        "outline": context.pages_dir / f"{prefix}__rough-outline-candidates.json",
        "foreshadowing": context.ledger_file,
    }


def _brief(context: Any) -> dict[str, Any]:
    return _read(_paths(context)["brief"])


def _world_building(brief: dict[str, Any]) -> dict[str, Any]:
    source = brief.get("world_building", {})
    source = source if isinstance(source, dict) else {}
    power = source.get("power_system", {})
    power = power if isinstance(power, dict) else {}
    factions = source.get("factions", [])
    return {
        "status": "candidate",
        "canon_status": "not_canon",
        "era_context": str(source.get("era_context") or "待人工补充时代背景"),
        "world_rules": str(source.get("world_rules") or "待人工补充世界规则"),
        "factions": [str(item) for item in factions] if isinstance(factions, list) else [],
        "power_system": {
            "source": str(power.get("source") or "待人工补充力量来源"),
            "levels": str(power.get("levels") or "待人工补充力量阶梯"),
            "cost": str(power.get("cost") or "待人工补充力量代价"),
            "limitations": str(power.get("limitations") or "待人工补充使用限制"),
        },
    }


def generate_initial_blueprint(project_id: str) -> dict[str, Any]:
    context = resolve_context(project_id)
    if context.layout != "project-v2":
        raise ValueError("initial blueprint requires a project-v2 novel")
    paths = _paths(context)
    existing = _read(paths["blueprint"])
    if existing.get("human_selection"):
        raise ValueError("a human volume selection already exists; do not overwrite it with regenerated candidates")
    brief = _brief(context)
    overview, seed, targets = brief.get("overview", {}), brief.get("story_seed", {}), brief.get("construction_targets", {})
    volume_count = int(targets.get("planned_volumes") or 10)
    chapters_per_volume = int(targets.get("chapters_per_volume") or 100)
    beats = [
        ("规则初醒", "主角发现善恶与寿命/修行的交换规则，先求活下去", "第一笔高代价收益出现"),
        ("人情做局", "主角用小善小恶试探人心与势力边界", "一次好意反噬成全城误判"),
        ("旧法残卷", "追查被废弃的旧法与灵气复苏传闻", "残卷指向主角身世缺口"),
        ("善恶倒账", "系统账目开始失真，主角被迫选择承担者", "最信任的人被写进负账"),
        ("诸方收网", "管理者、边缘者与掠夺者同时收网", "主角主动制造身份死亡"),
        ("灵潮前夜", "灵气复苏前兆引爆资源争夺", "世界规则第一次公开崩裂"),
        ("天命伪证", "主角发现命运叙事被人为维护", "真相让既有同盟分裂"),
        ("万愿归一", "所有愿力/善恶账汇入同一源头", "力量来源反咬持有者"),
        ("仙帝门槛", "主角逼近终局资格，却需决定保留何种人性", "最终敌手给出共治条件"),
        ("红尘凡愿", "以凡人选择重写力量结算方式", "结局留下可验证但不封死的余波"),
    ]
    volumes = []
    for number in range(1, volume_count + 1):
        name, purpose, hook = beats[(number - 1) % len(beats)]
        start = (number - 1) * chapters_per_volume + 1
        end = number * chapters_per_volume
        volumes.append({
            "volume": number,
            "title": f"第{number}卷·{name}",
            "chapter_range": [start, end],
            "chapter_count": chapters_per_volume,
            "candidate_purpose": purpose,
            "candidate_conflict": seed.get("central_conflict", "主角必须在善意与恶意的收益之间承担后果"),
            "end_hook": hook,
            "status": "candidate",
            "canon_status": "not_canon",
        })
    blueprint = {
        "schema_version": "initial-book-blueprint-v1",
        "project_id": context.project_id,
        "generated_at": _now(),
        "status": "candidate",
        "canon_status": "not_canon",
        "title": overview.get("title", context.title),
        "protagonist": seed.get("protagonist_name", "主角"),
        "volume_count": volume_count,
        "chapters_per_volume": chapters_per_volume,
        "total_chapters": volume_count * chapters_per_volume,
        "world_building": _world_building(brief),
        "volumes": volumes,
        "human_selection": None,
        "writing_access": {"status": "locked", "reason": "select one candidate volume before opening the human writing entry"},
    }
    _write(paths["blueprint"], blueprint)
    return blueprint


def get_blueprint(project_id: str) -> dict[str, Any]:
    context = resolve_context(project_id)
    paths = _paths(context)
    result = _read(paths["blueprint"])
    if not result:
        return generate_initial_blueprint(project_id)
    if "world_building" not in result:
        result["world_building"] = _world_building(_brief(context))
        _write(paths["blueprint"], result)
    return result


def select_volume(project_id: str, volume: int, reviewer_id: str) -> dict[str, Any]:
    context = resolve_context(project_id)
    data = get_blueprint(project_id)
    selected = next((item for item in data["volumes"] if item["volume"] == volume), None)
    if not selected:
        raise ValueError("unknown candidate volume")
    reviewer = str(reviewer_id or "").strip()
    if not reviewer:
        raise ValueError("reviewer_id is required")
    paths = _paths(context)
    outline = _read(paths["outline"])
    previous = data.get("human_selection") or {}
    if outline.get("selected_volume") and int(outline["selected_volume"]) != volume:
        raise ValueError("rough outline already exists for another selected volume; preserve that human decision")
    history = data.get("selection_history", [])
    if previous and (previous.get("volume") != volume or previous.get("reviewer_id") != reviewer):
        history.append(previous)
    data["selection_history"] = history
    data["human_selection"] = {"volume": volume, "reviewer_id": reviewer, "selected_at": _now(), "source": "human_blueprint_selection"}
    data["writing_access"] = {"status": "human_selected", "volume": volume, "reason": "selected volume may enter the human writing workflow after rough outline review"}
    _write(_paths(context)["blueprint"], data)
    return data


def advance_to_rough_outline(project_id: str) -> dict[str, Any]:
    context = resolve_context(project_id)
    blueprint = get_blueprint(project_id)
    selected = blueprint.get("human_selection") or {}
    if not selected.get("volume"):
        raise ValueError("a human must select one candidate volume before advancing")
    chapters = []
    for volume in blueprint["volumes"]:
        start, end = volume["chapter_range"]
        for chapter in range(start, end + 1):
            phase = (chapter - start) // max(1, volume["chapter_count"] // 4) + 1
            chapters.append({
                "chapter": chapter,
                "volume": volume["volume"],
                "phase": min(phase, 4),
                "candidate_goal": f"推进{volume['title']}的阶段目标",
                "candidate_conflict": volume["candidate_conflict"],
                "candidate_hook": volume["end_hook"] if chapter % 10 == 0 else "留下一个可回收的选择后果",
                "status": "candidate",
                "canon_status": "not_canon",
            })
    outline = {
        "schema_version": "rough-outline-candidates-v1",
        "project_id": context.project_id,
        "generated_at": _now(),
        "status": "candidate",
        "canon_status": "not_canon",
        "selected_volume": selected["volume"],
        "chapter_count": len(chapters),
        "chapters": chapters,
        "writing_access": {"status": "human_review_required", "volume": selected["volume"], "reason": "rough outline and foreshadow candidates require human review before writing"},
    }
    foreshadows = {
        "schema_version": "foreshadowing-ledger-candidates-v1",
        "project_id": context.project_id,
        "generated_at": _now(),
        "status": "candidate",
        "canon_status": "not_canon",
        "items": [{
            "id": f"fs-{index:02d}", "plant_chapter": 1 + (index - 1) * 50,
            "payoff_chapter": min(blueprint["total_chapters"], 100 + (index - 1) * 50),
            "candidate": f"伏笔 {index}: 将第{index}个规则代价埋入人物选择，并在后续反转其含义",
            "status": "candidate", "canon_status": "not_canon",
        } for index in range(1, 21)],
    }
    paths = _paths(context)
    _write(paths["outline"], outline)
    _write(paths["foreshadowing"], foreshadows)
    blueprint["advance"] = {
        "generated_at": outline["generated_at"],
        "selected_volume": selected["volume"],
        "rough_outline_chapters": len(chapters),
        "foreshadow_count": len(foreshadows["items"]),
        "status": "candidate",
        "canon_status": "not_canon",
    }
    _write(paths["blueprint"], blueprint)
    return {"blueprint": blueprint, "outline": outline, "foreshadows": foreshadows}


def get_writing_plan(project_id: str) -> dict[str, Any]:
    """Return the selected-volume candidate plan for the project-v2 writing entry."""
    context = resolve_context(project_id)
    blueprint = get_blueprint(project_id)
    selection = blueprint.get("human_selection") or {}
    selected_volume = selection.get("volume")
    if not selected_volume:
        raise ValueError("a human must select a candidate volume before opening the writing plan")
    paths = _paths(context)
    outline = _read(paths["outline"])
    foreshadows = _read(paths["foreshadowing"])
    if not outline.get("chapters"):
        raise ValueError("candidate rough outline must be generated before opening the writing plan")
    volume = next((item for item in blueprint.get("volumes", []) if item.get("volume") == selected_volume), None)
    if not volume:
        raise ValueError("selected candidate volume no longer exists")
    chapters = [item for item in outline.get("chapters", []) if item.get("volume") == selected_volume]
    return {
        "schema_version": "candidate-writing-plan-v1",
        "project_id": context.project_id,
        "status": "candidate",
        "canon_status": "not_canon",
        "selection": selection,
        "selected_volume": selected_volume,
        "volume": volume,
        "chapters": chapters,
        "chapter_count": len(chapters),
        "foreshadow_count": len(foreshadows.get("items", [])),
        "writing_boundary": "Candidate plan only. Human authorship and review are required before prose, canon, or publication.",
    }
