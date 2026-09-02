#!/usr/bin/env python3
"""Apply a human-directed Golden Three setup as candidate planning and Readiness only."""

from __future__ import annotations

import argparse
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from human_writing_readiness import _load, _save, brief_hash, readiness_path
from initial_book_blueprint import get_writing_plan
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
        "directive": context.pages_dir / f"{prefix}__golden-three-directive-candidate.json",
        "candidates": context.pages_dir / f"{prefix}__golden-three-candidates.json",
    }


def _directive(project_id: str) -> dict[str, Any]:
    return {
        "schema_version": "golden-three-directive-candidate-v1",
        "project_id": project_id,
        "status": "candidate",
        "canon_status": "not_canon",
        "source": "human-directed-golden-three-setup",
        "constraints": [
            "梁飞凡是梁国质子，受困于魏国都城的监禁/软禁体系。",
            "梁飞凡平日以恶人面孔示人，背地里还假扮另一名江湖大侠。",
            "江湖传闻恶名质子与蒙面大侠对立，实则二者是同一个人。",
            "明面恶质子身份只积累恶名值并兑换寿命；蒙面大侠身份只积累善意值并兑换修为。两种身份不可同时现身，同一事件可留下彼此纠葛的因果线索。",
            "改编优先：黄金三章直入囚禁困境、公开冲突和章末钩子，不用世界观讲解替代事件；每章要有可分镜动作、具体场景和情绪外化。",
            "角色标签必须可选角、可传播：恶名质子/蒙面大侠的极致反差、斗笠与旧印等可视化标志物、可执行的身份切换动作。",
            "节奏按三章小爽点、十章大转折推进；每卷保留可拆单元强冲突与贯穿主线，市场适配由人工评分卡遴选。",
        ],
        "review_boundary": "Human-directed candidate setup only; it must not be promoted to canon or prose without per-chapter readiness confirmation.",
    }


def _chapter_cards() -> list[dict[str, Any]]:
    return [
        {
            "chapter": 1,
            "title": "恶名囚徒",
            "opening": "魏都质子府的铁门在夜雨中开启，梁飞凡当众杖责替他求情的老仆，坐实“梁国恶质子”的恶名。",
            "core_turn": "夜半，他以藏在囚居暗道中的蒙面侠客身份救下被魏国密探追杀的江湖信使；同一座府邸里，恶名与侠名第一次并存。",
            "system_beat": "系统确立纯增益规则：白日恶质子获得的恶名值可兑换寿命；夜间蒙面大侠获得的善意值可兑换修为。系统只提供正向结算。",
            "end_hook": "系统弹出首个身份选择：明日午时前，梁飞凡要以恶质子坐实魏都的恶名，或在夜里让江湖相信蒙面侠客仍在城中；两张脸不能同场，却会为同一事件留下互相纠葛的证据。",
        },
        {
            "chapter": 2,
            "title": "死敌同席",
            "opening": "魏都茶楼传遍消息：恶质子梁飞凡悬赏缉拿蒙面大侠，价码高到连乞丐都想拿一段衣角换钱。",
            "core_turn": "梁飞凡白日加码悬赏、夜里披上斗篷故意劫走悬赏银；他让两个身份在同一条追捕线上互相逼近。",
            "system_beat": "系统第一次给出结算提示：恶质子身份积累的恶名值可兑换寿命；蒙面侠客救人所得的善意值可兑换修为。两项均为纯增益，不能在同一时刻以两张身份同时结算。",
            "end_hook": "魏国廷尉拿出一枚只属于梁国质子的旧印，宣称蒙面大侠正是梁飞凡的同谋。",
        },
        {
            "chapter": 3,
            "title": "一人双面",
            "opening": "魏都校场公开审讯开始，梁飞凡必须当着所有人承认自己与蒙面大侠不共戴天。",
            "core_turn": "他故意制造“质子刺杀大侠未遂”的现场，再以大侠身份从高台救走证人；敌我双方都以为自己抓到了对方的破绽。",
            "system_beat": "系统揭示规则：恶名值与善意值是彼此独立的增益轨道，前者兑换寿命、后者兑换修为；身份切换受时空与行动约束，系统只提供正向结算。",
            "end_hook": "系统结算后显示一行血字：魏都之中，已有第二个人知道你是同一个人。",
        },
    ]


