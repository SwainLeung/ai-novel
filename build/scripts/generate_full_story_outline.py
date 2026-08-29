#!/usr/bin/env python3
"""从卷/篇骨架、已有局部粗纲和伏笔表补齐 1-2000 章粗纲。

这是“前置规划”工具，不生成正文。生成的每章都必须包含：
标题、剧情类型、核心事件、人物选择、因果结果、场景节拍和章末钩子。
标题采用“主题·阶段·动作·结果·四位章节号”扩充，章节号只是最后的硬
唯一键，前面的语义部分仍然来自本篇主冲突和当前动作，避免纯编号凑标题。
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

import compile_story_plan
from compile_story_plan import (
    ARC_FILE,
    PLAN_CANDIDATES,
    ROOT,
    THREAD_FILE,
    arc_chapter_plans,
    find_plan_file,
    parse_markdown_plan,
)
from story_variation_engine import build_variation_contract, validate_variation_distribution
from entity_outline_contract import (
    apply_state_continuity_contract,
    build_explicit_entity_contract,
)
from world_model_adapter import load_model


OUTPUT_FILE = ROOT / "build" / "pages" / "full-book-chapter-plan.json"


def configure_context(project_id=None, project_root=None):
    global ARC_FILE, PLAN_CANDIDATES, ROOT, THREAD_FILE, OUTPUT_FILE
    compile_story_plan.configure_context(project_id, project_root)
    os.environ["NOVEL_PROJECT_ID"] = compile_story_plan.CONTEXT.project_id
    os.environ["NOVEL_PROJECT_ROOT"] = str(compile_story_plan.CONTEXT.project_root)
    ARC_FILE = compile_story_plan.ARC_FILE
    PLAN_CANDIDATES = compile_story_plan.PLAN_CANDIDATES
    ROOT = compile_story_plan.ROOT
    THREAD_FILE = compile_story_plan.THREAD_FILE
    OUTPUT_FILE = compile_story_plan.FULL_PLAN_FILE


PHASES = [
    {
        "label": "余波承接",
        "type": "调查",
        "actions": ["把上一阶段留下的异常拆成两条可验证的线", "回访旧地点并核对一条被忽略的记录", "接住一个表面普通却带有旧标记的任务"],
        "obstacles": ["证据被提前清理", "知情人只肯说半句", "两份记录的时间对不上"],
        "choices": ["先保留退路，再拿小证据换大信息", "放弃眼前的快收益，追查更危险的旧记录", "故意暴露一个假线索观察谁会接手"],
        "results": ["主线从传闻变成可追踪对象", "主角获得一件会影响后续行动的实物", "旧事件和当前任务第一次发生重叠"],
        "hooks": ["有人已经知道他查到了这里", "记录末尾出现不属于当年的人名", "下一份任务主动点名了这个异常"],
    },
    {
        "label": "身份试探",
        "type": "伪装潜入",
        "actions": ["换一个低存在感身份进入目标区域", "用对方的流程反查对方的盲区", "把一件危险物品伪装成日常货物带入现场"],
        "obstacles": ["目标临时更换了验身流程", "同一身份已经被别人用过", "现场出现一个不在计划内的目击者"],
        "choices": ["保住身份，不急着拿走全部证据", "主动留下可控破绽换取更深权限", "把目击者纳入假戏而不是直接灭口"],
        "results": ["伪装获得短暂可信度，但留下可追溯痕迹", "主角看见了计划外的内部关系", "一个新身份开始反过来影响主线"],
        "hooks": ["有人用同样的口令叫出了他的旧代号", "验身记录里多出一条提前完成的签名", "目标把下一步行动改成了针对他的测试"],
    },
    {
        "label": "交易换证",
        "type": "交易",
        "actions": ["拿一项有限资源换取被封存的情报", "把两方都不愿承认的旧账摆上桌", "用一次看似亏本的交易试探幕后买家"],
        "obstacles": ["交易条件里藏着身份绑定", "对方只提供真假各半的证据", "第三方突然抬价并改变了现场规则"],
        "choices": ["接受不完整情报，但把验证成本留在自己手里", "拒绝最便宜的答案，换取可复核的证据", "让交易失败得足够像意外"],
        "results": ["得到线索，同时背上一笔必须偿还的代价", "确认某个阵营正在利用旧线索钓人", "主角的资源边界被迫公开一角"],
        "hooks": ["收据上的签名与十年前的死者一致", "对方说出了他从未对外使用的称呼", "下一次交易地点被改到了他的安全屋附近"],
    },
    {
        "label": "关系错位",
        "type": "人物冲突",
        "actions": ["让一个临时盟友替自己做出错误选择", "核对同伴口中的旧记忆", "把本该私下解决的分歧推到公开场合"],
        "obstacles": ["盟友知道的事实比主角更多", "一段记忆出现两个互相冲突的版本", "对方的善意本身带着任务目的"],
        "choices": ["不揭穿对方，先观察他会保护什么", "承认自己也可能记错，换取一次坦白", "切断关系，但保留可回头的证据"],
        "results": ["关系没有立刻破裂，却产生了不可逆的裂缝", "主角获得一个不可靠但关键的证人", "个人问题被升级成阵营问题"],
        "hooks": ["盟友临走前留下了主角自己的字迹", "同一个人被两种称呼同时追捕", "下一章必须在信任和行动速度间二选一"],
    },
    {
        "label": "反制设局",
        "type": "冲突",
        "actions": ["故意让敌人以为自己走进了陷阱", "把两支互不信任的队伍引到同一条证据线上", "利用一条旧规矩反过来锁死执行者"],
        "obstacles": ["敌人的应变比预估更快", "计划中唯一的安全出口被提前封死", "真正的幕后人没有出现在现场"],
        "choices": ["舍弃预设战果，先保住能继续追查的人和证据", "用一具马甲承担损失，保留核心目的", "把自己的真实意图再往后藏一层"],
        "results": ["敌人受损却没有暴露全部底牌", "主角赢下现场，但失去一项长期资源", "两条敌对线索被迫在同一事件上留下指纹"],
        "hooks": ["现场留下的不是敌人的标记，而是主角的旧标记", "有人提前替他完成了撤退", "敌人临死前喊出的称呼指向更早的章节"],
    },
    {
        "label": "代价升级",
        "type": "追杀/代价",
        "actions": ["带着受损资源继续完成半截任务", "在追杀中验证一个不稳定能力", "把撤退路线改成能够反向取证的路线"],
        "obstacles": ["能力的副作用比上次更重", "追兵掌握了主角不该暴露的习惯", "必须在救人和保留证据间取舍"],
        "choices": ["接受局部失败，确保主线证据不被销毁", "救下一个会拖慢行动的人", "让敌人以为自己已经支付了全部代价"],
        "results": ["身体、身份或关系出现明确损耗", "主角确认敌人正在研究他的死亡/能力机制", "退路被切断，只剩一条带风险的前进路线"],
        "hooks": ["下一次使用能力会触发更严重的后果", "追兵带走了一个主角以为已经死亡的人", "主角回到安全屋，却发现那里先被谁使用过"],
    },
    {
        "label": "交叉取证",
        "type": "线索交叉",
        "actions": ["把两条看似无关的记录放进同一张时间表", "用一个旧物验证不同阵营的版本", "追查同一编号在不同地点留下的痕迹"],
        "obstacles": ["证据之间只差一个决定性细节", "所有知情者都只记得结果不记得过程", "时间线里出现了一段被人为挖空的空白"],
        "choices": ["不急着下结论，先记录无法解释的部分", "公开一半证据逼迫对方补全另一半", "用一个假日期测试谁会先纠正它"],
        "results": ["旧线索获得新的解释，但真相仍不能提前揭开", "主角发现自己曾经参与过这条线", "一个看似无关的角色被拉进核心因果链"],
        "hooks": ["时间表上的空白正好对应一次死亡", "两份档案用的是同一套删除手法", "下一条线索要求主角回到已经离开的地方"],
    },
    {
        "label": "错误判断",
        "type": "误判/转折",
        "actions": ["根据半真证据做出一次可控误判", "相信一个看似合理的解释并测试它的边界", "把敌人的假目标当作真目标追到最后一步"],
        "obstacles": ["错误判断立刻牵连到无辜者", "主角的旧经验在新规则下失效", "幕后人故意让错误答案看起来更安全"],
        "choices": ["及时承认判断错了，并承担公开修正的代价", "继续利用错误答案反追真正操盘者", "放弃解释自己，先阻止错误扩大"],
        "results": ["主角获得一个不能再忽略的盲点", "错误判断反而暴露了敌人的控制范围", "原本的安全方案被永久标记为不可信"],
        "hooks": ["有人早就等着他犯这个错", "被他救下的人带来了更坏的消息", "下一阶段的入口正是这次误判留下的伤口"],
    },
    {
        "label": "真相逼近",
        "type": "局部揭示",
        "actions": ["用实物、口供和时间线拼出一层局部真相", "逼迫关键人物在两个版本里选一个", "回到最早的异常处重新审视旧证据"],
        "obstacles": ["真相只能解释一半事实", "揭示会暴露主角自己的过去", "关键证据必须由敌人主动打开"],
        "choices": ["只揭开足够改变行动的一层", "把真相留给一个可能背叛的人保管", "承认自己也是局的一部分"],
        "results": ["一个旧问题得到答案，同时出现更大的问题", "主角第一次改变对自身经历的解释", "敌我关系从追杀转成争夺解释权"],
        "hooks": ["证据最后写着主角自己的名字", "揭示者说出的下一句与第一章呼应", "真相不是终点，而是一个必须立刻做出的选择"],
    },
    {
        "label": "高潮布阵",
        "type": "终局布阵",
        "actions": ["把前面几条线索变成同一场行动的条件", "安排敌对阵营在同一地点同时出手", "用一个无法撤回的选择逼幕后人现身"],
        "obstacles": ["每一方都准备了备用方案", "主角必须让自己成为最显眼的诱饵", "行动一旦开始就无法保留安全退路"],
        "choices": ["接受自己无法控制全部结果", "把决定权交给最不可靠的人", "毁掉最有价值的证据以换取真正的自由"],
        "results": ["阶段性冲突完成闭环，但付出不可逆代价", "幕后人露出一层身份，真正敌人仍在后面", "旧伏笔被兑现为新的任务条件"],
        "hooks": ["高潮之后留下一个比高潮更具体的危险", "主角的胜利被另一份记录改写", "下一卷的核心对象在现场第一次被点名"],
    },
    {
        "label": "卷末余震",
        "type": "卷末钩子",
        "actions": ["清点残局并确认哪些东西没有随爆炸消失", "在新身份下回看本卷最早的一个动作", "处理胜利后立刻到来的追责和追踪"],
        "obstacles": ["真正损失直到事后才显现", "所有人都把主角的行为解释成另一件事", "新压力来自一个已经埋下很久的名字"],
        "choices": ["不回到旧生活，主动追向更大的问题", "保留一件危险遗物而不是销毁它", "拒绝一个看似安全的归宿"],
        "results": ["本卷主线完成阶段性收束", "主角的身份、关系或能力进入新状态", "下一卷的冲突被具体化而非只留下抽象悬念"],
        "hooks": ["陌生人准确叫出主角的旧代号", "一件已确认销毁的物品重新出现", "有人用第一章的语气说：又回来了"],
    },
]


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def short_phrase(text: str, fallback: str, limit: int = 8) -> str:
    chunks = re.findall(r"[\u4e00-\u9fff]{2,}", text or "")
    if chunks:
        return chunks[0][:limit]
    compact = re.sub(r"\s+", "", text or "")
    return (compact[:limit] or fallback)


def unique_title(base: str, phase: str, action: str, result: str, chapter: int) -> str:
    base = short_phrase(base, "本篇主线", 10)
    action = short_phrase(action, "行动转向", 10)
    result = short_phrase(result, "结果留下", 10)
    return f"{base}·{phase}·{action}·{result}·{chapter:04d}"


def phase_for(relative: int) -> Dict[str, Any]:
    if relative >= 95:
        return PHASES[-1]
    return PHASES[min(relative // 10, len(PHASES) - 2)]


def part_contexts() -> List[Dict[str, Any]]:
    arc = read_json(ARC_FILE)
    parts: List[Dict[str, Any]] = []
    for volume in arc.get("volumes", []):
        for part in volume.get("parts", []):
            item = dict(part)
            item["volume_number"] = volume.get("volume_number")
            item["volume_title"] = volume.get("title", "")
            parts.append(item)
    return parts


def existing_rows() -> Dict[int, Dict[str, Any]]:
    rows: Dict[int, Dict[str, Any]] = {}
    arc_rows = arc_chapter_plans(read_json(ARC_FILE))
    for chapter, row in arc_rows.items():
        rows[chapter] = dict(row)
        if not row.get("hook"):
            scenes = row.get("scenes", [])
            row["hook"] = str(scenes[-1].get("content_hint", "下一章压力出现")) if scenes else "下一章压力出现"
    # 始终从原始 Markdown 读取人工细纲；不要把上一次生成的 JSON 当作输入，
    # 否则二次运行会把“已合并来源”误当成唯一来源，掩盖人工修订。
    for plan_file in PLAN_CANDIDATES:
        if plan_file.suffix.lower() == ".md" and plan_file.exists():
            rows.update(parse_markdown_plan(plan_file))
            break
    return rows


def thread_milestones() -> Dict[int, List[Dict[str, str]]]:
    output: Dict[int, List[Dict[str, str]]] = {}
    for thread in read_json(THREAD_FILE).get("threads", []):
        points = []
        if thread.get("first_hint_chapter") is not None:
            points.append(("first_hint", int(thread["first_hint_chapter"])))
        for chapter in thread.get("development_chapters", []) or []:
            points.append(("development", int(chapter)))
        if thread.get("revelation_chapter") is not None:
            points.append(("revelation", int(thread["revelation_chapter"])))
        if thread.get("closure_chapter") is not None:
            points.append(("closure", int(thread["closure_chapter"])))
        for kind, chapter in points:
            output.setdefault(chapter, []).append({
                "thread_id": thread.get("id", ""),
                "thread_name": thread.get("name", ""),
                "milestone": kind,
                "expected_twist": thread.get("expected_twist", ""),
            })
    return output


def future_reveal_boundaries(chapter: int) -> List[Dict[str, Any]]:
    boundaries = []
    for thread in read_json(THREAD_FILE).get("threads", []):
        reveal = thread.get("revelation_chapter")
        if reveal is not None and int(reveal) > chapter:
            boundaries.append({
                "thread_id": thread.get("id", ""),
                "thread_name": thread.get("name", ""),
                "revelation_chapter": int(reveal),
            })
    return boundaries


def texture_characters_for_chapter(chapter: int, seed: int) -> List[str]:
    support_pool = ["信号", "老账本", "裁缝", "屠夫", "守墓人"]
    return ["季爽", support_pool[(chapter + seed) % len(support_pool)]]


def build_generated_chapter(chapter: int, part: Dict[str, Any], existing: Dict[str, Any],
                            milestones: Dict[int, List[Dict[str, str]]],
                            model: Dict[str, Any],
                            state_registry: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    start, end = [int(value) for value in part["chapter_range"]]
    relative = chapter - start
    phase = phase_for(relative)
    seed = chapter * 17 + int(part.get("part_number", 1)) * 31
    focus_values = part.get("key_tropes", []) or [part.get("title", "主线")]
    focus = str(focus_values[seed % len(focus_values)])
    action = phase["actions"][seed % len(phase["actions"])]
    obstacle = phase["obstacles"][(seed // 3) % len(phase["obstacles"])]
    choice = phase["choices"][(seed // 5) % len(phase["choices"])]
    result = phase["results"][(seed // 7) % len(phase["results"])]
    hook = phase["hooks"][(seed // 11) % len(phase["hooks"])]

    if existing:
        title_base = str(existing.get("title", part.get("title", "章节")))
        core = str(existing.get("core", "")).strip()
        hook = str(existing.get("hook", hook)).strip() or hook
        plot_type = str(existing.get("type", phase["type"])).strip() or phase["type"]
        if not core:
            core = f"围绕{focus}推进本篇冲突。"
    else:
        title_base = focus
        plot_type = phase["type"]
        core = (
            f"本篇主冲突围绕{focus}展开；本章处于{phase['label']}阶段，"
            f"主角{action}，却遇到{obstacle}。他选择{choice}，"
            f"因此{result}；这一步把{part.get('title', '本篇')}从局部问题推进到下一层。"
        )

    title = unique_title(title_base, phase["label"], action, result, chapter)
    causal_result = f"{result}；后续必须处理：{hook}。"
    scenes = [
        {"scene": 1, "type": "承接", "content_hint": f"从上一章的实际后果切入，落地{focus}带来的新限制。"},
        {"scene": 2, "type": "选择", "content_hint": f"主角在{obstacle}下做出选择：{choice}。"},
        {"scene": 3, "type": "结果/钩子", "content_hint": f"结果是{result}；章末留下具体压力：{hook}。"},
    ]
    row = {
        "chapter": chapter,
        "title": title,
        "type": plot_type,
        "core": core,
        "character_choice": choice,
        "causal_result": causal_result,
        "scenes": existing.get("scenes", scenes) if existing else scenes,
        "hook": hook,
        "word_target": existing.get("word_target", "2200-3000") if existing else "2200-3000",
        "tension_target": existing.get("tension_target", 6 + (relative % 4)) if existing else 6 + (relative % 4),
        "volume_number": part.get("volume_number"),
        "volume_title": part.get("volume_title", ""),
        "part_number": part.get("part_number"),
        "part_title": part.get("title", ""),
        "chapter_in_part": relative + 1,
        "part_range": part.get("chapter_range"),
        "location": part.get("location", ""),
        "power_span": part.get("power_span", ""),
        "key_tropes": part.get("key_tropes", []),
        "climax_chapter": part.get("climax_chapter"),
        "main_conflict": part.get("main_conflict", ""),
        "required_characters": texture_characters_for_chapter(chapter, seed),
        "thread_obligations": milestones.get(chapter, []),
        "planning_flags": ["requires_causal_result", "requires_unique_title", "do_not_reveal_future_answer"],
        "variation_contract": build_variation_contract(
            chapter,
            {"title": title, "core": core, "character_choice": choice, "hook": hook},
            seed=seed,
        ),
        "source": "generated_from_volume_part_skeleton" if not existing else "merged_existing_outline",
    }
    row["future_reveal_boundaries"] = future_reveal_boundaries(chapter)
    row.update(build_explicit_entity_contract(row, model))
    apply_state_continuity_contract(row, state_registry)
    return row


def generate() -> Dict[str, Any]:
    parts = part_contexts()
    existing = existing_rows()
    milestones = thread_milestones()
    model = load_model()
    state_registry: Dict[str, Dict[str, Any]] = {}
    chapters: List[Dict[str, Any]] = []
    for part in parts:
        start, end = [int(value) for value in part["chapter_range"]]
        for chapter in range(start, end + 1):
            chapters.append(build_generated_chapter(
                chapter,
                part,
                existing.get(chapter, {}),
                milestones,
                model,
                state_registry,
            ))

    titles: Dict[str, List[int]] = {}
    core_values: Dict[str, List[int]] = {}
    for item in chapters:
        titles.setdefault(item["title"], []).append(item["chapter"])
        core_key = re.sub(r"\s+", "", item["core"])
        core_values.setdefault(core_key, []).append(item["chapter"])
    duplicate_titles = {title: numbers for title, numbers in titles.items() if len(numbers) > 1}
    duplicate_cores = {core: numbers for core, numbers in core_values.items() if len(numbers) > 1}
    variation_validation = validate_variation_distribution(chapters)
    if duplicate_titles:
        raise RuntimeError(f"生成器仍有重复标题：{list(duplicate_titles.items())[:3]}")

    return {
        "schema_version": "v1.2.0",
        "status": "ready" if len(chapters) == 2000 and not duplicate_cores else "needs_review",
        "scope": {"start": 1, "end": 2000, "chapter_count": len(chapters)},
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "strategy": {
            "block_size": 100,
            "title_rule": "主题·阶段·动作·结果·四位章节号",
            "chapter_contract": [
                "core", "character_choice", "causal_result", "scenes", "hook",
                "temporal_anchor", "entity_refs", "entity_changes",
                "relation_changes", "event_impacts", "entity_visibility",
                "invariant_texture", "texture_obligations", "continuity_snapshot",
            ],
            "generated_missing_ranges": ["11-100", "201-2000"],
            "existing_ranges_merged": ["1-10", "101-200"],
        },
        "validation": {
            "chapter_count": len(chapters),
            "duplicate_title_count": len(duplicate_titles),
            "duplicate_core_count": len(duplicate_cores),
            "duplicate_title_examples": duplicate_titles,
            "duplicate_core_examples": {key[:100]: value for key, value in list(duplicate_cores.items())[:10]},
            "variation_contract": variation_validation,
        },
        "chapters": chapters,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="补齐并验证 1-2000 章全书粗纲")
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--project-id")
    parser.add_argument("--project-root", type=Path)
    args = parser.parse_args()
    configure_context(args.project_id, args.project_root)
    if args.output is None:
        args.output = OUTPUT_FILE
    result = generate()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(
            f"full-outline {result['scope']['start']}-{result['scope']['end']}: "
            f"{result['status']} / chapters={len(result['chapters'])} / "
            f"duplicate_titles={result['validation']['duplicate_title_count']} / "
            f"duplicate_cores={result['validation']['duplicate_core_count']}"
        )
    return 0 if result["status"] == "ready" else 1


if __name__ == "__main__":
    raise SystemExit(main())
