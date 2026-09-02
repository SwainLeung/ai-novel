#!/usr/bin/env python3
"""Candidate-only adaptation-first contract for animation, short drama, and comic drama."""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from human_writing_readiness import _load, _save, readiness_path
from project_context import resolve_context

ACTION_MARKERS = ("抬", "按", "拔", "踢", "转", "冲", "砸", "推", "躲", "盯", "站", "走", "落", "抓")
INNER_MARKERS = ("心想", "心里", "暗自", "觉得", "想道", "思忖", "脑中", "内心")
SCENE_MARKERS = ("门", "雨", "灯", "巷", "堂", "府", "街", "台", "城", "车", "刀")


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _read(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _write(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        temporary = Path(handle.name)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def contract_path(context: Any) -> Path:
    return context.workspace_dir / f"{context.project_id}__adaptation-first-contract.json"


def _contract(context: Any) -> dict[str, Any]:
    return {
        "schema_version": "adaptation-first-candidate-v1",
        "project_id": context.project_id,
        "status": "candidate",
        "canon_status": "not_canon",
        "updated_at": _now(),
        "targets": ["动画", "竖屏短剧", "漫剧"],
        "golden_three": [
            "开篇直入可见困境、明确冲突和章末钩子；不以世界观讲解替代事件。",
            "每章至少给出一个可分镜动作、一个具体场景锚点和一个可拍摄的情绪动作。",
            "前三章完成一次小爽点；第十章完成一次可拆分的大转折。",
        ],
        "narration": {
            "prefer": ["动作", "场景", "可见细节", "对话推进", "情绪外化"],
            "warn": ["堆叠形容词", "长段内心独白", "先讲设定后发生事件"],
        },
        "character_casting": [
            "主角和关键配角须有一句话标签、极致反差、可视化标志物和可执行行为。",
            "角色传播点必须能落到选角方向、服化道或标志性动作。",
        ],
        "rhythm": {"micro_payoff_every": 3, "major_turn_every": 10, "rule": "稳定起伏优先于章章大高潮。"},
        "market_selection": {
            "mode": "human-maintained scorecard",
            "axes": ["目标格式适配", "开篇钩子", "镜头可视化", "角色记忆与选角", "情绪节奏", "单元可拆分", "主线延展", "制作成本"],
            "rule": "每卷与新选题均需人工填写评分和市场备注；系统不把短期热点自动写入 canon。",
        },
        "boundary": "All adaptation guidance is candidate-only. It cannot rewrite human text, lock Readiness, promote canon, or publish.",
    }


def evaluate_draft_adaptation(chapter: int, body: str) -> dict[str, Any]:
    action = sum(body.count(marker) for marker in ACTION_MARKERS)
    inner = sum(body.count(marker) for marker in INNER_MARKERS)
    scene = sum(body.count(marker) for marker in SCENE_MARKERS)
    dialogue = body.count("“") + body.count("”")
    visual_score = min(100, 35 + action * 3 + scene * 2 + dialogue * 2 - inner * 8)
    warnings = []
    if inner > max(2, action // 2):
        warnings.append("内心独白信号偏多：改写时优先用动作、表情、场景和对白外化情绪。")
    if action < 3:
        warnings.append("可分镜动作不足：补一个可见动作链。")
    if scene < 2:
        warnings.append("具体场景锚点不足：补地点、道具、光线或空间关系。")
    return {
        "status": "candidate_review",
        "chapter": int(chapter),
        "formats": ["动画", "竖屏短剧", "漫剧"],
        "visual_score": visual_score,
        "signals": {"action": action, "scene": scene, "dialogue": dialogue, "interior": inner},
        "rhythm": {"micro_payoff": int(chapter) % 3 == 0, "major_turn": int(chapter) % 10 == 0},
        "warnings": warnings,
        "guidance": "直入困境与冲突；镜头化动作和场景优先；情绪由动作呈现；角色标签与钩子必须可见。",
        "candidate_only": True,
        "canon_status": "not_canon",
    }


def apply_adaptation_first(project_id: str) -> dict[str, Any]:
    context = resolve_context(project_id)
    contract = _contract(context)
    _write(contract_path(context), contract)
    creation_path = context.pages_dir / f"{context.project_id}__creation-brief.json"
    creation = _read(creation_path)
    if creation:
        creation["adaptation"] = {
            "status": "candidate",
            "canon_status": "not_canon",
            "contract_ref": str(contract_path(context)),
            "targets": contract["targets"],
            "selection_rule": contract["market_selection"]["rule"],
        }
        _write(creation_path, creation)
    blueprint_path = context.pages_dir / f"{context.project_id}__initial-blueprint-candidates.json"
    blueprint = _read(blueprint_path)
    if isinstance(blueprint.get("volumes"), list):
        for volume in blueprint["volumes"]:
            if isinstance(volume, dict):
                volume["adaptation_market_screening_candidate"] = {
                    "status": "pending_human_score",
                    "targets": contract["targets"],
                    "axes": contract["market_selection"]["axes"],
                    "unit_arc_requirement": "本卷可拆为强冲突单元，同时推进全书主线。",
                    "canon_status": "not_canon",
                }
        _write(blueprint_path, blueprint)
    database = _load(readiness_path(context))
    records = database.setdefault("chapters", {})
    updated = 0
    for key, record in records.items():
        if not key.isdigit() or not isinstance(record, dict):
            continue
        chapter = int(key)
        record["adaptation_review_candidate"] = {
            "status": "candidate_guidance",
            "targets": contract["targets"],
            "rhythm": {"micro_payoff": chapter % 3 == 0, "major_turn": chapter % 10 == 0},
            "required_beats": ["可见困境/冲突", "可分镜动作与场景", "角色标签或反差", "章末可拍钩子"],
            "market_selection_ref": "human-maintained scorecard",
            "boundary": "Candidate review aid only; does not alter locked human-approved Readiness.",
        }
        updated += 1
    _save(readiness_path(context), database)
    return {"project_id": context.project_id, "status": "candidate", "canon_status": "not_canon", "contract_path": str(contract_path(context)), "readiness_records_tagged": updated, "volume_scorecards_tagged": len(blueprint.get("volumes", [])), "targets": contract["targets"]}


def dashboard(project_id: str) -> dict[str, Any]:
    context = resolve_context(project_id)
    contract = _read(contract_path(context))
    records = _load(readiness_path(context)).get("chapters", {})
    reviews = [record.get("adaptation_review_candidate") for record in records.values() if isinstance(record, dict) and isinstance(record.get("adaptation_review_candidate"), dict)]
    return {"project_id": context.project_id, "status": "candidate", "canon_status": "not_canon", "contract": contract, "reviewed_chapters": len(reviews), "micro_payoff_chapters": sum(1 for item in reviews if item.get("rhythm", {}).get("micro_payoff")), "major_turn_chapters": sum(1 for item in reviews if item.get("rhythm", {}).get("major_turn")), "boundary": "Adaptation checks are candidate-only and require human market-score review."}


def audit(project_id: str) -> dict[str, Any]:
    context = resolve_context(project_id)
    contract = _read(contract_path(context))
    records = _load(readiness_path(context)).get("chapters", {})
    errors = []
    if contract.get("canon_status") != "not_canon" or not contract.get("market_selection", {}).get("axes"):
        errors.append("missing adaptation-first contract or market scorecard")
    for key, record in records.items():
        if key.isdigit() and isinstance(record, dict) and not record.get("adaptation_review_candidate"):
            errors.append(f"chapter {key}: adaptation review missing")
    return {"project_id": context.project_id, "passed": not errors, "errors": errors, "boundary": "candidate/not_canon"}
