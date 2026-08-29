#!/usr/bin/env python3
"""从现有最新完整章开始，按第二篇粗纲连续写作若干章节。

特点：
* 使用 ch101-200 粗纲和上一章实际正文尾部，不使用旧小说批量模板；
* 每章独立保存，失败不会覆盖已有文件；
* 低于 2000 个中文字符时，只从当前结尾续写有效剧情，最多三轮；
* 生成结果交给 quality_gate_v2.py 做独立质量复核。
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import argparse
from pathlib import Path

# Keep long-running generation logs readable on Windows GBK consoles.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from chapter_length_policy import (
    MAX_RECOVERY_ROUNDS,
    MIN_CHINESE_CHARS,
    count_cn_chars,
)
from chapter_quality_guard import (
    build_admission_contract,
    build_remediation_plan,
    format_admission_contract,
    repair_body as guard_repair_body,
)
from story_variation_engine import build_variation_contract, format_variation_contract
from world_model_adapter import build_plan_context
from manifest_contract import is_compatible_manifest
from compile_story_plan import (
    LEDGER_FILE,
    MANIFEST_FILE,
    compile_plan,
)
import compile_story_plan
from project_context import resolve_context
from project_naming import chapter_filename


CONTEXT = resolve_context()
ROOT = CONTEXT.project_root
CONFIGURED_PLAN_FILE = os.environ.get("STORY_PLAN_FILE", "").strip()
CHAPTERS_DIR = CONTEXT.chapters_dir
PLAN_FILE = ROOT / "docs" / "arcs" / "arc-1" / "part2-ch101-200-plan.md"
SOUL_FILE = CONTEXT.soul_file
CONSTITUTION_FILE = CONTEXT.constitution_file
ARCH_FILE = CONTEXT.arc_file
BASE_URL = os.environ.get("AGNES_BASE_URL", "https://apihub.agnes-ai.com/v1").rstrip("/")
MODEL = os.environ.get("AGNES_MODEL", "agnes-2.0-flash")
SOFT_MAX_CHINESE_CHARS = 3000
HARD_MAX_CHINESE_CHARS = 3000
PLAN_BLOCK_SIZE = 100
REQUEST_TIMEOUT = int(os.environ.get("AGNES_REQUEST_TIMEOUT", "180"))
MAX_API_ATTEMPTS = int(os.environ.get("AGNES_MAX_API_ATTEMPTS", "4"))


def configure_context(project_id=None, project_root=None) -> None:
    global CONTEXT, ROOT, CONFIGURED_PLAN_FILE, CHAPTERS_DIR, PLAN_FILE
    global SOUL_FILE, CONSTITUTION_FILE, ARCH_FILE, LEDGER_FILE, MANIFEST_FILE
    CONTEXT = resolve_context(project_id, project_root=project_root)
    os.environ["NOVEL_PROJECT_ID"] = CONTEXT.project_id
    os.environ["NOVEL_PROJECT_ROOT"] = str(CONTEXT.project_root)
    ROOT = CONTEXT.project_root
    CONFIGURED_PLAN_FILE = os.environ.get("STORY_PLAN_FILE", "").strip()
    CHAPTERS_DIR = CONTEXT.chapters_dir
    PLAN_FILE = ROOT / "docs" / "arcs" / "arc-1" / "part2-ch101-200-plan.md"
    SOUL_FILE = CONTEXT.soul_file
    CONSTITUTION_FILE = CONTEXT.constitution_file
    ARCH_FILE = CONTEXT.arc_file
    compile_story_plan.configure_context(project_id, project_root)
    try:
        import world_model_adapter
        world_model_adapter.configure_context(project_id, project_root)
    except ImportError:
        pass
    LEDGER_FILE = compile_story_plan.LEDGER_FILE
    MANIFEST_FILE = compile_story_plan.MANIFEST_FILE


def load_env_file(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and value:
            os.environ.setdefault(key, value)


load_env_file(Path.home() / ".hermes" / ".env")
API_KEY = os.environ.get("AGNES_API_KEY", "")


def count_body(text: str) -> int:
    match = re.search(r"(?ms)^\[Body\]\s*(.*)$", text or "")
    return count_cn_chars(match.group(1) if match else "")


def read_body(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    match = re.search(r"(?ms)^\[Body\]\s*(.*)$", text)
    return match.group(1).strip() if match else ""


def latest_complete_chapter() -> tuple[int, str]:
    candidates = []
    for path in list(CHAPTERS_DIR.glob("ch*.nwd")) + list(CHAPTERS_DIR.glob("chapter-*.nwd")):
        match = re.fullmatch(r"(?:ch(\d+)|chapter-(\d{4}))([ab])?\.nwd", path.name)
        if not match:
            continue
        body = read_body(path)
        if count_cn_chars(body) >= MIN_CHINESE_CHARS:
            episode_order = {"": 0, "a": 1, "b": 2}.get(match.group(3) or "", 0)
            candidates.append((int(match.group(1) or match.group(2)), episode_order, body))
    if not candidates:
        raise RuntimeError("未找到达到 2000 个中文字符的现有完整章。")
    latest = max(candidates, key=lambda item: (item[0], item[1]))
    return latest[0], latest[2]


def _write_plan_artifacts(manifest: dict) -> None:
    MANIFEST_FILE.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_FILE.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    LEDGER_FILE.parent.mkdir(parents=True, exist_ok=True)
    LEDGER_FILE.write_text(
        json.dumps({
            "schema_version": "v1.0.0",
            "scope": manifest["scope"],
            "generated_at": manifest["generated_at"],
            "source_hash": manifest["source_hash"],
            "threads": manifest["foreshadowing_ledger"],
            "validation": manifest["validation"],
        }, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def ensure_planning_manifest(chapter_start: int, chapter_end: int) -> dict:
    """写作前锁定完整规划块，并拒绝使用过期或不完整的粗纲。"""
    block_start = ((chapter_start - 1) // PLAN_BLOCK_SIZE) * PLAN_BLOCK_SIZE + 1
    block_end = ((chapter_end - 1) // PLAN_BLOCK_SIZE + 1) * PLAN_BLOCK_SIZE
    existing = None
    if MANIFEST_FILE.exists():
        try:
            existing = json.loads(MANIFEST_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            existing = None
    if existing and CONFIGURED_PLAN_FILE:
        configured = Path(CONFIGURED_PLAN_FILE)
        if not configured.is_absolute():
            configured = ROOT / configured
        configured_source = str(configured.resolve().relative_to(ROOT)).replace("\\", "/")
        existing_sources = {
            str(item).replace("\\", "/")
            for item in existing.get("sources", [])
        }
        if configured_source not in existing_sources:
            existing = None
    if existing and not is_compatible_manifest(existing):
        print("检测到旧范式 manifest，将按 entity_state_graph v2.0.0 重新编译", flush=True)
        existing = None

    if existing:
        scope = existing.get("scope", {})
        covers_range = (
            int(scope.get("start", 0)) <= chapter_start
            and int(scope.get("end", 0)) >= chapter_end
        )
        if covers_range:
            block_start = int(scope["start"])
            block_end = int(scope["end"])

    manifest = compile_plan(block_start, block_end)
    if not is_compatible_manifest(manifest):
        raise RuntimeError("写作前 manifest 范式不兼容：必须是 entity_state_graph v2.0.0")
    if manifest.get("status") != "ready":
        validation = manifest.get("validation", {})
        raise RuntimeError(
            f"写作前规划门禁失败：scope={block_start}-{block_end}, "
            f"errors={validation.get('error_count', 0)}；请先修复粗纲和伏笔账本"
        )
    if (
        not existing
        or existing.get("source_hash") != manifest.get("source_hash")
        or existing.get("scope") != manifest.get("scope")
    ):
        _write_plan_artifacts(manifest)
    return manifest


def parse_plan(manifest: dict) -> dict[int, dict[str, object]]:
    rows: dict[int, dict[str, object]] = {}
    for item in manifest.get("chapters", []):
        chapter = int(item["chapter"])
        rows[chapter] = {
            "title": str(item.get("title", "")).strip(),
            "type": str(item.get("type", "")).strip(),
            "core": str(item.get("core", "")).strip(),
            "hook": str(item.get("hook", "")).strip(),
            "thread_obligations": item.get("thread_obligations", []),
            "future_reveal_boundaries": item.get("future_reveal_boundaries", []),
            "temporal_anchor": item.get("temporal_anchor", {}),
            "location_state": item.get("location_state", {}),
            "entity_refs": item.get("entity_refs", {}),
            "entity_changes": item.get("entity_changes", []),
            "relation_changes": item.get("relation_changes", []),
            "event_impacts": item.get("event_impacts", []),
            "entity_visibility": item.get("entity_visibility", []),
            "invariant_texture": item.get("invariant_texture", []),
            "texture_obligations": item.get("texture_obligations", []),
            "entity_contract_source": item.get("entity_contract_source", {}),
            "continuity_snapshot": item.get("continuity_snapshot", {}),
            "state_registry_write": item.get("state_registry_write", {}),
            "state_delta": item.get("state_delta", "legacy_inferred"),
            "variation_contract": item.get("variation_contract", {}),
        }
    return rows


def load_story_context() -> str:
    soul = SOUL_FILE.read_text(encoding="utf-8") if SOUL_FILE.exists() else ""
    constitution = {}
    if CONSTITUTION_FILE.exists():
        constitution = json.loads(CONSTITUTION_FILE.read_text(encoding="utf-8"))
    outline = {}
    if ARCH_FILE.exists():
        outline = json.loads(ARCH_FILE.read_text(encoding="utf-8"))
    texture = outline.get("_meta", {}).get("human_texture_contract", {})
    return "\n".join([
        "【作品设定与文风】",
        soul[:9000],
        "【总体叙事方向】",
        str(constitution.get("overall_tone", ""))[:5000],
        "【人类质感合同】",
        json.dumps(texture, ensure_ascii=False, indent=2),
    ])


def api_call(messages: list[dict[str, str]], max_tokens: int = 6000, temperature: float = 0.82) -> str:
    if not API_KEY:
        raise RuntimeError("AGNES_API_KEY 未配置。")
    payload = json.dumps({
        "model": MODEL,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        f"{BASE_URL}/chat/completions",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {API_KEY}",
        },
    )
    for attempt in range(MAX_API_ATTEMPTS):
        try:
            with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
                data = json.loads(response.read().decode("utf-8"))
            return str(data["choices"][0]["message"]["content"])
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, KeyError, IndexError) as exc:
            if attempt == MAX_API_ATTEMPTS - 1:
                raise RuntimeError(f"模型调用失败：{exc}") from exc
            time.sleep(2 ** attempt)
    raise RuntimeError("模型调用失败。")


def clean_model_body(output: str) -> str:
    text = output.strip().replace("```text", "").replace("```", "").strip()
    if "[Body]" in text:
        text = text.split("[Body]", 1)[1]
    text = re.split(r"\n\[(?:Title|ChapterMeta|StoryBoard|Scenes)\]", text, maxsplit=1)[0]
    text = re.sub(r"^第\s*\d+\s*章[^\n]*\n+", "", text).strip()
    return text


def build_prompt(chapter: int, plan: dict[str, object], previous_body: str, context: str, recent_titles: list[str]) -> list[dict[str, str]]:
    thread_obligations = json.dumps(plan.get("thread_obligations", []), ensure_ascii=False)
    future_boundaries = json.dumps(plan.get("future_reveal_boundaries", []), ensure_ascii=False)
    recent = "、".join(recent_titles[-4:]) or "无"
    admission_contract = format_admission_contract(build_admission_contract(plan, target_risk=25))
    variation_contract = format_variation_contract(
        plan.get("variation_contract")
        or build_variation_contract(chapter, plan)
    )
    entity_context = build_plan_context(chapter, plan)
    entity_context_text = json.dumps(entity_context, ensure_ascii=False, indent=2)
    profile = CONTEXT.profile
    identity = json.dumps({
        "project_id": CONTEXT.project_id,
        "title": CONTEXT.title,
        "genre": CONTEXT.genre,
        "theme": profile.get("theme", ""),
        "style_profile": CONTEXT.style_profile,
    }, ensure_ascii=False, indent=2)
    system = f"""你是当前项目的正式网络小说作者，不是提纲生成器。
