"""Controlled variation for chapter planning and generation.

The engine keeps plot obligations fixed while varying the route into the
scene, the protagonist's mistake, the social friction, the joke source and
the shape of the ending.  A selected seed is stored in the plan/prompt so a
good improvisation can be reproduced without making every chapter identical.
"""

from __future__ import annotations

import json
import os
import random
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Optional

from meme_continuity import build_meme_continuity_context
from meme_association import recommend_meme_candidates, similar_meme_pool
from meme_review import resolve_tolerance
from project_artifact_paths import creative_artifact_path


RISK_LEVELS = {"low": 0, "medium": 1, "high": 2}


def _string_set(value: Any) -> set[str]:
    if not isinstance(value, (list, tuple, set)):
        return set()
    return {str(item) for item in value if isinstance(item, str) and item}


VARIATION_MODULES = {
    "entry": [
        {"id": "mid_action", "instruction": "Open in the middle of a concrete action or interruption; skip neutral environment setup."},
        {"id": "object_anomaly", "instruction": "Open with an ordinary object behaving incorrectly and force an immediate interpretation."},
        {"id": "late_arrival", "instruction": "Start after an unseen event has already happened; reveal it through physical evidence."},
    ],
    "pressure": [
        {"id": "resource_shortage", "instruction": "Make a limited resource or damaged tool change the available choices."},
        {"id": "wrong_witness", "instruction": "Let an inconvenient witness misunderstand the scene and create a new cost."},
        {"id": "protocol_shift", "instruction": "Change one familiar procedure at the worst moment; keep the change causally explainable."},
    ],
    "human_reaction": [
        {"id": "controlled_misread", "instruction": "Give the protagonist a plausible but wrong first read; make the correction cost information or trust."},
        {"id": "defensive_joke", "instruction": "Use a dry joke or evasive answer to hide fear, fatigue or embarrassment; make someone react to it."},
        {"id": "habit_backfire", "instruction": "Let a practical habit or bias solve one problem while creating another."},
    ],
    "social_friction": [
        {"id": "bad_timing", "instruction": "Force the protagonist to answer a personal or absurd question during a dangerous task."},
        {"id": "credit_misfire", "instruction": "Another character takes credit or blame for the protagonist's move, changing the next negotiation."},
        {"id": "polite_threat", "instruction": "Deliver a threat through a mundane courtesy or bureaucratic procedure."},
    ],
    "meme_transform": [
        {"id": "world_slang", "instruction": "If a meme is used, translate its emotional function into local slang, faction jargon or a material metaphor."},
        {"id": "misuse_then_reclaim", "instruction": "Let a side character misuse a fashionable phrase; the protagonist corrects it with a colder in-world version."},
        {"id": "meme_as_evidence", "instruction": "Turn a joke phrase into a clue, password, receipt label or procedural shorthand instead of a detached punchline."},
    ],
    "ending": [
        {"id": "practical_pressure", "instruction": "End on a concrete next action, missing resource, exposed identity or countdown."},
        {"id": "social_aftershock", "instruction": "End with another character taking the wrong meaning from the protagonist's choice."},
        {"id": "partial_win", "instruction": "Give a local win that permanently removes one safe option."},
    ],
}


def _load_meme_bank() -> list[dict[str, Any]]:
    path = creative_artifact_path("meme_bank.json", "meme_bank")
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return list(data.get("entries", []))


