#!/usr/bin/env python3
"""
writing_workbench.py — 写作工作台

一体化工具：选章→看规范→AI写→审稿→人审→标记

用法:
    python writing_workbench.py                  # 交互式模式
    python writing_workbench.py --chapter 1      # 直接操作第1章
    python writing_workbench.py --chapter 1 --ai  # AI写第1章草稿
    python writing_workbench.py --review 1       # 审稿第1章
    python writing_workbench.py --status 1       # 查看第1章的状态
    python writing_workbench.py --dashboard      # 全局进度看板
"""

import json, os, re, sys, textwrap, urllib.request, urllib.error
from pathlib import Path
from datetime import datetime
from chapter_length_policy import (
    MAX_RECOVERY_ROUNDS,
    MIN_CHINESE_CHARS,
    count_cn_chars,
    extract_body,
    replace_body,
    target_from_plan,
)
from chapter_quality_guard import (
    build_admission_contract,
    build_remediation_plan,
    format_admission_contract,
    repair_body as guard_repair_body,
)
from story_variation_engine import build_variation_contract, format_variation_contract
from world_model_adapter import build_plan_context
from project_context import resolve_context
sys.stdout.reconfigure(encoding='utf-8')

# ==================== 路径 ====================

CONTEXT = resolve_context()
BASE_DIR = CONTEXT.project_root / "build" if CONTEXT.layout == "legacy-root" else CONTEXT.project_root
CHAPTERS_DIR = CONTEXT.chapters_dir
ARC_OUTLINE = CONTEXT.arc_file
FRAMING = CONTEXT.framing_file
CHARACTERS = CONTEXT.characters_file
PLOT_THREADS = CONTEXT.thread_file
MEMORY_BANK = CONTEXT.memory_bank_file
SOUL_FILE = CONTEXT.soul_file
OUTPUT_STATS = CONTEXT.stats_dir


def configure_context(project_id=None, project_root=None):
    global CONTEXT, BASE_DIR, CHAPTERS_DIR, ARC_OUTLINE, FRAMING
    global CHARACTERS, PLOT_THREADS, MEMORY_BANK, SOUL_FILE, OUTPUT_STATS
    CONTEXT = resolve_context(project_id, project_root=project_root)
    os.environ["NOVEL_PROJECT_ID"] = CONTEXT.project_id
    os.environ["NOVEL_PROJECT_ROOT"] = str(CONTEXT.project_root)
    BASE_DIR = CONTEXT.project_root / "build" if CONTEXT.layout == "legacy-root" else CONTEXT.project_root
    CHAPTERS_DIR = CONTEXT.chapters_dir
    ARC_OUTLINE = CONTEXT.arc_file
    FRAMING = CONTEXT.framing_file
    CHARACTERS = CONTEXT.characters_file
    PLOT_THREADS = CONTEXT.thread_file
    MEMORY_BANK = CONTEXT.memory_bank_file
    SOUL_FILE = CONTEXT.soul_file
    OUTPUT_STATS = CONTEXT.stats_dir
    try:
        import world_model_adapter
        world_model_adapter.configure_context(project_id, project_root)
    except ImportError:
        pass

# ==================== API 配置 ====================

LLM_API_KEY = os.environ.get("AGNES_API_KEY", "")
LLM_BASE_URL = "https://apihub.agnes-ai.com/v1"
LLM_MODEL = "agnes-2.0-flash"

if not LLM_API_KEY:
    hermes_env = Path.home() / ".hermes" / ".env"
    if hermes_env.exists():
        for line in hermes_env.read_text(encoding='utf-8').split('\n'):
            if line.startswith("AGNES_API_KEY="):
                LLM_API_KEY = line.split("=", 1)[1].strip()
                break

# ==================== 数据加载 ====================

def load_json(path):
    if path.exists():
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def load_chapter_plan(chapter_num):
    """从 arc-outline.json 加载指定章节的规划"""
    outline = load_json(ARC_OUTLINE)
    for arc in outline.get('arcs', []):
        for stage in arc.get('stages', []):
            cr = stage.get('chapter_range', [0, 0])
            if cr[0] <= chapter_num <= cr[1]:
                plans = stage.get('chapter_plans', []) or stage.get('detailed_chapters', [])
                for plan in plans:
                    if plan.get('ch') == chapter_num:
                        return {
                            'arc': arc['arc_number'],
                            'arc_title': arc['title'],
                            'stage': stage['stage_number'],
                            'stage_title': stage['title'],
                            'chapter_range': cr,
                            'plan': plan,
                            'climax_chapter': stage.get('climax_chapter'),
                        }
    return None

