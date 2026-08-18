#!/usr/bin/env python3
"""Shared chapter preflight and repair guard.

This module is deliberately conservative:

* deterministic checks identify hard failures and review signals;
* an LLM is only asked to repair a chapter when a hard failure is present,
  or when the chapter is in the prioritized opening-hook set;
* every caller receives an auditable result and may decide whether a human
  review is still required.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from chapter_length_policy import count_cn_chars, extract_body, replace_body

MIN_CHARS = 2000
SOFT_MAX_CHARS = 3000
HARD_MAX_CHARS = 3000

LLMCall = Callable[[list[dict[str, str]], int, float], str]

HOOK_PATTERNS = (
    r"[！？!?]",
    r"突然|忽然|意外|不对|不对劲|怎么会|为什么|难道|究竟|谁在|有人在",
    r"名单|记录|名字|脚步|枪|血|尸体|门|手机|屏幕|信号|仓库|安全屋",
    r"停了|响了|断了|消失|出现|多出|少了|认出|盯着|死了|醒来|回头",
)

TEMPLATE_PATTERNS = (
    "试图",
    "仿佛",
    "如同",
    "宛若",
    "映入眼帘",
    "这意味着",
    "也就是说",
    "综上所述",
    "显而易见",
    "真正重要的是",
)


def load_plan(manifest_path: Path, chapter: int) -> Dict[str, Any]:
    if not manifest_path.exists():
        return {}
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    for row in data.get("chapters", []):
        if int(row.get("chapter", 0)) == chapter:
            return row
    return {}


def opening_hook_score(body: str) -> int:
    """Return a structural hook score for the first 500 characters.

    The old checker only searched for a small fixed keyword list and produced
    false negatives for concrete openings such as a door, signal, record, or
    body already changing.  This score is an editor signal, not a claim that
    a chapter is objectively good.
    """
    first = (body or "")[:500]
    score = 0
    if any(re.search(pattern, first) for pattern in HOOK_PATTERNS[:2]):
        score += 1
    if any(re.search(pattern, first) for pattern in HOOK_PATTERNS[2:]):
        score += 1
    if re.search(r"[！？!?]", first):
        score += 1
    if re.search(r"(门|手机|屏幕|名单|记录|尸体|脚步|枪|血).{0,30}(响|停|断|开|关|多出|少了|消失|出现|盯|认出|死)", first):
        score += 1
    return score


def has_opening_hook(body: str) -> bool:
    return opening_hook_score(body) >= 1


def template_hits(body: str) -> list[str]:
    return [word for word in TEMPLATE_PATTERNS if word in (body or "")]


def deduplicate_repeated_paragraphs(body: str) -> tuple[str, int]:
    """Remove obvious copied paragraph blocks while preserving short dialogue.

    Long paragraphs are kept once.  Very short dialogue or separators may be
    kept twice because intentional callbacks are common in serial fiction.
    The function is only applied when repetition is materially abnormal by
    ``repair_body``; it is not a general prose normalizer.
    """
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", body or "") if part.strip()]
    if len(paragraphs) < 20:
        return (body or "").strip(), 0
    counts: Dict[str, int] = {}
    duplicate_count = 0
    for paragraph in paragraphs:
        counts[paragraph] = counts.get(paragraph, 0) + 1
        if counts[paragraph] > 1:
            duplicate_count += 1
    duplicate_ratio = duplicate_count / max(len(paragraphs), 1)
    if duplicate_ratio < 0.18:
        return "\n\n".join(paragraphs).strip(), 0

    kept: list[str] = []
    seen: Dict[str, int] = {}
    for paragraph in paragraphs:
        seen[paragraph] = seen.get(paragraph, 0) + 1
        keep_limit = 2 if len(paragraph) <= 12 else 1
        if seen[paragraph] <= keep_limit:
            kept.append(paragraph)
    return "\n\n".join(kept).strip(), len(paragraphs) - len(kept)


def deduplicate_repeated_sentences(body: str) -> tuple[str, int]:
    """Remove exact repeated sentences only when repetition is extreme."""
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", body or "") if part.strip()]
    sentences = [
        sentence.strip()
        for paragraph in paragraphs
        for sentence in re.split(r"(?<=[\u3002\uff01\uff1f!?])", paragraph)
        if sentence.strip()
    ]
    if len(sentences) < 40:
        return (body or "").strip(), 0
    counts: Dict[str, int] = {}
    for sentence in sentences:
        counts[sentence] = counts.get(sentence, 0) + 1
    duplicate_count = sum(count - 1 for count in counts.values() if count > 1)
    if duplicate_count / max(len(sentences), 1) < 0.18:
        return "\n\n".join(paragraphs).strip(), 0

    seen: Dict[str, int] = {}
    kept_paragraphs: list[str] = []
    removed = 0
    for paragraph in paragraphs:
        kept_sentences: list[str] = []
        for sentence in re.split(r"(?<=[\u3002\uff01\uff1f!?])", paragraph):
            sentence = sentence.strip()
            if not sentence:
                continue
            seen[sentence] = seen.get(sentence, 0) + 1
            short = len(re.sub(r"[^\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]", "", sentence)) <= 8
            limit = 2 if short else 1
            if seen[sentence] <= limit:
                kept_sentences.append(sentence)
            else:
                removed += 1
        if kept_sentences:
            kept_paragraphs.append("".join(kept_sentences))
    return "\n\n".join(kept_paragraphs).strip(), removed


def sanitize_template_phrases(body: str) -> tuple[str, int]:
    """Apply narrow, meaning-preserving substitutions to known forbidden forms."""
    replacements = (
        (r"他感到", "他只觉"),
        (r"她感到", "她只觉"),
        (r"他意识到", "他这才明白"),
        (r"她意识到", "她这才明白"),
        (r"他明白了", "他终于看清"),
        (r"她明白了", "她终于看清"),
        (r"这意味着", "结果是"),
        (r"这说明", "从这点看"),
        (r"其实就是", "其实是"),
        (r"这就是", "那便是"),
        (r"仿佛", "像"),
        (r"如同", "像"),
        (r"宛若", "像"),
    )
    current = body or ""
    replaced = 0
    for pattern, replacement in replacements:
        current, count = re.subn(pattern, replacement, current)
        replaced += count
    return current, replaced


def assess_body(body: str) -> Dict[str, Any]:
    """Assess a body without writing files or calling a network service."""
    result: Dict[str, Any] = {
        "word_count": count_cn_chars(body),
        "has_opening_hook": has_opening_hook(body),
        "opening_hook_score": opening_hook_score(body),
        "template_hits": template_hits(body),
        "word_ok": MIN_CHARS <= count_cn_chars(body) <= HARD_MAX_CHARS,
        "length_issue": None,
        "anti_ai_gate": None,
    }
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", body or "") if part.strip()]
    unique_paragraphs = len(set(paragraphs))
    result["paragraph_duplicate_ratio"] = round(
        1 - unique_paragraphs / max(len(paragraphs), 1), 3
    )
    if result["word_count"] < MIN_CHARS:
        result["length_issue"] = "short"
    elif result["word_count"] > HARD_MAX_CHARS:
        result["length_issue"] = "long"

    try:
        from anti_ai_review_gate import evaluate_text

        result["anti_ai_gate"] = evaluate_text(body).to_dict()
    except Exception as exc:  # pragma: no cover - defensive fallback
        result["anti_ai_error"] = str(exc)
    return result


def build_admission_contract(plan: Optional[Dict[str, Any]] = None, *, target_risk: int = 25) -> Dict[str, Any]:
    """Return the pre-generation contract shared by every writing entrypoint.

    This is intentionally explicit: the model sees the acceptance dimensions
    before writing, while the post-generation guard remains the enforcement
    point.  A contract is not an approval; it is the set of conditions the
    draft must satisfy before it can enter the next workflow step.
    """
    plan = plan or {}
    return {
        "version": "admission-v1",
        "purpose": "在产出前约束章节，减少事后返工",
        "dimensions": [
            {
                "id": "plot_change",
                "requirement": "本章必须产生可见的信息、关系、资源、风险或选择变化",
                "evidence": "动作/对话/物件/现场后果之一，不得只复述大纲",
            },
            {
                "id": "character_agency",
                "requirement": "主角至少做出一次选择，并承担可见代价或后果",
                "evidence": "犹豫、误判、嘴硬、答非所问或习惯性动作必须改变现场",
            },
            {
                "id": "serial_hook",
                "requirement": "前500字出现具体异常、阻力、危险、证据变化或选择",
                "evidence": "开场不能只做环境铺陈",
            },
            {
                "id": "human_texture",
                "requirement": "避免整齐句式、抽象总结和模板连接词",
                "evidence": "长短句和段落有变化，信息通过现场反应承载",
            },
            {
                "id": "delivery_integrity",
                "requirement": f"正文中文字符在 {MIN_CHARS}-{HARD_MAX_CHARS} 范围内",
                "evidence": "不得用摘要、重复或空泛升华凑字数",
            },
        ],
        "targets": {
            "title": plan.get("title", plan.get("title_suggestion", "")),
            "core": plan.get("core", ""),
            "hook": plan.get("hook", plan.get("hooks_for_next", "")),
            "target_risk": target_risk,
            "target_word_range": [MIN_CHARS, HARD_MAX_CHARS],
        },
        "admission_rule": "任何P0维度失败，先进入AI修复，不得直接交给人工或标记定稿。",
    }


def format_admission_contract(contract: Optional[Dict[str, Any]] = None) -> str:
    """Format the admission contract for a generation prompt."""
    contract = contract or build_admission_contract()
    lines = ["【写作准入合同：写之前就必须满足】"]
    for item in contract.get("dimensions", []):
        lines.append(f"- {item['requirement']}；验收证据：{item['evidence']}")
    targets = contract.get("targets", {})
    if targets.get("core"):
        lines.append(f"- 本章核心必须落地为现场事件：{targets['core']}")
    if targets.get("hook"):
        lines.append(f"- 章末必须留下具体压力：{targets['hook']}")
    lines.append(contract.get("admission_rule", "先AI修复，再决定是否升级人工。"))
    return "\n".join(lines)


def build_persona_review(
    body: str,
    anti_ai_gate: Optional[Dict[str, Any]] = None,
    issues: Optional[list[dict[str, Any]]] = None,
    *,
    target_risk: int = 25,
) -> Dict[str, Any]:
    """Build an AI-persona approval report with actionable corrections.

    This is an editorial quality contract, not an external-platform detector
    or an author-identity claim.  It makes the former ``HUMAN_REVIEW`` state
    executable: score dimensions, propose edits, then let the optimizer
    re-run the same report.
    """
    issues = issues or []
    gate = anti_ai_gate or {}
    assessment = assess_body(body)
    structure = gate.get("structure", {}) or {}
    risk = int(gate.get("risk_score") or 0)
    naturalness = int(gate.get("naturalness_score") or 0)
    duplicate_ratio = float(structure.get("duplicate_sentence_ratio") or 0)
    diversity = float(structure.get("bigram_diversity") or 0)
    structure_score = int(structure.get("structure_score") or 50)
    cn_chars = assessment["word_count"]

    dialogue_chars = sum(
        len(match.group(0))
        for match in re.finditer(r'"[^"\n]*"|「[^」\n]*」|『[^』\n]*』', body or "")
    )
    dialogue_pct = round(dialogue_chars / max(len(body or ""), 1) * 100, 1)
    has_missing_hook = any(item.get("category") == "missing_hook" for item in issues)
    low_dialogue = any(item.get("category") == "low_dialog" for item in issues)
    template_words = assessment.get("template_hits") or []

    dimensions = {
        "risk_control": {
            "score": max(0, min(100, 100 - risk)),
            "evidence": f"risk_score={risk}，目标≤{target_risk}",
        },
        "naturalness": {
            "score": naturalness,
            "evidence": f"naturalness_score={naturalness}",
        },
        "sentence_rhythm": {
            "score": structure_score,
            "evidence": f"structure_score={structure_score}，重复句比例={duplicate_ratio:.2f}，二字片段多样性={diversity:.2f}",
        },
        "human_texture": {
            "score": max(0, min(100, round((1 - duplicate_ratio) * 60 + diversity * 40))),
            "evidence": "以重复率、片段多样性和句式波动作为代理信号",
        },
        "serial_hook": {
            "score": 45 if has_missing_hook else 90,
            "evidence": "前500字缺少具体钩子" if has_missing_hook else "前500字存在异常/阻力/选择型开场信号",
        },
        "scene_dialogue": {
            "score": max(0, min(100, 80 if not low_dialogue else 55)),
            "evidence": f"对白估算占比={dialogue_pct}%",
        },
        "delivery_integrity": {
            "score": 100 if MIN_CHARS <= cn_chars <= HARD_MAX_CHARS else 40,
            "evidence": f"中文字符={cn_chars}，要求 {MIN_CHARS}-{HARD_MAX_CHARS}",
        },
    }

    corrections: list[dict[str, Any]] = []
    if risk > target_risk:
        corrections.append({
            "priority": "P0" if risk >= 40 else "P1",
            "dimension": "risk_control",
            "problem": f"风险分 {risk} 高于目标 {target_risk}",
            "action": "重写解释链和模板化段落，改用动作、物件、感官、对话和具体后果承载信息。",
        })
    if duplicate_ratio > 0.18:
        corrections.append({
            "priority": "P0",
            "dimension": "sentence_rhythm",
            "problem": f"重复句比例 {duplicate_ratio:.2f}",
            "action": "删除复制段落/句子，保留必要的角色口头禅，重新安排长短句和段落落点。",
        })
    if template_words:
        corrections.append({
            "priority": "P1",
            "dimension": "human_texture",
            "problem": "模板表达：" + "、".join(template_words),
            "action": "将抽象判断替换为角色动作、环境反馈或不完整但有指向性的表达。",
        })
    if has_missing_hook:
        corrections.append({
            "priority": "P0",
            "dimension": "serial_hook",
            "problem": "开头500字缺少具体压力",
            "action": "在开头直接放入异常、阻力、倒计时、证据变化或人物选择。",
        })
    if low_dialogue:
        corrections.append({
            "priority": "P2",
            "dimension": "scene_dialogue",
            "problem": "对白现场感偏弱",
            "action": "在不灌水的前提下补入带目的的对话和打断，让信息通过冲突交换。",
        })
    if cn_chars < MIN_CHARS or cn_chars > HARD_MAX_CHARS:
        corrections.append({
            "priority": "P0",
            "dimension": "delivery_integrity",
            "problem": "字数不在交付区间",
            "action": "短章从当前结尾补写有效因果；长章压缩重复解释，不改变核心事件。",
        })

    approved = (
        cn_chars >= MIN_CHARS
        and cn_chars <= HARD_MAX_CHARS
        and not has_missing_hook
        and risk <= target_risk
        and naturalness >= 70
        and not gate.get("gate") == "BLOCKED"
    )
    return {
        "version": "persona-v1",
        "decision": "AI_APPROVED" if approved else "AI_REVIEW_REQUIRED",
        "approved": approved,
        "target_risk": target_risk,
        "dimensions": dimensions,
        "corrections": corrections,
        "priority": "P0" if any(item["priority"] == "P0" for item in corrections) else "P1" if corrections else "none",
        "note": "AI拟人化审批是内部编辑闭环，不代表外部平台检测或作者身份结论。",
    }


def build_remediation_plan(
    body: str,
    anti_ai_gate: Optional[Dict[str, Any]] = None,
    issues: Optional[list[dict[str, Any]]] = None,
    persona_review: Optional[Dict[str, Any]] = None,
    *,
    target_risk: int = 25,
    ai_attempts_completed: int = 0,
) -> Dict[str, Any]:
    """Turn a failed admission into AI actions and explicit human choices.

    Human review is only an escalation state.  The report must say what AI
    already tried, why another automatic rewrite is unsafe or ineffective,
    and which human-controlled option can be selected next.
    """
    issues = issues or []
    gate = anti_ai_gate or {}
    persona_review = persona_review or build_persona_review(body, gate, issues, target_risk=target_risk)
    assessment = assess_body(body)
    corrections = persona_review.get("corrections", [])
    categories = {str(item.get("category")) for item in issues}
    risk = int(gate.get("risk_score") or 0)
    naturalness = int(gate.get("naturalness_score") or 0)
    length_issue = assessment.get("length_issue")

    ai_actions: list[Dict[str, Any]] = []
    if length_issue == "short":
        ai_actions.append({
            "id": "ai_continue_from_tail",
            "label": "从当前结尾续写",
            "trigger": "正文低于最低字数",
            "steps": ["保留当前正文", "从结尾补动作/对话/阻力/结果", "重新跑字数与钩子检查"],
            "max_attempts": 2,
        })
    if length_issue == "long":
        ai_actions.append({
            "id": "ai_compress_causally",
            "label": "按因果压缩",
            "trigger": "正文超过3000字",
            "steps": ["保留核心事件和选择", "删除重复解释/环境/无效回合", "重新跑字数、连续性和风险检查"],
            "max_attempts": 2,
        })
    if risk > target_risk or naturalness < 70 or "anti_ai_review_gate" in categories:
        ai_actions.append({
            "id": "ai_targeted_rewrite",
            "label": "按失败维度定向重写",
            "trigger": f"risk={risk}、naturalness={naturalness} 或 Anti-AI Gate 未达标",
            "steps": ["只修复P0/P1维度", "保留人物、事实、时间线和核心因果", "重新跑同一份门禁而不是换评分器"],
            "max_attempts": 2,
        })
    if "missing_hook" in categories or not assessment.get("has_opening_hook"):
        ai_actions.append({
            "id": "ai_opening_hook",
            "label": "重建开头压力",
            "trigger": "前500字无具体钩子",
            "steps": ["把异常/阻力/证据变化前置", "避免补一段抽象旁白", "复跑开头钩子与人物承接检查"],
            "max_attempts": 1,
        })
    if not ai_actions:
        ai_actions.append({
            "id": "ai_recheck_only",
            "label": "只做一次确定性复检",
            "trigger": "未发现可安全自动修复的硬问题",
            "steps": ["保留原稿", "复跑质量门禁", "不自动改写正文"],
            "max_attempts": 1,
        })

    unresolved = [item.get("problem", item.get("message", "未命名问题")) for item in corrections]
    human_reasons: list[str] = []
    if ai_attempts_completed > 0:
        human_reasons.append(f"AI已完成{ai_attempts_completed}轮尝试，仍未达到准入合同")
    if risk >= 40 or naturalness < 60:
        human_reasons.append("风险/自然度已达到高风险区，继续整章重写可能损失人物声音或事实")
    if length_issue == "long":
        human_reasons.append("压缩会影响因果完整性，需要人确认删减边界")
    if "style_story_structure" in categories or "style_style_expression" in categories:
        human_reasons.append("问题涉及叙事意图、视角或角色声音，规则替换无法可靠判断")
    if not human_reasons and not persona_review.get("approved", False):
        human_reasons.append("自动门禁仍未批准，需要选择修改边界后再执行")

    human_options = [
        {
            "id": "targeted_edit",
            "label": "方案A：局部定向修改（推荐）",
            "when": "核心事件和人物声音基本成立，只剩少量P0/P1问题",
            "steps": ["选择要保留的段落/事实", "按纠正清单只改开头、重复句、模板表达或结尾压力", "重新跑质量门禁并保留前后版本"],
            "tradeoff": "改动最小，风险最低；可能无法解决深层结构问题。",
        },
        {
            "id": "author_intent_lock",
            "label": "方案B：先锁定创作意图，再让AI重写",
            "when": "AI多轮改写损伤了人物声音、事实边界或叙事意图",
            "steps": ["人工填写必须保留的3-5个事实/语气锚点", "AI按锚点重写整章", "人工只确认锚点兑现与否，再跑门禁"],
            "tradeoff": "能解决声音和意图问题；需要一次明确的人工输入。",
        },
        {
            "id": "structural_rebuild",
            "label": "方案C：拆解重排或拆章",
            "when": "超长、重复、事件过多或因果顺序混乱",
            "steps": ["标出核心事件、必要证据和章末压力", "决定压缩、拆成上下集或重排场景", "AI按新结构重写，系统检查章节号和跨章承接"],
            "tradeoff": "最可能解决结构问题；改动面最大，需要人工确认章节边界。",
        },
    ]

    approved = bool(persona_review.get("approved"))
    needs_human = not approved and bool(human_reasons)
    return {
        "version": "remediation-v1",
        "status": "AI_APPROVED" if approved else "HUMAN_REQUIRED" if needs_human else "AI_RETRY_REQUIRED",
        "ai_attempts_completed": ai_attempts_completed,
        "ai_first_rule": "先按AI方案执行并复评；只有自动修复失败、风险过高或需要创作意图选择时才升级人工。",
        "unresolved_problems": unresolved,
        "ai_actions": ai_actions,
        "human_required": needs_human,
        "human_escalation_reasons": human_reasons,
        "human_options": human_options,
        "execution_route": [
            {"step": 1, "owner": "system", "action": "保存原稿快照并生成准入报告", "exit": "问题分类完成"},
            {"step": 2, "owner": "AI", "action": "按P0→P1顺序执行ai_actions", "exit": "达到准入或达到自动尝试上限"},
            {"step": 3, "owner": "system", "action": "使用同一质量门禁复评并记录前后差异", "exit": "AI_APPROVED 或生成升级包"},
            {"step": 4, "owner": "human", "action": "仅在human_required=true时从human_options选择A/B/C", "exit": "选择方案并确认保留边界"},
            {"step": 5, "owner": "AI+system", "action": "执行选定方案、复评、保留审计", "exit": "通过准入或明确延期原因"},
        ],
    }


def _clean_body(text: str) -> str:
    text = (text or "").strip().replace("```text", "").replace("```", "").strip()
    if "[Body]" in text:
        text = text.split("[Body]", 1)[1]
    text = re.split(r"\n\[(?:Title|ChapterMeta|StoryBoard|Scenes)\]", text, maxsplit=1)[0]
    text = re.sub(r"^第\s*\d+\s*章[^\n]*\n+", "", text).strip()
    text = re.sub(r"^#+\s*第\s*\d+\s*章[^\n]*\n+", "", text).strip()
    return text


def _plan_text(plan: Dict[str, Any]) -> tuple[str, str, str]:
    title = str(plan.get("title", "")).strip()
    core = str(plan.get("core", "")).strip()
    hook = str(plan.get("hook", plan.get("chapter_hook", ""))).strip()
    return title, core, hook


def _repair_prompt(chapter: int, body: str, plan: Dict[str, Any], reason: str) -> list[dict[str, str]]:
    title, core, hook = _plan_text(plan)
    return [
        {
            "role": "system",
            "content": (
                "你是中文网络小说责任编辑兼作者。只输出可直接发表的正文，"
                "不要标题、提纲、解释、JSON或自检报告。保留原章人物、事实、"
                "时间线和核心因果，不得凭空添加世界观设定。"
            ),
        },
        {
            "role": "user",
            "content": f"""请修复第{chapter}章《{title}》。
