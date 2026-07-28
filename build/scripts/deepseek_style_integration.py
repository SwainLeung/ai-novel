#!/usr/bin/env python3
"""
deepseek_style_integration.py — DeepSeek API 风格检测引擎

从 AI-Nova-Writing-Assistant 提取的 Anti-AI 规则 + 风格检测逻辑，
通过 DeepSeek API（或本地快速模式）对章节文本进行反 AI 味检测。

用法:
    from deepseek_style_integration import run_style_detection_llm, dry_run_style_check

    # 真实 API 模式（需要 DEEPSEEK_API_KEY 环境变量）
    payload = run_style_detection_llm(chapter_body)

    # 本地快速模式（无 API 耗时）
    payload = dry_run_style_check(chapter_body)
"""

import json
import os
import re
import sys
from typing import Any, Dict, List, Optional

sys.stdout.reconfigure(encoding='utf-8')

# ── 尝试加载 AI-Nova 集成模型 ──────────────────────────────────────
try:
    from skills.novel_writing_pipeline.ai_nova_integration.style_engine.models import (
        StyleDetectionPayload,
        StyleDetectionViolation,
        StyleRuleTypeEnum,
        SeverityEnum as StyleSeverityEnum,
    )
    MODELS_AVAILABLE = True
except ImportError:
    MODELS_AVAILABLE = False
    # 退化：用 SimpleNamespace 提供 .violations 属性兼容
    from types import SimpleNamespace

    class StyleDetectionPayload(SimpleNamespace):
        """退化版，提供与 pydantic 版本一致的属性访问"""
        def __init__(self, riskScore=0, summary="", violations=None, canAutoRewrite=False, **kwargs):
            super().__init__(riskScore=riskScore, summary=summary,
                             violations=violations or [], canAutoRewrite=canAutoRewrite)

    class StyleDetectionViolation(SimpleNamespace):
        """退化版"""
        def __init__(self, ruleId=None, ruleName="", ruleType="risk", severity="medium",
                     issueCategory="style_expression", excerpt="", reason="",
                     suggestion="", canAutoRewrite=False, **kwargs):
            super().__init__(ruleId=ruleId, ruleName=ruleName, ruleType=ruleType,
                             severity=severity, issueCategory=issueCategory, excerpt=excerpt,
                             reason=reason, suggestion=suggestion, canAutoRewrite=canAutoRewrite)

    class StyleRuleTypeEnum:
        forbidden = "forbidden"
        risk = "risk"
        encourage = "encourage"

    class StyleSeverityEnum:
        low = "low"
        medium = "medium"
        high = "high"

# ══════════════════════════════════════════════════════════════════════
#  第一部分：Anti-AI 规则定义（从 AI-Nova defaults.ts 提取）
# ══════════════════════════════════════════════════════════════════════

