#!/usr/bin/env python3
"""Candidate-only author-feedback learning and 100-chapter lead maintenance.

v2 (2026-09-07): distributional style profile with per-volume segmentation,
revision-delta learning from human edits, observation history in Readiness,
deterministic auto-lead drafts whose skeleton is driven by the learned profile
(opening/closing modes, paragraph mix, sentence-length targets).

Boundaries are unchanged: this module never promotes canon, never writes formal
chapters, learns only from human-edited candidate drafts in the active project,
and uses deterministic, inspectable signals to guide later candidate packets.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
from collections import Counter
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from human_writing_readiness import REQUIRED_FIELDS, _load, _save, brief_hash, readiness_path
from project_context import resolve_context

LEAD = 100
BATCH = 10
HISTORY_LIMIT = 40
KNOWN_ANCHORS = ("梁飞凡", "魏都", "质子府", "蒙面大侠", "福伯", "廷尉", "梁国", "魏国", "恶名值", "善意值")

ACTION_VERBS = ("抬", "按", "拔", "踢", "转", "冲", "砸", "推", "躲", "盯", "站", "走", "落", "抓", "抄", "攥", "挡", "闪")
ENVIRONMENT_MARKERS = ("雨", "灯", "门", "窗", "街", "巷", "墙", "火", "风", "雪", "檐", "城", "铜", "烛", "府", "都", "堂", "案", "纸")
PHYSIOLOGICAL_MARKERS = ("冷汗", "发颤", "发抖", "心跳", "屏住", "喘", "喉", "手心", "青筋", "指尖发", "脸色", "血")
SENSORY_MARKERS = ("闻到", "听见", "听见", "触到", "腥气", "气味", "味道", "声音", "响")
INNER_MARKS = ("心想", "心里", "暗自", "觉得", "想道", "思忖", "脑中", "内心", "意识到", "明白")
SUSPENSE_TAILS = ("还没", "不知", "究竟", "到底", "竟然", "却", "……", "？", "没有追", "没有看")
QUOTE_PAIRS = (("“", "”"), ("\"", "\""), ("'", "'"))


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _sha(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _read(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def _write(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        temporary = Path(handle.name)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _profile_path(context: Any) -> Path:
    return context.workspace_dir / f"{context.project_id}__author-style-profile.json"


def _lead_path(context: Any) -> Path:
    return context.workspace_dir / f"{context.project_id}__candidate-lead-status.json"


def _lead_outline_path(context: Any) -> Path:
    return context.workspace_dir / f"{context.project_id}__auto-lead-candidate-outlines.json"


def _draft_path(context: Any, chapter: int) -> Path | None:
    matches = sorted((context.drafts_dir / "candidates").glob(f"chapter-{chapter:04d}__*.md"))
    return matches[0] if matches else None


def _parse_draft(path: Path) -> tuple[dict[str, str], list[str], str]:
    raw = path.read_text(encoding="utf-8-sig")
    if not raw.startswith("---\n"):
        raise ValueError(f"candidate draft metadata is missing: {path.name}")
    parts = raw.split("---\n", 2)
    if len(parts) != 3:
        raise ValueError(f"candidate draft metadata is malformed: {path.name}")
    metadata: dict[str, str] = {}
    order: list[str] = []
    for line in parts[1].splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        metadata[key] = value.strip()
        order.append(key)
    body = parts[2].strip()
    if body.startswith("# "):
        _, _, body = body.partition("\n")
    return metadata, order, body.strip()


def _write_draft(path: Path, metadata: dict[str, str], order: list[str], body: str) -> None:
    keys = order + [key for key in metadata if key not in order]
    heading = f"# 第{metadata.get('chapter', '')}章 {metadata.get('title', '')}".rstrip()
    rendered = "---\n" + "\n".join(f"{key}: {metadata[key]}" for key in keys) + f"\n---\n\n{heading}\n\n{body.strip()}\n"
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        handle.write(rendered)
        temporary = Path(handle.name)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _clip(value: str, limit: int = 96) -> str:
    value = " ".join(value.split())
    return value[:limit] + ("…" if len(value) > limit else "")


# ---------------------------------------------------------------- statistics

def _percentiles(values: list[float], keys: tuple[str, ...] = ("p25", "p50", "p75")) -> dict[str, float]:
    if not values:
        return {key: 0.0 for key in keys}
    ordered = sorted(values)
    result: dict[str, float] = {}
    for key in keys:
        rank = {"p25": 0.25, "p50": 0.5, "p75": 0.75}[key]
        position = rank * (len(ordered) - 1)
        lower = int(position)
        upper = min(lower + 1, len(ordered) - 1)
        frac = position - lower
        result[key] = round(ordered[lower] * (1 - frac) + ordered[upper] * frac, 1)
    return result


def _stddev(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    mean = sum(values) / len(values)
    return round((sum((value - mean) ** 2 for value in values) / (len(values) - 1)) ** 0.5, 1)


def _quote_content(body: str, open_mark: str = "“", close_mark: str = "”") -> list[str]:
    utterances = []
    for match in re.finditer(re.escape(open_mark) + r"(.*?)" + re.escape(close_mark), body, re.DOTALL):
        content = " ".join(match.group(1).split())
        if content:
            utterances.append(content)
    return utterances


def _paragraph_kind(paragraph: str, has_dialogue: bool) -> str:
    if has_dialogue:
        return "dialogue"
    verbs = sum(paragraph.count(marker) for marker in ACTION_VERBS)
    environment = sum(paragraph.count(marker) for marker in ENVIRONMENT_MARKERS)
    if verbs >= 2:
        return "action"
    if environment >= 1 and len(paragraph) <= 90:
        return "description"
    return "narration"


def _opening_mode(paragraphs: list[str]) -> str:
    if not paragraphs:
        return "narration_open"
    opening = paragraphs[0]
    if any(mark in opening for mark in ("“", "”", '"', "'")):
        return "dialogue_open"
    verbs = sum(opening.count(marker) for marker in ACTION_VERBS)
    environment = sum(opening.count(marker) for marker in ENVIRONMENT_MARKERS)
    if verbs >= 2:
        return "action_open"
    if environment >= 1:
        return "environment_open"
    return "narration_open"


def _closing_mode(paragraphs: list[str]) -> str:
    if not paragraphs:
        return "narration_close"
    closing = paragraphs[-1]
    if any(mark in closing for mark in ("“", "”", '"', "'")):
        return "dialogue_close"
    if any(tail in closing[-40:] for tail in SUSPENSE_TAILS):
        return "suspense_close"
    verbs = sum(closing.count(marker) for marker in ACTION_VERBS)
    environment = sum(closing.count(marker) for marker in ENVIRONMENT_MARKERS)
    if environment >= 2 and verbs <= 2:
        return "image_close"
    if verbs >= 2:
        return "action_close"
    return "narration_close"


def _texture_scan(body: str) -> dict[str, Any]:
    action = sum(body.count(marker) for marker in ACTION_VERBS)
    environment = sum(body.count(marker) for marker in ENVIRONMENT_MARKERS)
    physiological = sum(body.count(marker) for marker in PHYSIOLOGICAL_MARKERS)
    sensory = sum(body.count(marker) for marker in SENSORY_MARKERS)
    inner = sum(body.count(marker) for marker in INNER_MARKS)
    template_hits: Counter[str] = Counter()
    try:
        from deepseek_style_integration import HIGH_FREQ_TEMPLATE_WORDS
    except Exception:
        HIGH_FREQ_TEMPLATE_WORDS = ()  # type: ignore[assignment]
    for word in HIGH_FREQ_TEMPLATE_WORDS:
        count = body.count(word)
        if count:
            template_hits[word] = count
    return {
        "externalization": {
            "action": action,
            "environment": environment,
            "physiological": physiological,
            "sensory": sensory,
        },
        "inner_voice_marks": inner,
        "ai_template_word_hits": dict(template_hits.most_common(10)),
    }


def _diff_signal(previous_body: str, body: str) -> dict[str, Any]:
    if not previous_body or previous_body == body:
        return {
            "status": "unchanged",
            "removed_chars": 0,
            "added_chars": 0,
            "net_chars": 0,
            "rewrite_ratio": 0.0,
            "paragraphs_removed": 0,
            "paragraphs_added": 0,
            "paragraphs_replaced": 0,
            "removed_text_samples": [],
        }
    previous_paragraphs = [item.strip() for item in previous_body.split("\n\n") if item.strip()]
    body_paragraphs = [item.strip() for item in body.split("\n\n") if item.strip()]
    matcher = SequenceMatcher(a=previous_paragraphs, b=body_paragraphs, autojunk=False)
    removed_paragraphs = [previous_paragraphs[index] for tag, i1, i2, j1, j2 in matcher.get_opcodes() if tag in ("delete", "replace") for index in range(i1, i2)]
    added_paragraphs = [body_paragraphs[index] for tag, i1, i2, j1, j2 in matcher.get_opcodes() if tag in ("insert", "replace") for index in range(j1, j2)]
    removed_text = "\n".join(removed_paragraphs)
    added_text = "\n".join(added_paragraphs)
    removed_scan = _texture_scan(removed_text)
    added_scan = _texture_scan(added_text)
    removed_ai_hits = sum(removed_scan["ai_template_word_hits"].values())
    added_ai_hits = sum(added_scan["ai_template_word_hits"].values())
    return {
        "status": "changed",
        "removed_chars": len(removed_text),
        "added_chars": len(added_text),
        "net_chars": len(body) - len(previous_body),
        "rewrite_ratio": round(max(len(removed_text), len(added_text)) / max(1, len(previous_body)), 3),
        "paragraphs_removed": len(removed_paragraphs),
        "paragraphs_added": len(added_paragraphs),
        "paragraphs_replaced": sum(1 for tag, i1, i2, j1, j2 in matcher.get_opcodes() if tag == "replace"),
        "removed_ai_template_hits": removed_ai_hits,
        "added_ai_template_hits": added_ai_hits,
        "removed_inner_voice_marks": removed_scan["inner_voice_marks"],
        "added_inner_voice_marks": added_scan["inner_voice_marks"],
        "removed_text_samples": [_clip(item, 60) for item in removed_paragraphs[:3]],
    }


def _observe(body: str, *, previous_body: str = "") -> dict[str, Any]:
    paragraphs = [item.strip() for item in body.split("\n\n") if item.strip()]
    sentences = [item.strip() for item in re.split(r"[。！？!?]", body) if item.strip()]
    first_person = body.count("我") + body.count("我们")
    third_person = body.count("梁飞凡") + body.count("他")
    anchors = [anchor for anchor in KNOWN_ANCHORS if anchor in body]
    dialogue_chars = sum(body.count(mark) for mark in ("“", "”", '"'))
    dialogue_paragraphs = [item for item in paragraphs if "“" in item]
    utterances = _quote_content(body)
    kinds = Counter(_paragraph_kind(item, "“" in item) for item in paragraphs)
    sentence_lengths = [float(len(item)) for item in sentences]
    paragraph_lengths = [float(len(item)) for item in paragraphs]
    pov = "第一人称" if first_person > third_person * 1.2 else "第三人称限知"
    pov_votes = first_person + third_person
    pov_confidence = round(max(first_person, third_person) / max(1, pov_votes), 2) if pov_votes else 0.0
    observation: dict[str, Any] = {
        "observed_at": _now(),
        "draft_sha256": _sha(body),
        "candidate_only": True,
        "canon_status": "not_canon",
        "facts_candidate": {
            "anchors": anchors,
            "opening_evidence": _clip(paragraphs[0]) if paragraphs else "",
            "ending_evidence": _clip(paragraphs[-1]) if paragraphs else "",
        },
        "narrative_candidate": {
            "pov": pov,
            "pov_confidence": pov_confidence,
            "paragraph_count": len(paragraphs),
            "sentence_count": len(sentences),
            "average_sentence_chars": round(sum(sentence_lengths) / max(1, len(sentence_lengths)), 1),
            "sentence_chars_percentiles": _percentiles(sentence_lengths),
            "sentence_chars_std": _stddev(sentence_lengths),
            "paragraph_chars_percentiles": _percentiles(paragraph_lengths),
            "dialogue_density": round(dialogue_chars / max(1, len(body)), 3),
            "dialogue_share": round(len(dialogue_paragraphs) / max(1, len(paragraphs)), 3),
            "mean_utterance_chars": round(sum(map(len, utterances)) / max(1, len(utterances)), 1) if utterances else 0.0,
            "preferred_terminal": "！" if body.count("！") > body.count("。") * 0.22 else "。",
        },
        "composition_candidate": {
            "paragraph_mix": {key: kinds.get(key, 0) for key in ("dialogue", "action", "description", "narration")},
            "opening_mode": _opening_mode(paragraphs),
            "closing_mode": _closing_mode(paragraphs),
        },
        "texture_candidate": _texture_scan(body),
        "revision_delta_candidate": _diff_signal(previous_body, body),
        "boundary": "Auto-extracted candidate observations only; human-approved Readiness brief and canon state are unchanged.",
    }
    if previous_body and previous_body != body:
        observation["previous_draft_sha256"] = _sha(previous_body)
    return observation


def _observation_light(observation: dict[str, Any]) -> dict[str, Any]:
    narrative = observation.get("narrative_candidate", {})
    composition = observation.get("composition_candidate", {})
    return {
        "observed_at": observation.get("observed_at"),
        "draft_sha256": observation.get("draft_sha256"),
        "pov": narrative.get("pov"),
        "average_sentence_chars": narrative.get("average_sentence_chars"),
        "sentence_p50": narrative.get("sentence_chars_percentiles", {}).get("p50"),
        "dialogue_density": narrative.get("dialogue_density"),
        "opening_mode": composition.get("opening_mode"),
        "closing_mode": composition.get("closing_mode"),
        "rewrite_ratio": observation.get("revision_delta_candidate", {}).get("rewrite_ratio"),
    }


# ------------------------------------------------------------ readiness sync

def _readiness_record(data: dict[str, Any], chapter: int) -> dict[str, Any]:
    record = data.setdefault("chapters", {}).get(str(int(chapter)))
    if not isinstance(record, dict):
        raise ValueError(f"Readiness is missing for chapter {chapter}")
    return record


def _append_history(record: dict[str, Any], observation: dict[str, Any], reviewer_id: str, note: str) -> None:
    history = record.setdefault("author_revision_history", [])
    if not isinstance(history, list):
        history = []
        record["author_revision_history"] = history
    history.append({
        "observed_at": observation.get("observed_at"),
        "draft_sha256": observation.get("draft_sha256"),
        "editor_id": reviewer_id,
        "note": _clip(note, 120),
        "revision_delta_candidate": observation.get("revision_delta_candidate", {}),
    })
    del history[:-HISTORY_LIMIT]


def record_author_revision(project_id: str, chapter: int, body: str, reviewer_id: str, note: str, *, previous_body: str = "") -> dict[str, Any]:
    """Extract deterministic observations from a human-edited candidate draft and
    update the Readiness record plus the project style profile."""
    context = resolve_context(project_id)
    data = _load(readiness_path(context))
    record = _readiness_record(data, chapter)
    previous = (previous_body or "").strip()
    observation = _observe(body, previous_body=previous)
    record["author_revision_observations"] = observation
    try:
        from adaptation_first_candidate import evaluate_draft_adaptation
        record["adaptation_review_candidate"] = evaluate_draft_adaptation(int(chapter), body)
    except (ImportError, ValueError):
        pass
    record["readiness_delta_candidate"] = {
        "status": "candidate_extracted",
        "updated_at": _now(),
        "editor_id": reviewer_id,
        "note": note,
        "suggested_pov_voice": observation["narrative_candidate"]["pov"],
        "pov_confidence": observation["narrative_candidate"]["pov_confidence"],
        "scene_evidence": observation["facts_candidate"],
        "opening_mode": observation["composition_candidate"]["opening_mode"],
        "closing_mode": observation["composition_candidate"]["closing_mode"],
        "revision_delta_candidate": observation["revision_delta_candidate"],
        "boundary": "Candidate extraction only. It supplements Readiness review and does not overwrite a locked human-approved brief.",
    }
    _append_history(record, observation, str(reviewer_id).strip(), note)
    data["chapters"][str(int(chapter))] = record
    _save(readiness_path(context), data)
    profile = _rebuild_profile(context)
    return {"observation": observation, "profile": profile["style"], "profile_path": str(_profile_path(context))}


def _draft_samples(context: Any) -> list[tuple[int, str, dict[str, str]]]:
    samples: list[tuple[int, str, dict[str, str]]] = []
    for path in sorted((context.drafts_dir / "candidates").glob("chapter-*.md")):
        try:
            metadata, _, body = _parse_draft(path)
            chapter = int(metadata.get("chapter", "0"))
        except (ValueError, OSError):
            continue
        if chapter and metadata.get("last_human_editor") and body:
            samples.append((chapter, body, metadata))
    return samples[-50:]


def backfill_author_revision_observations(project_id: str, chapter: int | None = None) -> dict[str, Any]:
    """Backfill Readiness observations/history from candidate drafts that carry a
    named human editor but lack an extracted observation or history (e.g. edits
    saved before the learning pipeline was wired). Never rewrites the
    human-approved brief."""
    context = resolve_context(project_id)
    data = _load(readiness_path(context))
    filled_observations: list[int] = []
    filled_history: list[int] = []
    for sample_chapter, body, metadata in _draft_samples(context):
        if chapter is not None and sample_chapter != int(chapter):
            continue
        record = data.setdefault("chapters", {}).get(str(sample_chapter))
        if not isinstance(record, dict):
            continue
        existing = record.get("author_revision_observations")
        history = record.get("author_revision_history")
        if isinstance(existing, dict) and not (isinstance(history, list) and history):
            # v1-era observation without a history trail: backfill the history entry.
            delta = record.get("readiness_delta_candidate") if isinstance(record.get("readiness_delta_candidate"), dict) else {}
            editor = delta.get("editor_id") or metadata.get("last_human_editor", "")
            note = delta.get("note") or metadata.get("human_edit_note", "")
            _append_history(record, existing, str(editor), str(note) or "backfill-history")
            filled_history.append(sample_chapter)
            continue
        if isinstance(existing, dict):
            continue
        observation = _observe(body)
        record["author_revision_observations"] = observation
        record["readiness_delta_candidate"] = {
            "status": "candidate_backfilled",
            "updated_at": _now(),
            "editor_id": metadata.get("last_human_editor", ""),
            "note": metadata.get("human_edit_note", "回填自具名人工编辑稿。"),
            "suggested_pov_voice": observation["narrative_candidate"]["pov"],
            "scene_evidence": observation["facts_candidate"],
            "opening_mode": observation["composition_candidate"]["opening_mode"],
            "closing_mode": observation["composition_candidate"]["closing_mode"],
            "revision_delta_candidate": observation["revision_delta_candidate"],
            "boundary": "Backfilled candidate observation only; the locked human-approved brief is unchanged.",
        }
        _append_history(record, observation, metadata.get("last_human_editor", ""), "backfill")
        filled_observations.append(sample_chapter)
    _save(readiness_path(context), data)
    profile = _rebuild_profile(context)
    return {
        "project_id": project_id,
        "status": "candidate",
        "canon_status": "not_canon",
        "filled_chapters": sorted(filled_observations),
        "history_backfilled_chapters": sorted(filled_history),
        "profile_sample_count": profile.get("sample_count", 0),
        "profile_path": str(_profile_path(context)),
        "boundary": "Backfill only adds candidate observations; it never rewrites the locked brief.",
    }


# ------------------------------------------------------------ profile v2

def _distribution_block(observations: list[dict[str, Any]], label: str) -> dict[str, Any]:
    narratives = [item.get("narrative_candidate", {}) for item in observations]
    sentence_values = [float(item.get("average_sentence_chars", 0)) for item in narratives if item.get("average_sentence_chars")]
    if not sentence_values:
        return {"label": label, "sample_count": 0}
    dialogue_shares = [float(item.get("dialogue_share", 0)) for item in narratives]
    densities = [float(item.get("dialogue_density", 0)) for item in narratives]
    povs = Counter(item.get("pov", "第三人称限知") for item in narratives)
    openings = Counter(item.get("composition_candidate", {}).get("opening_mode") for item in observations)
    closings = Counter(item.get("composition_candidate", {}).get("closing_mode") for item in observations)
    paragraph_values = []
    for item in observations:
        paragraph_percentiles = item.get("narrative_candidate", {}).get("paragraph_chars_percentiles", {})
        if paragraph_percentiles.get("p50"):
            paragraph_values.append(float(paragraph_percentiles["p50"]))
    externalization = Counter()
    inner_voice = 0
    template_hits = 0
    texture_total = 0
    for item in observations:
        texture = item.get("texture_candidate", {})
        channels = texture.get("externalization", {})
        for channel, count in channels.items():
            if isinstance(count, (int, float)):
                externalization[channel] += count
        inner_voice += int(texture.get("inner_voice_marks", 0))
        template_hits += sum(texture.get("ai_template_word_hits", {}).values())
        texture_total += 1
    anchors = Counter(anchor for item in observations for anchor in item.get("facts_candidate", {}).get("anchors", []))
    dominant_pov, pov_count = povs.most_common(1)[0]
    return {
        "label": label,
        "sample_count": len(observations),
        "pov": dominant_pov,
        "pov_confidence": round(pov_count / max(1, len(observations)), 2),
        "average_sentence_chars": round(sum(sentence_values) / len(sentence_values), 1),
        "sentence_chars_std": _stddev(sentence_values),
        "paragraph_p50_chars": round(sum(paragraph_values) / max(1, len(paragraph_values)), 1) if paragraph_values else 0.0,
        "dialogue_density": round(sum(densities) / len(densities), 3),
        "dialogue_share": round(sum(dialogue_shares) / len(dialogue_shares), 3),
        "preferred_anchors": [key for key, _ in anchors.most_common(6)],
        "opening_modes": [{"mode": mode, "count": count} for mode, count in openings.most_common(3)],
        "closing_modes": [{"mode": mode, "count": count} for mode, count in closings.most_common(3)],
        "externalization": {channel: externalization.get(channel, 0) for channel in ("action", "environment", "physiological", "sensory")},
        "inner_voice_marks_per_sample": round(inner_voice / max(1, texture_total), 1),
        "ai_template_hits_per_sample": round(template_hits / max(1, texture_total), 1),
    }


def _directive(block: dict[str, Any], volume_label: str) -> str:
    modes = "、".join(item["mode"] for item in block.get("opening_modes", [])) or "直入场景"
    closing = "、".join(item["mode"] for item in block.get("closing_modes", [])) or "悬置收束"
    return (
        f"{block.get('pov', '第三人称限知')}（可信度 {int(block.get('pov_confidence', 0) * 100)}%）；"
        f"句长中位约 {block.get('average_sentence_chars', 21)} 字（样本波动 ±{round(block.get('sentence_chars_std', 4))}）；"
        f"段长中位约 {round(block.get('paragraph_p50_chars', 90))} 字；"
        f"对白密度约 {block.get('dialogue_density', 0.013):.1%}，对白段约占 {int(block.get('dialogue_share', 0.1) * 100)}%；"
        f"常用开场模式：{modes}；常用收束模式：{closing}；"
        f"优先锚点：{'、'.join(block.get('preferred_anchors', [])[:5]) or '梁飞凡、魏都'}。"
        f"镜头化动作、具体场景和情绪外化优先（动作/环境/生理反应外化密度按 {volume_label} 样本计），避免长段内心独白。"
    )


def _rebuild_profile(context: Any) -> dict[str, Any]:
    samples = _draft_samples(context)
    observations = [_observe(body) for _, body, _ in samples]
    by_volume: dict[int, list[dict[str, Any]]] = {}
    for (chapter, _, _), observation in zip(samples, observations):
        by_volume.setdefault((chapter - 1) // 100 + 1, []).append(observation)
    anchor_counter = Counter(anchor for item in observations for anchor in item.get("facts_candidate", {}).get("anchors", []))
    terminal_counter = Counter(item.get("narrative_candidate", {}).get("preferred_terminal", "。") for item in observations)
    narrative_counter = Counter(item.get("narrative_candidate", {}).get("pov", "第三人称限知") for item in observations)
    dominant_pov, pov_count = narrative_counter.most_common(1)[0]
    learning_deltas = [item.get("revision_delta_candidate", {}) for item in observations if item.get("revision_delta_candidate", {}).get("status") == "changed"]
    template_removed = [item for item in learning_deltas if item.get("removed_ai_template_hits") or item.get("removed_inner_voice_marks")]
    if learning_deltas:
        edit_direction = (
            "人工编辑整体以删除与压缩为主（平均改写比 "
            f"{round(sum(item.get('rewrite_ratio', 0) for item in learning_deltas) / len(learning_deltas), 2)}"
            "），删减片段的 AI 模板词/内心独白信号在 "
            f"{round(len(template_removed) / len(learning_deltas) * 100)}%"
            " 的改写中出现；对白与动作段保留度高于纯叙述段。"
        )
    else:
        edit_direction = "暂无足够含前稿的编辑样本；回填与后续具名保存会持续补充修订方向信号。"
    global_block = _distribution_block(observations, "全部人工编辑样本")
    if global_block.get("sample_count"):
        global_block["directive"] = _directive(global_block, "全卷")
    per_volume: dict[str, Any] = {}
    for volume, volume_observations in sorted(by_volume.items()):
        if not volume_observations:
            continue
        block = _distribution_block(volume_observations, f"第{volume}卷")
        if block.get("sample_count"):
            block["directive"] = _directive(block, f"第{volume}卷")
        per_volume[str(volume)] = block
    profile = {
        "schema_version": "author-style-profile-candidate-v2",
        "project_id": context.project_id,
        "status": "candidate_learning",
        "canon_status": "not_canon",
        "updated_at": _now(),
        "sample_count": len(samples),
        "sample_chapters": [chapter for chapter, _, _ in samples],
        "style": {
            "pov": global_block.get("pov", dominant_pov or "第三人称限知"),
            "pov_confidence": global_block.get("pov_confidence", round(pov_count / max(1, len(observations)), 2) if observations else 0.0),
            "average_sentence_chars": global_block.get("average_sentence_chars", 21.0),
            "sentence_chars_std": global_block.get("sentence_chars_std", 0.0),
            "paragraph_p50_chars": global_block.get("paragraph_p50_chars", 90.0),
            "dialogue_density": global_block.get("dialogue_density", 0.013),
            "dialogue_share": global_block.get("dialogue_share", 0.1),
            "terminal": terminal_counter.most_common(1)[0][0] if terminal_counter else "。",
            "preferred_anchors": [key for key, _ in anchor_counter.most_common(8)] or ["梁飞凡", "魏都"],
            "opening_modes": global_block.get("opening_modes", []),
            "closing_modes": global_block.get("closing_modes", []),
            "externalization": global_block.get("externalization", {}),
            "inner_voice_marks_per_sample": global_block.get("inner_voice_marks_per_sample", 0.0),
            "ai_template_hits_per_sample": global_block.get("ai_template_hits_per_sample", 0.0),
            "directive": global_block.get("directive") or _directive(global_block, "全卷"),
        },
        "segmentations": {
            "schema": "author-style-profile-segmentation-v1",
            "per_volume": per_volume,
        },
        "learning_signals": {
            "edits_with_delta": len(learning_deltas),
            "edits_total": len(samples),
            "avg_rewrite_ratio": round(sum(item.get("rewrite_ratio", 0) for item in learning_deltas) / max(1, len(learning_deltas)), 3),
            "avg_removed_chars": round(sum(item.get("removed_chars", 0) for item in learning_deltas) / max(1, len(learning_deltas)), 1),
            "avg_added_chars": round(sum(item.get("added_chars", 0) for item in learning_deltas) / max(1, len(learning_deltas)), 1),
            "ai_marker_removal_rate": round(len(template_removed) / max(1, len(learning_deltas)), 2),
            "edit_direction": edit_direction,
        },
        "observations_summary": [_observation_light(item) for item in observations[-20:]],
        "boundary": "Derived only from human-edited candidate drafts. It guides future candidate drafts and never authorizes canon, publication, or overwriting human text.",
    }
    _write(_profile_path(context), profile)
    return profile


# ------------------------------------------------------------ lead maintenance

def _lead_status(context: Any) -> dict[str, Any]:
    candidates: set[int] = set()
    confirmed: list[int] = []
    for path in (context.drafts_dir / "candidates").glob("chapter-*.md"):
        try:
            metadata, _, _ = _parse_draft(path)
            chapter = int(metadata.get("chapter", "0"))
        except (ValueError, OSError):
            continue
        if chapter:
            candidates.add(chapter)
            if metadata.get("draft_confirmation_state") == "human_confirmed":
                confirmed.append(chapter)
    highest = max(confirmed, default=0)
    desired = min(1000, highest + LEAD) if highest else LEAD
    return {"confirmed_draft_count": len(confirmed), "highest_confirmed_chapter": highest, "candidate_draft_count": len(candidates), "highest_candidate_chapter": max(candidates, default=0), "desired_lead_end": desired, "lead_available": max(0, max(candidates, default=0) - highest), "lead_target": LEAD}


def _auto_brief(chapter: int, rough: dict[str, Any], directive: str) -> dict[str, str]:
    goal = str(rough.get("candidate_goal") or "推进当前候选阶段目标")
    conflict = str(rough.get("candidate_conflict") or "让双身份在同一事件的不同阶段留下因果纠葛")
    hook = str(rough.get("candidate_hook") or "留下可人工审阅的后续线索")
    volume = int(rough.get("volume") or ((chapter - 1) // 100 + 1))
    return {
        "who": "梁飞凡（明面恶质子 / 暗面蒙面大侠）与本章冲突相关人物",
        "what": goal,
        "when": f"第{volume}卷第{chapter}章候选阶段",
        "where": "魏都及候选世界观已确认的活动区域",
        "why": "推进候选粗纲，同时维持双身份互斥出场与同事件因果纠葛。",
        "how": f"按当前身份行动：恶名值只兑换寿命，善意值只兑换修为；围绕“{conflict}”布置可审阅线索。",
        "pov_voice": directive.split("；", 1)[0],
        "emotional_shift": "从当前局势压力推进到可选择、可追查的新线索。",
        "canon_constraints": "自动补稿仅为 candidate/not_canon；不得转正、发布或覆盖人工稿。",
        "decision_stakes": f"人物行动将改变身份线索的因果走向：{hook}",
        "output_boundary": "仅生成候选 Readiness、候选纲要与候选草稿；不确认、不锁定、不写入 content/chapters。",
        "human_review_target": "审阅自动提取的作者风格（含卷内分档）、双身份时序、因果线索与候选边界。",
        "style_guidance": directive + "；改编优先：直入困境与冲突，用动作、场景、对白和可拍钩子推进。",
        "audience_hook": hook,
        "research_boundaries": "不新增未经人工审阅的历史、世界规则或角色事实。",
        "risk_flags": "自动候选不得冒充人工确认稿；双身份不可同时同场。",
    }


def _sentence_target(style: dict[str, Any], shrink: int = 0) -> int:
    try:
        target = max(10, int(style.get("average_sentence_chars") or 21) - shrink)
    except (TypeError, ValueError):
        target = 21
    return target


def _opening_lines(mode: str, style: dict[str, Any], chapter: int, goal: str, conflict: str, anchors: list[str]) -> list[str]:
    anchor = (anchors[0] if anchors else "梁飞凡")
    variant = chapter % 3
    if mode == "dialogue_open":
        if variant == 0:
            lines = [f"“你再说一遍。”{anchor}把手里那件东西搁回案上，语气没抬，屋里的呼吸声却齐了一拍。", f"来报信的人咽了咽唾沫，把话压成一句：{_clip(conflict, 60)}。"]
        elif variant == 1:
            lines = [f"“这件事，只有你知道。”{anchor}压低声音，窗外的雨声替他把话尾吞掉。", f"对方没接话。案上摊着的那半页纸，正写着与{_clip(goal, 40)}有关的字。"]
        else:
            lines = [f"“说吧，这次又是谁的手笔。”{anchor}没有抬头，指尖拨着茶盏，像在拨一件早就猜到答案的旧事。", f"门里门外的影子各退半步，{_clip(conflict, 50)}——话就断在这里。"]
    elif mode == "action_open":
        if variant == 0:
            lines = [f"{anchor}把灯芯拨暗，起身推开书架后的暗板。潮湿的土腥气涌上来，混着更夫敲过三更的梆子声。"]
        elif variant == 1:
            lines = [f"{anchor}一脚踹开虚掩的门，屋里的灰呛得人睁不开眼。他扫了一圈，目光停在{_clip(goal, 50)}留下的那点痕迹上。"]
        else:
            lines = [f"{anchor}反手扣住递到面前的纸条，没有看送信人的脸，先把它凑到灯前。纸边焦卷起来，{_clip(conflict, 50)}三个字烧得最快。"]
    elif mode == "environment_open":
        if variant == 0:
            lines = [f"魏都的天色压得很低，雨水顺着质子府的檐角，一声一声砸在青砖上。"]
        elif variant == 1:
            lines = [f"巷口的油灯被风吹得忽明忽暗，雨丝把墙上的旧告示洇成一团墨迹。"]
        else:
            lines = [f"质子府的门槛外积了一夜的水，倒映着对面屋檐下新挂的灯笼。"]
    else:
        if variant == 0:
            lines = [f"{anchor}又收到一枚没有署名的旧印。这一次，印面压着的纸上写着与{_clip(goal, 45)}有关的消息。"]
        elif variant == 1:
            lines = [f"这些天魏都都在传一件事，传得连质子府的下人都学会了压低声音。{_clip(conflict, 70)}。"]
        else:
            lines = [f"{anchor}坐在中厅看雨，像往常一样不动声色。只有他自己知道，{_clip(goal, 60)}这一步，今晚就要落地。"]
    return lines


def _dialogue_line(style: dict[str, Any], chapter: int, conflict: str, goal: str) -> str:
    anchor = "梁飞凡"
    variant = chapter % 2
    if variant == 0:
        line = f"“把人撤了。”{anchor}终于开口，声音不高，“{_clip(conflict, 55)}。我要看他们怎么接。”"
    else:
        line = f"“不急。”{anchor}把东西收进袖里，“{_clip(goal, 55)}——先让他们以为我们走投无路。”"
    return line


def _action_line(anchor_choices: list[str], chapter: int) -> str:
    variant = chapter % 3
    if variant == 0:
        return f"他从廊下跃上墙头，落地时没有踩碎一片瓦。"
    if variant == 1:
        return f"他把斗笠往下压了压，穿过雨幕，贴着墙根走完那条街。"
    return f"他反手拨开剑鞘，刀光一闪，来人手里的火把已经熄了。"


def _closing_lines(mode: str, style: dict[str, Any], chapter: int, hook: str) -> list[str]:
    anchor = "梁飞凡"
    variant = chapter % 2
    if mode == "dialogue_close":
        if variant == 0:
            return [f"门外有人低声应了一句。{anchor}没有回头，只把那件东西收进怀里，转身往灯影深处走。"]
        return [f"“记住，今晚什么都没发生过。”{anchor}说完，先一步没入雨里。"]
    if mode == "suspense_close":
        if variant == 0:
            return [f"可他知道，这件事还没有完。{_clip(hook, 70)}——有人在暗处等着他先动。"]
        return [f"他没有追出去，只把窗推开一条缝。雨声里，似乎还留着刚才那声轻笑。"]
    if mode == "image_close":
        return [f"雨还在下。质子府的灯一盏一盏熄了，只剩他窗前那一点，亮到天明。"]
    if mode == "action_close":
        if variant == 0:
            return [f"他合上暗门，把两张脸都留在今夜的风雨里。"]
        return [f"他翻过矮墙，脚步声很快被雨声吞掉。"]
    return [f"今夜过后，魏都的传闻里又会多出半句真话。"]


def _render_auto_draft(context: Any, chapter: int, rough: dict[str, Any], style: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    goal = str(rough.get("candidate_goal") or "推进当前候选阶段目标")
    conflict = str(rough.get("candidate_conflict") or "让线索形成新的误判")
    hook = str(rough.get("candidate_hook") or "留下待审阅的线索")
    title = f"候选推进·{chapter:04d}"
    anchors = style.get("preferred_anchors") or ["梁飞凡", "魏都"]
    volume = int(rough.get("volume") or ((chapter - 1) // 100 + 1))
    per_volume = style.get("_segmentations", {}).get("per_volume", {}).get(str(volume), {})
    opening_modes = per_volume.get("opening_modes") or style.get("opening_modes") or [{"mode": "environment_open"}]
    closing_modes = per_volume.get("closing_modes") or style.get("closing_modes") or [{"mode": "suspense_close"}]
    opening_mode = opening_modes[0]["mode"]
    closing_mode = closing_modes[0]["mode"]
    dialogue_share = float(per_volume.get("dialogue_share") if per_volume.get("dialogue_share") is not None else style.get("dialogue_share") or 0.1)
    use_dialogue = dialogue_share >= 0.08
    paragraph_p50 = round(float(per_volume.get("paragraph_p50_chars") if per_volume.get("paragraph_p50_chars") is not None else style.get("paragraph_p50_chars") or 90))
    body_paragraphs: list[str] = []
    body_paragraphs += _opening_lines(opening_mode, style, chapter, goal, conflict, anchors)
    beat = f"这一章只推进一件事：{goal}。明面身份先承接恶名，换取可用寿命；夜里再由蒙面大侠介入同一事件的另一阶段，善意只转化为修为。"
    body_paragraphs.append(beat)
    if use_dialogue:
        body_paragraphs.append(_dialogue_line(style, chapter, conflict, goal))
    body_paragraphs.append(f"线索绕向{conflict}。他没有让两张脸同场，只让它们在前后脚印、口供和传闻里彼此纠葛。")
    body_paragraphs.append(_action_line(anchors, chapter))
    body_paragraphs.append(f"“把你看到的说清楚。”梁飞凡压低声音。对方迟疑片刻，只留下一个足以继续追查的词：{'、'.join(anchors[:3])}。")
    if paragraph_p50 >= 100:
        body_paragraphs.append("回府的路上，他把今夜所有片段重新排了一遍：谁看见质子，谁看见斗笠，谁手里的东西该在下一章出现。每一处都被安放在传闻能自圆其说的位置。")
    body_paragraphs += _closing_lines(closing_mode, style, chapter, hook)
    body = "\n\n".join(body_paragraphs)
    execution_notes = {
        "profile_schema_version": "author-style-profile-candidate-v2",
        "volume_segment_used": str(volume),
        "opening_mode_used": opening_mode,
        "closing_mode_used": closing_mode,
        "dialogue_paragraph_included": use_dialogue,
        "target_paragraph_p50": paragraph_p50,
        "sentence_p50_target": _sentence_target(style),
        "sample_count": style.get("sample_count", 0),
        "style_profile_ref": str(_profile_path(context)),
    }
    item = {
        "chapter": chapter,
        "title": title,
        "goal": goal,
        "scene_beats": [goal, conflict, hook],
        "style_guidance": str(style.get("directive") or "第三人称限知。"),
        "style_execution": execution_notes,
        "status": "candidate",
        "canon_status": "not_canon",
    }
    metadata = {
        "project_id": context.project_id,
        "chapter": str(chapter),
        "title": title,
        "status": "candidate",
        "canon_status": "not_canon",
        "source": "author-feedback-lead-v1",
        "style_profile_ref": str(_profile_path(context)),
        "style_profile_schema_version": "author-style-profile-candidate-v2",
        "style_profile_sample_count": str(style.get("sample_count", "")),
    }
    path = context.drafts_dir / "candidates" / f"chapter-{chapter:04d}__auto-lead-candidate.md"
    _write_draft(path, metadata, list(metadata), body)
    return str(path), item


def _maintain_lead(context: Any, reviewer_id: str, reason: str) -> dict[str, Any]:
    status = _lead_status(context)
    state = _read(_lead_path(context))
    count = status["confirmed_draft_count"]
    if count < BATCH or count % BATCH or int(state.get("last_trigger_confirmed", 0) or 0) >= count:
        status.update({"triggered": False, "created_chapters": [], "reason": "Waiting for the next 10-chapter human-confirmation milestone."})
        _write(_lead_path(context), {"schema_version": "candidate-lead-status-v1", "project_id": context.project_id, "status": "candidate", "canon_status": "not_canon", "updated_at": _now(), **status, "last_trigger_confirmed": state.get("last_trigger_confirmed", 0)})
        return status
    rough_document = _read(context.pages_dir / f"{context.project_id}__rough-outline-candidates.json")
    rough_by_chapter = {int(item.get("chapter")): item for item in rough_document.get("chapters", []) if isinstance(item, dict) and str(item.get("chapter", "")).isdigit()}
    profile = _rebuild_profile(context)
    style = dict(profile.get("style") or {})
    style["sample_count"] = profile.get("sample_count", 0)
    style["_segmentations"] = profile.get("segmentations", {})
    target = status["desired_lead_end"]
    existing = {int(path.name.split("__", 1)[0].replace("chapter-", "")) for path in (context.drafts_dir / "candidates").glob("chapter-*.md")}
    data = _load(readiness_path(context))
    records = data.setdefault("chapters", {})
    outlines = _read(_lead_outline_path(context)).get("chapters", [])
    created: list[int] = []
    for chapter in range(status["highest_confirmed_chapter"] + 1, target + 1):
        if chapter in existing or chapter not in rough_by_chapter:
            continue
        brief = _auto_brief(chapter, rough_by_chapter[chapter], style.get("directive", "第三人称限知。"))
        if str(chapter) not in records:
            records[str(chapter)] = {"chapter": chapter, "generation": {"status": "candidate_generated", "generated_at": _now(), "source": "author-feedback-lead-v1", "candidate_only": True, "canon_status": "not_canon"}, "proposal": {"source": "author-feedback-lead-v1", "requested_by": reviewer_id, "intent": brief["what"], "model": "deterministic-author-feedback-template-v2", "proposed_at": _now(), "brief": brief, "brief_sha256": brief_hash(brief), "candidate_only": True, "canon_status": "not_canon"}, "human_confirmation": None, "writing_detection": None}
        import time as _time
        from candidate_output_metrics import record_generation
        _started = _time.perf_counter()
        auto_path, outline = _render_auto_draft(context, chapter, rough_by_chapter[chapter], style)
        _elapsed = (_time.perf_counter() - _started) * 1000.0
        if Path(auto_path).exists():
            _parsed = _parse_draft(Path(auto_path))
            record_generation(context, batch="author-feedback-lead", chapter=chapter, source="author-feedback-lead-v1", body=_parsed[2], elapsed_ms=_elapsed)
        outlines.append(outline)
        created.append(chapter)
    _save(readiness_path(context), data)
    try:
        from adaptation_first_candidate import apply_adaptation_first
        apply_adaptation_first(context.project_id)
    except (ImportError, OSError, ValueError):
        pass
    _write(_lead_outline_path(context), {"schema_version": "auto-lead-candidate-outlines-v2", "project_id": context.project_id, "status": "candidate", "canon_status": "not_canon", "updated_at": _now(), "style_profile_ref": str(_profile_path(context)), "style_profile_schema_version": "author-style-profile-candidate-v2", "chapters": outlines})
    status = _lead_status(context)
    status.update({"triggered": True, "triggered_by": reviewer_id, "trigger_reason": reason, "created_chapters": created, "style_profile_samples": profile.get("sample_count", 0), "style_profile_schema_version": profile.get("schema_version", ""), "last_trigger_confirmed": count})
    _write(_lead_path(context), {"schema_version": "candidate-lead-status-v1", "project_id": context.project_id, "status": "candidate", "canon_status": "not_canon", "updated_at": _now(), **status})
    return status


def confirm_human_candidate_draft(project_id: str, chapter: int, reviewer_id: str, note: str) -> dict[str, Any]:
    context = resolve_context(project_id)
    chapter = int(chapter)
    reviewer_id, note = str(reviewer_id).strip(), " ".join(str(note).split())
    if len(reviewer_id) < 2 or not note:
        raise ValueError("draft confirmation requires a named reviewer and confirmation note")
    path = _draft_path(context, chapter)
    if not path:
        raise ValueError(f"candidate draft does not exist for chapter {chapter}")
    metadata, order, body = _parse_draft(path)
    if metadata.get("status") != "candidate" or metadata.get("canon_status") != "not_canon":
        raise ValueError("only candidate/not_canon drafts may be confirmed")
    if not metadata.get("last_human_editor"):
        raise ValueError("save a named human rewrite before confirming a draft")
    metadata.update({"draft_confirmation_state": "human_confirmed", "draft_confirmed_by": reviewer_id, "draft_confirmed_at": _now(), "draft_confirmation_note": note})
    _write_draft(path, metadata, order, body)
    feedback = record_author_revision(project_id, chapter, body, reviewer_id, note)
    lead = _maintain_lead(context, reviewer_id, note)
    return {"project_id": context.project_id, "chapter": chapter, "status": "candidate", "canon_status": "not_canon", "confirmation": {"reviewer_id": reviewer_id, "note": note, "confirmed_at": metadata["draft_confirmed_at"]}, "author_feedback": feedback, "lead": lead, "boundary": "Human confirmation is a candidate-draft workflow marker only; it does not promote canon, formal prose, or publication."}


def author_feedback_status(project_id: str) -> dict[str, Any]:
    context = resolve_context(project_id)
    profile = _read(_profile_path(context))
    lead = _lead_status(context)
    lead["last_auto_run"] = _read(_lead_path(context))
    return {"project_id": context.project_id, "status": "candidate", "canon_status": "not_canon", "style_profile": profile, "lead": lead, "boundary": "Style learning and lead generation apply only to candidate assets."}


def main() -> int:
    parser = argparse.ArgumentParser(description="Candidate-only author-feedback style learning and lead maintenance")
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--backfill-observations", action="store_true", help="backfill missing Readiness observations from named human-edited drafts")
    parser.add_argument("--rebuild-profile", action="store_true", help="rebuild the v2 author style profile from human-edited candidate drafts")
    args = parser.parse_args()
    if args.backfill_observations:
        print(json.dumps(backfill_author_revision_observations(args.project_id), ensure_ascii=False, indent=2))
    if args.rebuild_profile:
        context = resolve_context(args.project_id)
        profile = _rebuild_profile(context)
        print(json.dumps({"project_id": context.project_id, "schema_version": profile.get("schema_version"), "sample_count": profile.get("sample_count"), "style": profile.get("style", {}).get("directive", ""), "learning_signals": profile.get("learning_signals"), "per_volume": list(profile.get("segmentations", {}).get("per_volume", {}).keys())}, ensure_ascii=False, indent=2))
    if not (args.backfill_observations or args.rebuild_profile):
        context = resolve_context(args.project_id)
        print(json.dumps(author_feedback_status(args.project_id), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