当前项目身份（只能使用这一部作品）：
{identity}
不得读取、引用或混入其他 project_id 的人物、世界观、记忆、章节、报告或导出物。
不可改变的 canon_lock 只来自本项目规划和世界模型；style_profile 只控制表达、句法、节奏、对白比例、意象与禁用项。
只输出可直接发表的中文章节正文，不输出标题、元数据、解释、写作分析或自检结果。

{context}

{admission_contract}

{variation_contract}

硬性要求：
1. 本章必须完成粗纲核心内容，同时让局面、信息、关系、风险或选择至少发生一项实质变化。
2. 正文目标 2400-3000 个中文字符，绝不能明显低于 2000；不足时继续写新的有效场景，不得草率收尾。
3. 不得平铺直叙播报计划。必须通过正在发生的动作、对话、阻力、误判和选择推进。
4. 季爽必须保持冷静、谨慎、借刀、冷幽默和不圣母；可以先误判或犹豫，但必须付出信息/风险/关系代价。
5. 每章至少出现一处人物习惯、偏见、尴尬、嘴硬、答非所问或不合时宜的冷幽默；允许可控不工整，禁止故意错别字和随机跑题。
6. 流行梗只能被转译成角色化表达或烬城黑话，少量使用，不得用梗替代冲突，也不得出现热搜话题标签。
7. 章末必须兑现本章钩子，留下具体的新压力或问题；不要直接写下一章完整事件。
8. 本章实体论准入：至少让一个 entity_changes 的实体发生可验证变化。必须依据 state_before/state_after 写出动作、对话、物件、关系或信息边界的变化，不得只写“主角成长了”。
9. 只能改变 entity_changes 和 relation_changes 允许的实体/关系；entity_visibility 中 hidden_from 的信息不得提前揭示，future_reveal_boundaries 之后的答案不得在本章说透。
10. 本章必须让至少一个 invariant_texture 锚点显形。用微动作、措辞、感官细节、关系仪式或选择体现，不得直接写“他很谨慎/她很冷静”作为替代；允许表达路径变化，但不得无因打破 forbidden_break。
11. 若本章有多个角色纹理任务，主角和至少一名配角都要保留各自的行为签名，不能把配角压扁成传递信息的工具人。
12. continuity_snapshot 是本章真实前值；不得把上一章已经发生的改变重新写成“从未发生”，章末必须留下可供下一章承接的 state_registry_write。

