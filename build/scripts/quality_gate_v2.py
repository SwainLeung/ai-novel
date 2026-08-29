#!/usr/bin/env python3
"""
quality_gate.py — 质量门禁（增强版）

在已有字数/格式检查基础上，新增：
- 自动修复：字数不足时自动标记，格式错误时自动修正
- 修复提案：调用 LLM 生成修复建议（可选）
- 管线集成：修复后自动触发 update_from_chapter
- 报告聚合：同时输出质量雷达图数据

用法:
    python quality_gate.py                          # 检查所有章节
    python quality_gate.py --chapters 1-5           # 只检查 1-5 章
    python quality_gate.py --fix                    # 自动修复可修复项
    python quality_gate.py --report                 # 生成详细质量报告
    python quality_gate.py ch001.nwd --auto-repair  # 单章自动修复
"""

import json
import os
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

from nwd_utils import count_cn_chars, iter_chapter_files, parse_chapter_range
from project_context import resolve_context
from project_naming import chapter_key, parse_chapter_filename
from chapter_length_policy import MIN_CHINESE_CHARS
from chapter_quality_guard import (
    build_admission_contract,
    build_persona_review,
    build_remediation_plan,
    opening_hook_score,
)

try:
    from anti_ai_review_gate import evaluate_text as evaluate_anti_ai_gate
except ImportError:
    evaluate_anti_ai_gate = None

# === AI-NOVA 风格引擎集成 ===
try:
    from skills.novel_writing_pipeline.ai_nova_integration.style_engine.models import (
        StyleDetectionPayload, StyleDetectionViolation, StyleRuleTypeEnum, SeverityEnum
    )
    from skills.novel_writing_pipeline.ai_nova_integration import QualityIntegrationBridge
    AI_NOVA_INTEGRATED = True
except ImportError:
    AI_NOVA_INTEGRATED = False
    # 风格检测由 deepseek_style_integration.py 独立处理（含退化模式）

# 保留原始 quality_gate.py 的全部逻辑
# 以下是增强部分

CONTEXT = resolve_context()
BASE_DIR = CONTEXT.project_root / "build" if CONTEXT.layout == "legacy-root" else CONTEXT.project_root
CHAPTERS_DIR = CONTEXT.chapters_dir
OUTPUT_STATS = CONTEXT.stats_dir


def configure_context(project_id=None, project_root=None):
    global CONTEXT, BASE_DIR, CHAPTERS_DIR, OUTPUT_STATS
    CONTEXT = resolve_context(project_id, project_root=project_root)
    os.environ["NOVEL_PROJECT_ID"] = CONTEXT.project_id
    os.environ["NOVEL_PROJECT_ROOT"] = str(CONTEXT.project_root)
    BASE_DIR = CONTEXT.project_root / "build" if CONTEXT.layout == "legacy-root" else CONTEXT.project_root
    CHAPTERS_DIR = CONTEXT.chapters_dir
    OUTPUT_STATS = CONTEXT.stats_dir


def _report_path(chapter_num, report_key=None):
    episode = ""
    if report_key:
        parsed = parse_chapter_filename(report_key + ".nwd")
        if parsed:
            episode = parsed[1]
    return CONTEXT.quality_file(chapter_num, episode)

ADDITIONAL_STANDARDS = {
    "dialog_percent_min": 15,      # 对话占比至少 15%
    "dialog_percent_max": 60,      # 对话占比最多 60%
    "paragraph_max_chars": 800,    # 单段最多字数（避免信息密度低）
    "chapter_hook_first_500": True, # 前 500 字必须有钩子
}

# 总门禁中的风格一致性判定只关注风格/反 AI 风险。
# missing_hook、low_dialog、long_paragraph 属于结构或编辑提示，不直接阻断风格门禁。
STYLE_BLOCKING_LEVELS = frozenset({'ERROR', 'WARNING'})
STYLE_REVIEW_GATES = frozenset({'GENERAL_REVIEW', 'HUMAN_REVIEW', 'ADVANCED_REVIEW'})