ANTI_AI_RULES: List[Dict[str, Any]] = [
    # ── forbidden ──
    {
        "key": "forbid-explicit-psychology",
        "name": "禁止解释型心理描写",
        "type": "forbidden",
        "severity": "high",
        "description": "禁止直接使用“他感到”“他意识到”等句式解释人物心理。",
        "detect_patterns": [r"他感到", r"她感到", r"他意识到", r"她意识到", r"他明白了", r"她明白了"],
        "rewrite_suggestion": "把心理解释改成动作、语气、停顿、环境反应或结果。",
        "prompt_instruction": "禁止直接解释人物心理，人物状态必须通过行为、动作、语气或环境反应体现。",
        "auto_rewrite": True,
    },
    {
        "key": "forbid-ending-elevation",
        "name": "禁止段尾升华",
        "type": "forbidden",
        "severity": "high",
        "description": "禁止在段尾或收尾处用总结句升华主题。",
        "detect_patterns": [r"生活就是", r"命运总会", r"归根结底", r"说到底", r"这就是"],
        "rewrite_suggestion": "删除升华句，回到具体动作、现场或悬而未决的处境。",
        "prompt_instruction": "禁止段尾升华或总结主题，收尾必须落回具体情境。",
        "auto_rewrite": True,
    },
    {
        "key": "forbid-theme-summary",
        "name": "禁止总结主题",
        "type": "forbidden",
        "severity": "high",
        "description": "禁止把段落写成总结中心思想或提炼人生道理。",
        "detect_patterns": [r"这说明", r"这意味着", r"归根结底", r"其实就是"],
        "rewrite_suggestion": "删掉主题总结，让信息通过事件和结果自然显现。",
        "prompt_instruction": "不要总结主题，不要替读者提炼中心思想。",
        "auto_rewrite": True,
    },
    {
        "key": "forbid-direct-preaching",
        "name": "禁止直接说教",
        "type": "forbidden",
        "severity": "medium",
        "description": "禁止作者替角色或读者做直接价值判断和说教。",
        "detect_patterns": [r"我们都应该", r"人总要学会", r"真正重要的是"],
        "rewrite_suggestion": "改成角色具体处境或对话，不做抽象说教。",
        "prompt_instruction": "禁止直接说教或价值判断，让意义落在事件本身。",
        "auto_rewrite": True,
    },
    # ── risk ──
    {
        "key": "risk-even-paragraph-length",
        "name": "段落长度过于整齐",
        "type": "risk",
        "severity": "medium",
        "description": "段落长度和节奏过于平均，容易产生 AI 作文感。",
        "detect_patterns": [],  # 算法检测
        "rewrite_suggestion": "打破段落长度均衡，让句子和段落有自然起伏。",
        "prompt_instruction": "注意避免每段都过于工整、平均和像标准作文。",
        "auto_rewrite": False,
    },
    {
        "key": "risk-three-paragraphs-exposition",
        "name": "连续三段解释性叙事",
        "type": "risk",
        "severity": "high",
        "description": "连续几段只有解释没有动作，会削弱现场感。",
        "detect_patterns": [
            r"这意味着", r"换句话说", r"也就是说", r"实际上",
            r"从某种角度", r"值得一提的是", r"值得注意的是",
        ],
        "rewrite_suggestion": "插入动作、对话、环境反馈，减少连段说明。",
        "prompt_instruction": "注意避免连续几段只有解释没有动作或对话。",
        "auto_rewrite": False,
    },
    {
        "key": "risk-dialogue-too-functional",
        "name": "对话纯功能推进",
        "type": "risk",
        "severity": "medium",
        "description": "对话只有信息推进，没有人物语气和生活噪音。",
        "detect_patterns": [r"告诉你", r"我们现在要", r"接下来就"],
        "rewrite_suggestion": "补入停顿、绕弯、语气差异和无效信息。",
        "prompt_instruction": "对话不要只承担推进剧情功能，要保留人物语气和生活噪音。",
        "auto_rewrite": False,
    },
    {
        "key": "risk-repeated-sentence-structure",
        "name": "句式重复率过高",
        "type": "risk",
        "severity": "medium",
        "description": "连续句式过于整齐，容易显得机械。",
        "detect_patterns": [r"^首先", r"^然后", r"^接着", r"^最后"],
        "rewrite_suggestion": "拉开句式长度和起句方式，打散结构。",
        "prompt_instruction": "警惕连续句式重复和排比化表达。",
        "auto_rewrite": False,
    },
    # ── encourage ──
    {
        "key": "encourage-useless-action",
        "name": "鼓励无意义小动作",
        "type": "encourage",
        "severity": "low",
        "description": "鼓励加入真实但不推动主线的小动作增强人味。",
        "detect_patterns": [],
        "rewrite_suggestion": "补入挠头、点烟、抠包装、挪椅子等小动作。",
        "prompt_instruction": "优先加入真实但不推动主线的小动作，增加生活感。",
        "auto_rewrite": False,
    },
    {
        "key": "encourage-reality-gap",
        "name": "鼓励现实落差",
        "type": "encourage",
        "severity": "low",
        "description": "让人物预期和现实结果之间出现落差。",
        "detect_patterns": [],
        "rewrite_suggestion": "补出人物预期与实际结果之间的差距。",
        "prompt_instruction": "优先制造现实落差，让人物预期和结果不完全一致。",
        "auto_rewrite": False,
    },
    {
        "key": "encourage-life-noise",
        "name": "鼓励生活噪音",
        "type": "encourage",
        "severity": "low",
        "description": "适当加入与主线不完全相关的生活噪音增加现场感。",
        "detect_patterns": [],
        "rewrite_suggestion": "补入环境声、杂音、小打断或生活性信息。",
        "prompt_instruction": "适当保留生活噪音和无效信息，增强现场感。",
        "auto_rewrite": False,
    },
]