def load_chapter_file(chapter_num):
    """加载已写的 .nwd 文件"""
    path = CHAPTERS_DIR / f"ch{chapter_num:03d}.nwd"
    if path.exists():
        text = path.read_text(encoding='utf-8')
        sections = {}
        current = None
        buf = []
        for line in text.split('\n'):
            m = re.match(r'^\[(\w+)\]$', line.strip())
            if m:
                if current:
                    sections[current] = '\n'.join(buf).strip()
                current = m.group(1)
                buf = []
            elif current:
                buf.append(line)
        if current:
            sections[current] = '\n'.join(buf).strip()
        meta = {}
        if 'ChapterMeta' in sections:
            for line in sections['ChapterMeta'].split('\n'):
                if ':' in line:
                    k, v = line.split(':', 1)
                    meta[k.strip()] = v.strip()
        return {
            'title': sections.get('Title', '').strip(),
            'meta': meta,
            'body': sections.get('Body', ''),
            'status': meta.get('status', 'none'),
        }
    return None

# ==================== 写作规范 ====================

def get_writing_specs():
    """从 novel.SOUL.md 和 framing 生成写作规范文本"""
    specs = []
    
    # 字数规范
    specs.append("【字数规范】")
    specs.append("  • 每章正文：2000-3000中文字符（正文口径）")
    specs.append("  • 目标字数：2500中文字符/章")
    specs.append("  • 最低阈值：2000字（不足自动扩展）")

    # 粗纲级人类质感合同：让章节生成继承“人类思路/可控缺陷/梗边界”，
    # 但不把规则退化成固定关键词检查。
    human_texture = load_json(ARC_OUTLINE).get('_meta', {}).get('human_texture_contract', {})
    if human_texture:
        specs.append("\n【人类质感合同】")
        if human_texture.get('viewpoint_bias'):
            specs.append(f"  • 视角偏差：{human_texture['viewpoint_bias']}")
        for item in human_texture.get('human_reasoning', []):
            specs.append(f"  • 人类思路：{item}")
        for item in human_texture.get('controlled_imperfections', []):
            specs.append(f"  • 可控不完美：{item}")
        if human_texture.get('required_human_beat'):
            specs.append(f"  • 必须出现：{human_texture['required_human_beat']}")
        if human_texture.get('meme_policy'):
            specs.append(f"  • 梗边界：{human_texture['meme_policy']}")
        for item in human_texture.get('avoid', []):
            specs.append(f"  • 禁止：{item}")
    
    # 结构规范
    specs.append("\n【结构规范】")
    specs.append("  • 必须包含三个Section：[Title], [ChapterMeta], [Body]")
    specs.append("  • ChapterMeta 必须包含 chapter_number, volume, word_count_target, tension_target, status")
    specs.append("  • 标题格式：第X章 XXX")
    specs.append("  • 章末必须留悬念/钩子")
    
    # 风格规范（从 novel.SOUL.md）
    soul = SOUL_FILE.read_text(encoding='utf-8') if SOUL_FILE.exists() else ""
    if "对话占比" in soul:
        specs.append("\n【风格规范】")
        specs.append("  • 对话占比：40-60%")
        specs.append("  • 叙述占比：20-30%")
        specs.append("  • 描写占比：10-20%")
        specs.append("  • 战斗用短句、动词密集、少形容词")
        specs.append("  • 日常用细节描写、心理活动、环境烘托")
        specs.append("  • 每章至少1个爽点（打脸/升级/收获/揭秘）")
    
    # 力量体系规范
    framing = load_json(FRAMING)
    if framing:
        ps = framing.get('power_system', {})
        specs.append(f"\n【力量体系 - {ps.get('name', '未命名')}】")
        for level in ps.get('levels', []):
            specs.append(f"  • {level['name']} ({level.get('stage_count','')}) — {level.get('description','')}")
        specs.append(f"\n  专属机制: {ps.get('unique_mechanics', '无')}")
    
    return '\n'.join(specs)