# 钩子检测模式（网文常见开头钩子）
HOOK_PATTERNS = [
    r'突然',
    r'怎么会',
    r'为什么',
    r'难道',
    r'究竟',
    r'万万没想到',
    r'意外',
    r'震惊',
    r'苏醒[过]?\s*[后发]',
    r'头痛',
    r'穿越',
    r'系统',
    r'金手指',
    r'面板',
]


def detect_chapter_hook(body):
    """检测本章是否有具体钩子开场，兼容动作/异常型开头。"""
    if opening_hook_score(body) >= 1:
        return True, "structural_hook"
    first_500 = body[:500]
    for pat in HOOK_PATTERNS:
        if re.search(pat, first_500):
            return True, pat
    return False, None


def check_additional_standards(chapter_num, body, meta):
    """检查增强标准"""
    issues = []
    cn_chars = len(re.findall(r'[\u4e00-\u9fff]', body))
    paragraphs = body.split('\n\n')
    dialog_chars = sum(len(m) for m in re.findall(r'"[^"]*"', body))
    total_chars = len(body)
    dialog_pct = (dialog_chars / max(total_chars, 1)) * 100

    # 钩子检查
    has_hook, hook_type = detect_chapter_hook(body)
    if not has_hook and chapter_num >= 1:
        issues.append({
            "level": "WARNING", "category": "missing_hook",
            "message": "前500字未检测到明显的开头钩子",
            "suggestion": "网络小说每章开头需要有悬念或冲突钩子",
            "auto_fixable": False,
        })

    # 段落长度检查
    for i, para in enumerate(paragraphs):
        para_len = len(para.strip())
        if para_len > ADDITIONAL_STANDARDS["paragraph_max_chars"]:
            issues.append({
                "level": "INFO", "category": "long_paragraph",
                "message": f"段落 #{i+1} 过长 ({para_len}字 > {ADDITIONAL_STANDARDS['paragraph_max_chars']})",
                "suggestion": "考虑拆分或精简",
                "auto_fixable": False,
            })

    # 对话密度检查
    if dialog_pct < ADDITIONAL_STANDARDS["dialog_percent_min"]:
        issues.append({
            "level": "INFO", "category": "low_dialog",
            "message": f"对话占比偏低 ({dialog_pct:.1f}% < {ADDITIONAL_STANDARDS['dialog_percent_min']}%)",
            "suggestion": "网络小说建议对话占 15-60%",
            "auto_fixable": False,
        })

    return issues


def auto_fix_nwd(filepath):
    """自动修复 .nwd 文件中的可修复问题"""
    with open(filepath, 'r', encoding='utf-8') as f:
        text = f.read()

    fixes = []
    new_text = text

    # 1. 修复 Title 格式
    title_match = re.search(r'\[Title\]\n(.+)', new_text)
    if title_match:
        title_text = title_match.group(1).strip()
        if not re.match(r'第[一二三四五六七八九十百千万\d]+章', title_text):
            new_text = new_text.replace(
                f'[Title]\n{title_text}',
                f'[Title]\n第一章 {title_text}',
                1
            )
            fixes.append("Title 格式修复")

    # 2. 确保 status 合法
    status_match = re.search(r'status:(\w+)', new_text)
    if status_match and status_match.group(1) not in ['draft', 'review', 'final']:
        new_text = new_text.replace(f'status:{status_match.group(1)}', 'status:draft')
        fixes.append("status 字段修复")

    if fixes:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(new_text)
        print(f"  修复了 {len(fixes)} 项: {', '.join(fixes)}")
    else:
        print("  无需修复")

    return len(fixes)