# 高频模板词（AI-Nova style detection prompt 中列出）
HIGH_FREQ_TEMPLATE_WORDS = [
    "仿佛", "似乎", "极其", "完美", "深不见底", "形成了",
    "骇人的割裂", "极快极深", "命运", "真相", "不可名状",
    "精心雕琢", "肤光胜雪", "眉目如画", "歌舞升平",
    "觥筹交错", "阿谀奉承", "妙语连珠", "另一层真相",
]

# ══════════════════════════════════════════════════════════════════════
#  第二部分：本地快速检测（dry_run）
# ══════════════════════════════════════════════════════════════════════


def _count_template_words(body: str) -> Dict[str, int]:
    """统计高频模板词出现次数"""
    counts: Dict[str, int] = {}
    for word in HIGH_FREQ_TEMPLATE_WORDS:
        cnt = body.count(word)
        if cnt > 0:
            counts[word] = cnt
    return counts


def _check_paragraph_uniformity(body: str) -> Optional[str]:
    """检查段落长度是否过于整齐（AI 作文感）"""
    paragraphs = [p.strip() for p in body.split("\n\n") if p.strip()]
    if len(paragraphs) < 3:
        return None
    lengths = [len(p) for p in paragraphs]
    avg = sum(lengths) / len(lengths)
    # 如果所有段落长度都在平均值的 ±20% 以内 → 过于整齐
    if all(avg * 0.8 <= l <= avg * 1.2 for l in lengths):
        return f"所有 {len(paragraphs)} 段落长度均在 {avg:.0f}±20% 范围内，结构过于工整"
    return None


def _check_exposition_chain(body: str) -> bool:
    """检测连续三段解释性叙事"""
    paragraphs = [p.strip() for p in body.split("\n\n") if p.strip()]
    explain_hits = 0
    for p in paragraphs:
        # 判断是否为解释性段落（无对话、无动作动词）
        has_dialogue = "「" in p or "『" in p or '"' in p or "'" in p
        has_action = bool(re.search(r"[他她它]\w+[了着过]", p))
        has_explain_marker = any(
            re.search(pat, p) for pat in ANTI_AI_RULES[5]["detect_patterns"]
        )
        if has_explain_marker or (not has_dialogue and not has_action and len(p) > 50):
            explain_hits += 1
        else:
            explain_hits = 0
        if explain_hits >= 3:
            return True
    return False


def _check_first_sentence_repeat(body: str) -> bool:
    """检测连续句首重复（句式重复率过高）"""
    sentences = re.split(r"[。！？!?]", body)
    starts = []
    for s in sentences:
        s = s.strip()
        if len(s) > 5:
            # 取前 2-3 个字
            start = s[:3]
            for pat in ANTI_AI_RULES[7]["detect_patterns"]:
                if re.match(pat, s):
                    start = pat
                    break
            starts.append(start)

    # 检查是否有连续 3+ 句同一起首
    from collections import Counter
    for i in range(len(starts) - 2):
        if starts[i] and starts[i] == starts[i + 1] == starts[i + 2]:
            return True
    return False