def get_chapter_specs(chapter_num, plan_info):
    """生成单章的写作规范"""
    plan = plan_info['plan']
    specs = []
    
    specs.append(f"【{plan_info['arc_title']} → {plan_info['stage_title']}】")
    specs.append(f"  章节号: ch{chapter_num:03d}")
    specs.append(f"  建议标题: {plan.get('title_suggestion', '待定')}")
    specs.append(f"  剧情类型: {plan.get('plot_type', '未指定')}")
    specs.append(f"  字数目标: {plan.get('word_target', '2000-3000')}")
    specs.append(f"  张力目标: {plan.get('tension_target', 5)}/10")
    
    if plan.get('required_characters'):
        specs.append(f"\n  出场角色: {', '.join(plan['required_characters'])}")
    if plan.get('required_locations'):
        specs.append(f"\n  场景地点: {', '.join(plan['required_locations'])}")
    
    specs.append(f"\n  章末钩子: {plan.get('hooks_for_next', '（需设计）')}")

    specs.append("\n" + format_admission_contract(build_admission_contract(plan, target_risk=25)))
    specs.append("\n" + format_variation_contract(build_variation_contract(chapter_num, plan)))
    entity_row = {
        "chapter": chapter_num,
        "title": plan.get("title", plan.get("title_suggestion", "")),
        "type": plan.get("type", plan.get("plot_type", "")),
        "core": plan.get("core", "；".join(
            str(scene.get("content_hint", ""))
            for scene in plan.get("scenes", [])
            if isinstance(scene, dict)
        )),
        "hook": plan.get("hook", plan.get("hooks_for_next", "")),
        "character_choice": plan.get("character_choice", ""),
        "causal_result": plan.get("causal_result", ""),
        "location": plan.get("location", ""),
        "required_characters": plan.get("required_characters", []),
        "entity_refs": plan.get("entity_refs", {}),
        "entity_changes": plan.get("entity_changes", []),
        "relation_changes": plan.get("relation_changes", []),
        "event_impacts": plan.get("event_impacts", []),
        "entity_visibility": plan.get("entity_visibility", []),
        "invariant_texture": plan.get("invariant_texture", []),
        "texture_obligations": plan.get("texture_obligations", []),
        "continuity_snapshot": plan.get("continuity_snapshot", {}),
        "state_registry_write": plan.get("state_registry_write", {}),
        "meme_continuity_state": plan.get("meme_continuity_state", {}),
        "future_reveal_boundaries": plan.get("future_reveal_boundaries", []),
        "state_delta": plan.get("state_delta", ""),
    }
    specs.append("\n【本章实体论边界】")
    specs.append(json.dumps(build_plan_context(chapter_num, entity_row), ensure_ascii=False, indent=2))
    
    if plan.get('foreshadowing_to_plant'):
        specs.append(f"\n  需埋下伏笔:")
        for f in plan['foreshadowing_to_plant']:
            specs.append(f"    • {f}")
    
    return '\n'.join(specs)

# ==================== AI 写作 ====================

def call_llm(messages, max_tokens=16000, temperature=0.8):
    """调用 LLM API"""
    if not LLM_API_KEY:
        return "[ERROR: AGNES_API_KEY 未配置]"
    payload = json.dumps({
        'model': LLM_MODEL, 'messages': messages,
        'max_tokens': max_tokens, 'temperature': temperature,
    }).encode()
    req = urllib.request.Request(f"{LLM_BASE_URL}/chat/completions", payload)
    req.add_header('Content-Type', 'application/json')
    req.add_header('Authorization', f'Bearer {LLM_API_KEY}')
    try:
        resp = urllib.request.urlopen(req, timeout=300)
        return json.loads(resp.read())['choices'][0]['message']['content']
    except urllib.error.HTTPError as e:
        return f"[HTTP {e.code}] {e.read().decode()[:200]}"

