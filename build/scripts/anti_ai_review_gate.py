#!/usr/bin/env python3
"""anti_ai_review_gate.py - 内部 Anti-AI 文字评审 Gate。

本模块把已有风格检测、结构统计和黄金法则合并成一个可审计的内部评级：

    一般 / 优秀 / 高级

Gate 只评估文本的规则风险与写作自然度，不声称能证明作者身份，也不把
任何单一检测器的结果当成最终事实。默认不调用网络 API；如果调用方已经
有 DeepSeek 风格检测结果，可以通过 ``style_payload`` 传入，避免重复请求。
"""

from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


SCRIPT_DIR = Path(__file__).resolve().parent
BUILD_DIR = SCRIPT_DIR.parent
PROJECT_ROOT = BUILD_DIR.parent
RULE_PATH = BUILD_DIR / "rules" / "anti_ai_review_gate.json"
CHAPTERS_DIR = BUILD_DIR / "content" / "chapters"
RULES_DIR = BUILD_DIR / "rules"
if str(RULES_DIR) not in sys.path:
    sys.path.insert(0, str(RULES_DIR))


@dataclass
class ReviewGateResult:
    gate: str
    level: str
    risk_score: int
    naturalness_score: int
    golden_compliance: float
    high_severity_violations: int
    critical_violations: int
    structure: Dict[str, Any] = field(default_factory=dict)
    evidence: List[str] = field(default_factory=list)
    next_action: str = ""
    config_version: str = "v1.0.0"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _load_config(path: Path = RULE_PATH) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _value(value: Any, default: str = "") -> Any:
    return getattr(value, "value", value) if value is not None else default


def _clamp(value: float, low: float = 0, high: float = 100) -> int:
    return int(round(max(low, min(high, value))))


def _sentences(text: str) -> List[str]:
    return [item.strip() for item in re.split(r"[。！？!?；;\n]+", text) if item.strip()]


def _paragraphs(text: str) -> List[str]:
    return [item.strip() for item in re.split(r"\n\s*\n", text) if item.strip()]


def _cn_ngrams(text: str, size: int = 2) -> List[str]:
    compact = re.sub(r"[^\u4e00-\u9fff]", "", text)
    return [compact[index:index + size] for index in range(max(0, len(compact) - size + 1))]


def _structure_signals(text: str) -> Tuple[Dict[str, Any], List[str]]:
    sentences = _sentences(text)
    paragraphs = _paragraphs(text)
    lengths = [len(sentence) for sentence in sentences if sentence]
    evidence: List[str] = []

    if len(lengths) < 5:
        return {
            "sentence_count": len(lengths),
            "paragraph_count": len(paragraphs),
            "sentence_length_mean": round(statistics.mean(lengths), 2) if lengths else 0,
            "sentence_length_cv": None,
            "bigram_diversity": None,
            "duplicate_sentence_ratio": None,
            "structure_score": 50,
        }, ["文本样本过短，结构统计仅作参考"]

    mean = statistics.mean(lengths)
    deviation = statistics.pstdev(lengths)
    coefficient = deviation / mean if mean else 0
    # 句长完全均匀和极端跳变都不理想；0.25~0.85 作为较宽松的自然区间。
    burstiness = _clamp(100 - abs(coefficient - 0.52) * 135)

    ngrams = _cn_ngrams(text, 2)
    diversity = len(set(ngrams)) / len(ngrams) if ngrams else 0.5
    diversity_score = _clamp(diversity * 100)

    normalized = [re.sub(r"\s+", "", sentence) for sentence in sentences]
    duplicate_ratio = 1 - (len(set(normalized)) / len(normalized))
    repetition_score = _clamp(100 - duplicate_ratio * 100)

    structure_score = _clamp(
        burstiness * 0.45 + diversity_score * 0.35 + repetition_score * 0.20
    )

    if coefficient < 0.18:
        evidence.append(f"句长波动偏低（CV={coefficient:.2f}），存在节奏均匀风险")
    elif coefficient > 1.15:
        evidence.append(f"句长波动过高（CV={coefficient:.2f}），建议人工检查断裂感")
    if diversity < 0.42:
        evidence.append(f"二字片段多样性偏低（{diversity:.2f}）")
    if duplicate_ratio > 0.12:
        evidence.append(f"重复句比例偏高（{duplicate_ratio:.2f}）")

    return {
        "sentence_count": len(lengths),
        "paragraph_count": len(paragraphs),
        "sentence_length_mean": round(mean, 2),
        "sentence_length_cv": round(coefficient, 3),
        "bigram_diversity": round(diversity, 3),
        "duplicate_sentence_ratio": round(duplicate_ratio, 3),
        "structure_score": structure_score,
    }, evidence


def _style_signals(style_payload: Any) -> Tuple[int, int, int, List[str]]:
    if not style_payload:
        return 0, 0, 0, ["未提供风格检测结果"]

    violations = list(getattr(style_payload, "violations", None) or [])
    raw_risk = getattr(style_payload, "riskScore", 0) or 0
    risk_score = _clamp(float(raw_risk))
    high = 0
    critical = 0
    names: List[str] = []
    for violation in violations:
        severity = str(_value(getattr(violation, "severity", "medium"))).lower()
        if severity == "high":
            high += 1
        elif severity == "critical":
            critical += 1
        name = getattr(violation, "ruleName", None) or getattr(violation, "ruleId", None)
        if name and name not in names:
            names.append(str(name))

    evidence = [f"风格风险分={risk_score}/100，违规={len(violations)}，高危={high}，严重={critical}"]
    if names:
        evidence.append("命中规则：" + "、".join(names[:5]))
    return risk_score, high, critical, evidence