def select_meme_candidates(
    plan: Optional[Dict[str, Any]] = None,
    *,
    entries: Optional[list[dict[str, Any]]] = None,
) -> tuple[list[dict[str, Any]], Dict[str, Any]]:
    """Filter candidates using structured AI context, never raw text keywords.

    ``plan.meme_context`` is optional. When present it may contain ``categories``,
    ``subcategories``, ``trigger_ids``, ``genre_tags`` and ``risk_ceiling``.
    Deterministic filtering is only post-processing of those structured fields.
    """
    plan = plan or {}
    context = plan.get("meme_context")
    if not isinstance(context, dict):
        context = {}
    pool = list(entries if entries is not None else _load_meme_bank())
    categories = _string_set(context.get("categories"))
    subcategories = _string_set(context.get("subcategories"))
    trigger_ids = _string_set(context.get("trigger_ids"))
    genre_tags = _string_set(context.get("genre_tags"))
    avoid_family_ids = _string_set(context.get("avoid_family_ids"))
    requested_effects = _string_set(context.get("effect_tags") or context.get("dramatic_effects"))
    primary_effect = context.get("primary_effect") if isinstance(context.get("primary_effect"), str) else None
    risk_ceiling = context.get("risk_ceiling")
    if not isinstance(risk_ceiling, str):
        risk_ceiling = None
    max_risk = RISK_LEVELS.get(risk_ceiling, RISK_LEVELS["high"])
    candidates: list[dict[str, Any]] = []
    for item in pool:
        if item.get("status", "candidate") == "retired":
            continue
        if categories and item.get("category") not in categories:
            continue
        if subcategories and not subcategories.intersection(item.get("subcategories") or []):
            continue
        item_triggers = {
            trigger.get("id") for trigger in item.get("trigger_conditions", [])
            if isinstance(trigger, dict)
        }
        if trigger_ids and not trigger_ids.intersection(item_triggers):
            continue
        if genre_tags and not genre_tags.intersection(item.get("genre_tags") or []):
            continue
        dramatic_effect = item.get("dramatic_effect") if isinstance(item.get("dramatic_effect"), dict) else {}
        item_effects = _string_set(dramatic_effect.get("effect_tags"))
        if requested_effects and not requested_effects.intersection(item_effects):
            continue
        if primary_effect and dramatic_effect.get("primary") != primary_effect:
            continue
        if RISK_LEVELS.get(item.get("risk_level", "high"), 2) > max_risk:
            continue
        candidates.append(item)
    continuity_fallback = False
    if avoid_family_ids:
        preferred = [
            item for item in candidates
            if item.get("meme_family_id") not in avoid_family_ids
        ]
        if preferred:
            candidates = preferred
        else:
            continuity_fallback = True
    return candidates, {
        "requested_categories": sorted(categories),
        "requested_subcategories": sorted(subcategories),
        "requested_trigger_ids": sorted(trigger_ids),
        "requested_genre_tags": sorted(genre_tags),
        "requested_effect_tags": sorted(requested_effects),
        "requested_primary_effect": primary_effect,
        "avoided_family_ids": sorted(avoid_family_ids),
        "risk_ceiling": risk_ceiling or "high",
        "candidate_count": len(candidates),
        "continuity_fallback": continuity_fallback,
    }


def _rng(seed: Optional[int] = None) -> tuple[random.Random, int]:
    if seed is None:
        raw = os.environ.get("NOVEL_VARIATION_SEED", "")
        seed = int(raw) if raw.strip().lstrip("-").isdigit() else random.SystemRandom().randrange(1, 2**31)
    return random.Random(seed), seed


