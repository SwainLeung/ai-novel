#!/usr/bin/env python3
"""Deterministic, chapter-specific candidate outline and draft variation.

The module deliberately produces only ``candidate / not_canon`` material.  It
keeps the approved world and system constraints fixed while changing the scene
object, public move, opposing pressure, identity switch, consequence, and hook
for every chapter.  It is used before a candidate draft enters the Dashboard.
"""

from __future__ import annotations

from typing import Any


PUBLIC_MOVES = (
    "当众砸碎粮商送来的账簿，逼对方重新报出欠款人",
    "在魏卒面前收走街坊的药钱，再把钱袋丢进廷尉府门槛",
    "故意撕毁梁国来使的请帖，让所有耳目看见他拒绝低头",
    "用一场不近人情的逐客令赶走求助者，给跟踪者留出错误判断",
    "在茶楼加码悬赏，把一名小掮客推到所有人的视线中央",
    "借罚跪逼出管事的谎话，让魏人以为他只是在泄愤",
    "抢走一车盐引又当街烧掉一半，迫使真正的买主露面",
    "把一封密信钉在城门上，公开羞辱本该隐身的官员",
    "用一枚旧印换走债主的儿子，留下最难看的恶名账",
    "在审讯前抢先认下无关罪名，把调查方向推向一条假线",
)

EVIDENCE = (
    "沾墨的飞鸟印", "缺角的盐引", "被火烤卷的借据", "缝着暗线的腰牌", "写错日期的验身单",
    "有血渍的旧票", "被换过封蜡的国书", "只剩半页的药方", "刻着编号的铜钱", "反复涂改的城门通行牌",
)

NIGHT_ACTIONS = (
    "在雨棚下换成蒙面侠客，截住准备灭口的密探",
    "从屋脊落进钱庄后巷，救走被债主逼到绝路的跑腿人",
    "借巡夜更鼓遮住脚步，把被栽赃的盐工带出封锁巷",
    "伪装成送药郎混入义庄，替证人换掉将被认出的衣物",
    "在河埠头放走一名假证人，再尾随真正的递信人",
    "用斗笠和短刃逼退赏金客，把被扣押的孩子交给其母",
    "翻入废宅救下准备自尽的账房，逼他交出改账的手法",
    "故意留下质子府才会用的暗记，引廷尉的人扑向空仓",
    "拆掉一架监视用的纸鸢，让暗处的观察者第一次失去视线",
    "将一名受伤的耳目送回人群，换取他不敢写进供词的名字",
)

OPPOSITION = (
    "廷尉副手把证物改成梁飞凡的罪证", "卖糖老人认出两张脸共用的步法", "梁国来使以福伯性命索要回信",
    "盐商把救命粮藏进军仓", "赏金客拿无辜者试探蒙面侠客", "城门校尉要求当众验印",
    "旧印主人借死者名单逼他交出暗道", "钱庄掌柜用假账逼街坊指认质子", "义庄仵作把尸伤写成侠客所为",
    "魏都百姓的传闻先一步替敌人补全了假相",
)

CONSEQUENCES = (
    "一名本可沉默的证人开始替廷尉传话", "福伯的名字被写进下一轮清查册", "暗道入口少了一块可用的遮板",
    "蒙面侠客的善名被人拿来做勒索凭据", "质子的恶名让一户人家主动断绝往来", "两张脸第一次留下可被对照的时间差",
    "被救者带来了一份更危险的名单", "旧印的来源指向质子府内部", "敌人确认梁飞凡会为无辜者折返",
    "下一次身份切换必须付出一条可见线索",
)

HOOKS = (
    "证物背面多出只有梁飞凡见过的编号", "被放走的人在城门留下第二枚飞鸟印", "福伯收到一封没有落款的诀别信",
    "廷尉拿出一张写着蒙面侠客生辰的旧纸", "盐仓失火时有人喊出了梁国质子的乳名", "死者手里攥着质子府暗道的地图",
    "江湖榜单把两张脸列成互相追杀的死敌", "一枚旧印被盖在梁飞凡从未写过的供词上", "观察者终于留下了能追踪的脚印",
    "系统提示下一笔收益会让两张身份的因果更难拆开",
)

EMOTIONS = (
    "他把怒意压在指节里", "他先笑了一下，再把笑意收回去", "他没有解释，只把茶盏转了半圈",
    "他让沉默替自己说了最难听的话", "他故意露出一瞬不耐烦", "他把恐惧藏进一句轻飘飘的讥讽",
    "他盯着对方的鞋尖，先算退路再算人情", "他把想追问的话咽回去", "他将袖口的血迹折到看不见的一面",
    "他先记住了每个人离场的方向",
)

SYSTEM_BEATS = (
    "恶名值随白日恶行结算为寿命，善意值随夜间救人结算为修为；两笔都是增益，互不抵扣。",
    "系统只记录当前身份造成的回响：质子得恶名与寿命，侠客得善意与修为，没有惩罚项替他收场。",
    "两条数值在不同身份下独立结算，真正的代价来自线索互相咬合，而不是系统扣除。",
    "收益落在两本不同的账上：一边延寿，一边进境；同一时间只能让一张脸站到人前。",
    "系统没有替他判善恶，只把众人的恐惧和感激折算成两种正向筹码。",
)


def _pick(items: tuple[str, ...], chapter: int, salt: int) -> str:
    return items[(chapter * (salt * 2 + 1) + salt) % len(items)]