def ai_write_chapter(chapter_num, plan_info):
    """AI 根据规划写章节草稿"""
    plan = plan_info['plan']
    specs = get_writing_specs()
    ch_specs = get_chapter_specs(chapter_num, plan_info)
    
    # 加载前章摘要（如果有）
    prev_summary = ""
    if chapter_num > 1:
        prev = load_chapter_file(chapter_num - 1)
        if prev and prev['body']:
            prev_cn = len(re.findall(r'[\u4e00-\u9fff]', prev['body']))
            prev_summary = f"前章 (ch{chapter_num-1:03d}) 字数: {prev_cn}\n前章章末钩子: {prev.get('meta', {}).get('hooks_for_next', '无')}"

    # 加载当前 memory_bank 状态
    mb = load_json(MEMORY_BANK)
    prot_state = ""
    for name, state in mb.get('characters', {}).items():
        if state.get('current_level'):
            prot_state += f"  {name}: {state['current_level']} {state.get('current_sub_stage','')}"
            if state.get('inventory'):
                prot_state += f" | 物品: {', '.join(state['inventory'][:5])}"
            prot_state += "\n"

    system_prompt = f"""你是网络小说作家，按照以下规范生成章节正文。

{specs}

{ch_specs}

{prot_state}

{prev_summary}

本章必须让至少一个实体发生可验证变化。先写清状态前值，再通过动作、对话、物件、关系或信息可见性写出状态后值；不得提前揭示实体论上下文中的隐藏信息或未来揭示答案。
本章还必须保留人物稳定纹理：至少一个角色锚点要通过微动作、措辞、感官细节或关系仪式显形；状态可变，性格底色和行为签名不得无因消失。
本章必须承接 continuity_snapshot 的真实前值，并为下一章留下 state_registry_write；不得每章把人物状态重新归零。

输出格式:
[Title]
第X章 标题

[ChapterMeta]
chapter_number:{chapter_num}
volume:{plan_info['stage']}
word_count_target:{plan.get('word_target', '2000-3000')}
tension_target:{plan.get('tension_target', 5)}
status:draft
hooks_for_next:{plan.get('hooks_for_next', '')}

[Body]
(正文内容，不少于2000字)
"""

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"请生成第{chapter_num}章的正文章节，包含标题、元数据和正文。正文控制在2000-3000个中文字符。"}
    ]
    
    print(f"  AI 生成中 (max_tokens=16000)...")
    response = call_llm(messages, max_tokens=16000)
    if response.startswith("[ERROR") or response.startswith("[HTTP"):
        print(f"  {response}")
        return None
    
    # 提取并保存
    nwd_content = extract_nwd_from_response(response, chapter_num)
    if nwd_content:
        nwd_content = ensure_minimum_length(chapter_num, nwd_content, plan_info)
        guarded_body, guard_actions, guard_assessment = guard_repair_body(
            chapter_num,
            extract_body(nwd_content),
            plan,
            call_llm,
            force_hook=True,
            force_persona=True,
            target_risk=25,
            max_rounds=2,
        )
        if guard_actions:
            print(f"  质量守卫修复：{', '.join(guard_actions)}")
        nwd_content = replace_body(nwd_content, guarded_body)
        save_chapter(chapter_num, nwd_content)
        final_count = count_cn_chars(extract_body(nwd_content))
        guard_gate = guard_assessment.get('anti_ai_gate') or {}
        if final_count < MIN_CHINESE_CHARS or not guard_assessment.get('has_opening_hook') or guard_gate.get('gate') == 'BLOCKED':
            remediation = build_remediation_plan(
                extract_body(nwd_content),
                guard_gate,
                [],
                target_risk=25,
                ai_attempts_completed=len(guard_actions),
            )
            print(
                f"  ✗ ch{chapter_num:03d}.nwd 未进入后续流程："
                f"字数={final_count}，开头钩子={guard_assessment.get('has_opening_hook')}，"
                f"Anti-AI={guard_gate.get('gate', 'N/A')}"
            )
            print(f"  升级原因：{'；'.join(remediation['human_escalation_reasons']) or '需要继续AI修复'}")
            print("  可选方案：" + " / ".join(option['label'] for option in remediation['human_options']))
            return None
        if final_count >= MIN_CHINESE_CHARS:
            print(f"  ✓ ch{chapter_num:03d}.nwd 已保存（{final_count} 个中文字符，长度达标）")
        else:
            print(f"  ⚠ ch{chapter_num:03d}.nwd 已保存为未完成草稿（{final_count} 个中文字符，仍低于 {MIN_CHINESE_CHARS}）")
        
        # 自动运行质量检查
        run_quality_check(chapter_num)
    return nwd_content


