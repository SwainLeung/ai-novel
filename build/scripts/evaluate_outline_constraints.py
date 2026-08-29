#!/usr/bin/env python3
"""回测粗纲对正文输出的必要性、充分性、长度、深度和可读性。

这是离线评估，不替代人工编辑。它回答三个问题：
1. 章节有没有遵守长度和粗纲任务；
2. 遵守粗纲后，正文是否真的产生了选择、因果和信息增量；
3. 粗纲约束是否仍不足以保证可读性，需要补充 writer 规则。
"""

from __future__ import annotations

import argparse
import json
import math
import re
import statistics
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List

from chapter_length_policy import MIN_CHINESE_CHARS, count_cn_chars


ROOT = Path(__file__).resolve().parents[2]
CHAPTERS_DIR = ROOT / "build" / "content" / "chapters"
MANIFEST_FILE = ROOT / "build" / "pages" / "story-plan-manifest.json"
OUTPUT_DIR = ROOT / "build" / "output" / "evaluations"

STOPWORDS = {
    "本章", "主角", "必须", "继续", "推进", "出现", "留下", "下一章", "本篇", "阶段",
    "一个", "这个", "那个", "之后", "同时", "因此", "围绕", "结果", "问题", "故事",
}
CHOICE_MARKERS = ("选择", "决定", "答应", "拒绝", "放弃", "承认", "交换", "冒险", "赌", "留下", "离开", "反过来")
CAUSAL_MARKERS = ("因为", "所以", "因此", "导致", "代价", "结果", "于是", "不得不", "却", "但", "才发现", "换来")
INFO_MARKERS = ("发现", "记录", "档案", "编号", "证据", "名字", "坐标", "消息", "名单", "标记", "时间", "记忆", "线索")
COST_MARKERS = ("失去", "受伤", "暴露", "损耗", "代价", "欠下", "追杀", "死亡", "裂缝", "无法")