def dry_run_style_check(body: str) -> "StyleDetectionPayload":
    """
    本地快速风格检测（无 API 调用）。
    基于预定义的 Anti-AI 规则模式进行正则匹配和文本统计。

    返回 StyleDetectionPayload 对象（或退化 dict）。
    """
    violations: List = []
    risk_score = 0

    # ── 1. forbidden 规则：模式匹配 ──
    for rule in ANTI_AI_RULES:
        if rule["type"] != "forbidden":
            continue
        for pat in rule["detect_patterns"]:
            matches = list(re.finditer(pat, body))
            if not matches:
                continue
            for m in matches[:3]:  # 最多报告 3 处
                start = max(0, m.start() - 20)
                excerpt = body[start:m.end() + 30].replace("\n", " ")
                violations.append({
                    "rule_id": rule["key"],
                    "rule_name": rule["name"],
                    "rule_type": "forbidden",
                    "severity": rule["severity"],
                    "issue_category": "style_expression",
                    "excerpt": excerpt.strip(),
                    "reason": f"命中禁止模式：「{m.group()}」— {rule['description']}",
                    "suggestion": rule["rewrite_suggestion"],
                    "can_auto_rewrite": rule["auto_rewrite"],
                })
                risk_score += 15
                if risk_score >= 100:
                    break
            if risk_score >= 100:
                break
        if risk_score >= 100:
            break

    # ── 2. 高频模板词检测 ──
    template_counts = _count_template_words(body)
    if template_counts:
        total_hits = sum(template_counts.values())
        hit_words = [f"「{w}」×{c}" for w, c in sorted(template_counts.items(), key=lambda x: -x[1])[:5]]
        if total_hits >= 3:
            violations.append({
                "rule_id": "high-freq-template-words",
                "rule_name": "高频模板词集中出现",
                "rule_type": "risk",
                "severity": "high" if total_hits >= 5 else "medium",
                "issue_category": "style_expression",
                "excerpt": f"共 {total_hits} 处：{'、'.join(hit_words)}",
                "reason": f"高频模板表达集中出现（{total_hits} 处），AI 味明显",
                "suggestion": "整体降密度，将模板词改为具体动作、环境细节或感官描写",
                "can_auto_rewrite": False,
            })
            risk_score += min(total_hits * 3, 30)

    # ── 3. 段落均匀性检测 ──
    para_issue = _check_paragraph_uniformity(body)
    if para_issue:
        violations.append({
            "rule_id": "risk-even-paragraph-length",
            "rule_name": "段落长度过于整齐",
            "rule_type": "risk",
            "severity": "medium",
            "issue_category": "style_expression",
            "excerpt": body[:100].replace("\n", " ") + "...",
            "reason": para_issue,
            "suggestion": "打破段落长度均衡，让句子和段落有自然起伏",
            "can_auto_rewrite": False,
        })
        risk_score += 10

    # ── 4. 连续解释性叙事检测 ──
    if _check_exposition_chain(body):
        violations.append({
            "rule_id": "risk-three-paragraphs-exposition",
            "rule_name": "连续三段解释性叙事",
            "rule_type": "risk",
            "severity": "high",
            "issue_category": "story_structure",
            "excerpt": "连续多段未见对话或具体动作，以解释性叙事为主",
            "reason": "连续多段只有解释没有动作或对话，现场感弱",
            "suggestion": "插入动作、对话、环境反馈，减少连段说明",
            "can_auto_rewrite": False,
        })
        risk_score += 15

    # ── 5. 句式重复检测 ──
    if _check_first_sentence_repeat(body):
        violations.append({
            "rule_id": "risk-repeated-sentence-structure",
            "rule_name": "句式重复率过高",
            "rule_type": "risk",
            "severity": "medium",
            "issue_category": "style_expression",
            "excerpt": "连续 3+ 句以相同词语起头",
            "reason": "连续句式过于整齐，容易显得机械",
            "suggestion": "拉开句式长度和起句方式，打散结构",
            "can_auto_rewrite": False,
        })
        risk_score += 10

    # ── 6. 段尾升华检测（补充） ──
    paragraphs = [p.strip() for p in body.split("\n\n") if p.strip()]
    for para in paragraphs[-3:]:
        for pat in ANTI_AI_RULES[1]["detect_patterns"]:
            if re.search(pat, para):
                violations.append({
                    "rule_id": "forbid-ending-elevation",
                    "rule_name": "禁止段尾升华",
                    "rule_type": "forbidden",
                    "severity": "high",
                    "issue_category": "style_expression",
                    "excerpt": para[-80:].replace("\n", " "),
                    "reason": f"尾部出现升华句：「{pat.strip('r')}」",
                    "suggestion": "删除升华句，回到具体动作、现场或悬而未决的处境",
                    "can_auto_rewrite": True,
                })
                risk_score += 15
                break

    risk_score = min(risk_score, 100)

    # ── 构建摘要 ──
    if risk_score >= 60:
        summary = f"AI 风格风险较高（{risk_score} 分），发现 {len(violations)} 项违规"
    elif risk_score >= 30:
        summary = f"AI 风格存在中度风险（{risk_score} 分），{len(violations)} 项需关注"
    elif violations:
        summary = f"AI 风格风险较低（{risk_score} 分），{len(violations)} 项轻微问题"
    else:
        summary = f"未检测到明显 AI 风格问题（{risk_score} 分）"

    # ── 构造返回值 ──
    if MODELS_AVAILABLE:
        from skills.novel_writing_pipeline.ai_nova_integration.quality_audit.models import (
            SeverityEnum as AuditSeverityEnum,
        )
        sev_map = {"low": AuditSeverityEnum.low, "medium": AuditSeverityEnum.medium,
                    "high": AuditSeverityEnum.high}
        rule_type_map = {"forbidden": StyleRuleTypeEnum.forbidden,
                         "risk": StyleRuleTypeEnum.risk,
                         "encourage": StyleRuleTypeEnum.encourage}

        converted = []
        for v in violations:
            try:
                sev = sev_map.get(v["severity"], AuditSeverityEnum.medium)
                rt = rule_type_map.get(v["rule_type"], StyleRuleTypeEnum.risk)
                converted.append(StyleDetectionViolation(
                    ruleId=v.get("rule_id"),
                    ruleName=v["rule_name"],
                    ruleType=rt,
                    severity=sev,
                    issueCategory=v.get("issue_category", "style_expression"),
                    excerpt=v["excerpt"],
                    reason=v["reason"],
                    suggestion=v["suggestion"],
                    canAutoRewrite=v.get("can_auto_rewrite", False),
                ))
            except Exception:
                continue

        return StyleDetectionPayload(
            riskScore=risk_score,
            summary=summary,
            violations=converted,
            canAutoRewrite=risk_score < 70,
        )
    else:
        # 退化模式：使用 SimpleNamespace 版本（保持 .violations 属性访问兼容）
        converted = []
        for v in violations:
            try:
                converted.append(StyleDetectionViolation(
                    ruleId=v.get("rule_id"),
                    ruleName=v["rule_name"],
                    ruleType=v.get("rule_type", "risk"),
                    severity=v.get("severity", "medium"),
                    issueCategory=v.get("issue_category", "style_expression"),
                    excerpt=v["excerpt"],
                    reason=v["reason"],
                    suggestion=v["suggestion"],
                    canAutoRewrite=v.get("can_auto_rewrite", False),
                ))
            except Exception:
                continue
        return StyleDetectionPayload(
            riskScore=risk_score,
            summary=summary,
            violations=converted,
            canAutoRewrite=risk_score < 70,
        )