def _golden_signals(text: str) -> Tuple[float, List[str]]:
    try:
        from golden_rules import GoldenRulesValidator
    except ImportError:
        try:
            from build.rules.golden_rules import GoldenRulesValidator
        except ImportError:
            return 0.5, ["黄金法则模块不可用，合规率按中性值处理"]

    try:
        validator = GoldenRulesValidator(text)
        violations = validator.validate()
        compliance = float(validator.get_rules_compliance_rate())
        if violations:
            names = sorted({item.rule_name for item in violations})
            return compliance, [f"黄金法则合规率={compliance:.2f}，命中：" + "、".join(names)]
        return compliance, [f"黄金法则合规率={compliance:.2f}"]
    except Exception as exc:
        return 0.5, [f"黄金法则检查异常：{exc}"]


def evaluate_text(
    text: str,
    *,
    style_payload: Any = None,
    config: Optional[Dict[str, Any]] = None,
) -> ReviewGateResult:
    """评估一段正文并返回可序列化的内部 Gate 结果。"""
    config = config or _load_config()
    if style_payload is None:
        try:
            from deepseek_style_integration import dry_run_style_check
            style_payload = dry_run_style_check(text)
        except ImportError:
            style_payload = None

    risk_score, high, critical, style_evidence = _style_signals(style_payload)
    structure, structure_evidence = _structure_signals(text)
    golden_compliance, golden_evidence = _golden_signals(text)
    structure_score = int(structure.get("structure_score", 50))
    naturalness_score = _clamp(
        (100 - risk_score) * 0.55
        + structure_score * 0.30
        + golden_compliance * 100 * 0.15
    )

    block_config = config["block"]
    evidence = style_evidence + structure_evidence + golden_evidence
    is_blocked = (
        risk_score >= block_config["risk_score"]
        or critical >= block_config["critical_violation_count"]
        or naturalness_score < block_config["min_naturalness_score"]
    )

    selected_level = "一般"
    for level in ("高级", "优秀", "一般"):
        threshold = config["levels"][level]
        if (
            risk_score <= threshold["max_risk_score"]
            and naturalness_score >= threshold["min_naturalness_score"]
            and golden_compliance >= threshold["min_golden_compliance"]
            and high <= threshold.get("max_high_severity_violations", 999)
            and len(text) >= threshold.get("min_text_chars", 0)
            and structure.get("sentence_count", 0) >= threshold.get("min_sentence_count", 0)
        ):
            selected_level = level
            break

    if is_blocked:
        gate = "BLOCKED"
        next_action = "返工：优先处理高危风格规则、结构重复或黄金法则违规，再重新评审。"
    elif selected_level == "高级":
        gate = "ADVANCED_REVIEW"
        next_action = "进入高级人工复审；确认人物声音、事实一致性和创作意图后方可定稿。"
    elif selected_level == "优秀":
        gate = "HUMAN_REVIEW"
        next_action = "进入人工复审；重点确认语气、细节和本章钩子。"
    else:
        gate = "GENERAL_REVIEW"
        next_action = "允许继续内部流程，但必须完成一轮人工润色和复评。"

    return ReviewGateResult(
        gate=gate,
        level=selected_level,
        risk_score=risk_score,
        naturalness_score=naturalness_score,
        golden_compliance=round(golden_compliance, 2),
        high_severity_violations=high,
        critical_violations=critical,
        structure=structure,
        evidence=evidence,
        next_action=next_action,
        config_version=str(config.get("version", "unknown")),
    )


def evaluate_chapter_file(path: Path) -> ReviewGateResult:
    text = path.read_text(encoding="utf-8")
    body_match = re.search(r"\[Body\]\s*(.*)", text, flags=re.DOTALL)
    body = body_match.group(1).strip() if body_match else text
    return evaluate_text(body)


def _chapter_number(path: Path) -> int:
    match = re.search(r"ch(\d+)", path.name.lower())
    return int(match.group(1)) if match else 0


def _iter_chapters(chapters: Optional[str]) -> Iterable[Path]:
    paths = sorted(CHAPTERS_DIR.glob("ch*.nwd"), key=_chapter_number)
    if not chapters:
        return paths
    selected: set[int] = set()
    for item in chapters.split(","):
        if "-" in item:
            start, end = (int(value) for value in item.split("-", 1))
            selected.update(range(start, end + 1))
        else:
            selected.add(int(item))
    return [path for path in paths if _chapter_number(path) in selected]


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Novel 内部 Anti-AI 文字评审 Gate")
    parser.add_argument("--chapters", help="章节范围，例如 21-25 或 21,23")
    parser.add_argument("--file", type=Path, help="直接评审一个 .nwd 或文本文件")
    parser.add_argument("--json", action="store_true", help="输出 JSON 结果")
    parser.add_argument("--self-test", action="store_true", help="运行内置自测")
    args = parser.parse_args()

    if args.self_test:
        sample = "他停了一下。窗外的雨忽然大了起来。\n\n‘先吃饭。’陈默把碗推过去，自己却没有动筷子。"
        result = evaluate_text(sample)
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
        return

    if args.file:
        result = evaluate_chapter_file(args.file)
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2) if args.json else f"{args.file.name}: {result.level} / {result.gate} / {result.naturalness_score}")
        return

    paths = list(_iter_chapters(args.chapters))
    if not paths:
        parser.error("未找到章节文件")
    results = []
    for path in paths:
        result = evaluate_chapter_file(path)
        results.append({"chapter": _chapter_number(path), **result.to_dict()})
        print(f"ch{_chapter_number(path):03d} | {result.level:>2} | {result.gate:<16} | naturalness={result.naturalness_score:>3} | risk={result.risk_score:>3}")
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
