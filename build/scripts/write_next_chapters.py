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

from chapter_length_policy import (
    MAX_RECOVERY_ROUNDS,
    MIN_CHINESE_CHARS,
    count_cn_chars,
)
from compile_story_plan import (
    LEDGER_FILE,
    MANIFEST_FILE,
    compile_plan,
)


ROOT = Path(os.environ.get("NOVEL_PROJECT_ROOT", r"D:\AI novel")).resolve()
CHAPTERS_DIR = ROOT / "build" / "content" / "chapters"
PLAN_FILE = ROOT / "docs" / "arcs" / "arc-1" / "part2-ch101-200-plan.md"
SOUL_FILE = ROOT / "novel.SOUL.md"
CONSTITUTION_FILE = ROOT / "build" / "rules" / "constitution.json"
ARCH_FILE = ROOT / "build" / "pages" / "arc-outline.json"
BASE_URL = os.environ.get("AGNES_BASE_URL", "https://apihub.agnes-ai.com/v1").rstrip("/")
MODEL = os.environ.get("AGNES_MODEL", "agnes-2.0-flash")
SOFT_MAX_CHINESE_CHARS = 4200
HARD_MAX_CHINESE_CHARS = 5000
PLAN_BLOCK_SIZE = 100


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
    for path in CHAPTERS_DIR.glob("ch*.nwd"):
        match = re.fullmatch(r"ch(\d+)\.nwd", path.name)
        if not match:
            continue
        body = read_body(path)
        if count_cn_chars(body) >= MIN_CHINESE_CHARS:
            candidates.append((int(match.group(1)), body))
    if not candidates:
        raise RuntimeError("未找到达到 2000 个中文字符的现有完整章。")
    return max(candidates, key=lambda item: item[0])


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


def parse_plan(manifest: dict) -> dict[int, dict[str, str]]:
    rows: dict[int, dict[str, str]] = {}
    for item in manifest.get("chapters", []):
        chapter = int(item["chapter"])
        rows[chapter] = {
            "title": str(item.get("title", "")).strip(),
            "type": str(item.get("type", "")).strip(),
            "core": str(item.get("core", "")).strip(),
            "hook": str(item.get("hook", "")).strip(),
            "thread_obligations": item.get("thread_obligations", []),
            "future_reveal_boundaries": item.get("future_reveal_boundaries", []),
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


def api_call(messages: list[dict[str, str]], max_tokens: int = 10000, temperature: float = 0.82) -> str:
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
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=360) as response:
                data = json.loads(response.read().decode("utf-8"))
            return str(data["choices"][0]["message"]["content"])
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, KeyError, IndexError) as exc:
            if attempt == 2:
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


def build_prompt(chapter: int, plan: dict[str, str], previous_body: str, context: str, recent_titles: list[str]) -> list[dict[str, str]]:
    thread_obligations = json.dumps(plan.get("thread_obligations", []), ensure_ascii=False)
    future_boundaries = json.dumps(plan.get("future_reveal_boundaries", []), ensure_ascii=False)
    recent = "、".join(recent_titles[-4:]) or "无"
    system = f"""你是《长生纪》的正式网络小说作者，不是提纲生成器。
只输出可直接发表的中文章节正文，不输出标题、元数据、解释、写作分析或自检结果。

{context}

硬性要求：
1. 本章必须完成粗纲核心内容，同时让局面、信息、关系、风险或选择至少发生一项实质变化。
2. 正文目标 2400-3000 个中文字符，绝不能明显低于 2000；不足时继续写新的有效场景，不得草率收尾。
3. 不得平铺直叙播报计划。必须通过正在发生的动作、对话、阻力、误判和选择推进。
4. 季爽必须保持冷静、谨慎、借刀、冷幽默和不圣母；可以先误判或犹豫，但必须付出信息/风险/关系代价。
5. 每章至少出现一处人物习惯、偏见、尴尬、嘴硬、答非所问或不合时宜的冷幽默；允许可控不工整，禁止故意错别字和随机跑题。
6. 流行梗只能被转译成角色化表达或烬城黑话，少量使用，不得用梗替代冲突，也不得出现热搜话题标签。
7. 章末必须兑现本章钩子，留下具体的新压力或问题；不要直接写下一章完整事件。

上一章实际正文结尾如下，必须直接承接其时间、地点、人物状态和未兑现动作：
{previous_body[-2200:]}
"""
    user = f"""请写第{chapter}章《{plan['title']}》。
章节类型：{plan['type']}
本章核心：{plan['core']}
章末钩子：{plan['hook']}
前面最近的章节标题：{recent}

从上一章结尾自然开始，写出完整章节正文。"""
    system += f"\n\n本章伏笔触碰要求：{thread_obligations}\n未来揭示边界：{future_boundaries}"
    user += f"\n\n本章伏笔触碰要求：{thread_obligations}\n未来揭示边界：{future_boundaries}"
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
        ], max_tokens=7000, temperature=0.78)
        addition = clean_model_body(output)
        if not addition or count_cn_chars(addition) == 0:
            break
        body = f"{body.rstrip()}\n\n{addition}".strip()
        print(f"    长度恢复第{round_no}轮：{count_cn_chars(body)} 中文字符", flush=True)
    return body