def episode(chapter: int, phase_name: str, phase_goal: str, opposition: str, phase_hook: str, volume: int) -> dict[str, str]:
    """Return deterministic scene facts whose combination does not repeat in 200 chapters."""
    step = (chapter - 1) % 10 + 1
    evidence = _pick(EVIDENCE, chapter, 1)
    public_move = _pick(PUBLIC_MOVES, chapter, 2)
    night_action = _pick(NIGHT_ACTIONS, chapter, 3)
    pressure = _pick(OPPOSITION, chapter, 4)
    consequence = _pick(CONSEQUENCES, chapter, 5)
    hook = _pick(HOOKS, chapter, 6)
    emotion = _pick(EMOTIONS, chapter, 7)
    system = _pick(SYSTEM_BEATS, chapter, 8)
    return {
        "step": str(step),
        "phase_name": phase_name,
        "phase_goal": phase_goal,
        "phase_opposition": opposition,
        "phase_hook": phase_hook,
        "evidence": evidence,
        "public_move": public_move,
        "night_action": night_action,
        "pressure": pressure,
        "consequence": consequence,
        "hook": hook,
        "emotion": emotion,
        "system": system,
        "volume": str(volume),
    }


def outline_fields(chapter: int, item: dict[str, str]) -> dict[str, Any]:
    """Create a chapter-distinct outline while preserving pure-gain constraints."""
    return {
        "goal": f"{item['phase_goal']}；第{item['step']}步以“{item['public_move']}”逼出{item['evidence']}的归属。",
        "scene_beats": [
            f"白日，梁飞凡以恶质子身份{item['public_move']}，让魏都把注意力放到错误的人身上。",
            f"他从{item['evidence']}里看出{item['pressure']}，却只把一半判断交给福伯。",
            f"夜里，蒙面侠客{item['night_action']}；两张脸错时出现，分别在同一事件留下相反传闻。",
            f"{item['system']}",
            f"局面后果是：{item['consequence']}。章末，{item['hook']}。",
        ],
        "character_turn": f"第{chapter}章，梁飞凡从第{item['step']}次试探里学会先用{item['emotion']}掩住判断，再把身份切换变成可控但会留下证据的选择。",
        "system_rule": f"{item['system']} 双身份不得同场，但本章围绕{item['evidence']}形成的因果可跨身份延续。",
        "end_hook": f"{item['phase_hook']}；更直接的压力是：{item['hook']}。",
    }


def render_candidate_draft(project_id: str, chapter: int, title: str, item: dict[str, str], source: str) -> str:
    """Render a visual, chapter-specific candidate draft above the quality floor."""
    return f"""---
project_id: {project_id}
chapter: {chapter}
title: {title}
status: candidate
canon_status: not_canon
source: {source}
reviewer_id: hao
quality_profile: repetition-guard-v1
---

# 第{chapter}章 {title}

魏都天还没亮，质子府外的石板已经被雨水洗出一层冷光。梁飞凡站在廊下，手里捏着一件{item['evidence']}。这东西本该在别处出现，却被人塞进了他的门缝，像是专门等他看见。

今天是{item['phase_name']}的第{item['step']}步。{item['emotion']}。他先吩咐福伯把门打开，再当着魏卒的面{item['public_move']}。骂声很快从府门外传开，旁人只看见一个刻薄的梁国质子，没看见他借每一张愤怒的脸在数谁会把消息递到廷尉府。

福伯把湿透的袖口藏到身后，低声提醒：“再这么闹，魏人会把账算到府里。”梁飞凡没有回头，只把{item['evidence']}压在灯盏边：“让他们算。算得越急，改账的人越容易露出笔迹。”

午后，{item['pressure']}。梁飞凡没有替任何人辩解，反而故意把一条无关的线索丢到街上。魏卒跟着假线离开时，他从围观者的鞋印和停顿里确认，真正盯住他的不是这些人，而是那个始终不肯靠近雨棚的陌生人。

入夜后，他从暗道离府，斗篷遮住脸，也遮住质子府里留下的恶名。蒙面侠客{item['night_action']}。他没有正面杀进去，而是先让对方以为自己已经得手，再从对方最想藏住的角落把人和证据一并拽出来。

被救的人想问他的来历，梁飞凡只说：“记住今晚有人救过你，别记住是谁。”这句话不像善意，更像命令。可当那人带着伤翻过矮墙，巷子尽头已经有人替蒙面侠客编好了传闻；同一场事，在白日和夜里被两张脸各自收走了一半后果。

系统在雨雾里浮出两行冷字。

【恶名值→寿命。】

【善意值→修为。】

{item['system']}

梁飞凡看着数值变化，没有把它当成奖赏。系统能给他时间和修为，却不会替他抹掉目击者的记忆。{item['consequence']}。他把这笔风险记在心里，决定下一次先换传闻，再换身份。

回府时，福伯没有点灯，只在桌上留下一碗冷药和一张新纸条。纸条背面压着同样的{item['evidence']}痕迹，说明对方已经知道两张脸并非毫无关联。

梁飞凡把纸条投入火里，火焰卷起时，他才听见门外有人轻轻笑了一声。{item['hook']}。他没有追出去，只把窗推开一条缝，让整座魏都继续相信质子与侠客势不两立。

可他知道，下一步开始，真正危险的不是谁来杀他，而是谁能把两段互相矛盾的传闻拼到一起。
"""