修复原因：{reason}
本章核心：{core}
章末压力：{hook}

硬性要求：
1. 输出 2200-2800 个中文字符，绝不能低于 2000，也不要超过 3000。
2. 前 300-500 字必须出现具体异常、阻力、选择、危险或信息变化，不能用环境铺陈拖开场。
3. 保留原正文中的关键人物、证据和因果，不把正文改成摘要。
4. 打散连续整齐句式，减少“试图、仿佛、如同、映入眼帘、这意味着、真正重要的是”等模板表达。
5. 至少保留一处人物的犹豫、误判、嘴硬、答非所问或冷幽默，并让它产生可见后果。
6. 章末留下具体的新压力或未决行动，不要泛泛升华。

原正文：
{body}
""",
        },
    ]


def _persona_prompt(chapter: int, body: str, plan: Dict[str, Any], review: Dict[str, Any]) -> list[dict[str, str]]:
    title, core, hook = _plan_text(plan)
    corrections = "\n".join(
        f"- [{item['priority']}] {item['dimension']}：{item['problem']}；修正：{item['action']}"
        for item in review.get("corrections", [])
    ) or "- 重点保持人物声音、现场细节和因果推进，避免过度润色成模板腔。"
    return [
        {
            "role": "system",
            "content": (
                "你是一个有个人写作习惯的中文网络小说作者，同时是自己的责任编辑。"
                "请用具体经验、偏见、犹豫和现场反应写作。只输出完整正文，不输出分析、评分、"
                "修正清单、标题或元数据。不要提及AI、检测器或拟人化。"
            ),
        },
        {
            "role": "user",
            "content": f"""请对第{chapter}章《{title}》进行一次“作者自改版”重写。