上一章实际正文结尾如下，必须直接承接其时间、地点、人物状态和未兑现动作：
{previous_body[-2200:]}

本章实体状态上下文（来自 World Model 的稳定 ID 投影）：
{entity_context_text}
"""
    user = f"""请写第{chapter}章《{plan['title']}》。
章节类型：{plan['type']}
本章核心：{plan['core']}
章末钩子：{plan['hook']}
前面最近的章节标题：{recent}

从上一章结尾自然开始，写出完整章节正文。"""
    system += f"\n\n本章伏笔触碰要求：{thread_obligations}\n未来揭示边界：{future_boundaries}\n\n本章正文验收：核心事件必须转化为具体行动或现场证据；必须出现一次人物选择、一次可见因果结果和一个具体章末压力；不得只复述粗纲、不得用空泛总结代替推进。"
    user += f"\n\n本章伏笔触碰要求：{thread_obligations}\n未来揭示边界：{future_boundaries}"
    user += f"\n\n本章实体变化必须落地：{json.dumps(plan.get('entity_changes', []), ensure_ascii=False)}\n本章关系变化：{json.dumps(plan.get('relation_changes', []), ensure_ascii=False)}"
    user += f"\n\n本章稳定人物纹理：{json.dumps(plan.get('invariant_texture', []), ensure_ascii=False)}\n本章纹理执行任务：{json.dumps(plan.get('texture_obligations', []), ensure_ascii=False)}"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def recover_short_body(chapter: int, plan: dict[str, str], body: str, context: str) -> str:
    for round_no in range(1, MAX_RECOVERY_ROUNDS + 1):
        count = count_cn_chars(body)
        if count >= MIN_CHINESE_CHARS:
            break
        missing = max(MIN_CHINESE_CHARS - count, 300)
        output = api_call([
            {"role": "system", "content": "你是章节续写编辑，只能从现有结尾继续补写有效剧情，不重启、不复述、不写总结。"},
            {"role": "user", "content": f"""第{chapter}章目前只有 {count} 个中文字符，还缺至少 {missing} 个。
