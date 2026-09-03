#!/usr/bin/env python3
"""Apply the user-directed three-chapter system-reveal revision.

The revision deliberately preserves chapter one's existing human-written
foundation (the hostage-mansion confrontation, Fu Bo, the hidden passage,
and the masked rescue).  It only replaces its two explanatory system blocks,
then revises chapters two and three plus their candidate detailed outline.

All writes use the candidate-draft save contract: the result remains
candidate/not_canon and Readiness is synchronized without altering its locked
human-approved brief.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from generate_volume_one_candidate_drafts import update_volume_one_candidate_draft


ROOT = Path(__file__).resolve().parents[2]
PROJECT_ID = "nd260830"
DRAFTS = ROOT / "projects" / PROJECT_ID / "drafts" / "candidates"
OUTLINE = ROOT / "projects" / PROJECT_ID / "planning" / f"{PROJECT_ID}__golden-three-detailed-outline-candidates.json"
VOLUME_ONE_OUTLINE = ROOT / "projects" / PROJECT_ID / "planning" / f"{PROJECT_ID}__volume-1-detailed-outline-candidates.json"
NOTE = "按用户指令分三章渐进揭露善恶值转化系统；保留第一章既有质子府、福伯、暗道与蒙面救人基础。"


def candidate_body(chapter: int) -> str:
    path = next(DRAFTS.glob(f"chapter-{chapter:04d}__*.md"))
    raw = path.read_text(encoding="utf-8-sig")
    _, _, body = raw.split("---\n", 2)
    body = body.lstrip()
    if body.startswith("# "):
        body = body.split("\n", 1)[1]
    return body.strip()


def replace_once(value: str, start: str, end: str, replacement: str) -> str:
    if value.count(start) != 1 or value.count(end) != 1:
        raise ValueError(f"protected chapter-one anchor missing or ambiguous: {start[:12]!r} -> {end[:12]!r}")
    left, tail = value.split(start, 1)
    _, right = tail.split(end, 1)
    return left + replacement.rstrip() + "\n\n" + end + right


def revise_chapter_one(body: str) -> str:
    for anchor in ("福伯", "狭窄地道", "蒙面", "梁飞凡"):
        if anchor not in body:
            raise ValueError(f"chapter one foundation anchor was not found: {anchor}")
    if "【善恶值转化系统，已唤醒。】" in body and "【未命名人心反馈已记录。】" in body:
        return body

    body = replace_once(
        body,
        "【善恶值转化系统】",
        "他起身，推开书架后的",
        """【善恶值转化系统，已唤醒。】
【宿主：梁飞凡。】
【剩余寿元：99年。】
【恶名结算：可转化寿元8.5年。】
【提示：让他们畏惧你，才能让自己活下去。】
【检测到另一类人心反馈；需在下一次身份切换后解锁。】

梁飞凡没有去看更多。九十九年听着还长，可在这座连质子都能被人随手拿捏的魏都，一场病、一封伪信、一次“意外”便足以把年月削得干干净净。他得先把命攥住。""",
    )
    return replace_once(
        body,
        "梁飞凡忽然明白了。",
        "梁飞凡望着城中灯火",
        """梁飞凡视野边缘浮起两道一明一暗的墨痕，像两笔尚未落定的账。

【未命名人心反馈已记录。】
【当前权限：不可展开。】

他抬手按住斗笠边缘，没有追问。白日里众人的咒骂让他多了一截能握在手里的寿命；夜里这场救人，显然也替他留下了别的东西。那东西暂时没有名字，却已经把魏都的棋局推得更深。""",
    )


CHAPTER_TWO = """天一亮，魏都最大的茶楼便贴出了一张新悬赏。

纸上只有八个字：缉拿蒙面，生死不论。

落款却是梁飞凡。

赏银三百两，足够一个寻常人家吃上数年。消息刚出门，便被挑水的、跑堂的、替人写状子的传遍了半座城。人人都说梁国质子疯了：昨夜蒙面侠客刚在西巷救人，他白日便要买那人的脑袋。