def _readiness_overrides(card: dict[str, Any]) -> dict[str, str]:
    return {
        "who": "梁飞凡（梁国质子）/魏国监禁体系中的看守与廷尉/梁飞凡假扮的蒙面江湖大侠",
        "what": f"{card['opening']} {card['core_turn']}",
        "when": "魏国都城质子监禁期间，黄金三章开局",
        "where": "魏国都城的质子囚居、茶楼、校场与可回收的暗道网络",
        "why": "用同一人双身份制造身份差和阵营误判；明面恶名换取寿命，暗面善意换取修为，并建立可被动画、短剧和漫剧直接展示的冲突钩子。",
        "how": f"开场直接落在可见困境与冲突上；白天仅以恶质子身份行动并积累恶名，夜晚仅以蒙面侠客身份行动并积累善意。用动作、场景、道具和对白呈现情绪，两张脸不可同场，但可围绕同一事件布置可验证的因果假证据。{card['system_beat']}",
        "pov_voice": "第三人称限知，优先跟随梁飞凡的算计、风险与身份切换时机，不提前揭露旁人未知真相。",
        "emotional_shift": "从受囚与被动羞辱，转为掌控双身份切换节奏；结尾以新的因果证据制造悬念，而非系统惩罚。",
        "canon_constraints": "梁国质子、魏都监禁、恶人面相/蒙面侠客同一人、江湖假对立与善恶值系统均为本轮 candidate 约束；不得自动转正 canon。",
        "decision_stakes": "任何一次身份操作都可能坐实叛国或暴露暗道；系统收益始终是纯增益，戏剧压力来自身份切换与事件因果，而非数值惩罚。",
        "output_boundary": "仅生成候选正文前 Readiness；不生成正文、不定稿、不发布、不确认 canon。",
        "human_review_target": f"核对双身份互斥出场、同事件因果纠葛、魏都监禁可行性、纯增益规则、开局困境/冲突/钩子、镜头可视化、角色标签与章末钩子：{card['end_hook']}",
        "style_guidance": "快节奏、身份反差、悬赏与误判驱动；镜头化动作、具体场景和对白优先，情绪由行为外化；避免堆形容词、长段内心独白和全知碾压。",
        "audience_hook": card["end_hook"],
        "research_boundaries": "不新增未经审阅的魏梁历史设定、武学体系或政治事实。",
        "risk_flags": "双身份不能依赖巧合脱身或同时同场；善恶值规则必须在三章内可理解：恶名→寿命、善意→修为，系统只提供正向结算。",
    }


