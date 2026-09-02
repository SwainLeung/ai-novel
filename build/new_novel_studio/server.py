#!/usr/bin/env python3
"""Standalone, project-v2-only launcher for creating and opening new novels."""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
import tempfile
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = ROOT / "build" / "scripts"
WEB_DIR = Path(__file__).resolve().parent / "web"
sys.path.insert(0, str(SCRIPTS_DIR))

from project_context import list_projects, register_project, resolve_context


def _text(value: object, field: str, *, required: bool = False) -> str:
    text = str(value or "").strip()
    if required and not text:
        raise ValueError(f"{field} is required")
    if len(text) > 2400:
        raise ValueError(f"{field} must be 2400 characters or fewer")
    return text


def _number(value: object, field: str, *, default: int, minimum: int, maximum: int) -> int:
    raw = _text(value, field)
    if not raw:
        return default
    try:
        number = int(raw)
    except ValueError as exc:
        raise ValueError(f"{field} must be a whole number") from exc
    if not minimum <= number <= maximum:
        raise ValueError(f"{field} must be between {minimum} and {maximum}")
    return number


def _list(value: object) -> list[str]:
    return [part.strip() for part in str(value or "").replace("\n", ",").replace(";", ",").split(",") if part.strip()]


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", suffix=".tmp", delete=False) as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        temporary = Path(handle.name)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _read_json(path: Path) -> dict:
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _json_object(value: object, field: str) -> dict:
    raw = _text(value, field)
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{field} must be valid JSON") from exc
    if not isinstance(parsed, dict):
        raise ValueError(f"{field} must be a JSON object")
    return parsed


def _creative_profile(genre: str) -> dict[str, str]:
    normalized = genre.lower()
    if any(token in normalized for token in ("悬疑", "推理", "惊悚", "mystery", "thriller")):
        return {"pressure": "信息被人为遮蔽", "reveal": "一条证据反向指向主角", "arena": "一处规则严密的封闭城市", "motif": "被剪掉的录音"}
    if any(token in normalized for token in ("科幻", "赛博", "sci", "cyber")):
        return {"pressure": "技术便利正在索取隐性代价", "reveal": "系统把主角标成了异常样本", "arena": "被算法分区管理的城市", "motif": "失效的身份芯片"}
    if any(token in normalized for token in ("奇幻", "仙侠", "玄幻", "fantasy")):
        return {"pressure": "力量体系正在向主角索债", "reveal": "传承的代价早已写在契约里", "arena": "秩序与秘境彼此重叠的边境", "motif": "缺角的古印"}
    if any(token in normalized for token in ("现实", "情感", "都市", "romance")):
        return {"pressure": "日常关系被一项现实选择撕开", "reveal": "熟悉的人一直替主角承担后果", "arena": "高速变化的熟人社会", "motif": "从未寄出的信"}
    return {"pressure": "既有秩序正在挤压个人选择", "reveal": "主角最相信的线索存在缺口", "arena": "表面稳定、底层失衡的城市", "motif": "反复出现的旧钥匙"}