梁飞凡坐在二楼临窗的位置，慢条斯理地吹开茶沫。楼下每一句“梁国恶犬”，都像往他看不见的账上添了一笔。

【恶名结算：+12。】
【寿元可转化额度：增加。】

建将府书吏坐到他对面，笑得像一条晒干的蛇：“殿下肯替魏都除害，倒叫下官刮目相看。”

“本殿下不要你刮目相看。”梁飞凡把悬赏令推过去，“我要他的人头。若活捉，送进质子府。我亲手摘他的斗笠。”

书吏满意而去。梁飞凡垂眼看着杯中浮叶，指腹轻轻敲了两下桌沿。三百两银子只是饵，他要的是让全城先相信：梁飞凡与蒙面侠客，不共戴天。

入夜后，质子府的后墙没有开门。

一名黑衣斗笠客却从废井旁的阴影里翻出，贴着屋檐掠过，落进安放赏银的驿仓。仓中四名魏卒正围火盆赌钱，锁着的铁箱旁还蜷着一个十来岁的孩子。孩子怀里护着半块冷饼，手腕被麻绳勒得发紫。

“谁家的？”蒙面人压低声音。

孩子咬着牙不说话，直到看见他把短刃斩向锁链，才颤声道：“我爹替人送信，被他们说是江湖同党……我没偷银子。”

蒙面人没有取走铁箱，只挑开锁扣，将三百两赏银尽数倒在赌桌上。银锭撞得魏卒脸色大变。他又把箱底一枚沾泥的旧印按进雪水里，留下半枚残缺的梁国鸟纹。

“蒙面侠客劫赏银了！”

惊叫声冲出驿仓。黑衣人已带着孩子跃上屋脊，只留下半截断绳和一道通往质子府方向的浅痕。

第二日清晨，建将府果然带人闯进质子府。书吏将半枚旧印扔到梁飞凡脚边，冷声道：“蒙面贼人为何会有梁国旧印？”

梁飞凡穿着寝衣坐在廊下喂鱼，脸上先是一僵，随即压成更难看的怒意：“我悬赏要杀的人，偷了我的旧物，再把脏水泼回来。你们建将府连这种伎俩都看不穿？”

书吏盯着他。梁飞凡却在捡起旧印时，摸到断口里一缕冰凉的气息。那不是金铁，也不是雨水。它沿着指尖钻入经脉，像一根沉睡许久的细线。

昨夜被救的孩子，此刻正躲在街角摊后，望向远处质子府的高墙。没人知道他在谢谁，可那一点不肯熄灭的感激，还是穿过喧嚣落进梁飞凡眼前。

【善意结算：+7。】
【善意可转化为修炼年限。】
【当前修为：炼气一层。】

梁飞凡指节微紧。原来白日的恶名替他续命，夜里的善意替他修行；两笔账并不相杀，却会在同一座城里留下彼此咬合的痕迹。

旧印上的凉意再度跳动。

【探索任务簿，开启。】
【首条线索：魏无极修炼残卷。】
【说明：完整传承藏于魏都之内。】

梁飞凡抬起眼，正撞上书吏审视的目光。他将旧印攥进掌心，笑得阴冷：“怎么，还要本殿下替你们把贼抓回来？”

书吏没有回答，只从袖中取出另一半完整鸟纹印。

两枚断口，严丝合缝。"""


CHAPTER_THREE = """魏都校场的风很硬，刮在脸上像钝刀。

梁飞凡被押到高台中央时，四周已围满看热闹的人。魏国百姓想看梁国质子倒霉，江湖客想看蒙面侠客现身，建将府则想从两人之间扯出一条能通向梁国的线。

书吏将完整鸟纹印按在案上，声音传遍校场：“梁飞凡，你悬赏蒙面侠客；蒙面侠客却持有你的旧印。你二人究竟是什么关系？”

高台另一头吊着一个浑身血污的信使，正是前夜在西巷被蒙面人救下的人。他望向梁飞凡时没有半点感激，只有警惕与怨恨。对他而言，救命的是蒙面侠客；眼前这位梁国质子，却是要买侠客性命的恶人。

梁飞凡很满意这份误会。