本章核心：{plan['core']}
章末目标：{plan['hook']}
{context[:4500]}

请从下面正文结尾继续写，补充具体动作、对话、阻力、选择和结果，保留人物的误判/嘴硬/冷幽默等人类质感。只输出续写正文：
{body[-2000:]}"""},
        ], max_tokens=2800, temperature=0.68)
        addition = clean_model_body(output)
        if not addition or count_cn_chars(addition) == 0:
            break
        body = f"{body.rstrip()}\n\n{addition}".strip()
        print(f"    长度恢复第{round_no}轮：{count_cn_chars(body)} 中文字符", flush=True)
    return body


def regenerate_if_unusable(chapter: int, plan: dict[str, str], body: str, previous_body: str, context: str, recent_titles: list[str]) -> str:
    """模型偶发只返回标题、拒答或几十字时，重做整章而不是反复续写残片。"""
    if count_cn_chars(body) >= MIN_CHINESE_CHARS:
        return body
    best_body = body
    best_count = count_cn_chars(body)
    for attempt in range(1, 5):
        print(f"    初稿过短，整章重试第{attempt}轮", flush=True)
        retry_plan = dict(plan)
        retry_plan["core"] += "；必须写成完整正文，不能只给摘要或提纲。"
        output = api_call(build_prompt(chapter, retry_plan, previous_body, context, recent_titles))
        candidate = clean_model_body(output)
        candidate_count = count_cn_chars(candidate)
        if candidate_count > best_count:
            best_body = candidate
            best_count = candidate_count
        if candidate_count >= MIN_CHINESE_CHARS:
            return candidate
    return best_body


def emergency_generate_body(chapter: int, plan: dict[str, str], context: str) -> str:
    """普通提示连续返回短稿时，用最小上下文重新请求完整正文。"""
    messages = [
        {
            "role": "system",
            "content": "你是中文网络小说作者。只输出一章完整正文，目标 2200-3200 个中文字符。禁止输出标题、提纲、摘要、解释、JSON 或拒答；必须写具体行动、对话、人物选择、因果结果和章末压力。",
        },
        {
            "role": "user",
            "content": f"""请直接完成第{chapter}章《{plan['title']}》。