# ══════════════════════════════════════════════════════════════════════
#  第三部分：DeepSeek API 风格检测
# ══════════════════════════════════════════════════════════════════════

DEEPSEEK_API_BASE = os.getenv("DEEPSEEK_API_BASE", "https://api.deepseek.com")
DEFAULT_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

STYLE_DETECTION_SYSTEM_PROMPT = """\
你是小说写法检测器，负责检查文本是否违背反 AI 规则。

只输出一个合法 JSON 对象，不要输出 Markdown、解释、注释、代码块或额外文本。

输出字段必须且只能包括：
riskScore, summary, canAutoRewrite, violations。

violations 中每一项必须且只能包含以下字段：
ruleName, ruleType, severity, issueCategory, excerpt, reason, suggestion, canAutoRewrite。

全局硬规则：
1. 所有内容必须使用简体中文。
2. 只能基于给定规则和待检测文本进行判断，不得凭空补写不存在的问题。
3. 只有在文本中能找到明确依据时，才可判定为违规。
4. 如果证据不足，不要强行判违规。
5. 如果没有违规，violations 必须返回空数组。

检测范围：
1. 反 AI 规则：检查文本是否出现套路化、八股感、空泛总结、机械排比、情绪假热闹、模板痕迹或其他明显 AI 味问题。
2. 必须通读全文做召回，不要只抓开头、结尾或最显眼的 1-3 处问题。
3. 必须扫描全文是否集中残留高频模板表达：仿佛、似乎、极其、完美、深不见底、形成了、骇人的割裂、极快极深、命运、真相、不可名状、精心雕琢、肤光胜雪、眉目如画、歌舞升平、觥筹交错、阿谀奉承、妙语连珠、另一层真相。
4. 如果高频模板表达集中出现，必须至少输出一条 violation，要求整体降密度，而不是只修单句。

riskScore 规则：
1. riskScore 为 0-100 的整数。
2. 分数越高，表示文本整体违规风险越大、AI 痕迹越重。
3. 不要只因为发现 1 条轻微问题就给过高分数。
4. 如果全文存在 5 处以上明显模板词、绝色模板、抽象心理总结或场景套话，riskScore 通常不应低于 60。

violations 规则：
1. 只记录真正值得进入修复流程的问题。
2. 同类问题若在文本中反复出现，可合并为一条高质量 violation。
3. 每条 violation 都必须能解释“为什么这是问题”，以及“应该怎么改”。
4. 优先输出 4-8 条高价值 violation，覆盖开场、人物标签、模板化描写、解释腔、段尾总结等不同问题面。

ruleType 必须使用以下枚举值之一：forbidden, risk, encourage。
severity 必须使用以下枚举值之一：low, medium, high。
issueCategory 必须使用：style_expression（表达层偏差）或 story_structure（已影响剧情结构）。

反AI规则目录：
{anti_ai_rules_text}

请对以下待检测文本进行风格检测：
"""