def creative_recommendations(payload: dict) -> dict:
    """Return transparent local creative candidates; no external model is called."""
    if not isinstance(payload, dict):
        raise ValueError("request body must be a JSON object")
    genre = _text(payload.get("genre"), "genre") or "未定义类型"
    theme = _text(payload.get("theme"), "theme") or "选择与代价"
    audience = _text(payload.get("target_audience"), "target_audience") or "目标读者"
    title = _text(payload.get("title"), "title") or "这本书"
    premise = _text(payload.get("premise"), "premise")
    protagonist = _text(payload.get("protagonist_name"), "protagonist_name") or "主角"
    profile = _creative_profile(genre)
    context = f"基于《{title}》的 {genre} 定位、主题“{theme}”与 {audience} 的阅读预期"
    return {
        "schema_version": "new-novel-creative-recommendation-v1",
        "source": "local-explainable-recommendation-v1",
        "candidate_status": "candidate",
        "canon_status": "not_canon",
        "generated_at": _now(),
        "basis": {"title": title, "genre": genre, "theme": theme, "target_audience": audience, "premise": premise},
        "categories": [
            {
                "id": "opening_hook", "label": "开篇钩子", "reason": f"{context}，先用可见的异常建立阅读问题。",
                "options": [
                    {"id": "hook-evidence", "title": "证据先出现", "detail": f"{protagonist}收到一份不该存在的证据，{profile['reveal']}。", "apply": {"premise": f"{protagonist}必须处理一份不该存在的证据，而它{profile['reveal']}。"}},
                    {"id": "hook-deadline", "title": "倒计时逼近", "detail": f"在第一场景结束前，{protagonist}必须回应一条会改变关系的通知。", "apply": {"premise": f"{protagonist}必须在倒计时结束前回应一条通知，否则{profile['pressure']}。"}},
                    {"id": "hook-wrong-role", "title": "身份错位", "detail": f"所有人都把{protagonist}当成另一个人，而这份误认带来一扇危险的门。", "apply": {"premise": f"{protagonist}被迫利用一场身份错位进入真相，但每一步都在加深风险。"}},
                ],
            },
            {
                "id": "world_pressure", "label": "世界压力", "reason": f"{context}，环境规则应直接向人物施压，而不只是背景。",
                "options": [
                    {"id": "world-closed", "title": "封闭规则场", "detail": f"舞台是{profile['arena']}；所有人都知道规则，但没人说清代价。", "apply": {"world_setting": f"舞台是{profile['arena']}，人人遵守公开规则，却回避规则背后的代价。"}},
                    {"id": "world-resource", "title": "稀缺资源", "detail": f"关键资源有限，主角获得它就意味着有人会失去它。", "apply": {"world_setting": "关键资源被少数人控制；每一次取得都会让新的对手失去利益。"}},
                    {"id": "world-double", "title": "双层秩序", "detail": f"公开制度保障安全，地下秩序决定真实生存资格。", "apply": {"world_setting": "公开制度承诺安全，地下秩序却决定谁能真正获得生存资格。"}},
                ],
            },
            {
                "id": "protagonist_drive", "label": "主角驱动", "reason": "推荐将个人欲望与主题代价绑定，避免主角只被事件推动。",
                "options": [
                    {"id": "drive-protect", "title": "保护一个人", "detail": f"{protagonist}想保护重要的人，却发现保护本身会暴露对方。", "apply": {"protagonist_goal": "保护重要的人，同时不让自己的秘密成为对方的新枷锁。"}},
                    {"id": "drive-reclaim", "title": "夺回被拿走的东西", "detail": f"{protagonist}要夺回被组织/家族/系统拿走的身份或记忆。", "apply": {"protagonist_goal": "夺回被拿走的身份与选择权，并查清是谁从中获利。"}},
                    {"id": "drive-prove", "title": "证明一个被否定的真相", "detail": f"主角必须先承认自己也可能错，才能让别人相信证据。", "apply": {"protagonist_goal": "证明一个被所有人否定的真相，即使这会推翻主角对自己的判断。"}},
                ],
            },
            {
                "id": "central_conflict", "label": "核心冲突", "reason": f"主题“{theme}”需要一个每次选择都会付费的冲突机制。",
                "options": [
                    {"id": "conflict-trust", "title": "信任会泄密", "detail": "主角每建立一段信任，就会暴露一项不能公开的信息。", "apply": {"central_conflict": "主角每建立一段信任，就会暴露一项不能公开的信息；孤立与合作都要付代价。"}},
                    {"id": "conflict-cost", "title": "解决会制造新债", "detail": "每解决一个问题，都会欠下一个更难偿还的人情或资源债。", "apply": {"central_conflict": "每解决一个危机，都会欠下更难偿还的人情或资源债；主角必须决定债由谁承担。"}},
                    {"id": "conflict-choice", "title": "真相与安全不能兼得", "detail": "公开真相会伤害当下的人，隐瞒真相则会让更大的风险继续生长。", "apply": {"central_conflict": "公开真相会伤害当下的人，隐瞒真相则会让更大的风险继续生长。"}},
                ],
            },
            {
                "id": "signature_motif", "label": "标志意象", "reason": "用可重复出现、可变义的具体物件承载主题，便于后续规划与回收。",
                "options": [
                    {"id": "motif-profile", "title": "题材意象", "detail": f"使用“{profile['motif']}”作为线索、误导和最终回收的载体。", "apply": {"motifs": profile['motif']}},
                    {"id": "motif-object", "title": "失物意象", "detail": "用一件反复易主的旧物记录人物关系与权力变化。", "apply": {"motifs": "反复易主的旧物"}},
                    {"id": "motif-place", "title": "地点意象", "detail": "让同一处地点在不同阶段呈现相反含义，见证人物选择。", "apply": {"motifs": "反复变义的地点"}},
                ],
            },
        ],
    }