本章核心：{plan['core']}
章末压力：{plan['hook']}
前文承接：{context[-1800:]}

现在只输出可直接发布的中文正文，不要任何说明。""",
        },
    ]
    best = ""
    for attempt in range(1, 3):
        output = api_call(messages, max_tokens=7000, temperature=0.9)
        candidate = clean_model_body(output)
        if count_cn_chars(candidate) > count_cn_chars(best):
            best = candidate
        if count_cn_chars(candidate) >= MIN_CHINESE_CHARS:
            print(f"    紧急整章生成第{attempt}轮：{count_cn_chars(candidate)} 中文字符", flush=True)
            return candidate
        print(f"    紧急整章生成第{attempt}轮仍过短：{count_cn_chars(candidate)} 中文字符", flush=True)
    return best


def compress_overlong_body(chapter: int, plan: dict[str, str], body: str, context: str) -> str:
    """将明显超长章压回可读区间，保留核心事件、人物选择和章末钩子。"""
    if count_cn_chars(body) <= SOFT_MAX_CHINESE_CHARS:
        return body
    candidate_body = body
    for attempt in range(1, 3):
        output = api_call([
            {"role": "system", "content": "你是中文网络小说责任编辑，负责压缩过长初稿，不能删掉关键因果。"},
            {"role": "user", "content": f"""第{chapter}章《{plan['title']}》初稿有 {count_cn_chars(candidate_body)} 个中文字符，明显过长。
请压缩到 2600-3800 个中文字符，只输出完整正文，不输出分析或说明。
必须保留：本章核心 {plan['core']}；章末钩子 {plan['hook']}；季爽的关键选择、信息发现和人物人味。
可以删除重复环境描写、重复解释和无效回合，但不能把剧情改成摘要，不能抹平对话和冲突。

作品上下文：
{context[:3500]}

原正文：
{candidate_body}"""},
        ], max_tokens=5000, temperature=0.35)
        candidate = clean_model_body(output)
        candidate_count = count_cn_chars(candidate)
        if MIN_CHINESE_CHARS <= candidate_count <= HARD_MAX_CHINESE_CHARS:
            return candidate
        if candidate_count >= MIN_CHINESE_CHARS and candidate_count < count_cn_chars(candidate_body):
            candidate_body = candidate
        print(f"    第{attempt}轮压缩结果：{candidate_count} 中文字符", flush=True)
    print(f"    过长压缩未得到合格结果，保留当前较短稿：{count_cn_chars(candidate_body)} 中文字符", flush=True)
    return candidate_body


def regenerate_overlong_body(chapter: int, plan: dict[str, str], body: str, context: str) -> str:
    """压缩接口返回空结果时，改用一次完整重写，避免重复发送同一失败请求。"""
    if count_cn_chars(body) <= HARD_MAX_CHINESE_CHARS:
        return body
    for attempt in range(1, 3):
        output = api_call([
            {"role": "system", "content": "你是中文网络小说责任编辑。请把过长初稿重写为2400-3800字的完整正文，只输出正文，不要摘要，不要解释，不要删掉本章的因果、选择和章末钩子。"},
            {"role": "user", "content": f"""第{chapter}章《{plan['title']}》当前有 {count_cn_chars(body)} 个中文字，超过硬上限。