def ensure_minimum_length(chapter_num, nwd_content, plan_info):
    """生成后按正文尾部续写，直到达标或恢复轮次耗尽。"""
    body = extract_body(nwd_content)
    target = target_from_plan((plan_info or {}).get('plan', {}))
    current = count_cn_chars(body)
    if current >= MIN_CHINESE_CHARS:
        return nwd_content

    if not LLM_API_KEY:
        print(f"  ⚠ ch{chapter_num:03d} 缺少 API Key，无法自动补写；保留未完成草稿")
        return nwd_content

    for round_no in range(1, MAX_RECOVERY_ROUNDS + 1):
        missing = max(MIN_CHINESE_CHARS - current, target - current)
        tail = body[-1600:]
        prompt = f"""当前第{chapter_num}章正文只有 {current} 个中文字符，最低要求为 {MIN_CHINESE_CHARS} 个，目标约 {target} 个。
请从下面的正文结尾继续写，不要重启章节、不要复述前文、不要写总结，不要输出标题或元数据。
只补充有效的剧情场景：动作、对话、阻力、选择、结果和新的章末压力，至少补足 {missing} 个中文字符。

当前正文结尾：
{tail}
"""
        appendix = call_llm([
            {"role": "system", "content": "你是负责章节长度修复的网络小说编辑，只能续写有效剧情。"},
            {"role": "user", "content": prompt},
        ], max_tokens=8000, temperature=0.75)
        if appendix.startswith("[ERROR") or appendix.startswith("[HTTP"):
            print(f"  ⚠ ch{chapter_num:03d} 第{round_no}轮补写失败：{appendix}")
            break
        appendix_body = extract_body(appendix) if '[Body]' in appendix else appendix.strip()
        appendix_body = re.sub(r'^\[Title\].*?(?=\n\[Body\]|$)', '', appendix_body, flags=re.S).strip()
        added = count_cn_chars(appendix_body)
        if not appendix_body or added == 0:
            print(f"  ⚠ ch{chapter_num:03d} 第{round_no}轮未返回有效续写")
            break
        body = f"{body.rstrip()}\n\n{appendix_body}".strip()
        current = count_cn_chars(body)
        print(f"  ↻ ch{chapter_num:03d} 长度恢复第{round_no}轮：{current} 个中文字符")
        if current >= MIN_CHINESE_CHARS:
            break

    return replace_body(nwd_content, body)

def extract_nwd_from_response(response, chapter_num):
    """从 LLM 回复中提取或构建 .nwd 内容"""
    # 如果回复包含 [Title] 标记，直接使用
    if '[Title]' in response:
        # 提取 [Title] 到结尾
        start = response.index('[Title]')
        content = response[start:]
        # 清理多余的前置内容
        return content
    # 没有标记，构建一个
    return f"""[Title]
第{chapter_num}章

[ChapterMeta]
chapter_number:{chapter_num}
word_count_target:2000-3000
tension_target:5
status:draft

[Body]
{response}"""

def save_chapter(chapter_num, nwd_content):
    """保存 .nwd 文件"""
    path = CHAPTERS_DIR / f"ch{chapter_num:03d}.nwd"
    path.write_text(nwd_content, encoding='utf-8')
    # 同步更新 meta 中的章节号
    lines = nwd_content.split('\n')
    new_lines = []
    found_meta = False
    found_number = False
    for line in lines:
        if line.strip() == '[ChapterMeta]':
            found_meta = True
        elif found_meta and not found_number and line.strip().startswith('chapter_number:'):
            new_lines.append(f'chapter_number:{chapter_num}')
            found_number = True
            continue
        new_lines.append(line)
    if found_meta and not found_number:
        # 插入 chapter_number
        idx = new_lines.index('[ChapterMeta]') if '[ChapterMeta]' in new_lines else -1
        if idx >= 0:
            new_lines.insert(idx + 1, f'chapter_number:{chapter_num}')
    path.write_text('\n'.join(new_lines), encoding='utf-8')

