"""Human-in-the-loop planning, feedback and writing-library API."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, HTTPException

from hitl import HITLStore, build_text_diff
from noveldb import NovelDB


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