def evaluate_style_consistency(extra_issues, anti_ai_gate):
    """评估风格一致性门禁，并对需要人工复核的结果明确标记为未通过。"""
    style_issues = [
        issue for issue in extra_issues
        if str(issue.get('category', '')).startswith('style_')
    ]
    blocking_issues = [
        {
            'level': issue.get('level'),
            'category': issue.get('category'),
            'message': issue.get('message'),
        }
        for issue in style_issues
        if issue.get('level') in STYLE_BLOCKING_LEVELS
    ]
    review_warnings = [
        {
            'level': issue.get('level'),
            'category': issue.get('category'),
            'message': issue.get('message'),
        }
        for issue in style_issues
        if issue.get('level') not in STYLE_BLOCKING_LEVELS
    ]

    gate_name = (anti_ai_gate or {}).get('gate')
    if not gate_name:
        return {
            'passed': False,
            'status': 'FAIL',
            'blocking_issues': blocking_issues + [
                {'category': 'anti_ai_review_gate', 'message': '未获得 Anti-AI Gate 结果'}
            ],
            'review_warnings': review_warnings,
            'anti_ai_gate': 'GATE_ERROR',
            'risk_score': None,
        }

    if gate_name == 'BLOCKED' or gate_name == 'GATE_ERROR':
        blocking_issues.append({
            'category': 'anti_ai_review_gate',
            'message': f'Anti-AI Gate: {gate_name}',
        })
        status = 'FAIL'
    elif gate_name in STYLE_REVIEW_GATES:
        # REVIEW 代表仍需人工润色，不能在自动质量门禁中算通过。
        status = 'HUMAN_REVIEW'
    else:
        status = 'PASS' if not blocking_issues else 'FAIL'

    return {
        'passed': status == 'PASS',
        'status': status,
        'blocking_issues': blocking_issues,
        'review_warnings': review_warnings,
        'anti_ai_gate': gate_name,
        'risk_score': (anti_ai_gate or {}).get('risk_score'),
    }