本章核心：{core}
章末压力：{hook}
本轮多维修正方案：
{corrections}

要求：
1. 输出 2200-2800 个中文字符，保留原章核心人物、证据、时间线和因果结果。
2. 不要把正文改成提纲；每个重要信息必须通过动作、对话、物件、环境反馈或选择出现。
3. 拉开句子长度和段落长度，避免连续同一起首、连续解释和成组排比。
4. 删除抽象总结、说教和模板化连接词；允许角色说得不完整、答非所问或临场改口。
5. 至少保留一次人物误判/犹豫/嘴硬/习惯性动作，并让它改变现场结果。
6. 开头尽快出现具体异常或阻力，结尾落回可见的新压力。

原正文：
{body}
""",
        },
    ]


def _continuation_prompt(chapter: int, body: str, plan: Dict[str, Any], missing: int) -> list[dict[str, str]]:
    title, core, hook = _plan_text(plan)
    return [
        {
            "role": "system",
            "content": "你是中文网络小说续写编辑，只输出续写正文，不重启、不总结、不重复前文。",
        },
        {
            "role": "user",
            "content": f"""第{chapter}章《{title}》当前正文不足，还缺约 {missing} 个中文字符。
本章核心：{core}
章末压力：{hook}
请从当前结尾继续写出有效剧情，补充动作、对话、阻力、人物选择和因果结果，保持人物声音。

