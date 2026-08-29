#!/usr/bin/env python3
"""world_model_adapter.py - 现有 JSON/CANON 数据的统一 World Model 适配层。

设计目标：
1. 不替换现有 world.json、characters.json、plot-threads.json 和 canon 文件；
2. 将实体、关系、体系统一为可检索结构；
3. 为后续人工确认提供 draft/confirmed/rejected 与 active/reference/hidden 状态；
4. 生成章节上下文清单，记录实际进入写作上下文的内容。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from entity_outline_contract import build_plan_context as build_entity_plan_context
from project_context import resolve_context


CONTEXT = resolve_context()
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CONTEXT.project_root
BUILD_DIR = CONTEXT.project_root / "build" if CONTEXT.layout == "legacy-root" else CONTEXT.project_root
MODEL_PATH = CONTEXT.world_model_file
MANIFEST_DIR = CONTEXT.context_manifests_dir


def configure_context(project_id=None, project_root=None):
    global CONTEXT, PROJECT_ROOT, BUILD_DIR, MODEL_PATH, MANIFEST_DIR
    CONTEXT = resolve_context(project_id, project_root=project_root)
    os.environ["NOVEL_PROJECT_ID"] = CONTEXT.project_id
    os.environ["NOVEL_PROJECT_ROOT"] = str(CONTEXT.project_root)
    PROJECT_ROOT = CONTEXT.project_root
    BUILD_DIR = CONTEXT.project_root / "build" if CONTEXT.layout == "legacy-root" else CONTEXT.project_root
    MODEL_PATH = CONTEXT.world_model_file
    MANIFEST_DIR = CONTEXT.context_manifests_dir


def current_context():
    return CONTEXT


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _stable_id(kind: str, name: str) -> str:
    digest = hashlib.sha1(f"{kind}:{name}".encode("utf-8")).hexdigest()[:12]
    return f"{kind}_{digest}"


def _as_list(value: Any) -> List[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _text(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float, bool)):
        return str(value)
    return ""


def _walk_dicts(value: Any) -> Iterable[Dict[str, Any]]:
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _walk_dicts(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk_dicts(child)


def _extract_body(raw: str) -> str:
    match = re.search(r"\[Body\]\s*(.*)", raw, re.DOTALL)
    return match.group(1).strip() if match else raw


def _new_model() -> Dict[str, Any]:
    return {
        "schema_version": "v1.0.0",
        "model_version": "v1.0.0",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "sources": [],
        "entities": [],
        "relations": [],
        "systems": [],
    }


def _previous_state(existing: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    items = existing.get("entities", []) + existing.get("systems", [])
    return {item.get("id"): item for item in items if item.get("id")}


def normalize_project(project_root: Optional[Path] = None, existing: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """从现有项目数据构建统一模型，并保留已有人工状态。"""
    project_root = project_root or CONTEXT.project_root
    existing = existing or {}
    state = _previous_state(existing)
    model = _new_model()

    def add_item(collection: str, kind: str, name: str, description: str = "", aliases=None,
                 attributes=None, source: str = "") -> Optional[str]:
        if not name:
            return None
        item_id = _stable_id(kind, name)
        previous = state.get(item_id, {})
        item = {
            "id": item_id,
            "kind": kind,
            "name": name,
            "aliases": sorted(set(str(a) for a in (aliases or []) if a and a != name)),
            "description": description[:1200],
            "attributes": attributes or {},
            "source": source,
            "status": previous.get("status", "confirmed"),
            "visibility": previous.get("visibility", "active"),
        }
        model[collection].append(item)
        return item_id

    def add_relation(source_id: Optional[str], target_id: Optional[str], relation: str, source: str = "") -> None:
        if not source_id or not target_id:
            return
        relation_id = _stable_id("relation", f"{source_id}:{relation}:{target_id}")
        model["relations"].append({
            "id": relation_id,
            "source_id": source_id,
            "target_id": target_id,
            "relation": relation,
            "status": "confirmed",
            "visibility": "active",
            "source": source,
        })

    world_path = CONTEXT.world_file
    chars_path = CONTEXT.characters_file
    threads_path = CONTEXT.thread_file
    timeline_path = project_root / "build" / "canon" / "events" / "timeline.json" if CONTEXT.layout == "legacy-root" else project_root / "canon" / "events" / "timeline.json"
    foreshadow_path = CONTEXT.memory_dir / "longterm" / "foreshadowing.json"

    world = _read_json(world_path, {})
    characters = _read_json(chars_path, {})
    threads = _read_json(threads_path, {}).get("threads", [])
    timeline = _read_json(timeline_path, {})
    foreshadowings = _read_json(foreshadow_path, {})

    for path in (world_path, chars_path, threads_path, timeline_path, foreshadow_path):
        if path.exists():
            model["sources"].append(str(path.relative_to(project_root)).replace("\\", "/"))

    world_name = world.get("world_structure", {}).get("name", "玄黄宇宙·多层界域")
    add_item("entities", "world", world_name, world.get("identity", {}).get("theme", ""),
             attributes={"world_rules": world.get("world_structure", {}).get("world_rules", {})},
             source="build/dict/world.json")

    for key, label in (("power_system", "力量体系"), ("golden_finger", "金手指体系")):
        data = world.get(key, {})
        if isinstance(data, dict) and data.get("name"):
            add_item("systems", key, data["name"], data.get("origin", data.get("core_mechanic", "")),
                     attributes={k: v for k, v in data.items() if k not in {"name", "origin"}},
                     source="build/dict/world.json")

    for faction in _as_list(world.get("factions")):
        if isinstance(faction, dict):
            name = faction.get("name", faction.get("id", ""))
            add_item("entities", "faction", name, faction.get("description", ""),
                     attributes=faction, source="build/dict/world.json")

    character_ids: Dict[str, str] = {}
    protagonist = characters.get("protagonist", {})
    if protagonist.get("name"):
        cid = add_item("entities", "character", protagonist["name"], protagonist.get("background", ""),
                       aliases=["陈默"] if protagonist["name"] == "陈长生" else [],
                       attributes=protagonist, source="build/dict/characters.json")
        character_ids[protagonist["name"]] = cid or ""

    for role, values in characters.get("main_characters", {}).items():
        for character in _as_list(values):
            if not isinstance(character, dict) or not character.get("name"):
                continue
            cid = add_item("entities", "character", character["name"], character.get("arc_summary", ""),
                           attributes={**character, "role_group": role}, source="build/dict/characters.json")
            character_ids[character["name"]] = cid or ""

    for character in _as_list(characters.get("key_characters")):
        if not isinstance(character, dict) or not character.get("name"):
            continue
        cid = add_item(
            "entities",
            "character",
            character["name"],
            character.get("personality", character.get("role", "")),
            aliases=[character.get("codename", "")],
            attributes=character,
            source="build/dict/characters.json",
        )
        character_ids[character["name"]] = cid or ""

    for representative in _as_list(characters.get("faction_representatives")):
        if not isinstance(representative, dict) or not representative.get("name"):
            continue
        add_item(
            "entities",
            "character",
            representative["name"],
            representative.get("personality", representative.get("role", "")),
            attributes=representative,
            source="build/dict/characters.json",
        )

    thread_ids: Dict[str, str] = {}
    for thread in threads:
        if not isinstance(thread, dict):
            continue
        tid = add_item("entities", "plot_thread", thread.get("name", thread.get("id", "")),
                       thread.get("description", ""), attributes=thread, source="build/pages/plot-threads.json")
        if tid:
            thread_ids[thread.get("id", thread.get("name", ""))] = tid
            for character in thread.get("characters_involved", []):
                add_relation(character_ids.get(character), tid, "involved_in", "build/pages/plot-threads.json")

    event_count = 0
    for event in _walk_dicts(timeline):
        title = event.get("event_title", event.get("title", event.get("name", "")))
        chapter = event.get("chapter_number", event.get("chapter"))
        if title and chapter is not None and event_count < 500:
            add_item("entities", "event", f"{title}（ch{chapter}）", event.get("description", ""),
                     attributes=event, source="build/canon/events/timeline.json")
            event_count += 1

    for item in _as_list(foreshadowings.get("foreshadowings", foreshadowings.get("threads", foreshadowings))):
        if isinstance(item, dict):
            add_item("entities", "foreshadowing", item.get("name", item.get("id", "")),
                     item.get("description", item.get("hint", "")), attributes=item,
                     source="build/memory/longterm/foreshadowing.json")

    model["generated_at"] = datetime.now().isoformat(timespec="seconds")
    model["summary"] = {
        "entities": len(model["entities"]),
        "systems": len(model["systems"]),
        "relations": len(model["relations"]),
        "sources": len(model["sources"]),
    }
    return model


def load_model(path: Optional[Path] = None) -> Dict[str, Any]:
    path = path or MODEL_PATH
    if path.exists():
        return _read_json(path, normalize_project())
    return normalize_project()


def sync_model(path: Optional[Path] = None) -> Dict[str, Any]:
    path = path or MODEL_PATH
    existing = _read_json(path, {}) if path.exists() else {}
    model = normalize_project(existing=existing)
    _write_json(path, model)
    return model


def update_state(item_id: str, status: Optional[str] = None, visibility: Optional[str] = None,
                 path: Optional[Path] = None) -> Dict[str, Any]:
    path = path or MODEL_PATH
    model = load_model(path)
    allowed_status = {"draft", "confirmed", "rejected"}
    allowed_visibility = {"active", "reference", "hidden"}
    if status and status not in allowed_status:
        raise ValueError(f"invalid status: {status}")
    if visibility and visibility not in allowed_visibility:
        raise ValueError(f"invalid visibility: {visibility}")
    for item in model.get("entities", []) + model.get("systems", []):
        if item.get("id") == item_id:
            if status:
                item["status"] = status
            if visibility:
                item["visibility"] = visibility
            _write_json(path, model)
            return item
    raise KeyError(item_id)


def _terms(item: Dict[str, Any]) -> List[str]:
    return [item.get("name", "")] + item.get("aliases", [])


def build_context_manifest(chapter: int, body: Optional[str] = None, model: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    model = model or load_model()
    if body is None:
        chapter_path = CONTEXT.chapters_dir / f"ch{chapter:03d}.nwd"
        body = _extract_body(chapter_path.read_text(encoding="utf-8")) if chapter_path.exists() else ""
    text = body.lower()
    writer_context: List[Dict[str, Any]] = []
    reference_context: List[Dict[str, Any]] = []
    excluded: List[Dict[str, Any]] = []
    used_ids: List[str] = []
    all_items = model.get("entities", []) + model.get("systems", [])
    for item in all_items:
        matched = [term for term in _terms(item) if term and term.lower() in text]
        if not matched:
            continue
        compact = {"id": item["id"], "kind": item["kind"], "name": item["name"],
                   "description": item.get("description", ""), "matched_terms": matched,
                   "source": item.get("source", "")}
        used_ids.append(item["id"])
        if item.get("status") != "confirmed" or item.get("visibility") == "hidden":
            excluded.append({**compact, "status": item.get("status"), "visibility": item.get("visibility")})
        elif item.get("visibility") == "reference":
            reference_context.append(compact)
        else:
            writer_context.append(compact)
    return {
        "schema_version": "v1.0.0",
        "chapter": chapter,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "model_version": model.get("model_version", "unknown"),
        "writer_context": writer_context,
        "reference_context": reference_context,
        "excluded_matches": excluded,
        "used_item_ids": used_ids,
        "context_stats": {
            "writer_items": len(writer_context),
            "reference_items": len(reference_context),
            "excluded_items": len(excluded),
            "approx_chars": sum(len(item.get("description", "")) for item in writer_context),
        },
    }


def build_plan_context(chapter: int, plan: Dict[str, Any],
                       model: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """把章节粗纲的实体边界投影到 World Model，而不是只按正文关键词检索。"""
    model = model or load_model()
    row = dict(plan or {})
    row["chapter"] = chapter
    return build_entity_plan_context(row, model)


def write_context_manifest(chapter: int, path: Optional[Path] = None) -> Dict[str, Any]:
    path = path or MODEL_PATH
    model = load_model(path)
    manifest = build_context_manifest(chapter, model=model)
    output = CONTEXT.context_manifest_file(chapter)
    _write_json(output, manifest)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Novel World Model 适配层")
    parser.add_argument("--sync", action="store_true", help="从旧数据源同步 World Model")
    parser.add_argument("--manifest", type=int, metavar="CH", help="生成章节上下文清单")
    parser.add_argument("--set-state", metavar="ITEM_ID", help="更新实体/体系状态")
    parser.add_argument("--status", choices=["draft", "confirmed", "rejected"])
    parser.add_argument("--visibility", choices=["active", "reference", "hidden"])
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--project-id")
    parser.add_argument("--project-root", type=Path)
    args = parser.parse_args()

    configure_context(args.project_id, args.project_root)

    if args.sync:
        result = sync_model()
    elif args.set_state:
        result = update_state(args.set_state, args.status, args.visibility)
    elif args.manifest:
        result = write_context_manifest(args.manifest)
    else:
        result = load_model()
    print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else json.dumps(result.get("summary", result), ensure_ascii=False))


if __name__ == "__main__":
    main()
