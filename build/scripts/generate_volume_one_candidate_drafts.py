#!/usr/bin/env python3
"""Generate volume-one candidate detailed outlines and drafts after locked Readiness."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from candidate_content_quality import audit_candidate_assets
from candidate_output_metrics import record_generation
from candidate_draft_variation import episode, outline_fields, render_candidate_draft
from human_writing_readiness import REQUIRED_FIELDS, _load, _save, brief_hash, readiness_for_ai, readiness_path
from initial_book_blueprint import get_writing_plan
from project_context import resolve_context


PHASES = (
    (4, 10, "雨巷追印", "追查半枚飞鸟印的来处，先把魏国廷尉的怀疑引向一条假线。", "廷尉的密探、卖糖老人留下的观察痕迹", "梁飞凡发现第二个知情者能同时跟踪两张脸"),
    (11, 20, "盐案暗潮", "借魏都盐价风波制造恶名，替暗中被压榨的盐工留下求生出口。", "盐商、魏国官吏与被收买的江湖耳目", "蒙面大侠救人所得的善意值转化为一段可用修为"),
    (21, 30, "旧印回声", "沿梁国旧印追查质子被送入魏都的真正交易。", "梁国来使、魏都廷尉与一封被篡改的国书", "梁飞凡看到一份写着自己死亡日期的旧卷"),
    (31, 40, "双面悬赏", "让质子与蒙面大侠分别被不同阵营悬赏，借追杀筛出知情者。", "赏金客、假情报商人与暗中出价的贵族", "两个身份同时被锁定，暗道第一次失去安全性"),
    (41, 50, "城门假死", "制造质子在城门遇袭的假死局，逼观察者现身留痕。", "城门守军、廷尉副手与梁国暗线", "假死成功后，蒙面大侠却被迫在众目睽睽下出现"),
    (51, 60, "善意精进", "让蒙面大侠在救人后获得可见修为增长，并用身份切换避免线索直指质子。", "受救者、江湖盟友与借恩情索债的人", "一份能证明大侠清白的证据意外指向质子府的暗道"),
    (61, 70, "质子棋局", "揭开梁国把他送来并非单纯求和，而是把他当成可弃棋子的布局。", "梁国密使、魏国宗室与旧印主人", "梁飞凡得知梁国也在等他死"),
    (71, 80, "双面并进", "让同一事件在前后时段分别服务恶质子与蒙面大侠，展示恶名寿命与善意修为的独立增益。", "魏都百姓、被利用的江湖人和系统任务", "第二个知情者留下了可追踪的真名碎片"),
    (81, 90, "廷尉收网", "廷尉正式把梁飞凡与蒙面大侠列为同一案件的双目标。", "廷尉、密探网与反水的内应", "质子府暗道暴露，福伯被带走"),
    (91, 100, "恶名成局", "救出福伯并反向利用魏都审讯，完成卷一阶段性胜利。", "廷尉、观察者与梁国旧印背后的买主", "卷末血字提示：梁飞凡的第二张脸并非他亲手造出"),
)

READINESS_DISPLAY_FIELDS = (
    ("who", "谁"),
    ("what", "做什么"),
    ("when", "何时"),
    ("where", "何地"),
    ("why", "为什么"),
    ("how", "怎么做"),
    ("pov_voice", "视角与叙述"),
    ("emotional_shift", "情绪变化"),
    ("decision_stakes", "选择代价"),
    ("human_review_target", "人工审阅重点"),
    ("risk_flags", "风险提示"),
)


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _read(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", suffix=".tmp", delete=False) as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        temporary = Path(handle.name)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _write_text(path: Path, value: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", suffix=".tmp", delete=False) as handle:
        handle.write(value)
        temporary = Path(handle.name)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _draft_path(context: Any, chapter: int) -> Path:
    suffix = "golden-three-candidate" if chapter <= 3 else "volume-one-candidate"
    return context.drafts_dir / "candidates" / f"chapter-{chapter:04d}__{suffix}.md"


def _read_draft(path: Path, chapter: int) -> dict[str, Any] | None:
    if not path.exists():
        return None
    raw = path.read_text(encoding="utf-8-sig")
    metadata: dict[str, str] = {}
    body = raw
    if raw.startswith("---\n"):
        parts = raw.split("---\n", 2)
        if len(parts) == 3:
            _, frontmatter, body = parts
            for line in frontmatter.splitlines():
                if ":" in line:
                    key, value = line.split(":", 1)
                    metadata[key.strip()] = value.strip()
    if body.lstrip().startswith("# "):
        _, _, body = body.lstrip().partition("\n")
    return {
        "chapter": chapter,
        "project_id": metadata.get("project_id", ""),
        "title": metadata.get("title", f"第{chapter}章"),
        "status": metadata.get("status", "candidate"),
        "canon_status": metadata.get("canon_status", "not_canon"),
        "source": metadata.get("source", ""),
        "reviewer_id": metadata.get("reviewer_id", ""),
        "last_human_editor": metadata.get("last_human_editor", ""),
        "last_human_edit_at": metadata.get("last_human_edit_at", ""),
        "human_edit_note": metadata.get("human_edit_note", ""),
        "human_edit_count": metadata.get("human_edit_count", "0"),
        "body": body.strip(),
    }


def _candidate_edit_log_path(context: Any) -> Path:
    return context.workspace_dir / f"{context.project_id}__candidate-draft-edits.jsonl"


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _sync_candidate_draft_readiness(context: Any, chapter: int, body: str, reviewer_id: str, note: str) -> dict[str, Any]:
    """Store deterministic draft evidence without rewriting the human-approved brief."""
    data = _load(readiness_path(context))
    record = data.get("chapters", {}).get(str(chapter), {})
    brief = record.get("proposal", {}).get("brief", {}) if isinstance(record, dict) else {}
    who = str(brief.get("who", ""))
    protagonist = "梁飞凡" if "梁飞凡" in who else ""
    checks = {
        "minimum_candidate_length": len(body) >= 200,
        "protagonist_anchor": (not protagonist) or protagonist in body,
        "candidate_boundary": record.get("proposal", {}).get("canon_status") == "not_canon",
        "readiness_locked": record.get("writing_detection", {}).get("state") == "locked",
    }
    reasons = []
    if not checks["minimum_candidate_length"]: reasons.append("候选草稿少于 200 字，无法支撑 Readiness 对照")
    if not checks["protagonist_anchor"]: reasons.append("草稿未出现 Readiness 主角锚点")
    if not checks["candidate_boundary"]: reasons.append("Readiness 已不在 candidate/not_canon 边界")
    if not checks["readiness_locked"]: reasons.append("Readiness 未处于 locked 状态")
    sync = {
        "status": "aligned" if not reasons else "needs_human_readiness_review",
        "checked_at": _now(),
        "draft_sha256": _sha256(body),
        "draft_characters": len(body),
        "editor_id": reviewer_id,
        "edit_note": note,
        "checks": checks,
        "reasons": reasons,
        "boundary": "candidate/not_canon; Readiness brief remains human-approved and unchanged",
    }
    record["candidate_draft_sync"] = sync
    data.setdefault("chapters", {})[str(chapter)] = record
    _save(readiness_path(context), data)
    return sync


def update_volume_one_candidate_draft(
    project_id: str,
    chapter: int,
    body: str,
    reviewer_id: str,
    note: str,
) -> dict[str, Any]:
    """Persist a human edit to a candidate draft without touching canon prose."""
    context = resolve_context(project_id)
    chapter = int(chapter)
    reviewer_id = str(reviewer_id or "").strip()
    note = " ".join(str(note or "").split())
    body = str(body or "").strip()
    if chapter not in range(1, 101):
        raise ValueError("candidate-draft editing is limited to volume-one chapters 1-100")
    if len(reviewer_id) < 2:
        raise ValueError("candidate-draft editing requires a named human editor")
    if not note:
        raise ValueError("candidate-draft editing requires a human edit note")
    if len(body) < 20:
        raise ValueError("candidate-draft body must contain at least 20 characters")
    path = _draft_path(context, chapter)
    existing = _read_draft(path, chapter)
    if not existing:
        raise ValueError(f"candidate draft does not exist for chapter {chapter}")
    raw = path.read_text(encoding="utf-8-sig")
    if not raw.startswith("---\n"):
        raise ValueError(f"candidate draft metadata is missing for chapter {chapter}")
    parts = raw.split("---\n", 2)
    if len(parts) != 3:
        raise ValueError(f"candidate draft metadata is malformed for chapter {chapter}")
    _, frontmatter, previous_body = parts
    metadata: dict[str, str] = {}
    order: list[str] = []
    for line in frontmatter.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            key = key.strip()
            metadata[key] = value.strip()
            order.append(key)
    if metadata.get("project_id") != context.project_id or int(metadata.get("chapter", "0")) != chapter:
        raise ValueError("candidate draft metadata does not match the active project/chapter")
    if metadata.get("status") != "candidate" or metadata.get("canon_status") != "not_canon":
        raise ValueError("only candidate/not_canon drafts may be edited here")
    now = _now()
    edit_count = int(metadata.get("human_edit_count", "0") or 0) + 1
    metadata.update({
        "last_human_editor": reviewer_id,
        "last_human_edit_at": now,
        "human_edit_note": note,
        "human_edit_count": str(edit_count),
    })
    for key in ("last_human_editor", "last_human_edit_at", "human_edit_note", "human_edit_count"):
        if key not in order:
            order.append(key)
    frontmatter_text = "\n".join(f"{key}: {metadata[key]}" for key in order if key in metadata)
    updated_raw = f"---\n{frontmatter_text}\n---\n\n# 第{chapter}章 {metadata.get('title', existing['title'])}\n\n{body}\n"
    # previous_text keeps the human-facing pre-edit body for delta learning and
    # for the pre-edit version archive that runs before the file is overwritten.
    previous_text = previous_body.strip()
    if previous_text.startswith("# "):
        _, _, previous_text = previous_text.partition("\n")
        previous_text = previous_text.strip()
    # Archive the pre-edit candidate body before overwriting so any later
    # version compare or restore has a real target. The archive never leaves
    # candidate/not_canon and a failure here aborts the save (fail-closed).
    from candidate_version_archive import archive_candidate_draft
    archive_candidate_draft(
        context,
        chapter,
        previous_body=previous_text,
        reviewer_id=reviewer_id,
        note=note,
        edit_count=edit_count,
        kind="pre_edit",
    )
    _write_text(path, updated_raw)
    audit_record = {
        "project_id": context.project_id,
        "chapter": chapter,
        "reviewer_id": reviewer_id,
        "note": note,
        "edited_at": now,
        "candidate_only": True,
        "canon_status": "not_canon",
        "previous_body_sha256": _sha256(previous_text),
        "previous_body": previous_text,
        "previous_body_characters": len(previous_text),
        "updated_body_sha256": _sha256(body),
        "updated_body_characters": len(body),
    }
    with _candidate_edit_log_path(context).open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(audit_record, ensure_ascii=False) + "\n")
    readiness_sync = _sync_candidate_draft_readiness(context, chapter, body, reviewer_id, note)
    try:
        from author_feedback_candidate_pipeline import record_author_revision
        author_feedback = record_author_revision(
            context.project_id, chapter, body, reviewer_id, note,
            previous_body=previous_text,
        )
        readiness_sync["author_revision"] = author_feedback["observation"]
    except (OSError, ValueError, KeyError) as exc:
        author_feedback = {"status": "not_updated", "reason": str(exc)}
    try:
        from cross_volume_readiness_linkage import propagate_candidate_change
        readiness_sync["downstream_refresh"] = propagate_candidate_change(
            context.project_id, chapter, readiness_sync["draft_sha256"], reviewer_id, note
        )
    except (OSError, ValueError, KeyError) as exc:
        readiness_sync["downstream_refresh"] = {"status": "not_updated", "reason": str(exc)}
    draft = _read_draft(path, chapter)
    return {
        "project_id": context.project_id,
        "chapter": chapter,
        "draft": draft,
        "edit": audit_record,
        "readiness_sync": readiness_sync,
        "author_feedback": author_feedback,
        "review_boundary": "Human edit saved to candidate draft only; no canon, finalization, or publication state changed.",
    }


def _readiness_comparison(record: dict[str, Any] | None) -> dict[str, Any]:
    record = record if isinstance(record, dict) else {}
    proposal = record.get("proposal") if isinstance(record.get("proposal"), dict) else {}
    brief = proposal.get("brief") if isinstance(proposal.get("brief"), dict) else {}
    confirmation = record.get("human_confirmation") if isinstance(record.get("human_confirmation"), dict) else {}
    detection = record.get("writing_detection") if isinstance(record.get("writing_detection"), dict) else {}
    return {
        "generation": record.get("generation") if isinstance(record.get("generation"), dict) else {},
        "source": proposal.get("source", ""),
        "candidate_only": bool(proposal.get("candidate_only", False)),
        "canon_status": proposal.get("canon_status", "not_canon"),
        "brief": {
            key: str(brief.get(key, ""))
            for key in dict.fromkeys(REQUIRED_FIELDS + tuple(key for key, _ in READINESS_DISPLAY_FIELDS))
        },
        "confirmation": {
            "confirmed": bool(confirmation.get("confirmed")),
            "reviewer_id": str(confirmation.get("reviewer_id", "")),
            "confirmed_at": str(confirmation.get("confirmed_at", "")),
        },
        "writing_detection": {
            "state": str(detection.get("state", "not_ready")),
            "locked": bool(detection.get("locked")),
        },
        "candidate_draft_sync": record.get("candidate_draft_sync") if isinstance(record.get("candidate_draft_sync"), dict) else {},
        "upstream_dependencies": record.get("upstream_dependencies") if isinstance(record.get("upstream_dependencies"), dict) else {},
        "downstream_impacts": record.get("downstream_impacts") if isinstance(record.get("downstream_impacts"), dict) else {},
        "candidate_draft_refresh": record.get("candidate_draft_refresh") if isinstance(record.get("candidate_draft_refresh"), dict) else {},
    }


def _phase(chapter: int) -> tuple[int, int, str, str, str, str]:
    for item in PHASES:
        if item[0] <= chapter <= item[1]:
            return item
    raise ValueError(f"chapter {chapter} is outside volume-one generation range")


def _title(chapter: int, phase_name: str) -> str:
    suffixes = ("夜雨留痕", "错印", "反咬", "暗门", "借刀", "失算", "回账", "问局", "藏锋", "血字")
    return f"{phase_name}·{suffixes[(chapter - 4) % len(suffixes)]}"


def _outline(chapter: int) -> dict[str, Any]:
    start, end, phase_name, phase_goal, opposition, phase_hook = _phase(chapter)
    title = _title(chapter, phase_name)
    variation = episode(chapter, phase_name, phase_goal, opposition, phase_hook, 1)
    return {
        "chapter": chapter,
        "title": title,
        "phase": phase_name,
        **outline_fields(chapter, variation),
        "variation": variation,
        "status": "candidate",
        "canon_status": "not_canon",
    }


def _draft(project_id: str, chapter: int, item: dict[str, Any]) -> str:
    variation = item.get("variation") if isinstance(item.get("variation"), dict) else episode(
        chapter, str(item.get("phase", "候选推进")), str(item.get("goal", "推进线索")), "当前相位阻力", str(item.get("end_hook", "留下新钩子")), 1
    )
    return render_candidate_draft(project_id, chapter, str(item["title"]), variation, "volume-one-candidate-generator + repetition-guard-v1")


def generate_volume_one_candidates(project_id: str) -> dict[str, Any]:
    context = resolve_context(project_id)
    plan = get_writing_plan(project_id)
    if int(plan["selected_volume"]) != 1 or int(plan["chapter_count"]) != 100:
        raise ValueError("volume-one candidate generator requires the selected 100-chapter volume 1 plan")
    for chapter in range(1, 101):
        readiness = readiness_for_ai(context, chapter)
        if not readiness.get("ready"):
            raise ValueError(f"chapter {chapter} Readiness is not locked: {readiness.get('reason')}")
    outline_path = context.pages_dir / f"{context.project_id}__volume-1-detailed-outline-candidates.json"
    existing = _read(outline_path)
    existing_by_chapter = {int(item.get("chapter")): item for item in existing.get("chapters", []) if isinstance(item, dict) and item.get("chapter")}
    golden_outline = _read(context.pages_dir / f"{context.project_id}__golden-three-detailed-outline-candidates.json")
    for item in golden_outline.get("chapters", []):
        if isinstance(item, dict) and item.get("chapter"):
            existing_by_chapter[int(item["chapter"])] = item
    for chapter in range(4, 101):
        existing_by_chapter[chapter] = _outline(chapter)
    outline = {
        "schema_version": "volume-1-detailed-outline-candidates-v1",
        "project_id": context.project_id,
        "selected_volume": 1,
        "generated_at": _now(),
        "status": "candidate",
        "canon_status": "not_canon",
        "chapter_count": 100,
        "chapters": [
            existing_by_chapter[chapter] if chapter in existing_by_chapter else _outline(chapter)
            for chapter in range(1, 101)
        ],
        "review_boundary": "Readiness-locked candidate generation only; not final prose, canon, or publication.",
    }
    _write_json(outline_path, outline)
    drafts_dir = context.drafts_dir / "candidates"
    generated = 0
    preserved_drafts = 3
    for chapter in range(4, 101):
        item = outline["chapters"][chapter - 1]
        path = drafts_dir / f"chapter-{chapter:04d}__volume-one-candidate.md"
        existing_draft = _read_draft(path, chapter)
        if existing_draft and existing_draft.get("last_human_editor"):
            preserved_drafts += 1
            continue
        started = time.perf_counter()
        body = _draft(context.project_id, chapter, item)
        _write_text(path, body)
        record_generation(context, batch="volume-one-candidates", chapter=chapter, source="volume-one-candidate-generator + repetition-guard-v1", body=body, elapsed_ms=(time.perf_counter() - started) * 1000.0)
        generated += 1
    quality = audit_candidate_assets(
        context.project_id,
        outline_path,
        {chapter: _draft_path(context, chapter) for chapter in range(1, 101)},
    )
    if quality["status"] != "ready":
        codes = ", ".join(sorted({str(issue.get("code", "unknown")) for issue in quality["issues"]}))
        raise ValueError(f"candidate content quality gate failed: {len(quality['issues'])} issue(s): {codes}")
    return {
        "project_id": context.project_id,
        "status": "candidate",
        "canon_status": "not_canon",
        "chapter_count": 100,
        "drafts_generated": generated,
        "drafts_preserved": preserved_drafts,
        "outline_path": str(outline_path),
        "drafts_dir": str(drafts_dir),
        "content_quality": quality,
    }


def get_volume_one_candidate_dashboard(project_id: str) -> dict[str, Any]:
    """Read the generated 100-chapter candidate draft set for the Dashboard."""
    context = resolve_context(project_id)
    outline = _read(context.pages_dir / f"{context.project_id}__volume-1-detailed-outline-candidates.json")
    drafts = []
    for chapter in range(1, 101):
        draft = _read_draft(_draft_path(context, chapter), chapter)
        if draft:
            drafts.append(draft)
    return {
        "project_id": context.project_id,
        "status": "candidate",
        "canon_status": "not_canon",
        "chapter_count": len(outline.get("chapters", [])),
        "detailed_outline": outline,
        "draft_count": len(drafts),
        "drafts": drafts,
        "review_boundary": "Read-only candidate draft view; no canon promotion, finalization, or publication.",
    }


def get_volume_one_workflow_dashboard(project_id: str) -> dict[str, Any]:
    """Return one read-only, chapter-keyed packet for the entire candidate workflow."""
    context = resolve_context(project_id)
    plan = get_writing_plan(project_id)
    dashboard = get_volume_one_candidate_dashboard(project_id)
    outline_document = dashboard.get("detailed_outline", {})
    outlines = outline_document.get("chapters", [])
    inherited_outline_status = str(outline_document.get("status", "candidate"))
    inherited_outline_canon = str(outline_document.get("canon_status", "not_canon"))
    outline_by_chapter = {
        int(item.get("chapter")): {
            **item,
            "status": item.get("status", inherited_outline_status),
            "canon_status": item.get("canon_status", inherited_outline_canon),
        }
        for item in outlines
        if isinstance(item, dict) and str(item.get("chapter", "")).isdigit()
    }
    draft_by_chapter = {int(item["chapter"]): item for item in dashboard["drafts"]}
    readiness = _load(readiness_path(context)).get("chapters", {})
    content_quality = audit_candidate_assets(
        context.project_id,
        context.pages_dir / f"{context.project_id}__volume-1-detailed-outline-candidates.json",
        {chapter: _draft_path(context, chapter) for chapter in range(1, 101)},
    )
    quality_by_chapter = content_quality.get("issues_by_chapter", {})
    chapters = []
    for chapter_plan in plan["chapters"]:
        chapter = int(chapter_plan["chapter"])
        chapters.append({
            "chapter": chapter,
            "title": str((outline_by_chapter.get(chapter) or {}).get("title") or chapter_plan.get("title") or f"第{chapter}章"),
            "readiness": _readiness_comparison(readiness.get(str(chapter))),
            "outline": outline_by_chapter.get(chapter),
            "draft": draft_by_chapter.get(chapter),
            "content_quality": quality_by_chapter.get(str(chapter), []),
        })
    return {
        "project_id": context.project_id,
        "selected_volume": plan["selected_volume"],
        "status": "candidate",
        "canon_status": "not_canon",
        "chapter_count": len(chapters),
        "chapters": chapters,
        "content_quality": content_quality,
        "review_boundary": "Read-only Readiness-to-outline-to-draft comparison; no canon promotion, finalization, or publication.",
    }


def audit_volume_one_candidate_workflow(project_id: str) -> dict[str, Any]:
    """Audit the candidate-only Readiness → outline → draft chain without writing data."""
    workflow = get_volume_one_workflow_dashboard(project_id)
    expected = set(range(1, 101))
    errors: list[str] = []
    if workflow["project_id"] != project_id:
        errors.append(f"project mismatch: expected {project_id}, got {workflow['project_id']}")
    if workflow["selected_volume"] != 1:
        errors.append(f"selected volume must be 1, got {workflow['selected_volume']}")
    if workflow["status"] != "candidate" or workflow["canon_status"] != "not_canon":
        errors.append("workflow boundary is not candidate/not_canon")
    by_chapter = {int(item["chapter"]): item for item in workflow["chapters"]}
    content_quality = workflow.get("content_quality", {})
    if content_quality.get("status") != "ready":
        errors.append(f"candidate content quality gate: {len(content_quality.get('issues', []))} issue(s)")
    missing = sorted(expected - set(by_chapter))
    unexpected = sorted(set(by_chapter) - expected)
    if missing:
        errors.append(f"missing workflow chapters: {missing}")
    if unexpected:
        errors.append(f"unexpected workflow chapters: {unexpected}")
    for chapter in sorted(expected & set(by_chapter)):
        item = by_chapter[chapter]
        readiness = item["readiness"]
        brief = readiness["brief"]
        outline = item.get("outline")
        draft = item.get("draft")
        if not readiness["candidate_only"] or readiness["canon_status"] != "not_canon":
            errors.append(f"chapter {chapter}: readiness is outside candidate/not_canon boundary")
        if any(not brief.get(key, "").strip() for key in REQUIRED_FIELDS):
            errors.append(f"chapter {chapter}: readiness brief is incomplete")
        if not readiness["confirmation"]["confirmed"]:
            errors.append(f"chapter {chapter}: readiness lacks named human confirmation")
        if readiness["writing_detection"]["state"] != "locked" or not readiness["writing_detection"]["locked"]:
            errors.append(f"chapter {chapter}: writing detection is not locked")
        if not isinstance(outline, dict):
            errors.append(f"chapter {chapter}: detailed outline is missing")
        elif outline.get("status") != "candidate" or outline.get("canon_status") != "not_canon":
            errors.append(f"chapter {chapter}: detailed outline is outside candidate/not_canon boundary")
        if not isinstance(draft, dict):
            errors.append(f"chapter {chapter}: candidate draft is missing")
        else:
            if draft.get("project_id") != project_id:
                errors.append(f"chapter {chapter}: candidate draft belongs to another project")
            if draft.get("status") != "candidate" or draft.get("canon_status") != "not_canon":
                errors.append(f"chapter {chapter}: candidate draft is outside candidate/not_canon boundary")
            if not str(draft.get("body", "")).strip():
                errors.append(f"chapter {chapter}: candidate draft body is empty")
            if isinstance(outline, dict) and draft.get("title") != outline.get("title"):
                errors.append(f"chapter {chapter}: draft title does not match detailed outline")
    return {
        "project_id": project_id,
        "selected_volume": workflow["selected_volume"],
        "passed": not errors,
        "chapter_count": len(by_chapter),
        "errors": errors,
        "content_quality": content_quality,
        "boundary": "candidate/not_canon",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate volume-one candidate outlines and drafts")
    parser.add_argument("--project-id", required=True)
    args = parser.parse_args()
    print(json.dumps(generate_volume_one_candidates(args.project_id), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
