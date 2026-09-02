#!/usr/bin/env python3
"""Candidate-only author-feedback learning and 100-chapter lead maintenance.

This module never promotes canon or writes formal chapters.  It learns only from
human-edited candidate drafts in the active project and uses deterministic,
inspectable signals to guide later candidate packets.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from human_writing_readiness import REQUIRED_FIELDS, _load, _save, brief_hash, readiness_path
from project_context import resolve_context

LEAD = 100
BATCH = 10
KNOWN_ANCHORS = ("梁飞凡", "魏都", "质子府", "蒙面大侠", "福伯", "廷尉", "梁国", "魏国", "恶名值", "善意值")


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _sha(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _read(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def _write(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        temporary = Path(handle.name)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _profile_path(context: Any) -> Path:
    return context.workspace_dir / f"{context.project_id}__author-style-profile.json"


def _lead_path(context: Any) -> Path:
    return context.workspace_dir / f"{context.project_id}__candidate-lead-status.json"


def _lead_outline_path(context: Any) -> Path:
    return context.workspace_dir / f"{context.project_id}__auto-lead-candidate-outlines.json"


def _draft_path(context: Any, chapter: int) -> Path | None:
    matches = sorted((context.drafts_dir / "candidates").glob(f"chapter-{chapter:04d}__*.md"))
    return matches[0] if matches else None


def _parse_draft(path: Path) -> tuple[dict[str, str], list[str], str]:
    raw = path.read_text(encoding="utf-8-sig")
    if not raw.startswith("---\n"):
        raise ValueError(f"candidate draft metadata is missing: {path.name}")
    parts = raw.split("---\n", 2)
    if len(parts) != 3:
        raise ValueError(f"candidate draft metadata is malformed: {path.name}")
    metadata: dict[str, str] = {}
    order: list[str] = []
    for line in parts[1].splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        metadata[key] = value.strip()
        order.append(key)
    body = parts[2].strip()
    if body.startswith("# "):
        _, _, body = body.partition("\n")
    return metadata, order, body.strip()


def _write_draft(path: Path, metadata: dict[str, str], order: list[str], body: str) -> None:
    keys = order + [key for key in metadata if key not in order]
    heading = f"# 第{metadata.get('chapter', '')}章 {metadata.get('title', '')}".rstrip()
    rendered = "---\n" + "\n".join(f"{key}: {metadata[key]}" for key in keys) + f"\n---\n\n{heading}\n\n{body.strip()}\n"
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        handle.write(rendered)
        temporary = Path(handle.name)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _clip(value: str, limit: int = 96) -> str:
    value = " ".join(value.split())
    return value[:limit] + ("…" if len(value) > limit else "")


def _observe(body: str) -> dict[str, Any]:
    paragraphs = [item.strip() for item in body.split("\n\n") if item.strip()]
    sentences = [item.strip() for item in re.split(r"[。！？!?]", body) if item.strip()]
    first_person = body.count("我") + body.count("我们")
    third_person = body.count("梁飞凡") + body.count("他")
    anchors = [anchor for anchor in KNOWN_ANCHORS if anchor in body]
    dialogue_chars = sum(body.count(mark) for mark in ("“", "”", "\"") )
    pov = "第一人称" if first_person > third_person * 1.2 else "第三人称限知"
    return {
        "observed_at": _now(),
        "draft_sha256": _sha(body),
        "candidate_only": True,
        "canon_status": "not_canon",
        "facts_candidate": {
            "anchors": anchors,
            "opening_evidence": _clip(paragraphs[0]) if paragraphs else "",
            "ending_evidence": _clip(paragraphs[-1]) if paragraphs else "",
        },
        "narrative_candidate": {
            "pov": pov,
            "paragraph_count": len(paragraphs),
            "sentence_count": len(sentences),
            "average_sentence_chars": round(sum(map(len, sentences)) / max(1, len(sentences)), 1),
            "dialogue_density": round(dialogue_chars / max(1, len(body)), 3),
            "preferred_terminal": "！" if body.count("！") > body.count("。") * 0.22 else "。",
        },
        "boundary": "Auto-extracted candidate observations only; human-approved Readiness brief and canon state are unchanged.",
    }


def _rebuild_profile(context: Any) -> dict[str, Any]:
    samples: list[tuple[int, str, dict[str, str]]] = []
    for path in sorted((context.drafts_dir / "candidates").glob("chapter-*.md")):
        try:
            metadata, _, body = _parse_draft(path)
            chapter = int(metadata.get("chapter", "0"))
        except (ValueError, OSError):
            continue
        if chapter and metadata.get("last_human_editor") and body:
            samples.append((chapter, body, metadata))
    samples = samples[-50:]
    observations = [_observe(body) for _, body, _ in samples]
    povs = Counter(item["narrative_candidate"]["pov"] for item in observations)
    anchors = Counter(anchor for item in observations for anchor in item["facts_candidate"]["anchors"])
    avg_sentence = round(sum(item["narrative_candidate"]["average_sentence_chars"] for item in observations) / max(1, len(observations)), 1)
    dialogue = round(sum(item["narrative_candidate"]["dialogue_density"] for item in observations) / max(1, len(observations)), 3)
    terminal = Counter(item["narrative_candidate"]["preferred_terminal"] for item in observations).most_common(1)
    pov = povs.most_common(1)[0][0] if povs else "第三人称限知"
    style_directive = f"{pov}；平均句长约 {avg_sentence} 字；对白密度约 {dialogue:.1%}；以{terminal[0][0] if terminal else '。'}收束；优先保留锚点：{'、'.join(key for key, _ in anchors.most_common(5)) or '梁飞凡、魏都'}。镜头化动作、具体场景和情绪外化优先，避免长段内心独白。"
    profile = {
        "schema_version": "author-style-profile-candidate-v1",
        "project_id": context.project_id,
        "status": "candidate_learning",
        "canon_status": "not_canon",
        "updated_at": _now(),
        "sample_count": len(samples),
        "sample_chapters": [chapter for chapter, _, _ in samples],
        "style": {"pov": pov, "average_sentence_chars": avg_sentence, "dialogue_density": dialogue, "terminal": terminal[0][0] if terminal else "。", "preferred_anchors": [key for key, _ in anchors.most_common(8)], "directive": style_directive},
        "boundary": "Derived only from human-edited candidate drafts. It guides future candidate drafts and never authorizes canon, publication, or overwriting human text.",
    }
    _write(_profile_path(context), profile)
    return profile


def record_author_revision(project_id: str, chapter: int, body: str, reviewer_id: str, note: str) -> dict[str, Any]:
    context = resolve_context(project_id)
    data = _load(readiness_path(context))
    record = data.setdefault("chapters", {}).get(str(int(chapter)))
    if not isinstance(record, dict):
        raise ValueError(f"Readiness is missing for chapter {chapter}")
    observation = _observe(body)
    record["author_revision_observations"] = observation
    try:
        from adaptation_first_candidate import evaluate_draft_adaptation
        record["adaptation_review_candidate"] = evaluate_draft_adaptation(int(chapter), body)
    except (ImportError, ValueError):
        pass
    record["readiness_delta_candidate"] = {
        "status": "candidate_extracted",
        "updated_at": _now(),
        "editor_id": reviewer_id,
        "note": note,
        "suggested_pov_voice": observation["narrative_candidate"]["pov"],
        "scene_evidence": observation["facts_candidate"],
        "boundary": "Candidate extraction only. It supplements Readiness review and does not overwrite a locked human-approved brief.",
    }
    data["chapters"][str(int(chapter))] = record
    _save(readiness_path(context), data)
    profile = _rebuild_profile(context)
    return {"observation": observation, "profile": profile["style"], "profile_path": str(_profile_path(context))}


def _lead_status(context: Any) -> dict[str, Any]:
    candidates: set[int] = set()
    confirmed: list[int] = []
    for path in (context.drafts_dir / "candidates").glob("chapter-*.md"):
        try:
            metadata, _, _ = _parse_draft(path)
            chapter = int(metadata.get("chapter", "0"))
        except (ValueError, OSError):
            continue
        if chapter:
            candidates.add(chapter)
            if metadata.get("draft_confirmation_state") == "human_confirmed":
                confirmed.append(chapter)
    highest = max(confirmed, default=0)
    desired = min(1000, highest + LEAD) if highest else LEAD
    return {"confirmed_draft_count": len(confirmed), "highest_confirmed_chapter": highest, "candidate_draft_count": len(candidates), "highest_candidate_chapter": max(candidates, default=0), "desired_lead_end": desired, "lead_available": max(0, max(candidates, default=0) - highest), "lead_target": LEAD}


def _auto_brief(chapter: int, rough: dict[str, Any], directive: str) -> dict[str, str]:
    goal = str(rough.get("candidate_goal") or "推进当前候选阶段目标")
    conflict = str(rough.get("candidate_conflict") or "让双身份在同一事件的不同阶段留下因果纠葛")
    hook = str(rough.get("candidate_hook") or "留下可人工审阅的后续线索")
    volume = int(rough.get("volume") or ((chapter - 1) // 100 + 1))
    return {
        "who": "梁飞凡（明面恶质子 / 暗面蒙面大侠）与本章冲突相关人物",
        "what": goal,
        "when": f"第{volume}卷第{chapter}章候选阶段",
        "where": "魏都及候选世界观已确认的活动区域",
        "why": "推进候选粗纲，同时维持双身份互斥出场与同事件因果纠葛。",
        "how": f"按当前身份行动：恶名值只兑换寿命，善意值只兑换修为；围绕“{conflict}”布置可审阅线索。",
        "pov_voice": directive.split("；", 1)[0],
        "emotional_shift": "从当前局势压力推进到可选择、可追查的新线索。",
        "canon_constraints": "自动补稿仅为 candidate/not_canon；不得转正、发布或覆盖人工稿。",
        "decision_stakes": f"人物行动将改变身份线索的因果走向：{hook}",
        "output_boundary": "仅生成候选 Readiness、候选纲要与候选草稿；不确认、不锁定、不写入 content/chapters。",
        "human_review_target": "审阅自动提取的作者风格、双身份时序、因果线索与候选边界。",
        "style_guidance": directive + "；改编优先：直入困境与冲突，用动作、场景、对白和可拍钩子推进。",
        "audience_hook": hook,
        "research_boundaries": "不新增未经人工审阅的历史、世界规则或角色事实。",
        "risk_flags": "自动候选不得冒充人工确认稿；双身份不可同时同场。",
    }


def _render_auto_draft(context: Any, chapter: int, rough: dict[str, Any], style: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    goal = str(rough.get("candidate_goal") or "推进当前候选阶段目标")
    conflict = str(rough.get("candidate_conflict") or "让线索形成新的误判")
    hook = str(rough.get("candidate_hook") or "留下待审阅的线索")
    title = f"候选推进·{chapter:04d}"
    anchors = "、".join(style.get("preferred_anchors") or ["梁飞凡", "魏都"])
    voice = str(style.get("pov") or "第三人称限知")
    if voice == "第一人称":
        opening = "我把质子府的灯芯拨暗，先让魏都看见该看见的那张脸。"
    else:
        opening = "梁飞凡把质子府的灯芯拨暗，先让魏都看见该看见的那张脸。"
    body = "\n\n".join([
        opening,
        f"这一章只推进一件事：{goal}。明面身份先承接恶名，换取可用寿命；夜里再由蒙面大侠介入同一事件的另一阶段，善意只转化为修为。",
        f"线索绕向{conflict}。他没有让两张脸同场，只让它们在前后脚印、口供和传闻里彼此纠葛。",
        f"“把你看到的说清楚。”梁飞凡压低声音。对方迟疑片刻，只留下一个足以继续追查的词：{anchors}。",
        f"章末，新的候选钩子落下：{hook}",
    ])
    item = {"chapter": chapter, "title": title, "goal": goal, "scene_beats": [goal, conflict, hook], "style_guidance": style.get("directive", "第三人称限知。"), "status": "candidate", "canon_status": "not_canon"}
    metadata = {"project_id": context.project_id, "chapter": str(chapter), "title": title, "status": "candidate", "canon_status": "not_canon", "source": "author-feedback-lead-v1", "style_profile_ref": str(_profile_path(context)), "style_profile_sample_count": str(style.get("sample_count", ""))}
    path = context.drafts_dir / "candidates" / f"chapter-{chapter:04d}__auto-lead-candidate.md"
    _write_draft(path, metadata, list(metadata), body)
    return str(path), item


def _maintain_lead(context: Any, reviewer_id: str, reason: str) -> dict[str, Any]:
    status = _lead_status(context)
    state = _read(_lead_path(context))
    count = status["confirmed_draft_count"]
    if count < BATCH or count % BATCH or int(state.get("last_trigger_confirmed", 0) or 0) >= count:
        status.update({"triggered": False, "created_chapters": [], "reason": "Waiting for the next 10-chapter human-confirmation milestone."})
        _write(_lead_path(context), {"schema_version": "candidate-lead-status-v1", "project_id": context.project_id, "status": "candidate", "canon_status": "not_canon", "updated_at": _now(), **status, "last_trigger_confirmed": state.get("last_trigger_confirmed", 0)})
        return status
    rough_document = _read(context.pages_dir / f"{context.project_id}__rough-outline-candidates.json")
    rough_by_chapter = {int(item.get("chapter")): item for item in rough_document.get("chapters", []) if isinstance(item, dict) and str(item.get("chapter", "")).isdigit()}
    profile = _rebuild_profile(context)
    style = dict(profile.get("style") or {})
    style["sample_count"] = profile.get("sample_count", 0)
    target = status["desired_lead_end"]
    existing = {int(path.name.split("__", 1)[0].replace("chapter-", "")) for path in (context.drafts_dir / "candidates").glob("chapter-*.md")}
    data = _load(readiness_path(context))
    records = data.setdefault("chapters", {})
    outlines = _read(_lead_outline_path(context)).get("chapters", [])
    created: list[int] = []
    for chapter in range(status["highest_confirmed_chapter"] + 1, target + 1):
        if chapter in existing or chapter not in rough_by_chapter:
            continue
        brief = _auto_brief(chapter, rough_by_chapter[chapter], style.get("directive", "第三人称限知。"))
        if str(chapter) not in records:
            records[str(chapter)] = {"chapter": chapter, "generation": {"status": "candidate_generated", "generated_at": _now(), "source": "author-feedback-lead-v1", "candidate_only": True, "canon_status": "not_canon"}, "proposal": {"source": "author-feedback-lead-v1", "requested_by": reviewer_id, "intent": brief["what"], "model": "deterministic-author-feedback-template-v1", "proposed_at": _now(), "brief": brief, "brief_sha256": brief_hash(brief), "candidate_only": True, "canon_status": "not_canon"}, "human_confirmation": None, "writing_detection": None}
        _, outline = _render_auto_draft(context, chapter, rough_by_chapter[chapter], style)
        outlines.append(outline)
        created.append(chapter)
    _save(readiness_path(context), data)
    try:
        from adaptation_first_candidate import apply_adaptation_first
        apply_adaptation_first(context.project_id)
    except (ImportError, OSError, ValueError):
        pass
    _write(_lead_outline_path(context), {"schema_version": "auto-lead-candidate-outlines-v1", "project_id": context.project_id, "status": "candidate", "canon_status": "not_canon", "updated_at": _now(), "style_profile_ref": str(_profile_path(context)), "chapters": outlines})
    status = _lead_status(context)
    status.update({"triggered": True, "triggered_by": reviewer_id, "trigger_reason": reason, "created_chapters": created, "style_profile_samples": profile.get("sample_count", 0), "last_trigger_confirmed": count})
    _write(_lead_path(context), {"schema_version": "candidate-lead-status-v1", "project_id": context.project_id, "status": "candidate", "canon_status": "not_canon", "updated_at": _now(), **status})
    return status


def confirm_human_candidate_draft(project_id: str, chapter: int, reviewer_id: str, note: str) -> dict[str, Any]:
    context = resolve_context(project_id)
    chapter = int(chapter)
    reviewer_id, note = str(reviewer_id).strip(), " ".join(str(note).split())
    if len(reviewer_id) < 2 or not note:
        raise ValueError("draft confirmation requires a named reviewer and confirmation note")
    path = _draft_path(context, chapter)
    if not path:
        raise ValueError(f"candidate draft does not exist for chapter {chapter}")
    metadata, order, body = _parse_draft(path)
    if metadata.get("status") != "candidate" or metadata.get("canon_status") != "not_canon":
        raise ValueError("only candidate/not_canon drafts may be confirmed")
    if not metadata.get("last_human_editor"):
        raise ValueError("save a named human rewrite before confirming a draft")
    metadata.update({"draft_confirmation_state": "human_confirmed", "draft_confirmed_by": reviewer_id, "draft_confirmed_at": _now(), "draft_confirmation_note": note})
    _write_draft(path, metadata, order, body)
    feedback = record_author_revision(project_id, chapter, body, reviewer_id, note)
    lead = _maintain_lead(context, reviewer_id, note)
    return {"project_id": context.project_id, "chapter": chapter, "status": "candidate", "canon_status": "not_canon", "confirmation": {"reviewer_id": reviewer_id, "note": note, "confirmed_at": metadata["draft_confirmed_at"]}, "author_feedback": feedback, "lead": lead, "boundary": "Human confirmation is a candidate-draft workflow marker only; it does not promote canon, formal prose, or publication."}


def author_feedback_status(project_id: str) -> dict[str, Any]:
    context = resolve_context(project_id)
    profile = _read(_profile_path(context))
    lead = _lead_status(context)
    lead["last_auto_run"] = _read(_lead_path(context))
    return {"project_id": context.project_id, "status": "candidate", "canon_status": "not_canon", "style_profile": profile, "lead": lead, "boundary": "Style learning and lead generation apply only to candidate assets."}