def build_variation_contract(
    chapter: int,
    plan: Optional[Dict[str, Any]] = None,
    *,
    seed: Optional[int] = None,
) -> Dict[str, Any]:
    """Build one reproducible improvisation route without changing canon."""
    plan = plan or {}
    rng, selected_seed = _rng(seed)
    selected: Dict[str, Dict[str, Any]] = {}
    alternatives: Dict[str, list[str]] = {}
    for dimension, options in VARIATION_MODULES.items():
        chosen = rng.choice(options)
        selected[dimension] = chosen
        alternatives[dimension] = [item["id"] for item in options if item["id"] != chosen["id"]]

    meme_context = plan.get("meme_context") if isinstance(plan.get("meme_context"), dict) else {}
    character_ids = _string_set(meme_context.get("character_ids"))
    continuity_state = plan.get("meme_continuity_state")
    if not isinstance(continuity_state, dict):
        continuity_state = meme_context.get("continuity_state")
    meme_continuity = build_meme_continuity_context(
        sorted(character_ids), continuity_state if isinstance(continuity_state, dict) else None,
    )
    selection_context = dict(meme_context)
    if not _string_set(selection_context.get("avoid_family_ids")):
        selection_context["avoid_family_ids"] = sorted({
            family_id
            for character in meme_continuity.get("characters", [])
            for family_id in character.get("recent_family_ids", [])
            if family_id
        })
    selection_plan = dict(plan)
    selection_plan["meme_context"] = selection_context
    recommendation_query = {
        "entity_keys": sorted(_string_set(meme_context.get("entity_keys")) | _string_set(meme_context.get("setting_entity_keys"))),
        "character_ids": sorted(character_ids),
        "character_names": _string_set(meme_context.get("character_names")),
        "setting_names": _string_set(meme_context.get("setting_names")),
        "event_names": _string_set(meme_context.get("event_names")),
        "phonetic_entity_keys": _string_set(meme_context.get("phonetic_entity_keys")),
        "meme_context": selection_context,
    }
    meme_recommendation = recommend_meme_candidates(
        recommendation_query,
        continuity_state=continuity_state if isinstance(continuity_state, dict) else None,
    )
    meme_candidates, meme_filter = select_meme_candidates(selection_plan)
    recommendation_ids = {
        item.get("candidate", {}).get("id")
        for item in meme_recommendation.get("recommendations", [])
        if isinstance(item, dict)
    }
    recommendation_active = bool(
        meme_recommendation.get("binding_context", {}).get("bindings")
        or _string_set(selection_context.get("categories"))
        or _string_set(selection_context.get("effect_tags") or selection_context.get("dramatic_effects"))
        or _string_set(selection_context.get("trigger_ids"))
    )
    preferred_candidates = [item for item in meme_candidates if item.get("id") in recommendation_ids]
    if recommendation_active and preferred_candidates:
        meme = rng.choice(preferred_candidates) if rng.random() < 0.75 else rng.choice(meme_candidates)
    else:
        meme = rng.choice(meme_candidates) if meme_candidates and rng.random() < 0.55 else None
    similar_pool = similar_meme_pool(meme.get("id"), limit=12) if meme else {"schema_version": "meme-association-v1", "seed_id": None, "similar_candidates": [], "candidate_pool_count": 0}
    review_name = plan.get("meme_review", {}).get("tolerance") if isinstance(plan.get("meme_review"), dict) else None
    if not isinstance(review_name, str):
        review_name = meme_context.get("review_tolerance") if isinstance(meme_context.get("review_tolerance"), str) else None
    tolerance_name, tolerance_config = resolve_tolerance(review_name)
    return {
        "version": "variation-v1",
        "chapter": chapter,
        "seed": selected_seed,
        "canon_lock": ["core", "character_choice", "causal_result", "thread_obligations", "future_reveal_boundaries"],
        "selected": selected,
        "alternatives": alternatives,
        "meme": meme,
        "meme_filter": meme_filter,
        "meme_usage_contract": {
            "schema_version": "meme-continuity-v1",
            "status": "candidate" if meme else "unused",
            "requires_character_binding": bool(meme),
            "character_ids": sorted(character_ids),
            "allowed_surface_modes": ["dialogue", "action", "object", "relationship", "inner_voice"],
            "record_fields": ["character_id", "meme_id", "surface_mode", "transform_mode", "observed_by", "evidence"],
            "do_not_promote_to_canon_automatically": True,
        },
        "meme_continuity": meme_continuity,
        "meme_association": {
            "schema_version": "meme-association-v1",
            "binding_context": meme_recommendation.get("binding_context", {}),
            "recommendations": [
                {
                    "candidate_id": item.get("candidate", {}).get("id"),
                    "score": item.get("score"),
                    "reasons": item.get("reasons", []),
                    "recommendation_type": item.get("recommendation_type"),
                }
                for item in meme_recommendation.get("recommendations", [])[:12]
            ],
            "phonetic_candidates": [
                {
                    "candidate_id": item.get("candidate", {}).get("id"),
                    "score": item.get("score"),
                    "reasons": item.get("reasons", []),
                    "recommendation_type": item.get("recommendation_type"),
                }
                for item in meme_recommendation.get("phonetic_recommendations", [])[:12]
            ],
            "similar_meme_pool": [
                {
                    "candidate_id": item.get("candidate", {}).get("id"),
                    "score": item.get("score"),
                    "relation": item.get("relation"),
                    "reasons": item.get("reasons", []),
                }
                for item in similar_pool.get("similar_candidates", [])
            ],
            "candidate_pool_count": meme_recommendation.get("candidate_pool_count", 0),
            "phonetic_candidate_pool_count": meme_recommendation.get("phonetic_candidate_pool_count", 0),
            "canon_status": "review_required",
        },
        "meme_review": {
            "schema_version": "meme-review-v1",
            "tolerance": tolerance_name,
            "tolerance_config": tolerance_config,
            "density_scopes": ["chapter", "arc", "volume", "character"],
            "fit_dimensions": ["trigger_alignment", "character_continuity", "genre_alignment", "category_alignment", "effect_alignment", "translation_evidence"],
            "scope": "local_meme_review_only",
            "do_not_block_global_director": True,
        },
        "rule": "Vary scene route and reaction, never the required causal result or future reveal boundary.",
    }