def read_body(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    match = re.search(r"(?ms)^\[Body\]\s*(.*)$", text)
    return match.group(1).strip() if match else ""


def sentences(body: str) -> List[str]:
    return [item.strip() for item in re.split(r"[。！？!?；;\n]+", body) if item.strip()]


def paragraphs(body: str) -> List[str]:
    return [item.strip() for item in re.split(r"\n\s*\n", body) if item.strip()]


def chinese_terms(text: str) -> List[str]:
    terms: List[str] = []
    for chunk in re.findall(r"[\u4e00-\u9fff]{2,}", text or ""):
        for size in (4, 3, 2):
            terms.extend(chunk[i:i + size] for i in range(max(0, len(chunk) - size + 1)))
    return [term for term in terms if term not in STOPWORDS]


def unique_terms(text: str, limit: int = 18) -> List[str]:
    counts = Counter(chinese_terms(text))
    return [term for term, _ in counts.most_common(limit)]


def ratio_markers(body: str, markers: Iterable[str]) -> int:
    return sum(body.count(marker) for marker in markers)


def readability(body: str) -> Dict[str, Any]:
    sent = sentences(body)
    para = paragraphs(body)
    lengths = [len(item) for item in sent]
    mean = statistics.mean(lengths) if lengths else 0
    cv = statistics.pstdev(lengths) / mean if mean else 0
    normalized = [re.sub(r"\s+", "", item) for item in sent]
    duplicate_ratio = 1 - len(set(normalized)) / len(normalized) if normalized else 0
    max_para = max((len(item) for item in para), default=0)
    dialogue_chars = sum(len(item) for item in re.findall(r"[“\"].*?[”\"]", body, flags=re.S))
    dialogue_ratio = dialogue_chars / max(len(body), 1)
    score = 100
    if cv < 0.18:
        score -= 18
    if cv > 1.15:
        score -= 10
    if duplicate_ratio > 0.12:
        score -= 22
    if max_para > 900:
        score -= 15
    if dialogue_ratio < 0.03:
        score -= 8
    if len(para) < 6:
        score -= 8
    return {
        "sentence_count": len(sent),
        "paragraph_count": len(para),
        "sentence_length_mean": round(mean, 2),
        "sentence_length_cv": round(cv, 3),
        "duplicate_sentence_ratio": round(duplicate_ratio, 3),
        "max_paragraph_chars": max_para,
        "dialogue_ratio": round(dialogue_ratio, 3),
        "score": max(score, 0),
    }


def evaluate_chapter(chapter: int, body: str, plan: Dict[str, Any]) -> Dict[str, Any]:
    plan_text = " ".join(str(plan.get(key, "")) for key in ("title", "core", "hook"))
    anchor_terms = unique_terms(plan_text)
    matched_terms = [term for term in anchor_terms if term in body]
    coverage = len(matched_terms) / max(len(anchor_terms), 1)
    hook_terms = unique_terms(str(plan.get("hook", "")), limit=8)
    hook_matches = [term for term in hook_terms if term in body]

    obligations = plan.get("thread_obligations", []) or []
    obligation_hits = []
    for obligation in obligations:
        name = str(obligation.get("thread_name", ""))
        name_terms = unique_terms(name, limit=5)
        hit = [term for term in name_terms if term in body]
        obligation_hits.append({
            "thread_id": obligation.get("thread_id"),
            "milestones": obligation.get("milestones", obligation.get("milestone", [])),
            "matched_terms": hit,
            "passed": bool(hit) or not name_terms,
        })

    word_count = count_cn_chars(body)
    length_pass = 2000 <= word_count <= 5000
    choice_count = len({marker for marker in CHOICE_MARKERS if marker in body})
    causal_count = len({marker for marker in CAUSAL_MARKERS if marker in body})
    info_count = len({marker for marker in INFO_MARKERS if marker in body})
    cost_count = len({marker for marker in COST_MARKERS if marker in body})
    depth_score = min(100, choice_count * 15 + causal_count * 10 + info_count * 6 + cost_count * 6)
    read = readability(body)
    plan_pass = coverage >= 0.28 and (not obligations or all(item["passed"] for item in obligation_hits))
    depth_pass = depth_score >= 45
    readability_pass = read["score"] >= 70
    sufficient = length_pass and plan_pass and depth_pass and readability_pass

    return {
        "chapter": chapter,
        "word_count": word_count,
        "length_pass": length_pass,
        "plan_coverage": round(coverage, 3),
        "plan_anchor_terms": anchor_terms,
        "plan_matched_terms": matched_terms,
        "hook_coverage": round(len(hook_matches) / max(len(hook_terms), 1), 3),
        "thread_obligations": obligation_hits,
        "choice_signal_count": choice_count,
        "causal_signal_count": causal_count,
        "information_signal_count": info_count,
        "cost_signal_count": cost_count,
        "depth_score": depth_score,
        "depth_pass": depth_pass,
        "readability": read,
        "readability_pass": readability_pass,
        "plan_pass": plan_pass,
        "sufficient": sufficient,
        "necessity_evidence": {
            "has_plan_anchor": bool(matched_terms),
            "has_choice_or_causality": choice_count > 0 and causal_count > 0,
            "has_thread_obligation": bool(obligations),
        },
    }


def evaluate(start: int, end: int) -> Dict[str, Any]:
    manifest = json.loads(MANIFEST_FILE.read_text(encoding="utf-8"))
    plan_by_chapter = {int(item["chapter"]): item for item in manifest.get("chapters", [])}
    results: List[Dict[str, Any]] = []
    missing: List[int] = []
    for chapter in range(start, end + 1):
        path = CHAPTERS_DIR / f"ch{chapter:03d}.nwd"
        if path.exists():
            part_paths = [path]
        else:
            part_paths = sorted(CHAPTERS_DIR.glob(f"ch{chapter:03d}[ab].nwd"))
        if not part_paths:
            missing.append(chapter)
            continue
        part_bodies = [(part.stem, read_body(part)) for part in part_paths]
        combined_body = "\n\n".join(body for _, body in part_bodies)
        result = evaluate_chapter(chapter, combined_body, plan_by_chapter.get(chapter, {}))
        part_counts = {key: count_cn_chars(body) for key, body in part_bodies}
        result["chapter_key"] = path.stem if path.exists() else f"ch{chapter:03d}ab"
        result["parts"] = list(part_counts)
        result["part_word_counts"] = part_counts
        # 拆分章按每一集独立验收，避免合并后因总字数超过 5000 被误判。
        result["word_count"] = sum(part_counts.values())
        result["length_pass"] = all(MIN_CHINESE_CHARS <= value <= 5000 for value in part_counts.values())
        result["sufficient"] = (
            result["length_pass"]
            and result["plan_pass"]
            and result["depth_pass"]
            and result["readability_pass"]
        )
        results.append(result)

    def avg(key: str) -> float:
        values = [item[key] for item in results]
        return round(sum(values) / max(len(values), 1), 3)

    report = {
        "schema_version": "v1.0.0",
        "scope": {"start": start, "end": end},
        "evaluated_count": len(results),
        "missing_chapters": missing,
        "summary": {
            "length_pass": sum(item["length_pass"] for item in results),
            "plan_pass": sum(item["plan_pass"] for item in results),
            "depth_pass": sum(item["depth_pass"] for item in results),
            "readability_pass": sum(item["readability_pass"] for item in results),
            "sufficient": sum(item["sufficient"] for item in results),
            "avg_word_count": avg("word_count"),
            "avg_plan_coverage": avg("plan_coverage"),
            "avg_depth_score": avg("depth_score"),
            "avg_readability_score": round(avg("readability.score"), 3) if False else round(
                sum(item["readability"]["score"] for item in results) / max(len(results), 1), 3
            ),
        },
        "interpretation": {
            "necessity": "若 plan_coverage、choice/causality 或 thread obligation 缺失，正文任务完成度下降，说明这些约束是必要输入。",
            "sufficiency": "若 plan_pass 但 depth_pass/readability_pass 失败，说明粗纲约束本身不足，必须补充正文级长度、因果密度和可读性规则。",
            "next_iteration": [
                "先锁定 2000-5000 中文字符，再以 2400-3800 作为常规目标区间",
                "每章至少出现一次可验证的人物选择和一次因果结果",
                "伏笔任务必须在正文出现可追踪证据，不只在粗纲字段中存在",
                "可读性门禁独立于分数，句式重复或段落过长时不得自动通过",
            ],
        },
        "chapters": results,
    }
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="评估粗纲约束对正文的必要性与充分性")
    parser.add_argument("--start", type=int, default=129)
    parser.add_argument("--end", type=int, default=300)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    report = evaluate(args.start, args.end)
    output = args.output or OUTPUT_DIR / f"outline_constraint_eval_ch{args.start:03d}-{args.end:03d}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(json.dumps({"scope": report["scope"], "evaluated_count": report["evaluated_count"], "missing": len(report["missing_chapters"]), "summary": report["summary"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