def world_power_recommendations(payload: dict) -> dict:
    """Return local, explainable candidate rules for a new world's power system."""
    if not isinstance(payload, dict):
        raise ValueError("request body must be a JSON object")
    genre = _text(payload.get("genre"), "genre") or "未定义类型"
    theme = _text(payload.get("theme"), "theme") or "选择与代价"
    profile = _creative_profile(genre)
    return {
        "schema_version": "new-novel-world-power-recommendation-v1",
        "source": "local-explainable-world-power-recommendation-v1",
        "candidate_status": "candidate",
        "canon_status": "not_canon",
        "generated_at": _now(),
        "basis": {"genre": genre, "theme": theme, "world_setting": _text(payload.get("world_setting"), "world_setting")},
        "categories": [
            {
                "id": "world_order", "label": "世界秩序", "reason": f"{genre} 的冲突应由环境规则持续施压，而非只靠反派推动。",
                "options": [
                    {"id": "order-visible-hidden", "title": "公开秩序 / 隐秘秩序", "detail": "表面规则保障安全，真正的资源分配由隐秘规则决定。", "apply": {"world_rules": "公开规则保障安全，隐秘规则决定资源与资格；两套秩序在关键时刻发生冲突。"}},
                    {"id": "order-contract", "title": "契约秩序", "detail": "每项权利都对应可追溯的契约与代价。", "apply": {"world_rules": "关键权利通过可追溯契约获得；违约不会立刻惩罚，却会在最需要帮助时收取代价。"}},
                    {"id": "order-fracture", "title": "崩坏中的旧秩序", "detail": "旧制度仍在运转，但漏洞已经成为新的生存通道。", "apply": {"world_rules": "旧制度仍在运转，漏洞却被不同势力当作生存通道；修补与利用同样危险。"}},
                ],
            },
            {
                "id": "power_source", "label": "力量来源", "reason": f"力量最好来自世界的核心矛盾，并与主题“{theme}”绑定。",
                "options": [
                    {"id": "source-contract", "title": "契约与交换", "detail": "力量来自与人、物或组织达成的交换。", "apply": {"power_source": "力量来自可追溯的契约与交换，每次调用都会新增一笔必须偿还的债。"}},
                    {"id": "source-body", "title": "身体 / 血脉承载", "detail": "力量写在身体或血脉里，但使用会改变持有者。", "apply": {"power_source": "力量由身体或血脉承载，越深入使用，越会改变持有者与其关系。"}},
                    {"id": "source-knowledge", "title": "知识与认知", "detail": "掌握正确知识即可获得能力，但知道得越多越危险。", "apply": {"power_source": "力量来自对世界规则的正确认知；知道得越多，越难回到普通生活。"}},
                ],
            },
            {
                "id": "power_cost", "label": "代价与限制", "reason": "明确代价能防止力量体系无上限膨胀，并持续制造选择。",
                "options": [
                    {"id": "cost-memory", "title": "记忆折损", "detail": "每次突破都会失去一段与目标相关的记忆。", "apply": {"power_cost": "每次突破都会折损一段与目标相关的记忆。", "power_limit": "不能连续使用；失去的记忆只能通过高风险代价取回。"}},
                    {"id": "cost-exposure", "title": "使用即暴露", "detail": "力量越强，越容易被对手或体系定位。", "apply": {"power_cost": "每次高强度使用都会留下可追踪的痕迹。", "power_limit": "必须在隐蔽、效率与力量强度之间取舍。"}},
                    {"id": "cost-transfer", "title": "代价可转移", "detail": "主角可把代价转给他人，但这会成为道德与关系红线。", "apply": {"power_cost": "力量代价可以转移给其他人或物。", "power_limit": "转移必须获得明确同意，否则会触发不可逆的反噬。"}},
                ],
            },
            {
                "id": "power_progression", "label": "等级与势力张力", "reason": f"{profile['pressure']}适合让等级、资源与势力控制彼此咬合。",
                "options": [
                    {"id": "progression-four", "title": "四阶进阶", "detail": "感知 → 运用 → 掌控 → 改写，每阶开放一个新问题。", "apply": {"power_levels": "感知 → 运用 → 掌控 → 改写", "factions": "掌控资源的管理者, 追求突破的边缘者, 维持秩序的执行者"}},
                    {"id": "progression-license", "title": "许可等级", "detail": "力量并非私有，资格由组织授予、撤销或交易。", "apply": {"power_levels": "见习 → 执照 → 特许 → 禁级", "factions": "资格授予机构, 黑市中介, 无证使用者"}},
                    {"id": "progression-branches", "title": "分支专精", "detail": "每次升级必须放弃其他路线，角色差异由选择形成。", "apply": {"power_levels": "基础 → 分支专精 → 领域 → 代价化身", "factions": "不同专精家族/派系, 仲裁组织, 拒绝分支的异端"}},
                ],
            },
        ],
    }