本章核心：{plan['core']}
本章钩子：{plan['hook']}
作品上下文：{context[:2800]}

请保留人物选择、具体行动、信息变化和结果压力，删除重复描写、重复解释和空泛总结，重写下面正文：
{body}"""},
        ], max_tokens=4800, temperature=0.28)
        candidate = clean_model_body(output)
        candidate_count = count_cn_chars(candidate)
        print(f"    超长整章重写第{attempt}轮：{candidate_count} 中文字符", flush=True)
        if MIN_CHINESE_CHARS <= candidate_count <= SOFT_MAX_CHINESE_CHARS:
            return candidate
    return body


def split_overlong_body(chapter: int, plan: dict[str, str], body: str, context: str) -> tuple[str, str] | None:
    """将确有两个因果阶段的超长章拆成上/下集，保持逻辑章号不变。"""
    if count_cn_chars(body) <= HARD_MAX_CHINESE_CHARS:
        return None
    messages = [
        {"role": "system", "content": "你是中文网络小说分集编辑。只有当正文包含两个独立但连续的因果阶段时才拆分；必须保留主题完整度。只输出 JSON：{\"upper\":\"上集正文\",\"lower\":\"下集正文\"}。上集结尾必须留下具体未决压力、反转或行动倒计时，让读者想追下集；下集开头必须立即承接该压力，不能重复上集。每集目标 2200-3800 个中文字符。"},
        {"role": "user", "content": f"""第{chapter}章《{plan['title']}》当前 {count_cn_chars(body)} 个中文字符。
核心主题：{plan['core']}
原章钩子：{plan['hook']}
上下文：{context[:2500]}

请判断并拆分下面正文。上集完成前半阶段但不能假收束；下集完成后半阶段并兑现本章主题。保留人物选择、证据变化、代价和章末压力，删除重复解释。
原正文：
{body}"""},
    ]
    for attempt in range(1, 3):
        output = api_call(messages, max_tokens=9000, temperature=0.3)
        raw = output.strip().replace("```json", "").replace("```", "").strip()
        # 模型偶尔会在 JSON 前后附加说明，截取最外层对象后再解析。
        start = raw.find("{")
        end = raw.rfind("}")
        if start >= 0 and end > start:
            raw = raw[start:end + 1]
        try:
            data = json.loads(raw)
            upper = clean_model_body(str(data.get("upper", "")))
            lower = clean_model_body(str(data.get("lower", "")))
        except (json.JSONDecodeError, AttributeError, TypeError):
            print(f"    超长章拆分第{attempt}轮返回无法解析的 JSON", flush=True)
            continue
        upper_count = count_cn_chars(upper)
        lower_count = count_cn_chars(lower)
        if MIN_CHINESE_CHARS <= upper_count <= SOFT_MAX_CHINESE_CHARS and MIN_CHINESE_CHARS <= lower_count <= SOFT_MAX_CHINESE_CHARS:
            return upper, lower
        print(f"    超长章拆分第{attempt}轮长度不合规：{upper_count}/{lower_count}", flush=True)

    # 模型拆分失败时保留全部正文，按最近的自然段边界降级拆分，避免
    # 一个局部质量问题阻断后续章节；上下集仍各自执行长度验收。
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", body.strip()) if part.strip()]
    if len(paragraphs) < 2:
        paragraphs = [part.strip() for part in re.split(r"(?<=[。！？])", body.strip()) if part.strip()]
    best: tuple[str, str] | None = None
    best_distance = float("inf")
    upper_parts: list[str] = []
    total_count = count_cn_chars(body)
    for index in range(1, len(paragraphs)):
        upper_parts.append(paragraphs[index - 1])
        upper = "\n\n".join(upper_parts).strip()
        lower = "\n\n".join(paragraphs[index:]).strip()
        upper_count = count_cn_chars(upper)
        lower_count = count_cn_chars(lower)
        if MIN_CHINESE_CHARS <= upper_count <= HARD_MAX_CHINESE_CHARS and MIN_CHINESE_CHARS <= lower_count <= HARD_MAX_CHINESE_CHARS:
            distance = abs(upper_count - total_count / 2)
            if distance < best_distance:
                best = (upper, lower)
                best_distance = distance
    if best:
        print("    模型拆分失败，已按自然段边界降级拆分", flush=True)
        return best
    return None


def write_nwd(chapter: int, plan: dict[str, str], body: str, suffix: str = "", episode_label: str = "") -> Path:
    path = CONTEXT.chapter_file(chapter, suffix)
    if path.exists():
        raise FileExistsError(f"拒绝覆盖已有文件：{path}")
    content = f"""[Title]
