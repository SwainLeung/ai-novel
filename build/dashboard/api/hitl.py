"""Human-in-the-loop planning, feedback and writing-library API."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, HTTPException

from hitl import HITLStore, build_text_diff
from noveldb import NovelDB
from project_context import resolve_context
from human_writing_readiness import (
    ReadinessDatabaseBusy,
    confirm_ai_proposal,
    readiness_for_ai,
    writing_detection_state,
)
from legacy_content_registry import (
    chapter_source_context,
    list_story_candidates,
    retire_story_candidate,
    sync_legacy_content_registry,
)


router = APIRouter(prefix="/api/hitl", tags=["human-in-the-loop"])
db = NovelDB()
store = HITLStore(db)


def _payload(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise HTTPException(400, "请求体必须是 JSON 对象")
    return data


@router.get("/dashboard")
def get_hitl_dashboard():
    """全书 dashboard：卷 → 10篇 → 每篇20章，并附人工协同状态。"""
    return store.build_dashboard()


@router.get("/library")
def get_writing_library():
    """多维写作库，不把建议降级成单一 review 结果。"""
    return {"dimensions": sorted({item["dimension"] for item in store.library()}), "items": store.library()}


@router.get("/chapters/{chapter}/markers")
def get_chapter_markers(chapter: int):
    return {"chapter": chapter, "markers": store.markers(chapter)}


@router.post("/chapters/{chapter}/markers")
def save_chapter_markers(chapter: int, data: Any = Body(...)):
    body = _payload(data)
    markers = body.get("markers", [])
    if not isinstance(markers, list):
        raise HTTPException(400, "markers 必须是数组")
    return {"chapter": chapter, "markers": store.save_markers(chapter, markers, body.get("source", "ai"))}


@router.get("/chapters/{chapter}/feedback")
def get_chapter_feedback(chapter: int):
    state = store.state()
    return {"chapter": chapter, "feedback": state.get("chapter_feedback", {}).get(str(chapter), [])}


@router.post("/chapters/{chapter}/feedback")
def save_chapter_feedback(chapter: int, data: Any = Body(...)):
    return store.save_feedback(chapter, _payload(data))


@router.get("/chapters/{chapter}/readiness")
def get_chapter_readiness(chapter: int):
    try:
        return readiness_for_ai(resolve_context(), chapter)
    except ReadinessDatabaseBusy as exc:
        # This is a persisted-database write race, never a cue to regenerate
        # Readiness on page load.  Tell the UI to retry the same read instead.
        raise HTTPException(503, "Readiness 数据库正在原子更新，请稍后重试") from exc


@router.post("/chapters/{chapter}/readiness/propose")
def propose_chapter_readiness(chapter: int, data: Any = Body(...)):
    body = _payload(data)
    readiness_notes = body.get("readiness_notes", {})
    if not isinstance(readiness_notes, dict):
        raise HTTPException(400, "readiness_notes 必须是对象")
    try:
        from workflow_pipeline import configure_context, propose_ai_readiness
        context = resolve_context()
        configure_context(context.project_id, context.project_root)
        return propose_ai_readiness(
            chapter,
            str(body.get("requested_by", "")),
            str(body.get("intent", "")),
            readiness_notes=readiness_notes,
        )
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/chapters/{chapter}/readiness/confirm")
def confirm_chapter_readiness(chapter: int, data: Any = Body(...)):
    body = _payload(data)
    edited_brief = body.get("brief")
    if edited_brief is not None and not isinstance(edited_brief, dict):
        raise HTTPException(400, "brief 必须是对象")
    try:
        return confirm_ai_proposal(
            resolve_context(),
            chapter,
            str(body.get("reviewer_id", "")),
            str(body.get("note", "")),
            edited_brief=edited_brief,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/chapters/{chapter}/readiness-context")
def get_readiness_context(chapter: int):
    """Return historical evidence used by AI to generate, never approve, Readiness."""
    return chapter_source_context(resolve_context(), chapter)


@router.get("/chapters/{chapter}/writing-detection")
def get_writing_detection_state(chapter: int):
    return writing_detection_state(resolve_context(), chapter)


@router.post("/readiness/import-legacy")
def import_legacy_readiness(data: Any = Body({})):
    body = _payload(data)
    chapters = body.get("chapters")
    if chapters is not None and (not isinstance(chapters, list) or not all(isinstance(item, int) and item > 0 for item in chapters)):
        raise HTTPException(400, "chapters 必须是正整数数组")
    return sync_legacy_content_registry(resolve_context(), chapters)


@router.get("/candidates")
def get_story_candidates(chapter: int | None = None, include_retired: bool = False):
    return {"candidates": list_story_candidates(resolve_context(), chapter=chapter, include_retired=include_retired)}


@router.post("/candidates/{candidate_id}/retire")
def retire_candidate(candidate_id: str, data: Any = Body(...)):
    body = _payload(data)
    try:
        return retire_story_candidate(
            resolve_context(),
            candidate_id,
            str(body.get("reviewer_id", "")),
            str(body.get("reason", "")),
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/chapters/{chapter}/suggestions")
def get_chapter_suggestions(chapter: int, refresh: bool = False):
    return {"chapter": chapter, "suggestions": store.suggestions(chapter, refresh=refresh)}


@router.get("/chapters/{chapter}/comparison")
def get_last_comparison(chapter: int):
    return {"chapter": chapter, "comparison": store.last_comparison(chapter)}


@router.get("/chapters/{chapter}/version-content/{version_id}")
def get_version_content(chapter: int, version_id: str):
    versions = db.get_versions(chapter)
    if not any(item.get("version_id") == version_id for item in versions):
        raise HTTPException(404, "版本不存在或不属于该章节")
    content = store.version_content(version_id)
    if not content:
        raise HTTPException(404, "版本正文不存在")
    return {"chapter": chapter, "version_id": version_id, "content": content}


@router.post("/chapters/{chapter}/compare")
def compare_chapter_versions(chapter: int, data: Any = Body(...)):
    body = _payload(data)
    ai_version_id = str(body.get("ai_version_id", ""))
    human_version_id = str(body.get("human_version_id", "__current__"))
    ai_content = str(body.get("ai_content", ""))
    human_content = str(body.get("human_content", ""))

    if not ai_content and ai_version_id:
        ai_content = store.version_content(ai_version_id)
    if not human_content and human_version_id not in {"", "__current__"}:
        human_content = store.version_content(human_version_id)
    if not human_content:
        chapter_data = db.get_chapter(chapter)
        human_content = chapter_data.get("raw", "") if chapter_data else ""
    if not ai_content or not human_content:
        raise HTTPException(400, "需要 AI 草稿和人工手稿内容，或提供有效版本 ID")

    diff = build_text_diff(ai_content, human_content)
    return store.save_comparison(
        chapter,
        {
            "ai_version_id": ai_version_id,
            "human_version_id": human_version_id,
            "label": body.get("label", "AI草稿 vs 人工手稿"),
            **diff,
        },
    )


@router.get("/variables")
def get_global_variables():
    return {"variables": list(store.variables().values())}


@router.post("/variables")
def update_global_variables(data: Any = Body(...)):
    body = _payload(data)
    variables = body.get("variables", [])
    if not isinstance(variables, list):
        raise HTTPException(400, "variables 必须是数组")
    return {"variables": list(store.update_variables(variables, body.get("source", "human")).values())}