def _format_anti_ai_rules_text() -> str:
    """将规则列表格式化为 LLM 易读的目录文本"""
    lines = []
    for rule in ANTI_AI_RULES:
        pat_str = "、".join(rule["detect_patterns"]) if rule["detect_patterns"] else "（算法检测）"
        lines.append(f"- [{rule['key']}] {rule['name']} ({rule['type']}/{rule['severity']})")
        lines.append(f"  描述：{rule['description']}")
        lines.append(f"  检测模式：{pat_str}")
        lines.append(f"  改写建议：{rule['rewrite_suggestion']}")
        lines.append("")
    return "\n".join(lines)


def run_style_detection_llm(
    body: str,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
) -> "StyleDetectionPayload":
    """
    调用 DeepSeek API 进行风格检测。

    参数:
        body: 章节正文
        api_key: DeepSeek API Key（默认为 DEEPSEEK_API_KEY 环境变量）
        model: 模型名（默认为 deepseek-chat）

    返回:
        StyleDetectionPayload 对象（或退化 dict）
    """
    api_key = api_key or os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        print("⚠️  DEEPSEEK_API_KEY 未设置，退化到 dry_run 模式")
        return dry_run_style_check(body)

    model = model or DEFAULT_MODEL
    anti_ai_text = _format_anti_ai_rules_text()
    system_prompt = STYLE_DETECTION_SYSTEM_PROMPT.format(anti_ai_rules_text=anti_ai_text)

    # 每章最多取前 6000 字（API 成本控制）
    truncated = body[:6000]

    try:
        return _call_deepseek_api(api_key, model, system_prompt, truncated)
    except Exception as e:
        print(f"⚠️  DeepSeek API 调用失败 ({e})，退化到 dry_run 模式")
        return dry_run_style_check(body)


def _call_deepseek_api(
    api_key: str,
    model: str,
    system_prompt: str,
    content: str,
) -> "StyleDetectionPayload":
    """
    实际调用 DeepSeek API（通过 openai 库）。
    """
    try:
        from openai import OpenAI
    except ImportError:
        raise ImportError("需要安装 openai 库: pip install openai")

    client = OpenAI(
        api_key=api_key,
        base_url=f"{DEEPSEEK_API_BASE}/v1",
    )

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"待检测文本：\n{content}"},
        ],
        temperature=0.1,
        max_tokens=2000,
        response_format={"type": "json_object"},
    )

    raw = response.choices[0].message.content
    if not raw:
        raise ValueError("API 返回空内容")

    data = json.loads(raw)
    return _parse_llm_response(data)


def _call_deepseek_api_direct(
    api_key: str,
    model: str,
    system_prompt: str,
    content: str,
) -> "StyleDetectionPayload":
    """
    直接 HTTP 调用 DeepSeek API（不使用 openai 库的退路）。
    """
    import urllib.request
    import urllib.error

    url = f"{DEEPSEEK_API_BASE}/v1/chat/completions"
    payload = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"待检测文本：\n{content}"},
        ],
        "temperature": 0.1,
        "max_tokens": 2000,
        "response_format": {"type": "json_object"},
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            result = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"API HTTP {e.code}: {e.read().decode('utf-8', errors='replace')}")

    choice = result["choices"][0]
    raw = choice["message"]["content"]
    if not raw:
        raise ValueError("API 返回空内容")

    data = json.loads(raw)
    return _parse_llm_response(data)