当前结尾：
{body[-2600:]}
""",
        },
    ]


def repair_body(
    chapter: int,
    body: str,
    plan: Optional[Dict[str, Any]],
    llm_call: Optional[LLMCall],
    *,
    force_hook: bool = False,
    force_persona: bool = False,
    target_risk: int = 25,
    max_rounds: int = 3,
) -> tuple[str, list[str], Dict[str, Any]]:
    """Repair a body and return ``(body, actions, final_assessment)``."""
    plan = plan or {}
    current = (body or "").strip()
    actions: list[str] = []
    deduped, removed = deduplicate_repeated_paragraphs(current)
    if removed:
        current = deduped
        actions.append(f"paragraph_dedup:{removed}")
    sentence_deduped, sentence_removed = deduplicate_repeated_sentences(current)
    if sentence_removed:
        current = sentence_deduped
        actions.append(f"sentence_dedup:{sentence_removed}")
    sanitized, substitutions = sanitize_template_phrases(current)
    if substitutions:
        current = sanitized
        actions.append(f"template_sanitize:{substitutions}")
    if llm_call is None:
        return current, actions, assess_body(current)

    for _round in range(max_rounds):
        assessment = assess_body(current)
        gate = assessment.get("anti_ai_gate") or {}
        blocked = gate.get("gate") == "BLOCKED"
        needs_hook = force_hook and not assessment["has_opening_hook"]
        persona_review = build_persona_review(current, gate, [], target_risk=target_risk)
        needs_persona = force_persona and not persona_review.get("approved", False)
        length_issue = assessment.get("length_issue")

        if length_issue == "short":
            missing = max(MIN_CHARS - assessment["word_count"], 300)
            raw = llm_call(_continuation_prompt(chapter, current, plan, missing), 3500, 0.68)
            addition = _clean_body(raw)
            if not addition or count_cn_chars(addition) == 0:
                actions.append("length_recovery_retry_empty")
                continue
            current = f"{current.rstrip()}\n\n{addition}".strip()
            actions.append(f"length_recovery:{assessment['word_count']}->{count_cn_chars(current)}")
            continue

        if length_issue == "long":
            raw = llm_call(
                _repair_prompt(chapter, current, plan, "正文超过 3000 中文字符，需要压缩并保留完整因果"),
                6000,
                0.3,
            )
            candidate = _clean_body(raw)
            if MIN_CHARS <= count_cn_chars(candidate) <= HARD_MAX_CHARS:
                current = candidate
                actions.append(f"length_compression:{assessment['word_count']}->{count_cn_chars(current)}")
                continue
            if count_cn_chars(candidate) >= MIN_CHARS and count_cn_chars(candidate) < assessment["word_count"]:
                current = candidate
                actions.append(f"partial_compression:{assessment['word_count']}->{count_cn_chars(current)}")
                continue
            actions.append("length_compression_retry")
            continue

        if blocked or needs_hook or needs_persona:
            reason_parts = []
            if blocked:
                reason_parts.append(
                    f"朱雀内部 Gate 为 BLOCKED（risk={gate.get('risk_score')}, naturalness={gate.get('naturalness_score')}）"
                )
            if needs_hook:
                reason_parts.append("前 500 字缺少可识别的具体开场钩子")
            if needs_persona:
                reason_parts.append(
                    f"AI拟人审批未达标：risk={gate.get('risk_score')}，"
                    f"naturalness={gate.get('naturalness_score')}，目标risk≤{target_risk}"
                )
            hits = assessment.get("template_hits") or []
            if hits:
                reason_parts.append("模板表达：" + "、".join(hits[:5]))
            review = build_persona_review(current, gate, [], target_risk=target_risk)
            prompt = _persona_prompt(chapter, current, plan, review) if needs_persona else _repair_prompt(
                chapter, current, plan, "；".join(reason_parts)
            )
            raw = llm_call(prompt, 7000 if needs_persona else 6500, 0.58 if needs_persona else 0.42)
            candidate = _clean_body(raw)
            if count_cn_chars(candidate) >= MIN_CHARS:
                current = candidate
                actions.append("editorial_rewrite")
                continue
            actions.append("editorial_rewrite_retry_empty")
            continue

        break

    final_assessment = assess_body(current)
    if final_assessment.get("length_issue") == "short" and llm_call is not None:
        for _ in range(2):
            raw = llm_call(
                _repair_prompt(chapter, current, plan, "前面的续写恢复没有达到最低字数，必须补成完整可读章节"),
                7000,
                0.45,
            )
            candidate = _clean_body(raw)
            if count_cn_chars(candidate) >= MIN_CHARS:
                current = candidate
                actions.append(f"short_fallback_rewrite:{final_assessment['word_count']}->{count_cn_chars(current)}")
                final_assessment = assess_body(current)
                break
    if final_assessment.get("length_issue") == "long" and llm_call is not None:
        for _ in range(2):
            raw = llm_call(
                _repair_prompt(chapter, current, plan, "前面的压缩仍超过 3000 中文字符，必须重新压到 2200-2800 字"),
                7000,
                0.28,
            )
            candidate = _clean_body(raw)
            if MIN_CHARS <= count_cn_chars(candidate) <= HARD_MAX_CHARS:
                current = candidate
                actions.append(f"long_fallback_rewrite:{final_assessment['word_count']}->{count_cn_chars(current)}")
                final_assessment = assess_body(current)
                break
    if force_persona and llm_call is not None:
        final_gate = final_assessment.get("anti_ai_gate") or {}
        final_review = build_persona_review(current, final_gate, [], target_risk=target_risk)
        if not final_review.get("approved", False):
            raw = llm_call(
                _persona_prompt(chapter, current, plan, final_review),
                7500,
                0.62,
            )
            candidate = _clean_body(raw)
            if MIN_CHARS <= count_cn_chars(candidate) <= HARD_MAX_CHARS:
                current = candidate
                actions.append("persona_final_pass")
                final_assessment = assess_body(current)
    return current, actions, final_assessment


def read_nwd_body(path: Path) -> str:
    return extract_body(path.read_text(encoding="utf-8"))


def write_nwd_body(path: Path, body: str) -> None:
    text = path.read_text(encoding="utf-8")
    path.write_text(replace_body(text, body), encoding="utf-8")