def project_summary(project: dict) -> dict:
    layout = str(project.get("layout") or "")
    project_id = str(project.get("project_id") or "")
    return {
        "project_id": project_id,
        "display_name": str(project.get("display_name") or project_id),
        "title": str(project.get("title") or project.get("display_name") or project_id),
        "layout": layout,
        "status": str(project.get("status") or "active"),
        "root": str(project.get("resolved_root") or project.get("project_root") or project.get("root") or ""),
        "genre": str(project.get("genre") or ""),
        "theme": str(project.get("theme") or ""),
        "is_legacy": layout == "legacy-root" or project_id == "legacy-current",
        "is_new_book_workspace": layout == "project-v2" and project_id not in {"workspace-default", "legacy-current"},
    }


def list_project_summaries() -> list[dict]:
    return sorted((project_summary(project) for project in list_projects()), key=lambda item: item["project_id"])


def project_details(project_id: str) -> dict:
    project = next((item for item in list_project_summaries() if item["project_id"] == project_id), None)
    if project is None:
        raise KeyError(f"unknown project_id: {project_id}")
    if not project["is_new_book_workspace"]:
        raise ValueError("only a project-v2 new book can be activated in the New Book Dashboard")
    context = resolve_context(project_id)
    creation_brief = _read_json(context.pages_dir / f"{context.project_id}__creation-brief.json")
    world_candidate = _read_json(context.dict_dir / f"{context.project_id}__world-setup-candidate.json")
    return {
        "project": project,
        "creation_brief": creation_brief,
        "world_candidate": world_candidate,
        "activation": {
            "project_id": context.project_id,
            "dashboard_url": f"/?project={context.project_id}",
            "isolation": "project-v2 only; no legacy-current manuscript or canon is loaded",
        },
    }


