"""Human-in-the-loop writing state and planning helpers.

This module deliberately keeps HITL state separate from chapter source files.
The chapter remains the source of truth for prose; this store records why a
human changed it, what AI noticed, and which global facts should be carried
forward to later chapters.
"""

from __future__ import annotations

import json
import difflib
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, Optional


CHAR_MIN = 2000
CHAR_MAX = 3000
PARTS_PER_VOLUME = 10
CHAPTERS_PER_PART = 20


DEFAULT_LIBRARY: list[dict[str, Any]] = [
    {
        "id": "structure-pressure",
        "dimension": "结构",
        "title": "检查本章是否发生了不可逆变化",
        "when": ["missing_change", "low_tension", "overflow_detail"],
        "prompt": "本章结束时，人物关系、信息差、目标或风险至少改变一项；把纯解释移入上篇承接或下篇兑现。",
        "actions": ["补一个有代价的选择", "把背景说明改成现场行动", "将冗余细节移到上下篇的过渡节点"],
        "tags": ["节拍", "章功能", "上下篇"],
    },
    {
        "id": "character-choice",
        "dimension": "人物",
        "title": "把人物状态写成选择，而不是标签",
        "when": ["human_edit", "flat_character", "low_tension"],
        "prompt": "让角色用一个具体动作承担代价，避免用‘他很冷静/很悲伤’直接总结。",
        "actions": ["标出角色本章目标", "补一个拒绝或妥协", "记录选择带来的后果"],
        "tags": ["动机", "代价", "人味"],
    },
    {
        "id": "conflict-escalation",
        "dimension": "冲突",
        "title": "增加一层阻力或限制",
        "when": ["low_tension", "missing_change"],
        "prompt": "不要只提高敌人的战力；优先增加时间、身份、资源、误判或关系上的限制。",
        "actions": ["增加一个时间窗口", "让信息不完整但必须行动", "让解决方案留下新债务"],
        "tags": ["冲突", "限制", "升级"],
    },
    {
        "id": "clue-ledger",
        "dimension": "伏笔",
        "title": "给线索一个可追踪的状态变化",
        "when": ["human_edit", "missing_clue"],
        "prompt": "本章的伏笔必须标记为新增、加深、误导、回收或转移，并记录下一次触发章节。",
        "actions": ["绑定剧情线 ID", "写清读者知道/角色知道的差异", "设置下一次回收窗口"],
        "tags": ["伏笔", "信息差", "回收"],
    },
    {
        "id": "sensory-anchor",
        "dimension": "感官",
        "title": "用一个可复现的感官锚点替代抽象形容",
        "when": ["ai_marker", "flat_scene"],
        "prompt": "每个关键场景至少保留一个声音、触感、气味、光线或空间阻力，让人工改写有抓手。",
        "actions": ["补一个具体物件", "让感官细节影响行动", "避免连续堆叠形容词"],
        "tags": ["场景", "细节", "人类质感"],
    },
    {
        "id": "dialogue-subtext",
        "dimension": "对白",
        "title": "让对白承担关系博弈",
        "when": ["dialogue_flat", "ai_marker"],
        "prompt": "删掉能被旁白直接概括的对白，改成双方都在试探、遮掩、交换或争夺主动权。",
        "actions": ["给一句话加潜台词", "替换单一‘说道’标签", "让动作打断一次对白"],
        "tags": ["对白", "潜台词", "关系"],
    },
    {
        "id": "world-reveal",
        "dimension": "世界观",
        "title": "只在行动需要时揭示设定",
        "when": ["exposition_heavy", "overflow_detail"],
        "prompt": "把设定拆成角色此刻必须知道的一小块，其余内容进入全局变量或后续篇章，不在本章一次解释完。",
        "actions": ["把设定写成规则碰撞", "保留一个未解释的例外", "将百科段落转为任务约束"],
        "tags": ["设定", "信息释放", "冗余"],
    },
    {
        "id": "rhythm-contrast",
        "dimension": "节奏",
        "title": "制造长短句和场景推进的对比",
        "when": ["ai_marker", "rhythm_flat", "char_over"],
        "prompt": "在动作、对白、观察、停顿之间切换；超出 3000 字时优先删解释，不删关键选择和后果。",
        "actions": ["拆一段过长说明", "保留一个短句冲击点", "把重复动作合并为结果"],
        "tags": ["节奏", "句式", "压缩"],
    },
]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return default


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def _cn_chars(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", text or ""))


def _body_text(text: str) -> str:
    """Compare prose bodies while keeping chapter metadata out of the diff."""
    match = re.search(r"(?ms)^\[Body\]\s*(.*)$", text or "")
    return match.group(1).strip() if match else (text or "").strip()


def build_text_diff(ai_text: str, human_text: str) -> dict[str, Any]:
    """Build render-friendly diff segments for AI draft vs human manuscript.

    Character-level matching is intentional here: Chinese prose often has no
    whitespace boundaries, and a paragraph-level diff hides the exact edit
    location the human editor needs to inspect.
    """
    ai = _body_text(ai_text)
    human = _body_text(human_text)
    matcher = difflib.SequenceMatcher(None, list(ai), list(human), autojunk=False)
    ai_segments: list[dict[str, Any]] = []
    human_segments: list[dict[str, Any]] = []
    unified: list[dict[str, Any]] = []
    additions = deletions = changes = 0

    def add(side: list[dict[str, Any]], kind: str, value: str) -> None:
        if not value:
            return
        side.append({"type": kind, "text": value})

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        old = ai[i1:i2]
        new = human[j1:j2]
        if tag == "equal":
            add(ai_segments, "equal", old)
            add(human_segments, "equal", new)
            add(unified, "equal", old)
        elif tag == "delete":
            deletions += len(old)
            add(ai_segments, "delete", old)
            add(unified, "delete", old)
        elif tag == "insert":
            additions += len(new)
            add(human_segments, "insert", new)
            add(unified, "insert", new)
        else:
            changes += max(len(old), len(new))
            deletions += len(old)
            additions += len(new)
            add(ai_segments, "replace", old)
            add(human_segments, "replace", new)
            unified.append({"type": "replace", "old": old, "new": new})

    return {
        "ai_text": ai,
        "human_text": human,
        "ai_segments": ai_segments,
        "human_segments": human_segments,
        "unified_segments": unified,
        "stats": {
            "ai_chars": len(ai),
            "human_chars": len(human),
            "additions": additions,
            "deletions": deletions,
            "changes": changes,
            "changed_chars": additions + deletions,
        },
    }


def budget_status(chars: int) -> str:
    if chars < CHAR_MIN:
        return "under"
    if chars > CHAR_MAX:
        return "over"
    return "ok"


def _chapter_slot(chapter: int, volume_start: int) -> tuple[int, int]:
    offset = max(0, chapter - volume_start)
    return offset // CHAPTERS_PER_PART + 1, offset % CHAPTERS_PER_PART + 1


def _source_part(chapter: int, source_parts: Iterable[dict[str, Any]]) -> Optional[dict[str, Any]]:
    for part in source_parts:
        start, end = part.get("chapter_range", [0, 0])
        if start <= chapter <= end:
            return part
    return None


class HITLStore:
    """Persistent HITL state, suggestion library and dashboard aggregation."""

    def __init__(self, db: Any):
        self.db = db
        if getattr(db, "context", None) is not None:
            self.root = db.context.workspace_dir / "hitl"
        else:
            self.root = Path(db.base) / "workspace" / "hitl"
        self.state_file = self.root / "state.json"
        self.events_file = self.root / "events.jsonl"

    def _default_state(self) -> dict[str, Any]:
        return {
            "schema_version": "hitl-v1",
            "config": {
                "char_min": CHAR_MIN,
                "char_max": CHAR_MAX,
                "parts_per_volume": PARTS_PER_VOLUME,
                "chapters_per_part": CHAPTERS_PER_PART,
                "overflow_policy": "冗余细节优先移入上篇收束或下篇启动；不得靠超长单章消化。",
            },
            "global_variables": {},
            "chapter_markers": {},
            "chapter_feedback": {},
            "chapter_suggestions": {},
            "comparisons": {},
        }

    def state(self) -> dict[str, Any]:
        data = _read_json(self.state_file, self._default_state())
        if not isinstance(data, dict):
            data = self._default_state()
        defaults = self._default_state()
        for key, value in defaults.items():
            if key not in data:
                data[key] = value
        return data

    def _save(self, state: dict[str, Any]) -> None:
        state["updated_at"] = _now()
        _write_json(self.state_file, state)

    def _event(self, kind: str, payload: dict[str, Any]) -> dict[str, Any]:
        event = {"event_id": uuid.uuid4().hex, "kind": kind, "timestamp": _now(), **payload}
        self.root.mkdir(parents=True, exist_ok=True)
        with self.events_file.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")
        return event

    def variables(self) -> dict[str, Any]:
        return self.state().get("global_variables", {})

    def update_variables(self, variables: list[dict[str, Any]], source: str = "human") -> dict[str, Any]:
        state = self.state()
        current = state.setdefault("global_variables", {})
        changed = []
        for item in variables:
            name = str(item.get("name", "")).strip()
            if not name:
                continue
            record = {
                "name": name,
                "value": item.get("value"),
                "scope": item.get("scope", "book"),
                "source": source,
                "updated_at": _now(),
                "note": item.get("note", ""),
            }
            current[name] = record
            changed.append(record)
        self._save(state)
        if changed:
            self._event("variables_updated", {"source": source, "variables": changed})
        return current

    def record_chapter_snapshot(self, chapter: int, chars: int, source: str = "chapter_save") -> None:
        """Write lightweight chapter state to the global variable ledger."""
        self.update_variables(
            [
                {"name": f"chapter:{chapter}:cn_chars", "value": chars, "scope": f"chapter-{chapter}"},
                {"name": f"chapter:{chapter}:budget", "value": budget_status(chars), "scope": f"chapter-{chapter}"},
                {"name": "workflow:last_saved_chapter", "value": chapter, "scope": "book"},
            ],
            source=source,
        )

    def markers(self, chapter: int) -> list[dict[str, Any]]:
        return self.state().get("chapter_markers", {}).get(str(chapter), [])

    def save_markers(self, chapter: int, markers: list[dict[str, Any]], source: str = "ai") -> list[dict[str, Any]]:
        state = self.state()
        normalized = []
        for marker in markers:
            item = dict(marker)
            item.setdefault("marker_id", uuid.uuid4().hex[:12])
            item.setdefault("status", "open")
            item.setdefault("source", source)
            item.setdefault("created_at", _now())
            normalized.append(item)
        state.setdefault("chapter_markers", {})[str(chapter)] = normalized
        self._save(state)
        self._event("ai_markers_saved", {"chapter": chapter, "count": len(normalized), "source": source})
        return normalized

    def save_feedback(self, chapter: int, payload: dict[str, Any]) -> dict[str, Any]:
        state = self.state()
        feedback = {
            "feedback_id": uuid.uuid4().hex[:12],
            "chapter": chapter,
            "decision": payload.get("decision", "revise"),
            "note": payload.get("note", ""),
            "dimensions": payload.get("dimensions", []),
            "marker_ids": payload.get("marker_ids", []),
            "changed_variables": payload.get("changed_variables", []),
            "next_action": payload.get("next_action", "ai_reconcile"),
            "source": payload.get("source", "human"),
            "created_at": _now(),
        }
        state.setdefault("chapter_feedback", {}).setdefault(str(chapter), []).append(feedback)
        if feedback["changed_variables"]:
            self.update_variables(feedback["changed_variables"], source="human_feedback")
            state = self.state()
        self._save(state)
        self._event("human_feedback", feedback)
        return feedback

    def suggestions(self, chapter: int, refresh: bool = False) -> list[dict[str, Any]]:
        state = self.state()
        cached = state.setdefault("chapter_suggestions", {}).get(str(chapter))
        if cached and not refresh:
            return cached
        cf = self.db.get_chapter(chapter) or {}
        chars = int(cf.get("cn_chars", 0))
        markers = self.markers(chapter)
        triggers = {"ai_marker" if markers else ""}
        if chars < CHAR_MIN:
            triggers.add("char_under")
        if chars > CHAR_MAX:
            triggers.update({"char_over", "char_over"})
        if not cf:
            triggers.add("missing_change")
        suggestions = []
        for item in DEFAULT_LIBRARY:
            matched = [x for x in item.get("when", []) if x in triggers]
            # Keep a small baseline of cross-dimensional ideas even when no
            # hard trigger exists; this is the writing library, not a gate.
            if matched or len(suggestions) < 4:
                result = dict(item)
                result["reason"] = "、".join(matched) if matched else "常规创作校准"
                result["chapter"] = chapter
                suggestions.append(result)
        state["chapter_suggestions"][str(chapter)] = suggestions[:8]
        self._save(state)
        return suggestions[:8]

    def library(self) -> list[dict[str, Any]]:
        return DEFAULT_LIBRARY

    def version_content(self, version_id: str) -> str:
        """Read a saved version by id with a conservative filename check."""
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", str(version_id or "")):
            return ""
        version_dir = self.db.context.versions_dir if getattr(self.db, "context", None) else Path(self.db.base) / "output" / "versions"
        path = version_dir / f"{version_id}.nwd"
        if not path.exists():
            return ""
        return path.read_text(encoding="utf-8")

    def save_comparison(self, chapter: int, comparison: dict[str, Any]) -> dict[str, Any]:
        state = self.state()
        record = {
            "comparison_id": uuid.uuid4().hex[:12],
            "chapter": chapter,
            "created_at": _now(),
            **comparison,
        }
        state.setdefault("comparisons", {})[str(chapter)] = record
        self._save(state)
        self._event(
            "draft_comparison_saved",
            {
                "chapter": chapter,
                "comparison_id": record["comparison_id"],
                "ai_version_id": record.get("ai_version_id", ""),
                "human_version_id": record.get("human_version_id", ""),
                "stats": record.get("stats", {}),
            },
        )
        return record

    def last_comparison(self, chapter: int) -> dict[str, Any]:
        return self.state().get("comparisons", {}).get(str(chapter), {})

    def build_dashboard(self) -> dict[str, Any]:
        state = self.state()
        outline = self.db._read_json("volume_outline", {})
        arc_outline = self.db._read_json("arc_outline", {})
        volumes = outline.get("volumes", []) if isinstance(outline, dict) else []
        if not volumes:
            volumes = arc_outline.get("volumes", []) if isinstance(arc_outline, dict) else []

        result_volumes = []
        totals = {"planned": 0, "written": 0, "final": 0, "under": 0, "over": 0, "ok": 0, "blocked": 0}
        for v_index, volume in enumerate(volumes, start=1):
            v_start, v_end = volume.get("chapter_range", [0, 0])
            if not v_start or not v_end:
                v_start = (v_index - 1) * 200 + 1
                v_end = v_start + 199
            source_parts = volume.get("parts", volume.get("stages", []))
            part_items = []
            for part_index in range(PARTS_PER_VOLUME):
                part_start = v_start + part_index * CHAPTERS_PER_PART
                part_end = min(v_end, part_start + CHAPTERS_PER_PART - 1)
                source = _source_part(part_start, source_parts) or {}
                chapters = []
                part_counts = {"written": 0, "final": 0, "under": 0, "over": 0, "ok": 0, "blocked": 0}
                for chapter in range(part_start, part_end + 1):
                    cf = self.db.get_chapter(chapter)
                    summary = cf.get("summary", {}) if cf else {"chapter": chapter, "exists": False}
                    chars = int((cf or {}).get("cn_chars", summary.get("cn_chars", 0)) or 0)
                    budget = budget_status(chars) if cf else "empty"
                    feedback = state.get("chapter_feedback", {}).get(str(chapter), [])
                    markers = state.get("chapter_markers", {}).get(str(chapter), [])
                    open_markers = sum(1 for m in markers if m.get("status", "open") == "open")
                    last_feedback = feedback[-1] if feedback else None
                    blocked = bool(last_feedback and last_feedback.get("decision") in {"revise", "hold", "split"})
                    item = {
                        **summary,
                        "chapter": chapter,
                        "exists": bool(cf),
                        "cn_chars": chars,
                        "budget_status": budget,
                        "ai_marker_count": open_markers,
                        "feedback_count": len(feedback),
                        "human_status": "needs_action" if blocked or open_markers else ("reviewed" if feedback else "unreviewed"),
                        "slot": part_index * CHAPTERS_PER_PART + (chapter - part_start) + 1,
                    }
                    chapters.append(item)
                    if cf:
                        part_counts["written"] += 1
                        totals["written"] += 1
                    if summary.get("status") == "final":
                        part_counts["final"] += 1
                        totals["final"] += 1
                    if budget in part_counts:
                        part_counts[budget] += 1
                        totals[budget] += 1
                    if blocked:
                        part_counts["blocked"] += 1
                        totals["blocked"] += 1
                planned = max(0, part_end - part_start + 1)
                totals["planned"] += planned
                part_items.append({
                    "part_number": part_index + 1,
                    "title": source.get("title", "") or f"第{part_index + 1}篇",
                    "display_title": f"第{part_index + 1}篇 · {source.get('title', '')}".rstrip(" ·"),
                    "chapter_range": [part_start, part_end],
                    "planned": planned,
                    "chapters": chapters,
                    **part_counts,
                    "overflow_policy": state["config"]["overflow_policy"],
                })
            overflow = max(0, (v_end - v_start + 1) - PARTS_PER_VOLUME * CHAPTERS_PER_PART)
            result_volumes.append({
                "volume_number": volume.get("volume_number", v_index),
                "title": volume.get("title", f"第{v_index}卷"),
                "chapter_range": [v_start, v_end],
                "parts": part_items,
                "overflow_chapters": overflow,
                "theme": volume.get("theme", ""),
                "volume_hook": volume.get("volume_hook", ""),
            })
        return {
            "schema_version": "hitl-dashboard-v1",
            "config": state["config"],
            "volumes": result_volumes,
            "totals": totals,
            "global_variables": list(state.get("global_variables", {}).values()),
            "open_feedback": sum(
                1 for items in state.get("chapter_feedback", {}).values()
                for item in items[-1:]
                if item.get("decision") in {"revise", "hold", "split"}
            ),
            "library_dimensions": sorted({item["dimension"] for item in DEFAULT_LIBRARY}),
            "updated_at": state.get("updated_at", ""),
        }