def apply_golden_three_candidates(project_id: str) -> dict[str, Any]:
    context = resolve_context(project_id)
    plan = get_writing_plan(project_id)
    if int(plan["selected_volume"]) != 1:
        raise ValueError("golden-three candidate setup currently requires selected volume 1")
    directive = _directive(context.project_id)
    cards = _chapter_cards()
    paths = _paths(context)
    _write(paths["directive"], directive)
    candidates = {
        "schema_version": "golden-three-candidates-v1",
        "project_id": context.project_id,
        "selected_volume": 1,
        "generated_at": _now(),
        "status": "candidate",
        "canon_status": "not_canon",
        "directive_ref": str(paths["directive"]),
        "chapters": cards,
        "review_boundary": "No candidate is prose, canon, or a human readiness confirmation.",
    }
    _write(paths["candidates"], candidates)
    readiness_db_path = readiness_path(context)
    readiness = _load(readiness_db_path)
    records = readiness.setdefault("chapters", {})
    requester = str((plan.get("selection") or {}).get("reviewer_id") or "human-reviewer")
    updated = 0
    for card in cards:
        chapter = int(card["chapter"])
        record = records.get(str(chapter), {})
        detection = record.get("writing_detection") if isinstance(record, dict) else None
        if isinstance(detection, dict) and detection.get("state") == "locked":
            raise ValueError(f"chapter {chapter} is already human-confirmed and locked; create a new review cycle instead")
        proposal = record.get("proposal", {}) if isinstance(record, dict) else {}
        proposal = proposal if isinstance(proposal, dict) else {}
        brief = proposal.get("brief", {}) if isinstance(proposal.get("brief"), dict) else {}
        brief.update(_readiness_overrides(card))
        now = _now()
        records[str(chapter)] = {
            "chapter": chapter,
            "generation": {
                "status": "candidate_generated",
                "generated_at": now,
                "source": "human-directed-golden-three-candidate-v1",
                "candidate_only": True,
                "canon_status": "not_canon",
                "message": "已按人类给出的黄金三章指令更新；等待逐章具名确认。",
            },
            "proposal": {
                "source": "human-directed-golden-three-candidate-v1",
                "requested_by": requester,
                "intent": card["title"],
                "model": "human-directed-candidate-plan-v1",
                "proposed_at": now,
                "brief": brief,
                "human_input": {"golden_three_directive": "梁国质子、恶人/侠客双身份、假对立、善恶值系统"},
                "brief_sha256": brief_hash(brief),
                "candidate_only": True,
                "canon_status": "not_canon",
                "golden_three_card": card,
            },
            "human_confirmation": None,
            "writing_detection": None,
        }
        updated += 1
    readiness["schema_version"] = "human-writing-readiness-v3"
    _save(readiness_db_path, readiness)
    return {"directive": directive, "candidates": candidates, "readiness_updated": updated, "readiness_path": str(readiness_db_path)}


def get_golden_three_candidates(project_id: str) -> dict[str, Any]:
    context = resolve_context(project_id)
    return _read(_paths(context)["candidates"])


def get_golden_three_dashboard(project_id: str) -> dict[str, Any]:
    """Read existing Golden Three candidate assets for the project-v2 Dashboard."""
    context = resolve_context(project_id)
    paths = _paths(context)
    detailed = _read(context.pages_dir / f"{context.project_id}__golden-three-detailed-outline-candidates.json")
    drafts_dir = context.drafts_dir / "candidates"
    drafts = []
    for chapter in (1, 2, 3):
        path = drafts_dir / f"chapter-{chapter:04d}__golden-three-candidate.md"
        if not path.exists():
            continue
        raw = path.read_text(encoding="utf-8-sig")
        metadata: dict[str, str] = {}
        body = raw
        if raw.startswith("---\n"):
            _, frontmatter, body = raw.split("---\n", 2)
            for line in frontmatter.splitlines():
                if ":" in line:
                    key, value = line.split(":", 1)
                    metadata[key.strip()] = value.strip()
        title = metadata.get("title", f"第{chapter}章")
        if body.lstrip().startswith("# "):
            _, _, body = body.lstrip().partition("\n")
        drafts.append({
            "chapter": chapter,
            "title": title,
            "status": metadata.get("status", "candidate"),
            "canon_status": metadata.get("canon_status", "not_canon"),
            "body": body.strip(),
        })
    return {
        "project_id": context.project_id,
        "status": "candidate",
        "canon_status": "not_canon",
        "detailed_outline": detailed,
        "drafts": drafts,
        "draft_count": len(drafts),
        "review_boundary": "Read-only candidate outline and draft view. This does not publish, finalize, or promote canon.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="写入黄金三章候选规划与 Readiness")
    parser.add_argument("--project-id", required=True)
    args = parser.parse_args()
    print(json.dumps(apply_golden_three_candidates(args.project_id), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