def create_project(payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("request body must be a JSON object")
    project_id = _text(payload.get("project_id"), "project_id", required=True)
    if project_id in {"legacy-current", "workspace-default"}:
        raise ValueError("reserved project_id cannot be used for a new novel")
    title = _text(payload.get("title"), "title", required=True)
    display_name = _text(payload.get("display_name"), "display_name") or title
    style_profile = {
        "voice": _text(payload.get("pov"), "pov") or "第三人称限知",
        "pacing": _text(payload.get("pacing"), "pacing") or "中快节奏",
        "sentence_texture": _text(payload.get("tone"), "tone") or "克制、具象、行动驱动",
        "dialogue_ratio": _text(payload.get("dialogue_ratio"), "dialogue_ratio") or "30%-45%",
        "taboos": _list(payload.get("taboos")),
        "signature_motifs": _list(payload.get("motifs")),
    }
    creative_selection = _json_object(payload.get("creative_selections"), "creative_selections")
    world_power_selection = _json_object(payload.get("world_power_selections"), "world_power_selections")
    context = register_project(
        project_id,
        display_name,
        title=title,
        genre=_text(payload.get("genre"), "genre") or "未定义类型",
        theme=_text(payload.get("theme"), "theme"),
        style_profile=style_profile,
    )
    brief = {
        "schema_version": "new-novel-creation-brief-v1",
        "project_id": context.project_id,
        "created_at": _now(),
        "status": "candidate",
        "canon_status": "not_canon",
        "creation_stage": "new_book_setup",
        "overview": {
            "title": title,
            "display_name": display_name,
            "genre": _text(payload.get("genre"), "genre") or "未定义类型",
            "theme": _text(payload.get("theme"), "theme"),
            "target_audience": _text(payload.get("target_audience"), "target_audience"),
            "one_sentence_premise": _text(payload.get("premise"), "premise"),
        },
        "story_seed": {
            "protagonist_name": _text(payload.get("protagonist_name"), "protagonist_name"),
            "protagonist_goal": _text(payload.get("protagonist_goal"), "protagonist_goal"),
            "world_setting": _text(payload.get("world_setting"), "world_setting"),
            "central_conflict": _text(payload.get("central_conflict"), "central_conflict"),
        },
        "construction_targets": {
            "planned_volumes": _number(payload.get("planned_volumes"), "planned_volumes", default=10, minimum=1, maximum=100),
            "chapters_per_volume": _number(payload.get("chapters_per_volume"), "chapters_per_volume", default=20, minimum=1, maximum=200),
            "target_words_per_chapter": _number(payload.get("target_words_per_chapter"), "target_words_per_chapter", default=2500, minimum=300, maximum=20000),
            "pov": style_profile["voice"],
            "tone": style_profile["sentence_texture"],
            "pacing": style_profile["pacing"],
            "dialogue_ratio": style_profile["dialogue_ratio"],
            "taboos": style_profile["taboos"],
            "motifs": style_profile["signature_motifs"],
        },
        "creative_selection": {
            "status": "selected_candidate" if creative_selection.get("choices") else "not_selected",
            "source": "local-explainable-recommendation-v1" if creative_selection.get("choices") else None,
            "choices": creative_selection.get("choices", []) if isinstance(creative_selection.get("choices", []), list) else [],
            "selected_at": _now() if creative_selection.get("choices") else None,
        },
        "world_building": {
            "status": "candidate",
            "canon_status": "not_canon",
            "era_context": _text(payload.get("era_context"), "era_context"),
            "world_rules": _text(payload.get("world_rules"), "world_rules"),
            "factions": _list(payload.get("factions")),
            "power_system": {
                "source": _text(payload.get("power_source"), "power_source"),
                "levels": _text(payload.get("power_levels"), "power_levels"),
                "cost": _text(payload.get("power_cost"), "power_cost"),
                "limitations": _text(payload.get("power_limit"), "power_limit"),
            },
            "selected_candidates": {
                "source": "local-explainable-world-power-recommendation-v1" if world_power_selection.get("choices") else None,
                "choices": world_power_selection.get("choices", []) if isinstance(world_power_selection.get("choices", []), list) else [],
                "selected_at": _now() if world_power_selection.get("choices") else None,
            },
        },
        "review_boundary": "This creation brief is a reversible candidate. Human review is required before it can influence canon, planning manifests, prose, or publication.",
    }
    brief_path = context.pages_dir / f"{context.project_id}__creation-brief.json"
    _write_json(brief_path, brief)
    world_candidate_path = context.dict_dir / f"{context.project_id}__world-setup-candidate.json"
    _write_json(world_candidate_path, {
        "schema_version": "new-novel-world-setup-candidate-v1",
        "project_id": context.project_id,
        "created_at": _now(),
        "status": "candidate",
        "canon_status": "not_canon",
        "world_building": brief["world_building"],
        "review_boundary": brief["review_boundary"],
    })
    result = project_summary(context.describe())
    result["creation_brief_path"] = str(brief_path)
    result["world_candidate_path"] = str(world_candidate_path)
    result["creation_brief"] = brief
    return result


class NewNovelStudioHandler(BaseHTTPRequestHandler):
    server_version = "NewNovelStudio/1.0"

    def log_message(self, format: str, *args: object) -> None:
        print(f"[new-novel-studio] {self.address_string()} - {format % args}")

    def _send_json(self, payload: object, status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        raw_length = self.headers.get("Content-Length", "0")
        try:
            length = int(raw_length)
        except ValueError as exc:
            raise ValueError("invalid Content-Length") from exc
        if length <= 0 or length > 64 * 1024:
            raise ValueError("request body must be between 1 and 65536 bytes")
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("request body must be valid UTF-8 JSON") from exc
        if not isinstance(payload, dict):
            raise ValueError("request body must be a JSON object")
        return payload

    def _serve_static(self, path: str) -> None:
        relative = "index.html" if path in {"", "/"} else unquote(path).lstrip("/")
        target = (WEB_DIR / relative).resolve()
        if WEB_DIR not in target.parents and target != WEB_DIR:
            self._send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)
            return
        if not target.is_file():
            self._send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)
            return
        body = target.read_bytes()
        content_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if content_type.startswith("text/") or target.suffix in {".js", ".css"}:
            content_type += "; charset=utf-8"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/api/health":
            self._send_json({"status": "ok", "service": "new-novel-studio", "legacy_dashboard_port": 8765})
            return
        if path == "/api/projects":
            self._send_json({"projects": list_project_summaries()})
            return
        if path.startswith("/api/projects/"):
            project_id = unquote(path.removeprefix("/api/projects/")).strip()
            try:
                self._send_json(project_details(project_id))
            except (KeyError, ValueError) as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.NOT_FOUND)
            return
        self._serve_static(path)

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        try:
            payload = self._read_json()
        except ValueError as exc:
            self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return
        if path == "/api/creative-recommendations":
            try:
                self._send_json(creative_recommendations(payload))
            except ValueError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return
        if path == "/api/world-power-recommendations":
            try:
                self._send_json(world_power_recommendations(payload))
            except ValueError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return
        if path != "/api/projects":
            self._send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)
            return
        try:
            project = create_project(payload)
        except (ValueError, FileExistsError) as exc:
            self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return
        self._send_json({"project": project}, HTTPStatus.CREATED)


def create_server(host: str = "127.0.0.1", port: int = 8766) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), NewNovelStudioHandler)


def main() -> int:
    parser = argparse.ArgumentParser(description="Standalone project-v2 new novel construction studio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8766, type=int)
    args = parser.parse_args()
    server = create_server(args.host, args.port)
    print(f"New Novel Studio running at http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