def format_variation_contract(contract: Optional[Dict[str, Any]] = None) -> str:
    contract = contract or build_variation_contract(0)
    lines = [
        "[CONTROLLED IMPROVISATION CONTRACT]",
        "Keep canon locks unchanged. Use the selected route as a pressure, not as a checklist.",
    ]
    for dimension, item in (contract.get("selected") or {}).items():
        lines.append(f"- {dimension}: {item.get('instruction', '')}")
    meme = contract.get("meme")
    if meme:
        lines.append(
            "- meme_slot: use only the emotional function and translate it into in-world language; "
            f"candidate={meme.get('label', meme.get('id', 'unknown'))}; never paste a trending slogan as narration."
        )
        trigger_text = ", ".join(
            trigger.get("description", "")
            for trigger in meme.get("trigger_conditions", [])
            if isinstance(trigger, dict)
        )
        if trigger_text:
            lines.append(f"- meme_trigger: {trigger_text}")
        dramatic_effect = meme.get("dramatic_effect") if isinstance(meme.get("dramatic_effect"), dict) else {}
        if dramatic_effect:
            effect_label = dramatic_effect.get("primary", "")
            effect_tags = ", ".join(sorted(_string_set(dramatic_effect.get("effect_tags"))))
            intensity = dramatic_effect.get("intensity", "")
            lines.append(f"- meme_effect: primary={effect_label}; tags={effect_tags}; intensity={intensity}")
        phonetic_candidates = contract.get("meme_association", {}).get("phonetic_candidates", [])
        if phonetic_candidates:
            lines.append(
                "- phonetic_name_event_pool: keep person/place/event homophone candidates separate; "
                "choose only after confirming entity identity and period fit."
            )
        usage_contract = contract.get("meme_usage_contract", {})
        if usage_contract.get("requires_character_binding"):
            lines.append(
                "- meme_continuity: bind this candidate to an explicit character and scene surface; "
                "record transformed evidence, never promote the label to a fixed catchphrase."
            )
    else:
        lines.append("- meme_slot: no meme required; a character reaction or object joke is preferred.")
    lines.append("- improvisation_test: include one unplanned but causal reaction, interruption or misread.")
    lines.append("- anti_flatness: do not narrate the outline in order; enter through action, friction or evidence.")
    return "\n".join(lines)


