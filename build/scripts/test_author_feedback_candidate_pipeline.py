#!/usr/bin/env python3
"""Regression checks for candidate-only author feedback and lead maintenance."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import project_context
from author_feedback_candidate_pipeline import (
    author_feedback_status,
    backfill_author_revision_observations,
    confirm_human_candidate_draft,
    _observe,
)
from candidate_volume_readiness import build_volume_readiness_candidates
from generate_volume_one_candidate_drafts import generate_volume_one_candidates, update_volume_one_candidate_draft
from golden_three_candidates import apply_golden_three_candidates, get_golden_three_candidates
from human_writing_readiness import _load, _save, confirm_ai_proposal, readiness_path
from initial_book_blueprint import advance_to_rough_outline, generate_initial_blueprint, select_volume


_SEED_GROUP_A = (
    "质子府的雨下到后半夜才见小。梁飞凡没有睡，坐在中厅最暗的那把椅子上，手边搁着一只凉透的茶盏。福伯把廊下的灯一盏一盏熄了，又在他面前放下一碗热汤，什么都没问。府外偶尔传来马蹄声，由远及近，再由近及远，像有人专门骑着马在街口绕圈，数他这扇门里还剩几点灯火。梁飞凡直到马蹄声第三次经过，才把茶盏放下，说了一句让福伯不敢接话的话：“把明天要用的东西都备好，我要出城一趟。”",
    "天亮之前，他果然从后门离开。斗笠压得很低，脚步踩在积水里没有声音。他先绕到卖糖老人的铺子后面，从墙缝里抽出一张油纸裹着的纸条，看了一眼就塞进怀里；又往城西的旧当铺走，在门口和守夜的伙计错身而过时，把一枚铜钱留在门槛缝里。三条街走完，他身后多了两名缀着不放的尾巴。梁飞凡没有回头，只是拐进一条只容一人通过的窄巷，贴着墙站定。那两人追进来时，巷子里已经只剩雨声。",
    "等他回到质子府，天已经蒙蒙亮。福伯等在门后，看见他衣摆上的泥点，没有问去处，只低声说夜里廷尉府的人来敲过门，说是例行巡查，却把每间屋子的窗台都摸了一遍。梁飞凡听完没有动气，反倒笑了一声：“摸窗台，是在数我屋里有没有第二个人的脚印。”他脱下外袍，把那张油纸纸条压在书页里，目光落在书案一角，那里压着一枚昨天刚出现的飞鸟印。他知道，留印的人要的从来不是他害怕，而是他先乱。",
    "他偏不先乱。白天他照常到前厅理事，把质子府的账册翻得哗哗响，对来探望的魏国官员不冷不热，只在对方提起梁国使团时，故意把茶盏重重一搁，摔出半声脆响。官员走后，福伯低声说外头都在传，梁国质子脾气越来越坏，迟早要闯大祸。梁飞凡听见这话反而放心了。传得越离谱，藏在暗处的人越愿意凑近来看。他转身回屋，从书页里抽出那张纸条，就着灯又看了一遍，指尖在最后一行字上停住。那里写着一段他等了很久的消息。",
)
_SEED_GROUP_B = (
    "魏都东城的巷子比质子府冷得多。雨从屋檐连成线，把墙根的青苔浇得发亮。梁飞凡换了身灰布衣裳，脸上抹了半道灰，混在等夜香的队伍里，没人多看他一眼。他真正要等的人，蹲在巷口那棵老槐树下，手里攥着一根旱烟杆，烟锅里的火星明明灭灭，像在给谁打暗号。等到更夫敲过三更，那人才起身，往巷子深处走去。梁飞凡隔了三步跟着，经过两个岔口，确认没有尾巴，才加快脚步，与那人在一扇钉满铁皮的门前会合。",
    "门里没有点灯。那人把旱烟杆在鞋底磕了磕，压低声音说近日有人出高价，要买质子府夜里的动静，连几点熄灯、几个人守夜都明码标价。梁飞凡听完沉默片刻，问买主是谁。那人摇头，说只见过中间人，戴一顶旧毡帽，说话带着北边的口音，走起路来右脚先着地。梁飞凡把这三条记在心里，从怀里摸出一串铜钱放在门槛上，又补了一句：“下次他再来，就说质子府夜里养了条恶犬，见人就咬。”那人咧嘴笑了一下，没有接钱，转身钻进雨里。",
    "回程的路上，梁飞凡绕道经过那座卖糖老人的旧铺。铺子门窗紧闭，门口贴着一张泛黄的迁铺告示，落款日期却是三年前。他站在檐下看了片刻，想起老人从前说过，铺子底下有一间地窖，直通一条旧水道。他没有进去，只把告示角落那枚不起眼的墨点记下来——那不是污渍，是有人用炭笔画了一半的鸟印。梁飞凡收回目光，快步离开。他知道这条线索现在还不能碰，一碰，就会把夜里那顶旧毡帽引到质子府门口来。",
    "回到质子府时天还没亮透。他照旧从后门进，先把灰布衣裳换下，把手上的灰土洗净，才去前厅坐下，像一夜未动似的端起那碗凉了的茶。福伯进来添炭，不经意地说了一句，昨夜西城当铺的伙计被人问过话，问的是近来有没有人拿旧印典当。梁飞凡端着茶盏的手没有停，只嗯了一声，心里却把这句话和昨夜那顶旧毡帽连在一起。两条线都指向同一件东西——那枚反复出现的飞鸟印。他放下茶盏，决定下一次，让印子自己开口。",
)
_SEED_GROUP_C = (
    "梁飞凡今早没有出府，却把质子府上下折腾得不轻。他先让人把前厅的桌椅换了个摆法，又嫌廊下灯笼挂得歪，指使两名小厮爬上爬下重挂了三回，最后连灶上的厨子都被叫来问今天吃什么，问完又不置可否，摆摆手让人退下。魏国派来照看他的那名官员坐在偏厅，看得眉头直皱，忍不住说质子今日好大的火气。梁飞凡这才像是刚想起他在，转过脸来，笑得很客气：“火气大些好，省得外人以为梁国质子是好捏的柿子。”",
    "官员走后，梁飞凡立刻收了笑。他让福伯关上正门，独自回到书房，从暗格里取出一只漆盒。盒里没有值钱的东西，只有半张羊皮纸，上面用细炭笔画着几条水道，其中一条从他脚下穿过整座魏都，通到城外的旧渡口。他看了很久，把羊皮纸折好，重新放进暗格，又取出一枚新磨的墨锭，在砚台里慢慢研开。他研得很慢，像是在等什么。果然，不到一炷香，墙外传来三声极轻的叩击，长短长短，是他和那位江湖朋友约好的暗号。",
    "梁飞凡没有立刻回应。他走到窗边，隔着窗纸看出去，院墙上空无一人，叩击声却还在继续，每一声都比前一声急。他这才用指节在窗棂上回了两下，短长，意思是今夜不便。墙外的声音立刻停了，停得干净利落，像从未出现过。梁飞凡退回书案前，把研好的墨汁倒进一只旧瓷碟，又用炭笔在纸上画了一枚飞鸟印的轮廓，在印尾处补了半笔。他盯着那半笔看了许久，忽然把纸团起来丢进炭盆，看着它烧成灰。他心里清楚，今夜不该让任何人靠近质子府。",
    "傍晚，福伯端饭进来时，看见书案上多了一本翻开的旧书，压在书页里的那张油纸纸条已经不见了。福伯没有问，梁飞凡也没有解释，只是接过碗筷，像平常一样吃饭。饭吃到一半，他忽然说：“明日若有人来送东西，你收下，不必问我。”福伯应了一声，退了出去。梁飞凡放下碗，走到窗前。雨已经停了，天边压着一层乌沉沉的云，云缝里漏出一点惨白的光，照在院墙的瓦当上。他看了很久，才低声对自己说了一句谁也听不清的话，然后把窗关上，转身没入灯影里。",
)


def _seed_golden_body(card: dict, chapter: int) -> str:
    group = {1: _SEED_GROUP_A, 2: _SEED_GROUP_B, 3: _SEED_GROUP_C}.get(chapter, _SEED_GROUP_A)
    goal = str(card.get("core_turn") or card.get("title") or "")
    hook = str(card.get("end_hook") or "")
    segments = list(group)
    segments.insert(2, "这一夜，他真正要办的事只有一件：" + goal)
    if hook:
        segments.append("离开前，他最后看了一眼来路。那里留着半句只有他自己看得懂的话：" + hook)
    return "\n\n".join(segments)


def _seed_golden(context, cards: list[dict]) -> None:
    path = context.pages_dir / f"{context.project_id}__golden-three-detailed-outline-candidates.json"
    path.write_text(json.dumps({"project_id": context.project_id, "status": "candidate", "canon_status": "not_canon", "chapters": [{"chapter": card["chapter"], "title": card["title"], "goal": card["core_turn"], "scene_beats": [card["opening"]], "character_turn": "候选", "system_rule": "候选", "end_hook": card["end_hook"], "status": "candidate", "canon_status": "not_canon"} for card in cards]}, ensure_ascii=False), encoding="utf-8")
    directory = context.drafts_dir / "candidates"
    directory.mkdir(parents=True, exist_ok=True)
    for card in cards:
        body = _seed_golden_body(card, int(card["chapter"]))
        (directory / f"chapter-{card['chapter']:04d}__golden-three-candidate.md").write_text(f"---\nproject_id: {context.project_id}\nchapter: {card['chapter']}\ntitle: {card['title']}\nstatus: candidate\ncanon_status: not_canon\nsource: test\n---\n\n# 第{card['chapter']}章 {card['title']}\n\n{body}\n", encoding="utf-8")


def test_human_revisions_update_profile_and_ten_confirmations_extend_lead() -> None:
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        old_root, old_registry = project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE
        project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE = root, root / "projects" / "registry.json"
        try:
            context = project_context.register_project("feedback-book", "Feedback Book", title="Feedback Book")
            generate_initial_blueprint("feedback-book")
            select_volume("feedback-book", 1, "editor-1")
            advance_to_rough_outline("feedback-book")
            build_volume_readiness_candidates("feedback-book")
            apply_golden_three_candidates("feedback-book")
            _seed_golden(context, get_golden_three_candidates("feedback-book")["chapters"])
            for chapter in range(1, 101):
                confirm_ai_proposal(context, chapter, "editor-1", "确认候选 Readiness。")
            generate_volume_one_candidates("feedback-book")
            for chapter in range(1, 11):
                body = f"梁飞凡站在魏都的雨里。\n\n“第{chapter}章，继续查。”\n\n他将恶名值兑换寿命，再在夜里以蒙面大侠积累善意值。"
                update_volume_one_candidate_draft("feedback-book", chapter, body, "editor-1", f"人工改写第{chapter}章。")
                result = confirm_human_candidate_draft("feedback-book", chapter, "editor-1", f"确认第{chapter}章人工改写。")
            assert result["lead"]["triggered"] is True
            assert result["lead"]["created_chapters"] == list(range(101, 111))
            status = author_feedback_status("feedback-book")
            profile = status["style_profile"]
            assert profile["sample_count"] == 10
            assert profile["schema_version"] == "author-style-profile-candidate-v2"
            assert profile["style"]["pov"] == "第三人称限知"
            assert profile["style"]["pov_confidence"] > 0
            assert profile["style"]["sentence_chars_std"] >= 0
            assert profile["style"]["paragraph_p50_chars"] > 0
            assert profile["style"]["opening_modes"]
            assert profile["style"]["closing_modes"]
            assert "1" in profile["segmentations"]["per_volume"]
            assert "learning_signals" in profile
            assert "observations_summary" in profile
            assert status["lead"]["confirmed_draft_count"] == 10
            assert status["lead"]["highest_candidate_chapter"] >= 110
            assert status["lead"]["last_auto_run"]["style_profile_schema_version"] == "author-style-profile-candidate-v2"
            readiness = _load(readiness_path(context))["chapters"]
            assert readiness["1"]["author_revision_observations"]["narrative_candidate"]["pov"] == "第三人称限知"
            assert len(readiness["1"]["author_revision_history"]) >= 2
            history_entry = readiness["1"]["author_revision_history"][-1]
            assert "revision_delta_candidate" in history_entry
            assert readiness["1"]["readiness_delta_candidate"]["opening_mode"] in ("dialogue_open", "action_open", "environment_open", "narration_open")
            assert readiness["101"]["proposal"]["candidate_only"] is True
            assert readiness["101"]["writing_detection"] is None
            auto_draft = context.drafts_dir / "candidates" / "chapter-0101__auto-lead-candidate.md"
            assert auto_draft.exists()
            text = auto_draft.read_text(encoding="utf-8")
            assert "canon_status: not_canon" in text
            assert not list(context.chapters_dir.glob("*"))
        finally:
            project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE = old_root, old_registry


def test_dashboard_exposes_author_feedback_controls() -> None:
    html = (Path(__file__).resolve().parents[1] / "dashboard" / "project-v2-writing.html").read_text(encoding="utf-8")
    server = (Path(__file__).resolve().parents[1] / "dashboard" / "server.py").read_text(encoding="utf-8")
    assert 'id="authorFeedback"' in html
    assert "确认本章人工改写" in html
    assert "/api/author-feedback/status" in html
    assert "/api/candidate-drafts/${packet.chapter}/confirm" in html
    assert "confirm_human_candidate_draft" in server
    assert "author_feedback_status" in server


def test_observe_v2_dimensions_and_backfill() -> None:
    """Pure-function v2 observation/delta plus a lightweight backfill round."""
    previous = "梁飞凡坐在廊下看雨。\n\n“殿下，还要闹大？”福伯低声问。\n\n他感到一阵寒意，心里盘算着下一步。"
    body = "梁飞凡坐在廊下看雨，指腹压着那张纸条。\n\n“殿下，还要闹大？”福伯低声问。\n\n“不闹大，藏着的人怎么肯动。”梁飞凡把纸条投入灯焰。\n\n雨声里，远处传来一声极轻的冷笑。"
    observation = _observe(body, previous_body=previous)
    narrative = observation["narrative_candidate"]
    assert narrative["sentence_chars_percentiles"]["p50"] > 0
    assert narrative["dialogue_share"] > 0
    assert observation["composition_candidate"]["paragraph_mix"]["dialogue"] >= 1
    assert observation["composition_candidate"]["opening_mode"] == "environment_open"
    assert observation["texture_candidate"]["inner_voice_marks"] >= 0
    delta = observation["revision_delta_candidate"]
    assert delta["status"] == "changed"
    assert delta["removed_ai_template_hits"] >= 0
    assert delta["removed_inner_voice_marks"] > 0
    assert "previous_draft_sha256" in observation
    unchanged = _observe(body, previous_body=body)
    assert unchanged["revision_delta_candidate"]["status"] == "unchanged"

    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        old_root, old_registry = project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE
        project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE = root, root / "projects" / "registry.json"
        try:
            context = project_context.register_project("backfill-book", "Backfill Book", title="Backfill Book")
            candidates = context.drafts_dir / "candidates"
            candidates.mkdir(parents=True, exist_ok=True)
            (candidates / "chapter-0007__volume-one-candidate.md").write_text(
                "---\nproject_id: backfill-book\nchapter: 7\nstatus: candidate\ncanon_status: not_canon\n"
                "last_human_editor: hao\nlast_human_edit_at: 2026-09-03T00:51:11Z\n---\n\n# 第7章 旧印\n\n"
                "魏都的雨没停。梁飞凡把灯芯拨亮，等一个该来的人。\n\n“殿下，廷尉府有人递话。”福伯立在门边。\n\n梁飞凡没有回头：“让他们等着。”\n",
                encoding="utf-8",
            )
            data = _load(readiness_path(context))
            data.setdefault("chapters", {})["7"] = {"chapter": 7, "proposal": {"canon_status": "not_canon"}, "writing_detection": {"state": "locked"}}
            _save(readiness_path(context), data)
            result = backfill_author_revision_observations("backfill-book")
            assert result["filled_chapters"] == [7]
            refreshed = _load(readiness_path(context))["chapters"]["7"]
            assert refreshed["author_revision_observations"]["narrative_candidate"]["pov"] == "第三人称限知"
            assert refreshed["author_revision_history"][0]["editor_id"] == "hao"
            assert refreshed["readiness_delta_candidate"]["status"] == "candidate_backfilled"
            profile = author_feedback_status("backfill-book")["style_profile"]
            assert profile["schema_version"] == "author-style-profile-candidate-v2"
            assert profile["sample_chapters"] == [7]
            # backfill is idempotent
            second = backfill_author_revision_observations("backfill-book")
            assert second["filled_chapters"] == []
            assert len(_load(readiness_path(context))["chapters"]["7"]["author_revision_history"]) == 1
        finally:
            project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE = old_root, old_registry


if __name__ == "__main__":
    test_human_revisions_update_profile_and_ten_confirmations_extend_lead()
    test_dashboard_exposes_author_feedback_controls()
    test_observe_v2_dimensions_and_backfill()
    print("author_feedback_candidate_pipeline=PASS")