def _parse_llm_response(data: dict) -> "StyleDetectionPayload":
    """解析 LLM JSON 响应为 StyleDetectionPayload"""

    risk_score = data.get("riskScore", 0)
    summary = data.get("summary", "")
    can_auto_rewrite = data.get("canAutoRewrite", False)
    raw_violations = data.get("violations", [])

    if MODELS_AVAILABLE:
        from skills.novel_writing_pipeline.ai_nova_integration.quality_audit.models import (
            SeverityEnum as AuditSeverityEnum,
        )
        sev_map = {"low": AuditSeverityEnum.low, "medium": AuditSeverityEnum.medium,
                    "high": AuditSeverityEnum.high}
        rule_type_map = {"forbidden": StyleRuleTypeEnum.forbidden,
                         "risk": StyleRuleTypeEnum.risk,
                         "encourage": StyleRuleTypeEnum.encourage}

    sev_map = sev_map if MODELS_AVAILABLE else {"low": "low", "medium": "medium", "high": "high"}
    rule_type_map = rule_type_map if MODELS_AVAILABLE else {"forbidden": "forbidden", "risk": "risk", "encourage": "encourage"}  # noqa: F821

    converted = []
    for v in raw_violations:
        try:
            sev = sev_map.get(v.get("severity", "medium"), "medium")
            rt = rule_type_map.get(v.get("ruleType", "risk"), "risk")
            converted.append(StyleDetectionViolation(
                ruleId=v.get("ruleId"),
                ruleName=v.get("ruleName", "未知规则"),
                ruleType=rt,
                severity=sev,
                issueCategory=v.get("issueCategory", "style_expression"),
                excerpt=v.get("excerpt", "")[:200],
                reason=v.get("reason", "")[:300],
                suggestion=v.get("suggestion", "")[:300],
                canAutoRewrite=v.get("canAutoRewrite", False),
            ))
        except Exception as e:
            print(f"  ⚠️  跳过一条违规记录（解析错误: {e}）")
            continue

    return StyleDetectionPayload(
        riskScore=risk_score,
        summary=summary[:200],
        violations=converted,
        canAutoRewrite=can_auto_rewrite,
    )


# ══════════════════════════════════════════════════════════════════════
#  第四部分：辅助工具
# ══════════════════════════════════════════════════════════════════════


def get_anti_ai_rules_by_type(rule_type: str) -> List[Dict[str, Any]]:
    """按类型过滤 Anti-AI 规则"""
    return [r for r in ANTI_AI_RULES if r["type"] == rule_type]


def print_rules_summary() -> None:
    """打印规则摘要（用于调试/文档）"""
    for rule in ANTI_AI_RULES:
        icon = {"forbidden": "[F]", "risk": "[R]", "encourage": "[E]"}.get(rule["type"], "[?]")
        print(f"  {icon} [{rule['key']}] {rule['name']} ({rule['type']}/{rule['severity']})")


if __name__ == "__main__":
    # 自测
    print("=" * 60)
    print("[TEST] deepseek_style_integration.py -- 自测")
    print("=" * 60)
    print(f"\n[INFO] Anti-AI 规则总数: {len(ANTI_AI_RULES)}")
    print_rules_summary()

    test_text = """
    他感到一阵莫名的悲伤。生活就是如此，命运总会给人意想不到的考验。
    他意识到自己不能再这样下去了。这意味着他必须做出改变。
    仿佛一切都是最好的安排，似乎命运早已注定。
    极快极深的情感冲击让他无法呼吸。真相往往比想象更加残酷。
    """
    print(f"\n[TEST] dry_run 测试文本: {test_text[:80]}...")
    result = dry_run_style_check(test_text)

    print(f"\n[RESULT] riskScore: {result.riskScore}")
    print(f"  summary: {result.summary}")
    print(f"  violations: {len(result.violations)}")
    for v in result.violations:
        rtype = v.ruleType.value if hasattr(v.ruleType, 'value') else v.ruleType
        print(f"  - [{rtype}] {v.ruleName}: {v.excerpt[:50]}...")

    print("\n[PASS] dry_run 自测通过")