# ==================== 审稿 ====================

def run_quality_check(chapter_num):
    """运行质量检查"""
    import subprocess
    try:
        result = subprocess.run(
            [sys.executable, str(BASE_DIR / "scripts" / "quality_gate_v2.py"),
             "--chapters", str(chapter_num)],
            capture_output=True, text=True, timeout=30,
            env={**os.environ, 'Path': os.environ.get('Path', ''),
                 'AGNES_API_KEY': os.environ.get('AGNES_API_KEY', '')}
        )
        print(f"  质量检查: {'通过' if 'PASS' in result.stdout else '发现问题'}")
        return result.stdout
    except Exception as e:
        return f"  质量检查失败: {e}"

def generate_review(chapter_num):
    """生成审稿报告"""
    chapter = load_chapter_file(chapter_num)
    if not chapter:
        return "章节不存在"
    
    body = chapter['body']
    cn_chars = count_cn_chars(body)
    paragraphs = body.split('\n\n')
    dialog_chars = sum(len(m) for m in re.findall(r'"[^"]*"', body))
    dialog_pct = (dialog_chars / max(len(body), 1)) * 100
    
    # 从规划获取期望
    plan_info = load_chapter_plan(chapter_num)
    
    review = []
    review.append(f"{'='*55}")
    review.append(f"  审稿报告 — ch{chapter_num:03d}")
    review.append(f"{'='*55}")
    review.append(f"  标题: {chapter['title']}")
    review.append(f"  状态: {chapter['status']}")
    
    # 字数检查
    review.append(f"\n【字数】")
    review.append(f"  正文中文字数: {cn_chars}")
    if cn_chars >= 2000:
        review.append(f"  ✅ 达标 (≥2000)")
    else:
        review.append(f"  ❌ 不足 ({cn_chars} < 2000)")
    if cn_chars > 3000:
        review.append(f"  ⚠️ 超长 ({cn_chars} > 3000)")
    
    # 对话密度
    review.append(f"\n【对话密度】")
    review.append(f"  对话占比: {dialog_pct:.1f}%")
    if 15 <= dialog_pct <= 60:
        review.append(f"  ✅ 合理区间")
    elif dialog_pct < 15:
        review.append(f"  ⚠️ 偏低 (< 15%)")
    else:
        review.append(f"  ⚠️ 偏高 (> 60%)")
    
    # 结构检查
    review.append(f"\n【结构】")
    has_title = '[Title]' in chapter.get('title', '') or any(kw in chapter.get('title', '') for kw in ['第', '章'])
    has_meta = chapter.get('meta', {}) != {}
    has_body = len(body) > 100
    review.append(f"  Title: {'✅' if has_title else '❌'}")
    review.append(f"  ChapterMeta: {'✅' if has_meta else '❌'}")
    review.append(f"  Body: {'✅' if has_body else '❌'}")
    
    # 钩子检查
    first_500 = body[:500]
    hook_keywords = ['突然', '怎么会', '为什么', '难道', '究竟', '意外', '震惊', '头痛', '穿越', '系统', '金手指', '面板']
    found_hooks = [kw for kw in hook_keywords if kw in first_500]
    review.append(f"\n【开头钩子】")
    if found_hooks:
        review.append(f"  ✅ 检测到: {'/'.join(found_hooks)}")
    else:
        review.append(f"  ⚠️ 前500字无显著钩子")
    
    # 与规划对比
    if plan_info:
        plan = plan_info['plan']
        review.append(f"\n【与规划对比】")
        review.append(f"  规划标题: {plan.get('title_suggestion', '未指定')}")
        review.append(f"  剧情类型: {plan.get('plot_type', '未指定')}")
        review.append(f"  规划张力: {plan.get('tension_target', '?')} → 实际: 待人工评估")
        if plan.get('required_characters'):
            mentioned = [c for c in plan['required_characters'] if c in body]
            missing = [c for c in plan['required_characters'] if c not in body]
            review.append(f"  出场角色: {'全部出场' if not missing else f'缺 {missing}'}")
        if plan.get('foreshadowing_to_plant'):
            planted = [f for f in plan['foreshadowing_to_plant'] if f[:4] in body]
            review.append(f"  伏笔: {'已埋下' if planted else '待补充'}")
    
    review.append(f"\n{'='*55}")
    review.append("  审稿人意见:")
    review.append("  [    ] 通过（使用 workflow_pipeline.py --step6 定稿）")
    review.append("  [    ] 需修改 (记录意见)")
    review.append("  [    ] 重写 (status=draft)")
    review.append(f"{'='*55}")
    
    return '\n'.join(review)