第{chapter}章{f'（{episode_label}）' if episode_label else ''} {plan['title']}

[ChapterMeta]
project_id:{CONTEXT.project_id}
chapter_number:{chapter}
episode:{episode_label or 'full'}
volume:1
word_count_target:2400-3000
tension_target:6-8
status:draft

[StoryBoard]
plot_type:{plan['type']}
description:{plan['core']} 章末钩子：{plan['hook']}

[Notes]
本卷：无名之辈。本篇：章节粗纲。写作来源：story-plan-manifest.json。

[Body]
{body.strip()}
"""
    path.write_text(content, encoding="utf-8")
    return path


def repair_existing(start: int, end: int, plans: dict[int, dict[str, str]], context: str) -> None:
    for chapter in range(start, end + 1):
        path = CONTEXT.chapter_file(chapter)
        if not path.exists() and CONTEXT.canonical_naming:
            path = CHAPTERS_DIR / chapter_filename(chapter, legacy=True)
        if not path.exists() or chapter not in plans:
            continue
        body = read_body(path)
        before = count_cn_chars(body)
        if before <= SOFT_MAX_CHINESE_CHARS:
            continue
        body = compress_overlong_body(chapter, plans[chapter], body, context)
        after = count_cn_chars(body)
        if after != before:
            text = path.read_text(encoding="utf-8")
            text = re.sub(r"(?ms)^(\[Body\]\s*).*$", lambda match: f"{match.group(1)}{body.strip()}\n", text)
            path.write_text(text, encoding="utf-8")
            print(f"已修复 {path.name}：{before} -> {after} 中文字符", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("count", nargs="?", type=int, default=20)
    parser.add_argument("--start", type=int, default=None)
    parser.add_argument("--end", type=int, default=None, help="生成到指定逻辑章号（含），便于断点续写")
    parser.add_argument("--repair-existing", action="store_true")
    parser.add_argument("--repair-start", type=int, default=109)
    parser.add_argument("--repair-end", type=int, default=128)
    parser.add_argument("--project-id")
    parser.add_argument("--project-root", type=Path)
    args = parser.parse_args()
    configure_context(args.project_id, args.project_root)
    count = args.count
    explicit_start = args.start
    latest_number, previous_body = latest_complete_chapter()
    start = explicit_start or latest_number + 1
    if args.end is not None:
        if args.end < start:
            raise ValueError(f"结束章号 {args.end} 小于起始章号 {start}")
        count = args.end - start + 1
    planning_start = args.repair_start if args.repair_existing else start
    planning_end = args.repair_end if args.repair_existing else start + count - 1
    planning_manifest = ensure_planning_manifest(planning_start, planning_end)
    plans = parse_plan(planning_manifest)
    context = load_story_context()
    if args.repair_existing:
        repair_existing(args.repair_start, args.repair_end, plans, context)
        return 0
    start = explicit_start or latest_number + 1
    print(f"最新完整章：ch{latest_number:03d}（{count_cn_chars(previous_body)} 中文字符）", flush=True)
    print(f"计划生成：ch{start:03d}-ch{start + count - 1:03d}", flush=True)

    recent_titles: list[str] = []
    for chapter in range(start, start + count):
        plan = plans.get(chapter)
        if not plan:
            raise RuntimeError(f"粗纲中没有第 {chapter} 章。")
        existing_path = CONTEXT.chapter_file(chapter)
        if existing_path.exists():
            previous_body = read_body(existing_path)
            recent_titles.append(f"第{chapter}章 {plan['title']}")
            print(
                f"    已存在 {existing_path.name}，跳过写入并作为后续承接（{count_cn_chars(previous_body)} 中文字符）",
                flush=True,
            )
            continue
        print(f"\n[{chapter:03d}/{start + count - 1:03d}] {plan['title']} — {plan['type']}", flush=True)
        output = api_call(build_prompt(chapter, plan, previous_body, context, recent_titles))
        body = clean_model_body(output)
        body = regenerate_if_unusable(chapter, plan, body, previous_body, context, recent_titles)
        body = compress_overlong_body(chapter, plan, body, context)
        body = recover_short_body(chapter, plan, body, context)
        body = compress_overlong_body(chapter, plan, body, context)
        body = regenerate_overlong_body(chapter, plan, body, context)
        # 最终验收前再给短稿两轮完整恢复机会，避免一次续写接口空响应
        # 直接中断整段批次，同时仍严格保留 2000 字最低门槛。
        for rescue_round in range(1, 3):
            if count_cn_chars(body) >= MIN_CHINESE_CHARS:
                break
            print(f"    最终短稿恢复第{rescue_round}轮", flush=True)
            emergency = emergency_generate_body(chapter, plan, context)
            if count_cn_chars(emergency) > count_cn_chars(body):
                body = emergency
            if count_cn_chars(body) >= MIN_CHINESE_CHARS:
                break
            body = regenerate_if_unusable(chapter, plan, body, previous_body, context, recent_titles)
            body = recover_short_body(chapter, plan, body, context)
        body, guard_actions, guard_assessment = guard_repair_body(
            chapter,
            body,
            plan,
            api_call,
            force_hook=True,
            force_persona=True,
            target_risk=25,
            max_rounds=2,
        )
        if guard_actions:
            print(f"    质量守卫修复：{', '.join(guard_actions)}", flush=True)
        final_count = count_cn_chars(body)
        if final_count < MIN_CHINESE_CHARS:
            remediation = build_remediation_plan(
                body,
                guard_assessment.get("anti_ai_gate") or {},
                [],
                target_risk=25,
                ai_attempts_completed=len(guard_actions),
            )
            print(f"    AI修复未达准入：{'；'.join(remediation['human_escalation_reasons']) or '继续自动修复'}", flush=True)
            raise RuntimeError(f"第 {chapter} 章生成后仍只有 {final_count} 个中文字符，停止以避免伪完成。")
        if not guard_assessment.get("has_opening_hook"):
            remediation = build_remediation_plan(
                body,
                guard_assessment.get("anti_ai_gate") or {},
                [{"category": "missing_hook", "level": "WARNING", "message": "前500字缺少具体开场钩子"}],
                target_risk=25,
                ai_attempts_completed=len(guard_actions),
            )
            print(f"    AI修复未达准入：{'；'.join(remediation['human_escalation_reasons']) or '继续自动修复'}", flush=True)
            raise RuntimeError(f"第 {chapter} 章前500字缺少具体开场钩子，停止写入以避免低质章节进入后续流程。")
        guard_gate = guard_assessment.get("anti_ai_gate") or {}
        if guard_gate.get("gate") == "BLOCKED":
            remediation = build_remediation_plan(
                body,
                guard_gate,
                [{"category": "anti_ai_review_gate", "level": "ERROR", "message": "Anti-AI Gate仍为BLOCKED"}],
                target_risk=25,
                ai_attempts_completed=len(guard_actions),
            )
            print(f"    AI修复未达准入：{'；'.join(remediation['human_escalation_reasons']) or '继续自动修复'}", flush=True)
            print("    可选人工方案：" + " / ".join(option["label"] for option in remediation["human_options"]), flush=True)
            raise RuntimeError(
                f"第 {chapter} 章 Anti-AI Gate 仍为 BLOCKED："
                f"risk={guard_gate.get('risk_score')} naturalness={guard_gate.get('naturalness_score')}"
            )
        if final_count > HARD_MAX_CHINESE_CHARS:
            split_parts = split_overlong_body(chapter, plan, body, context)
            if split_parts:
                upper_body, lower_body = split_parts
                upper_path = write_nwd(chapter, plan, upper_body, suffix="a", episode_label="上集")
                lower_path = write_nwd(chapter, plan, lower_body, suffix="b", episode_label="下集")
                print(
                    f"    超长章拆分：{upper_path.name}={count_cn_chars(upper_body)}字，"
                    f"{lower_path.name}={count_cn_chars(lower_body)}字",
                    flush=True,
                )
                previous_body = lower_body
                recent_titles.append(f"第{chapter}章上下集 {plan['title']}")
                continue
            raise RuntimeError(
                f"章节 {chapter} 超过硬上限：{final_count} > {HARD_MAX_CHINESE_CHARS}，"
                "压缩未达到门槛，停止写入以避免污染后续章节"
            )
        path = write_nwd(chapter, plan, body)
        print(f"    已保存 {path.name}：{final_count} 中文字符", flush=True)
        previous_body = body
        recent_titles.append(f"第{chapter}章 {plan['title']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