def validate_variation_distribution(
    rows: list[Dict[str, Any]],
    *,
    max_consecutive: int = 3,
    min_distinct: int = 2,
) -> Dict[str, Any]:
    """Check that generated chapters do not overuse one variation route."""
    errors: list[str] = []
    warnings: list[str] = []
    details: Dict[str, Any] = {}
    ordered = sorted(
        (row for row in rows if isinstance(row, dict)),
        key=lambda row: int(row.get("chapter", 0)),
    )
    for dimension in VARIATION_MODULES:
        values: list[str] = []
        chapters: list[int] = []
        for row in ordered:
            contract = row.get("variation_contract")
            selected = contract.get("selected", {}) if isinstance(contract, dict) else {}
            item = selected.get(dimension) if isinstance(selected, dict) else None
            value = item.get("id") if isinstance(item, dict) else None
            if not value:
                errors.append(f"chapter {row.get('chapter')}: missing variation {dimension}")
                continue
            values.append(str(value))
            chapters.append(int(row.get("chapter", 0)))

        counts = Counter(values)
        max_run = 0
        run_value = None
        current_value = None
        current_run = 0
        current_start = None
        longest_start = None
        longest_end = None
        for chapter, value in zip(chapters, values):
            if value == current_value:
                current_run += 1
            else:
                current_value = value
                current_run = 1
                current_start = chapter
            if current_run > max_run:
                max_run = current_run
                run_value = value
                longest_start = current_start
                longest_end = chapter
        if len(counts) < min_distinct and len(values) >= min_distinct:
            warnings.append(f"{dimension}: only {len(counts)} distinct route(s)")
        if max_run > max_consecutive:
            warnings.append(
                f"{dimension}: {run_value} repeated {max_run} times "
                f"(chapters {longest_start}-{longest_end})"
            )
        details[dimension] = {
            "counts": dict(sorted(counts.items())),
            "distinct_count": len(counts),
            "max_consecutive": max_run,
            "max_consecutive_value": run_value,
            "max_consecutive_range": [longest_start, longest_end]
            if longest_start is not None else [],
        }
    return {
        "status": "pass" if not errors and not warnings else "warning" if not errors else "error",
        "chapter_count": len(ordered),
        "max_consecutive_allowed": max_consecutive,
        "min_distinct_expected": min_distinct,
        "errors": errors,
        "warnings": warnings,
        "dimensions": details,
    }


def repair_variation_distribution(
    rows: list[Dict[str, Any]],
    *,
    max_consecutive: int = 3,
) -> Dict[str, Any]:
    """Repair high-risk consecutive reuse in-place using deterministic alternatives."""
    ordered = sorted(
        (row for row in rows if isinstance(row, dict)),
        key=lambda row: int(row.get("chapter", 0)),
    )
    repairs: list[Dict[str, Any]] = []
    for dimension, options in VARIATION_MODULES.items():
        recent: list[str] = []
        for row in ordered:
            contract = row.setdefault("variation_contract", {})
            selected = contract.setdefault("selected", {})
            item = selected.get(dimension) if isinstance(selected, dict) else None
            current = item.get("id") if isinstance(item, dict) else None
            if not current:
                continue
            if len(recent) >= max_consecutive and all(value == current for value in recent[-max_consecutive:]):
                candidates = [option for option in options if option["id"] not in recent[-max_consecutive:]]
                replacement = candidates[0] if candidates else next(
                    option for option in options if option["id"] != current
                )
                selected[dimension] = dict(replacement)
                contract.setdefault("alternatives", {})[dimension] = [
                    option["id"] for option in options if option["id"] != replacement["id"]
                ]
                repairs.append({
                    "chapter": int(row.get("chapter", 0)),
                    "dimension": dimension,
                    "from": current,
                    "to": replacement["id"],
                    "reason": f"连续复用超过{max_consecutive}章，按高危规则直接改选",
                })
                current = replacement["id"]
            recent.append(str(current))
    validation = validate_variation_distribution(ordered, max_consecutive=max_consecutive)
    return {"repairs": repairs, "validation": validation}