# ==================== 状态管理 ====================

def get_chapter_status(chapter_num):
    """获取章节完整状态"""
    chapter = load_chapter_file(chapter_num)
    plan_info = load_chapter_plan(chapter_num)
    
    status = {
        'chapter': chapter_num,
        'exists': chapter is not None,
        'status': chapter['status'] if chapter else 'none',
        'title': chapter['title'] if chapter else (plan_info['plan']['title_suggestion'] if plan_info else ''),
        'word_count': 0,
        'plan_match': plan_info is not None,
    }
    if chapter and chapter['body']:
        status['word_count'] = count_cn_chars(chapter['body'])
    return status

def show_dashboard():
    """显示全局进度看板"""
    outline = load_json(ARC_OUTLINE)
    
    print(f"\n{'='*60}")
    print(f"  全局进度看板")
    print(f"{'='*60}\n")
    
    total_planned = 0
    total_written = 0
    total_final = 0
    
    for arc in outline.get('arcs', []):
        print(f"📖 {arc['title']}")
        for stage in arc.get('stages', []):
            cr = stage.get('chapter_range', [0, 0])
            planned = cr[1] - cr[0] + 1
            written = 0
            finalized = 0
            for ch in range(cr[0], cr[1] + 1):
                ch_data = get_chapter_status(ch)
                if ch_data['exists']:
                    written += 1
                    if ch_data['status'] == 'final':
                        finalized += 1
            bar_len = 20
            fill = int(written / max(planned, 1) * bar_len)
            bar = '█' * fill + '░' * (bar_len - fill)
            pct = written / max(planned, 1) * 100
            print(f"  {stage['title']:<20s} [{bar}] {pct:4.0f}% ({written}/{planned}) final={finalized}")
            total_planned += planned
            total_written += written
            total_final += finalized
    
    print(f"\n{'─'*60}")
    fill = int(total_written / max(total_planned, 1) * 30)
    bar = '█' * fill + '░' * (30 - fill)
    total_pct = total_written / max(total_planned, 1) * 100
    print(f"  全书进度 [{bar}] {total_pct:.1f}% ({total_written}/{total_planned}章)")
    print(f"  已定稿: {total_final} 章")
    print(f"  草稿中: {total_written - total_final} 章")
    print(f"  待写: {total_planned - total_written} 章")
    return total_written, total_planned

# ==================== 主入口 ====================

def cmd_dashboard():
    show_dashboard()

def cmd_chapter_info(chapter_num):
    """显示章节详情"""
    plan_info = load_chapter_plan(chapter_num)
    chapter = load_chapter_file(chapter_num)
    
    print(f"\n{'='*55}")
    print(f"  章节 ch{chapter_num:03d} 详情")
    print(f"{'='*55}")
    
    if plan_info:
        print(f"\n【规划】")
        print(get_chapter_specs(chapter_num, plan_info))
    else:
        print(f"\n  未找到第{chapter_num}章的规划")
    
    if chapter:
        print(f"\n【已写内容】")
        print(f"  状态: {chapter['status']}")
        cn = count_cn_chars(chapter['body'])
        print(f"  字数: {cn}")
        print(f"  前200字: {chapter['body'][:200]}...")
    else:
        print(f"\n  未写 → 用 --ai 参数自动生成")

def cmd_ai_write(chapter_num):
    """AI 写章节"""
    plan_info = load_chapter_plan(chapter_num)
    if not plan_info:
        print(f"错误: 未找到第{chapter_num}章的规划")
        return
    print(f"\n{'='*55}")
    print(f"  AI 写作 — ch{chapter_num:03d}")
    print(f"{'='*55}")
    print(get_chapter_specs(chapter_num, plan_info))
    print()
    ai_write_chapter(chapter_num, plan_info)