“关系？”他抬起头，声音里带着压不住的戾气，“若他敢来，本殿下便亲手斩他。”

书吏冷笑：“如何证明？”

梁飞凡望向校场外的屋脊。那里空无一人，所有人却都相信，蒙面侠客若还在魏都，就不会放着这个证人去死。

“他若来，我便杀他。”

话音刚落，一柄短签破风而至，擦着梁飞凡肩头钉入木柱。黑衣斗笠客踏雪落下，身影快得像一抹被风卷碎的墨。

“蒙面侠客！”

校场轰然沸腾。

梁飞凡拔剑迎上。两人从高台杀到旗杆下，剑刃与短签每一次相撞都迸出火星。梁飞凡的剑狠而直，蒙面人的步子轻而诡；旁人看见的是死敌搏命，只有他自己知道第三步该往哪里退，第五剑该挑向哪一块裂砖。

他故意让剑锋划破手臂，血沿着袖口滴进雪里。黑衣人也在众目睽睽下被他削落半片斗笠，踉跄后退。

就在所有人的目光都追着这场厮杀时，一根细索从高台下弹起，割断了信使腕上的绳。黑衣人借一次交锋的遮掩，将信使拽入烟尘。梁飞凡反手一剑斩碎木架，轰塌的旗杆挡住追兵，也把自己半跪在雪泥中的狼狈留给所有人看。

“追！”他抬头厉喝，眼底杀意逼真得无人敢近。

书吏终于露出满意神色。梁飞凡刺杀未遂，蒙面侠客劫走证人——这场戏足够让魏都相信两人是死敌。

可当人群散开，梁飞凡的视野里却同时浮现两页账簿。一页墨黑，一页微白。它们没有互相吞噬，只在同一场风雪里各自亮起。

【恶名值：850。】
【可转化寿元：8.5年。】
【当前剩余寿元：99年。】

【善意值：500。】
【可转化修炼年限：5年。】
【当前修为：炼气一层。】

梁飞凡扶剑起身，才看见账簿后又翻开了第三页。

【探索点：250。】
【灵气诀：残缺版。补全推演需探索点996，另需核心传承线索。】
【木子飞刀：上篇。补全推演需探索点700，另需取得中篇。】

鸟纹旧印在他掌中发烫，校场地下却有一缕细若游丝的灵气回应它。

【天地状态：末法。】
【灵气复苏倒计时：四千九百九十九年。】
【探索任务：已解锁3/100。】
【一：魏无极修炼残卷。】
【二：木子飞刀中篇。】
【三：魏国筑基及更高阶修士的隐世据点。】

最后，账簿上的字慢慢沉下去，只剩一条规矩悬在最上方。

【梁飞凡与蒙面侠客不可同场现身。】
【同一事件可留下两种因果；身份暴露只由人证、物证与追查决定。】

他终于明白，这不是让他在好人与恶人之间挑一条路，而是逼他用两张脸在同一盘棋里夺寿命、夺修为、夺一个跨过末法的机会。

风从校场尽头卷来。人群里，一个卖糖人的老人已收起摊子，拄着拐杖慢慢离开。

梁飞凡看见老人袖口露出的半截鸟纹印。