def regenerate_if_unusable(chapter: int, plan: dict[str, str], body: str, previous_body: str, context: str, recent_titles: list[str]) -> str:
    """模型偶发只返回标题、拒答或几十字时，重做整章而不是反复续写残片。"""
    if count_cn_chars(body) >= 600:
        return body
    for attempt in range(1, 3):
        print(f"    初稿过短，整章重试第{attempt}轮", flush=True)
        retry_plan = dict(plan)
        retry_plan["core"] += "；必须写成完整正文，不能只给摘要或提纲。"
        output = api_call(build_prompt(chapter, retry_plan, previous_body, context, recent_titles))
        candidate = clean_model_body(output)
        if count_cn_chars(candidate) >= 600:
            return candidate
    return body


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
        if MIN_CHINESE_CHARS <= candidate_count <= SOFT_MAX_CHINESE_CHARS:
            return candidate
        if candidate_count >= MIN_CHINESE_CHARS and candidate_count < count_cn_chars(candidate_body):
            candidate_body = candidate
        print(f"    第{attempt}轮压缩结果：{candidate_count} 中文字符", flush=True)
    print(f"    过长压缩未得到合格结果，保留当前较短稿：{count_cn_chars(candidate_body)} 中文字符", flush=True)
    return candidate_body


def write_nwd(chapter: int, plan: dict[str, str], body: str) -> Path:
    path = CHAPTERS_DIR / f"ch{chapter:03d}.nwd"
    if path.exists():
        raise FileExistsError(f"拒绝覆盖已有文件：{path}")
    content = f"""[Title]
第{chapter}章 {plan['title']}

[ChapterMeta]
chapter_number:{chapter}
volume:1
word_count_target:2400-3000
tension_target:6-8
status:draft

[StoryBoard]
plot_type:{plan['type']}
description:{plan['core']} 章末钩子：{plan['hook']}

[Notes]
本卷：无名之辈。本篇：第二篇·谁认识我。写作来源：ch101-200 粗纲。

[Body]
{body.strip()}
"""
    path.write_text(content, encoding="utf-8")
    return path


def repair_existing(start: int, end: int, plans: dict[int, dict[str, str]], context: str) -> None:
    for chapter in range(start, end + 1):
        path = CHAPTERS_DIR / f"ch{chapter:03d}.nwd"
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
    parser.add_argument("--repair-existing", action="store_true")
    parser.add_argument("--repair-start", type=int, default=109)
    parser.add_argument("--repair-end", type=int, default=128)
    args = parser.parse_args()
    count = args.count
    explicit_start = args.start
    latest_number, previous_body = latest_complete_chapter()
    start = explicit_start or latest_number + 1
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
        print(f"\n[{chapter:03d}/{start + count - 1:03d}] {plan['title']} — {plan['type']}", flush=True)
        output = api_call(build_prompt(chapter, plan, previous_body, context, recent_titles))
        body = clean_model_body(output)
        body = regenerate_if_unusable(chapter, plan, body, previous_body, context, recent_titles)
        body = compress_overlong_body(chapter, plan, body, context)
        body = recover_short_body(chapter, plan, body, context)
        body = compress_overlong_body(chapter, plan, body, context)
        final_count = count_cn_chars(body)
        if final_count < MIN_CHINESE_CHARS:
            raise RuntimeError(f"第 {chapter} 章生成后仍只有 {final_count} 个中文字符，停止以避免伪完成。")
        path = write_nwd(chapter, plan, body)
        print(f"    已保存 {path.name}：{final_count} 中文字符", flush=True)
        previous_body = body
        recent_titles.append(f"第{chapter}章 {plan['title']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