def cmd_review(chapter_num):
    """审稿"""
    plan_info = load_chapter_plan(chapter_num)
    chapter = load_chapter_file(chapter_num)
    if not chapter:
        print(f"ch{chapter_num:03d} 尚未写作")
        return
    report = generate_review(chapter_num)
    print(report)

def cmd_set_status(chapter_num, new_status):
    """修改章节状态"""
    path = CHAPTERS_DIR / f"ch{chapter_num:03d}.nwd"
    if not path.exists():
        print(f"章节文件不存在: {path}")
        return
    text = path.read_text(encoding='utf-8')
    if new_status == 'final':
        print("拒绝直接设置 final：请使用 workflow_pipeline.py --step6 经过统一质量门禁和回写")
        return
    if new_status in ['draft', 'review']:
        text = re.sub(r'status:\w+', f'status:{new_status}', text)
        path.write_text(text, encoding='utf-8')
        print(f"  ✓ ch{chapter_num:03d} 状态已更新为: {new_status}")
    else:
        print(f"无效状态: {new_status} (可选: draft/review；final 必须走 workflow_pipeline)")

def cmd_list_chapters(range_str=None):
    """列出章节规划"""
    outline = load_json(ARC_OUTLINE)
    if range_str:
        parts = range_str.split('-')
        start, end = int(parts[0]), int(parts[1]) if len(parts) > 1 else int(parts[0])
    else:
        start, end = 1, 10
    
    for arc in outline.get('arcs', []):
        for stage in arc.get('stages', []):
            cr = stage.get('chapter_range', [0, 0])
            if cr[0] > end or cr[1] < start:
                continue
            plans = stage.get('chapter_plans', []) or stage.get('detailed_chapters', [])
            for plan in plans:
                ch = plan.get('ch')
                if start <= ch <= end:
                    st = get_chapter_status(ch)
                    mark = {'none': '○', 'draft': '✎', 'review': '◎', 'final': '✅'}
                    status_mark = mark.get(st['status'], '○')
                    wc = st.get('word_count', 0)
                    wt = plan.get('word_target', '')
                    print(f"  {status_mark} ch{ch:03d} | {plan.get('title_suggestion',''):20s} | {plan.get('plot_type',''):8s} | {wc:>4}字")
            break  # 只显示第一篇
        break

def main():
    import argparse
    parser = argparse.ArgumentParser(description="写作工作台")
    parser.add_argument("--chapter", "-c", type=int, help="章节号")
    parser.add_argument("--ai", "-a", action="store_true", help="AI 写该章节")
    parser.add_argument("--review", "-r", action="store_true", help="审稿")
    parser.add_argument("--status", "-s", type=str, help="设置状态 (draft/review；final 必须走 workflow_pipeline)")
    parser.add_argument("--dashboard", "-d", action="store_true", help="全局进度看板")
    parser.add_argument("--list", "-l", type=str, nargs='?', const="1-10", help="列出章节规划 (默认1-10)")
    parser.add_argument("--info", "-i", action="store_true", help="显示章节详情")
    parser.add_argument("--project-id")
    parser.add_argument("--project-root", type=Path)
    args = parser.parse_args()
    configure_context(args.project_id, args.project_root)
    
    if args.dashboard:
        cmd_dashboard()
    elif args.list:
        cmd_list_chapters(args.list)
    elif args.chapter:
        if args.ai:
            cmd_ai_write(args.chapter)
        elif args.review:
            cmd_review(args.chapter)
        elif args.status:
            cmd_set_status(args.chapter, args.status)
        elif args.info:
            cmd_chapter_info(args.chapter)
        else:
            cmd_chapter_info(args.chapter)
    else:
        # 交互式模式
        cmd_dashboard()
        print(f"\n常用命令:")
        print(f"  python writing_workbench.py --chapter 1 --info    查看第1章详情")
        print(f"  python writing_workbench.py --chapter 1 --ai       AI写第1章")
        print(f"  python writing_workbench.py --chapter 1 --review   审稿第1章")
        print(f"  python workflow_pipeline.py --step6 1  经过统一门禁后定稿")
        print(f"  python writing_workbench.py --list 1-20            列出1-20章规划")
        print(f"  python writing_workbench.py --dashboard            全局进度")

if __name__ == "__main__":
    main()