【警告：魏都之中，已有第二人怀疑两张脸属于同一人。】"""


OUTLINE_UPDATES = {
    1: {
        "goal": "保留梁飞凡在质子府经营恶名、暗道换装救人的既有基础，仅以寿元危机和恶名续命揭开系统第一层。",
        "scene_beats": [
            "梁飞凡当众逼退福伯与魏卒，稳住魏都眼中的恶质子形象。",
            "关门后以药方、伤势和暗道说明恶戏是为了保护福伯。",
            "系统只显示寿元危机与恶名可换寿元，另一种人心反馈暂不展开。",
            "梁飞凡换上蒙面身份救下江湖信使，留下第二种未命名反馈。",
            "魏都同时开始流传恶质子与蒙面侠客的两条传闻。",
        ],
        "character_turn": "梁飞凡从被困质子转为主动经营恶名以保命，却发现第二身份还会带来未知收益。",
        "system_rule": "第一层只揭示：恶名来自真实畏惧与厌弃，可转化为寿元；系统尚未解释另一条收益。",
        "end_hook": "夜间救人后出现未命名人心反馈，梁飞凡决定继续把两张脸留在魏都。",
    },
    2: {
        "goal": "坐实恶质子悬赏蒙面侠客的死敌传闻，并在救下被牵连孩子后揭示善意转修为与魏无极残卷线索。",
        "scene_beats": [
            "梁飞凡公开悬赏蒙面侠客，令魏都对质子与侠客的敌对关系深信不疑。",
            "夜间蒙面身份潜入驿仓，救下被牵连的孩子并制造劫赏银假象。",
            "他留下半枚梁国鸟纹旧印，让建将府误以为蒙面侠客栽赃梁飞凡。",
            "被救孩子的感激触发善意结算，系统揭示善意可转修炼年限与炼气一层。",
            "鸟纹旧印激活首条探索线索：魏无极修炼残卷藏在魏都。",
        ],
        "character_turn": "梁飞凡确认双账户并非善恶互耗，而是白日续命、夜里修行的两条独立路径。",
        "system_rule": "第二层揭示：善意来自真实感激与敬重，可转化为修炼年限；恶名与善意均为纯增益。",
        "end_hook": "书吏亮出完整鸟纹印，断印严丝合缝，质子与蒙面侠客的线索开始被外人串联。",
    },
    3: {
        "goal": "在校场公开演成质子刺杀侠客未遂，完整揭示两仪账户、末法倒计时、残篇升级条件和前三条探索任务。",
        "scene_beats": [
            "建将府以鸟纹旧印公开审讯梁飞凡，并以受救信使作证诱出蒙面侠客。",
            "梁飞凡与蒙面身份上演搏命交锋，在众目睽睽下救走证人。",
            "魏都相信两人是死敌，恶名与善意在错时身份切换后分别结算。",
            "系统完整展示寿元、修为、探索点、残篇功法与武技的补全条件。",
            "末法倒计时与前三条探索任务出现，鸟纹老人留下第二知情者警告。",
        ],
        "character_turn": "梁飞凡从操盘两条传闻，进入被人证、物证与未知观察者反向追查的棋局。",
        "system_rule": "第三层揭示：双身份不可同场现身；同一事件可留下两种因果；暴露风险只由人物与线索决定，不由系统施加数值惩罚。",
        "end_hook": "第二名知情者携鸟纹离场，魏无极残卷与魏都隐修者的追查正式开始。",
    },
}


def revise_outline(path: Path) -> None:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    for item in data["chapters"]:
        update = OUTLINE_UPDATES.get(int(item["chapter"]))
        if update:
            item.update(update)
    data["system_revision"] = "staggered-reveal-v1: chapter 1 reveals survival through evil reputation; chapter 2 reveals goodwill cultivation; chapter 3 reveals full two-identity, exploration, and end-of-dharma contract."
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reviewer-id", default="hao")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    first = revise_chapter_one(candidate_body(1))
    revisions = {1: first, 2: CHAPTER_TWO, 3: CHAPTER_THREE}
    for chapter, body in revisions.items():
        if len(body) < 650:
            raise ValueError(f"chapter {chapter} is below the candidate quality floor")
    if not args.apply:
        print(json.dumps({"status": "dry_run", "chapters": {str(chapter): len(body) for chapter, body in revisions.items()}}, ensure_ascii=False))
        return 0

    changed_chapters = []
    for chapter, body in revisions.items():
        if candidate_body(chapter) != body:
            update_volume_one_candidate_draft(PROJECT_ID, chapter, body, args.reviewer_id, NOTE)
            changed_chapters.append(chapter)
    revise_outline(OUTLINE)
    revise_outline(VOLUME_ONE_OUTLINE)
    print(json.dumps({"status": "applied", "project_id": PROJECT_ID, "chapters": [1, 2, 3], "drafts_changed": changed_chapters, "outlines_updated": [OUTLINE.name, VOLUME_ONE_OUTLINE.name], "boundary": "candidate/not_canon"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