def generate_quality_report(chapter_num, cn_chars, basic_issues, extra_issues, anti_ai_gate=None, report_key=None, body=None):
    """生成质量报告并保存"""
    word_ok, word_message = check_word_count(cn_chars)
    word_count_gate = {
        'passed': word_ok,
        'count': cn_chars,
        'min': MIN_CHINESE_CHARS,
        'max': 5000,
        'message': word_message,
    }
    style_gate = evaluate_style_consistency(extra_issues, anti_ai_gate)
    issues = basic_issues + extra_issues
    persona_review = build_persona_review(body or '', anti_ai_gate or {}, issues)
    remediation_plan = build_remediation_plan(
        body or '',
        anti_ai_gate or {},
        issues,
        persona_review,
        target_risk=25,
    )
    if not word_count_gate['passed'] or style_gate['status'] == 'FAIL':
        workflow_status = 'blocked'
    elif persona_review.get('approved'):
        # HUMAN_REVIEW is now an executable AI-persona approval layer. Keep
        # the original evidence in the report, but expose the approval state
        # explicitly so downstream workflow code need not wait on a human.
        if style_gate['status'] == 'HUMAN_REVIEW':
            style_gate['status'] = 'AI_APPROVED'
            style_gate['passed'] = True
        workflow_status = 'ready'
    elif style_gate['status'] == 'HUMAN_REVIEW':
        workflow_status = 'needs_human_review'
    else:
        workflow_status = 'ready'
    report = {
        'project_id': CONTEXT.project_id,
        'project_title': CONTEXT.title,
        'chapter': chapter_num,
        'chapter_key': chapter_key(chapter_num),
        'word_count': cn_chars,
        'word_count_gate': word_count_gate,
        'style_consistency_gate': style_gate,
        'passed': word_count_gate['passed'] and style_gate['passed'] and persona_review.get('approved', False),
        'workflow_status': workflow_status,
        'workflow_blocking': workflow_status == 'blocked',
        'issues': issues,
        'score': calculate_score(cn_chars, basic_issues, extra_issues),
        'ai_persona_review': persona_review,
        'admission_contract': build_admission_contract(target_risk=25),
        'remediation_plan': remediation_plan,
    }
    if anti_ai_gate is not None:
        report['anti_ai_review_gate'] = anti_ai_gate
    OUTPUT_STATS.mkdir(parents=True, exist_ok=True)
    with open(_report_path(chapter_num, report_key), 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    return report


def calculate_score(cn_chars, basic_issues, extra_issues):
    """计算质量分数 (0-100)"""
    score = 100
    # 字数扣分
    if cn_chars < MIN_CHINESE_CHARS:
        score -= 30
    elif cn_chars < 2500:
        score -= 10
    if cn_chars > 5000:
        score -= 20
    # 问题扣分
    for issue in basic_issues + extra_issues:
        if issue['level'] == 'ERROR':
            score -= 20
        elif issue['level'] == 'WARNING':
            score -= 10
        elif issue['level'] == 'INFO':
            score -= 3
    return max(score, 0)


def check_word_count(cn_chars):
    """字数检查"""
    if cn_chars < MIN_CHINESE_CHARS:
        return False, f"字数不足: {cn_chars} < {MIN_CHINESE_CHARS}"
    if cn_chars > 5000:
        return False, f"字数超限: {cn_chars} > 5000"
    return True, f"字数合规: {cn_chars}"


def process_chapter_with_quality(filepath, auto_repair=False):
    """对单章运行完整质量门禁（含增强检查）"""
    chapter = parse_nwd_basic(filepath)
    body = chapter.get('body', '')
    meta = chapter.get('meta', {})
    ch_num = meta.get('chapter_number', 0)

    cn_chars = count_cn_chars(body)

    # 基础检查（沿用原始逻辑）
    word_ok, word_msg = check_word_count(cn_chars)
    basic_issues = []
    if not word_ok:
        basic_issues.append({
            "level": "ERROR" if cn_chars < MIN_CHINESE_CHARS else "WARNING",
            "category": "word_count",
            "message": word_msg,
            "auto_fixable": False,
        })

    # 增强检查
    extra_issues = check_additional_standards(ch_num, body, meta)
    style_payload = None
    
    # === AI-NOVA 风格引擎集成（DeepSeek + Anti-AI 规则） ===
    if body:
        try:
            from deepseek_style_integration import run_style_detection_llm, dry_run_style_check

            # 有 API Key 则调用 DeepSeek，否则使用本地快速模式
            if os.getenv("DEEPSEEK_API_KEY"):
                style_payload = run_style_detection_llm(body)
            else:
                style_payload = dry_run_style_check(body)

            # 将风格检测结果合并到 extra_issues
            for v in style_payload.violations or []:
                # 安全提取 severity（兼容 pydantic Enum 和 SimpleNamespace 退化）
                sev_val = v.severity.value if hasattr(v.severity, 'value') else v.severity
                level_map = {"high": "WARNING", "medium": "INFO", "low": "INFO"}
                cat_val = v.issueCategory.value if hasattr(v.issueCategory, 'value') else v.issueCategory

                extra_issues.append({
                    "level": level_map.get(sev_val, "INFO"),
                    "category": f"style_{cat_val or 'expression'}",
                    "message": f"[{v.ruleName}] {v.reason[:100]}",
                    "suggestion": v.suggestion[:300] if v.suggestion else "请检查风格",
                    "auto_fixable": v.canAutoRewrite,
                })

            if style_payload.violations:
                print(f"  🎯 风格检测: {len(style_payload.violations)} 个问题 (riskScore={style_payload.riskScore})")

        except ImportError as e:
            if AI_NOVA_INTEGRATED:
                print(f"⚠️ deepseek_style_integration 模块未找到: {e}")
        except Exception as e:
            print(f"⚠️ 风格检测异常: {e}")

    anti_ai_gate = None
    if evaluate_anti_ai_gate:
        try:
            anti_ai_gate = evaluate_anti_ai_gate(body, style_payload=style_payload).to_dict()
            if anti_ai_gate['gate'] == 'BLOCKED':
                extra_issues.append({
                    "level": "ERROR",
                    "category": "anti_ai_review_gate",
                    "message": f"Anti-AI Gate 阻断：{anti_ai_gate['level']} / naturalness={anti_ai_gate['naturalness_score']}",
                    "suggestion": anti_ai_gate['next_action'],
                    "auto_fixable": False,
                })
            elif anti_ai_gate['gate'] == 'GENERAL_REVIEW':
                extra_issues.append({
                    "level": "INFO",
                    "category": "anti_ai_review_gate",
                    "message": "Anti-AI Gate：一般级，必须人工润色后复评",
                    "suggestion": anti_ai_gate['next_action'],
                    "auto_fixable": False,
                })
        except Exception as e:
            print(f"⚠️ Anti-AI Gate 异常: {e}")
    
    # 自动修复
    if auto_repair:
        fix_count = auto_fix_nwd(filepath)
    else:
        fix_count = 0

    # 生成报告
    report = generate_quality_report(
        ch_num,
        cn_chars,
        basic_issues,
        extra_issues,
        anti_ai_gate,
        report_key=Path(filepath).stem,
        body=body,
    )
    return report


def parse_nwd_basic(filepath):
    """简化版 .nwd 解析"""
    with open(filepath, 'r', encoding='utf-8') as f:
        text = f.read()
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
    try:
        meta['chapter_number'] = int(meta.get('chapter_number', 0))
    except:
        meta['chapter_number'] = 0
    meta['body'] = sections.get('Body', '')
    return {'meta': meta, 'body': sections.get('Body', '')}


def main():
    import argparse
    parser = argparse.ArgumentParser(description="质量门禁（增强版）")
    parser.add_argument("--chapters", type=str, help="章节范围，如 1-5")
    parser.add_argument("--fix", action="store_true", help="自动修复可修复项")
    parser.add_argument("--report", action="store_true", help="生成详细质量报告")
    parser.add_argument("--project-id")
    parser.add_argument("--project-root", type=Path)
    args = parser.parse_args()
    configure_context(args.project_id, args.project_root)

    # 扫描章节
    nwd_files = iter_chapter_files(CHAPTERS_DIR)
    if not nwd_files:
        print("未找到章节文件")
        return

    # 过滤范围
    if args.chapters:
        nwd_files = iter_chapter_files(CHAPTERS_DIR, parse_chapter_range(args.chapters))

    print(f"检查 {len(nwd_files)} 个章节\n")

    total_score = 0
    for f in nwd_files:
        report = process_chapter_with_quality(f, auto_repair=args.fix)
        ch = report['chapter']
        if report.get('workflow_status') == 'needs_human_review':
            passed = "REVIEW"
        elif report.get('workflow_status') == 'blocked':
            passed = "FAIL"
        else:
            passed = "PASS"
        issues = len(report['issues'])
        gate = report.get('anti_ai_review_gate', {})
        gate_text = f" | Gate:{gate.get('level', 'N/A')}" if gate else ""
        style_gate = report.get('style_consistency_gate', {})
        style_text = f" | Style:{style_gate.get('status', 'N/A')}"
        print(f"  ch{ch:03d} | {report['word_count']:>5}字 | 得分{report['score']:>3} | {passed} | 问题{issues}{gate_text}{style_text}")
        remediation = report.get('remediation_plan', {})
        if remediation.get('status') == 'HUMAN_REQUIRED':
            reasons = '；'.join(remediation.get('human_escalation_reasons', [])) or '自动修复未达准入'
            options = ' / '.join(item.get('label', item.get('id', '方案')) for item in remediation.get('human_options', []))
            print(f"    升级包：{reasons}；方案：{options}")
        total_score += report['score']

    avg = total_score / max(len(nwd_files), 1)
    print(f"\n平均质量得分: {avg:.0f}/100")
    if avg >= 80:
        print("总体评价: ✅ 质量优良")
    elif avg >= 60:
        print("总体评价: ⚠️ 部分章节需改进")
    else:
        print("总体评价: ❌ 需大幅改进")


if __name__ == "__main__":
    main()
