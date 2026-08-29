#!/usr/bin/env python3
"""Generate the semantic meme candidate bank used by the variation engine.

The bank intentionally stores meme functions rather than copy-ready punchlines.
Each seed meme is crossed with narrative situations so retrieval can be driven by
structured story context instead of a brittle keyword list.
"""

from __future__ import annotations

import json
from typing import Any

from project_artifact_paths import creative_artifact_path

OBSERVED_AT = "2026-08-28"

GENRE_TAGS = {
    "emotion_reaction": ["通用", "玄幻", "高武", "系统"],
    "self_mockery_failure": ["通用", "高武", "系统"],
    "social_embarrassment": ["通用", "玄幻", "系统"],
    "poverty_consumption": ["通用", "玄幻", "系统"],
    "workplace_labor": ["通用", "系统"],
    "study_exam": ["通用", "玄幻", "高武", "系统"],
    "romance_relationship": ["通用", "玄幻", "系统"],
    "family_home": ["通用", "玄幻", "高武", "系统"],
    "hot_blooded_reversal": ["玄幻", "高武", "系统"],
    "lying_flat": ["通用", "玄幻", "系统"],
    "contrast_posturing": ["通用", "玄幻", "系统"],
    "shock_silence": ["通用", "玄幻", "高武", "系统"],
    "question_roast": ["通用", "玄幻", "系统"],
    "controversy_debate": ["通用", "玄幻", "系统"],
    "gaming_gacha": ["通用", "玄幻", "系统"],
    "tech_ai": ["通用", "系统"],
    "daily_life": ["通用", "玄幻", "高武", "系统"],
    "language_template": ["通用", "玄幻", "高武", "系统"],
    "identity_role": ["通用", "玄幻", "高武", "系统"],
    "plot_structure": ["通用", "玄幻", "高武", "系统"],
}

EFFECT_CATALOG = {
    "comedy": {"label": "喜剧", "description": "通过夸张、错位或自嘲制造可笑感"},
    "awkwardness": {"label": "尴尬", "description": "通过体面崩塌、误会或不合时宜制造社交不适"},
    "strong_contrast": {"label": "强烈对比", "description": "让预期与现实、身份与行为或语气与后果形成反差"},
    "situational_conflict": {"label": "情景冲突", "description": "让表达直接改变选择、关系、资源或现场压力"},
    "irony": {"label": "反讽", "description": "表层表达与真实立场或结果形成反向关系"},
    "tension_relief": {"label": "张力缓冲", "description": "在高压推进中提供短暂喘息但不取消代价"},
    "characterization": {"label": "人物塑造", "description": "让人物稳定的应对方式通过行动或措辞显形"},
    "foreshadowing": {"label": "伏笔承载", "description": "把一次表达转成后续可回收的物件、程序或意象"},
    "warmth": {"label": "关系温度", "description": "通过照料、互损或旁观反应显出关系温度"},
    "shock": {"label": "震撼", "description": "让信息或行动突破角色已有认知模型"},
}

CONTEXT_EFFECTS = {
    "failure": ("comedy", ["awkwardness", "tension_relief"], "medium", ["dialogue", "reaction"]),
    "pressure": ("situational_conflict", ["strong_contrast", "tension_relief"], "strong", ["action", "dialogue"]),
    "misunderstanding": ("awkwardness", ["comedy", "situational_conflict"], "medium", ["dialogue", "reaction"]),
    "negotiation": ("situational_conflict", ["irony", "strong_contrast"], "medium", ["dialogue", "relationship"]),
    "discovery": ("strong_contrast", ["shock", "foreshadowing"], "strong", ["object", "narrative_evidence"]),
    "relationship": ("awkwardness", ["warmth", "strong_contrast"], "medium", ["dialogue", "relationship"]),
    "recovery": ("tension_relief", ["comedy", "warmth"], "light", ["action", "object"]),
    "climax": ("strong_contrast", ["situational_conflict", "shock"], "strong", ["action", "dialogue"]),
    "foreshadowing": ("foreshadowing", ["irony", "strong_contrast"], "medium", ["object", "narrative_evidence"]),
}

CATEGORY_EFFECTS = {
    "emotion_reaction": ["characterization"], "self_mockery_failure": ["comedy", "characterization"],
    "social_embarrassment": ["awkwardness", "comedy"], "poverty_consumption": ["situational_conflict"],
    "workplace_labor": ["irony", "situational_conflict"], "study_exam": ["strong_contrast", "characterization"],
    "romance_relationship": ["awkwardness", "warmth"], "family_home": ["warmth", "situational_conflict"],
    "hot_blooded_reversal": ["strong_contrast", "situational_conflict"], "lying_flat": ["comedy", "tension_relief"],
    "contrast_posturing": ["strong_contrast", "irony"], "shock_silence": ["shock", "strong_contrast"],
    "question_roast": ["comedy", "irony"], "controversy_debate": ["situational_conflict", "irony"],
    "gaming_gacha": ["comedy", "situational_conflict"], "tech_ai": ["strong_contrast", "foreshadowing"],
    "daily_life": ["comedy", "warmth"], "language_template": ["comedy", "characterization"],
    "identity_role": ["strong_contrast", "characterization"], "plot_structure": ["foreshadowing", "strong_contrast"],
}


CONTEXTS = [
    ("failure", "刚失败但还要维持体面", "失败后的短暂喘息", "失败现场"),
    ("pressure", "资源、时间或退路突然收紧", "缓冲压力并暴露代价", "高压推进"),
    ("misunderstanding", "他人误读了角色的意图", "制造误会并推动澄清", "误会与反应"),
    ("negotiation", "角色需要讨价还价、求助或交换条件", "软化对抗并留下谈判筹码", "交易与谈判"),
    ("discovery", "角色发现记录、证据或常识出现异常", "把情绪反应转成线索入口", "发现与调查"),
    ("relationship", "关系中的一方试探、疏远或突然示好", "显出关系温度和防御方式", "关系摩擦"),
    ("recovery", "角色从损失、惊吓或疲惫中重新行动", "提供微小恢复并保留伤痕", "恢复与再出发"),
    ("climax", "关键选择逼近，角色不能继续回避", "制造反差但不抢走高潮因果", "高潮前后"),
    ("foreshadowing", "当前小事需要为后续秘密或反转留痕", "把梗转成可回收的意象或程序", "伏笔与回收"),
]


# 20 semantic categories × 120 roots × 9 story contexts, plus legacy entries.
SEEDS: list[tuple[str, str, list[str], str, str, list[str], list[str]]] = [
    ("emotion_reaction", "情绪反应", ["破防", "蚌埠住了", "绷不住了", "人麻了", "我真的会谢", "情绪稳定"], "面对意外、尴尬或失控时的即时情绪外露", "surprise", ["情绪泄压", "显出人味", "制造反差"], ["庄严悼亡", "连续高潮"]),
    ("emotion_reaction", "情绪反应", ["好家伙", "离谱", "这合理吗", "不是吧", "啊这", "6"], "用短促反应标记常识被击穿", "incredulity", ["打断套话", "标记异常", "给对手留白"], ["关键告白", "严肃宣判"]),
    ("emotion_reaction", "情绪反应", ["绝绝子", "yyds", "神了", "太顶了", "真有你的", "有点东西"], "对结果、技艺或临场操作的夸张认可", "approval", ["烘托高光", "建立崇拜", "制造夸赞反差"], ["角色首次死亡", "世界观说明段"]),
    ("emotion_reaction", "情绪反应", ["emo", "低电量", "心态崩了", "当场裂开", "精神状态良好", "先缓缓"], "疲惫、焦虑或过载时的自我标记", "overload", ["表现疲惫", "降低紧张", "埋下状态代价"], ["纯动作高潮", "急救现场"]),
    ("emotion_reaction", "情绪反应", ["沉默是金", "我先静静", "懂的都懂", "不说了", "无话可说", "笑死"], "无力解释或不愿正面回应时的回避", "avoidance", ["制造停顿", "保留信息", "表现防御"], ["需要明确命令", "真相揭示核心句"]),
    ("emotion_reaction", "情绪反应", ["泰裤辣", "真香", "上头了", "爽到", "这波不亏", "值回票价"], "结果超出预期后短暂的兴奋与自我奖励", "excitement", ["奖励角色", "形成节奏", "衬托后续代价"], ["哀悼", "无资源的绝境"]),

    ("self_mockery_failure", "自嘲失败", ["小丑竟是我自己", "我太难了", "菜就多练", "又菜又爱玩", "寄了", "凉凉"], "判断失误、能力不足或计划失败后的自我保护", "failure", ["保护体面", "塑造弱点", "允许重新尝试"], ["胜负刚落定", "创伤揭露"]),
    ("self_mockery_failure", "自嘲失败", ["高估自己了", "想多了", "是我不配", "我不理解", "这题超纲", "我裂开了"], "角色承认能力、情报或资格不足", "inadequacy", ["承认盲区", "推动求助", "制造人物成长入口"], ["主角宣誓", "终局选择"]),
    ("self_mockery_failure", "自嘲失败", ["本来稳赢", "稳了稳了", "问题不大", "一切尽在掌握", "优势在我", "拿捏了"], "角色嘴硬地宣称掌控局面，随后被现实反驳", "overconfidence", ["制造反差", "提前埋雷", "暴露性格"], ["真正的胜利宣告", "庄严仪式"]),
    ("self_mockery_failure", "自嘲失败", ["我选择狗带", "重开吧", "下次一定", "先跑为敬", "溜了溜了", "撤回一个决定"], "角色想逃离失败现场或推迟承担后果", "escape", ["制造退场动作", "显出胆怯", "给追击留下理由"], ["牺牲兑现", "不可逆死亡"]),
    ("self_mockery_failure", "自嘲失败", ["人类的本质是复读机", "又双叒叕", "历史总是惊人相似", "重蹈覆辙", "还是熟悉的味道", "老毛病了"], "角色重复旧错误或旧关系模式", "recurrence", ["提示循环", "强化角色缺陷", "暗示结构回收"], ["首次相遇", "全新世界规则"]),
    ("self_mockery_failure", "自嘲失败", ["我悟了但没完全悟", "懂了个寂寞", "学废了", "理论会了实践不会", "知识盲区", "只会纸上谈兵"], "角色拥有片面理解，行动时暴露缺口", "partial_knowledge", ["表现学习曲线", "引出导师", "制造实践冲突"], ["纯信息说明", "人物已完成成长"]),

    ("social_embarrassment", "社交尴尬", ["脚趾抠出三室一厅", "大型社死现场", "尴尬得能用脚趾挖洞", "原地升天", "空气突然安静", "地铁老人看手机"], "公开场合中角色的体面突然崩塌", "embarrassment", ["制造群像反应", "暴露关系", "转换场景节奏"], ["严肃审判", "悲剧核心场面"]),
    ("social_embarrassment", "社交尴尬", ["这能播吗", "我不敢看", "救命啊", "谁来救救我", "别说了", "当我没来过"], "角色被迫见证或参与难以处理的场面", "secondhand_embarrassment", ["转移视线", "推动救场", "加强旁观者反应"], ["秘密揭晓", "最终诀别"]),
    ("social_embarrassment", "社交尴尬", ["显眼包", "社牛", "社恐", "i人", "e人", "熟人社会"], "角色的社交模式与当前场合不匹配", "social_mismatch", ["区分人物", "形成团队互补", "制造误解"], ["群体灭亡", "沉浸式战斗"]),
    ("social_embarrassment", "社交尴尬", ["礼貌吗你", "夺笋啊", "有被冒犯到", "扎心了", "太真实了", "你礼貌吗"], "对方一句话精准戳中禁忌、弱点或现实", "boundary_violation", ["引爆口角", "暴露底线", "推动关系重谈"], ["没有对话的追逐", "庄严宣誓"]),
    ("social_embarrassment", "社交尴尬", ["在线等挺急的", "急急如律令", "先问是不是再问为什么", "这谁顶得住", "我该说什么", "沉浸式尴尬"], "角色临时求助却发现没人能提供合适答案", "helplessness", ["制造群像", "延迟决策", "暴露组织缺陷"], ["答案必须立即给出", "独处内心戏"]),
    ("social_embarrassment", "社交尴尬", ["懂王", "自信发言", "张口就来", "指点江山", "键盘侠", "纸上谈兵"], "角色在证据不足时发表过度自信的判断", "performative_expertise", ["制造错误线索", "引出反驳", "刻画权力表演"], ["专家正式报告", "作者旁白"]),

    ("poverty_consumption", "贫穷消费", ["贫穷限制了想象力", "吃土", "月光族", "钱包空空", "穷到响叮当", "精打细算"], "资源不足直接改变角色的选择和尊严", "scarcity", ["落地世界规则", "制造交易", "增加现实阻力"], ["资源无限的神战", "纯浪漫告白"]),
    ("poverty_consumption", "贫穷消费", ["我不配", "买不起但可以看看", "消费降级", "穷鬼套餐", "白嫖真香", "蹭一口"], "角色想要某物却只能选择廉价替代或借用", "frugality", ["制造选择代价", "表现阶层", "引出互助"], ["奢华庆典", "最终奖励展示"]),
    ("poverty_consumption", "贫穷消费", ["剁手", "冲动消费", "真香警告", "买它", "种草", "拔草"], "欲望、宣传或同伴影响改变原本谨慎的计划", "temptation", ["制造诱因", "埋下债务", "体现关系操控"], ["资源危机已经封死", "肃杀决战"]),
    ("poverty_consumption", "贫穷消费", ["人均富豪", "凡尔赛", "低调奢华", "有钱人的快乐", "豪横", "不差钱"], "角色用炫耀或反向炫耀隐藏真实资源状况", "status_display", ["制造误判", "引出抢夺", "建立伪装"], ["贫民窟写实段", "真实遗言"]),
    ("poverty_consumption", "贫穷消费", ["打工人买不起", "价格刺客", "智商税", "割韭菜", "套路贷", "冤大头"], "交易规则不透明，角色承担了不对等成本", "exploitation", ["制造冲突", "暴露制度", "推动复仇"], ["纯私人悼念", "无交易场景"]),
    ("poverty_consumption", "贫穷消费", ["薅羊毛", "省钱小妙招", "平替", "性价比", "便宜没好货", "好货不便宜"], "角色以替代方案换取短期生存空间", "tradeoff", ["塑造生存智慧", "制造后续隐患", "给配角高光"], ["不可替代的圣物", "终局牺牲"]),

    ("workplace_labor", "打工职场", ["打工人打工魂", "搬砖", "牛马", "社畜", "加班使我快乐", "摸鱼"], "角色被组织、工期或考核推着前进", "labor", ["呈现制度压力", "制造团队摩擦", "形成黑色幽默"], ["神圣授勋", "纯田园休息"]),
    ("workplace_labor", "打工职场", ["画大饼", "饼到脸上了", "老板画饼", "绩效自由", "晋升无望", "卷王"], "承诺与实际回报严重错位", "broken_promise", ["暴露权力关系", "推动离职或反抗", "制造讽刺"], ["真诚师徒传承", "兑现的封赏"]),
    ("workplace_labor", "打工职场", ["已读不回", "收到请回复", "线上会议", "开会开到天荒地老", "流程正确", "盖章"], "程序、消息和审批阻碍了真正重要的行动", "bureaucracy", ["制造延迟", "把笑点转成线索", "揭示组织缺陷"], ["必须即时救援", "单人荒野"]),
    ("workplace_labor", "打工职场", ["卷生卷死", "内卷", "反内卷", "躺平式上班", "职场PUA", "情绪价值"], "竞争、操控或过度付出改变角色的关系选择", "competition", ["构造派系", "制造资源争夺", "塑造边界"], ["真正平等的伙伴关系", "终局决战动作段"]),
    ("workplace_labor", "打工职场", ["特种兵旅游", "特种兵打工", "一人分饰多角", "全能王", "救火队员", "背锅侠"], "一个角色被迫承担超出职责的任务", "overload_role", ["制造责任转移", "刻画可靠性", "引出反抗"], ["角色已明确退休", "没有组织结构"]),
    ("workplace_labor", "打工职场", ["下班是不可能下班的", "先干完再说", "自愿加班", "工位求生", "打卡", "带薪发呆"], "休息、自由或私人计划被工作持续侵占", "boundary_pressure", ["显出时间成本", "形成追赶", "引发家庭线"], ["时间静止", "隐居修行"]),

    ("study_exam", "学习考试", ["学霸", "学渣", "临时抱佛脚", "熬夜复习", "挂科预警", "考前突击"], "角色面对知识、资格或训练门槛", "evaluation", ["表现成长", "制造时间限制", "引出导师"], ["不需要学习的天赋", "已完成毕业"]),
    ("study_exam", "学习考试", ["超纲", "这题我不会", "选择题全靠蒙", "答案在风中", "看不懂但大受震撼", "我裂开了"], "规则或问题超出角色已有认知", "knowledge_gap", ["暴露盲点", "制造求证", "给反派先手"], ["答案已明确", "纯动作追逐"]),
    ("study_exam", "学习考试", ["学以致用", "实践出真知", "理论联系实际", "纸上谈兵", "作业没写完", "拖延症"], "掌握概念与完成行动之间出现落差", "practice_gap", ["生成失败代价", "推动训练", "落地世界机制"], ["展示成果的终局", "无需操作的预言"]),
    ("study_exam", "学习考试", ["努力不一定成功", "天道酬勤", "赢在起跑线", "逆袭", "黑马", "厚积薄发"], "投入、天赋和结果之间出现张力", "growth", ["铺设成长曲线", "制造不公平", "给角色选择"], ["一步登天且无代价", "纯喜剧插科"]),
    ("study_exam", "学习考试", ["复读", "重修", "补考", "开卷考试", "临阵磨枪", "错题本"], "角色必须重新��对曾经失败或遗漏的内容", "revision", ["回收伏笔", "补偿过去", "制造第二次机会"], ["不可逆的过去", "首次遭遇"]),
    ("study_exam", "学习考试", ["导师带带我", "求大佬指点", "自学成才", "知识付费", "学无止境", "毕业了"], "角色寻求指导、资格或正式告别学习阶段", "mentorship", ["建立关系", "传递限制", "完成阶段转折"], ["无人可教的秘密", "角色拒绝成长"]),

    ("romance_relationship", "恋爱关系", ["上头", "下头", "心动了", "破镜重圆", "be美学", "甜度超标"], "关系吸引、失望或重新靠近改变行动", "attraction", ["显出关系温度", "制造选择", "推动靠近与疏离"], ["严肃死亡确认", "没有关系人物"]),
    ("romance_relationship", "恋爱关系", ["暧昧期", "双向奔赴", "单向奔赴", "纯爱战神", "恋爱脑", "嘴硬心软"], "角色的表达与真实需求不一致", "attachment", ["制造误读", "延迟表白", "形成关系债务"], ["无情绪的政务会议", "战斗规则说明"]),
    ("romance_relationship", "恋爱关系", ["海王", "渣男", "渣女", "中央空调", "养鱼", "翻车现场"], "关系承诺分散、暧昧或被揭穿", "betrayal", ["暴露秘密", "推动决裂", "重建边界"], ["角色无亲密线", "庄严葬礼"]),
    ("romance_relationship", "恋爱关系", ["分手快乐", "好聚好散", "爱而不得", "意难平", "破防文学", "回头草"], "关系结束后仍残留未完成的情绪", "unfinished_attachment", ["保留余波", "制造回收", "推动再选择"], ["真正释怀的尾声", "无关系支线"]),
    ("romance_relationship", "恋爱关系", ["安全感", "边界感", "情绪价值", "恋爱降智", "尊重祝福", "不合适"], "关系中的需求、底线或权力失衡需要被说清", "boundary", ["明确关系规则", "推动谈判", "揭示控制"], ["只有单向动作", "意识流高潮"]),
    ("romance_relationship", "恋爱关系", ["官宣", "嗑到了", "CP感", "锁死", "拆CP", "意外之喜"], "旁观者给关系贴标签，反而影响当事人选择", "public_label", ["制造第三方误读", "增强群像", "形成舆论压力"], ["隐秘关系核心", "无人旁观"]),

    ("family_home", "亲情家庭", ["家人们谁懂啊", "父母爱情", "隔代亲", "鸡娃", "望子成龙", "棍棒教育"], "家庭期待与角色真实愿望发生冲突", "expectation", ["刻画家庭压力", "推动离家或和解", "形成代际冲突"], ["无家庭角色", "纯规则介绍"]),
    ("family_home", "亲情家庭", ["回家过年", "常回家看看", "家的味道", "嘴上嫌弃", "刀子嘴豆腐心", "老父亲"], "角色以笨拙方式表达照料或牵挂", "care", ["制造温度", "反衬危险", "留下物件伏笔"], ["无休止追杀", "最终牺牲现场"]),
    ("family_home", "亲情家庭", ["催婚", "相亲", "亲戚局", "别人家的孩子", "攀比", "家长里短"], "家庭社交把角色推入不想面对的比较", "social_expectation", ["制造尴尬", "揭示身份", "触发逃离"], ["战斗高峰", "孤独荒野"]),
    ("family_home", "亲情家庭", ["断舍离", "老物件", "传家宝", "祖传手艺", "家底", "吃老本"], "旧物、旧技艺或旧债影响当前选择", "inheritance", ["承载记忆", "提供线索", "制造代际回收"], ["全新文明初建", "没有遗产的角色"]),
    ("family_home", "亲情家庭", ["熊孩子", "神兽", "带娃", "全职主夫", "贤妻良母", "家庭主理人"], "照料责任打乱了角色的行动计划", "care_burden", ["增加时间成本", "制造保护动机", "形成反差"], ["无人需要照顾", "纯个人决斗"]),
    ("family_home", "亲情家庭", ["家丑不可外扬", "亲情绑架", "为你好", "孝顺", "懂事", "长大了"], "爱、责任和控制被同一套话语包装", "coercive_care", ["揭示隐性控制", "推动边界建立", "制造道德困境"], ["明确互信关系", "轻松日常收束"]),

    ("hot_blooded_reversal", "热血逆袭", ["燃起来了", "热血沸腾", "这就是青春", "全力以赴", "背水一战", "最后一搏"], "角色在退路减少时主动承担更大风险", "resolve", ["抬高行动强度", "凝聚同伴", "制造阶段高点"], ["静态谈判", "恢复场景"]),
    ("hot_blooded_reversal", "热血逆袭", ["扮猪吃虎", "王者归来", "莫欺少年穷", "三十年河东", "逆风翻盘", "绝境翻盘"], "被低估者暂时隐藏实力并改变评价", "reversal", ["制造身份反差", "回收早期细节", "改变关系权力"], ["身份已公开", "失败必须保留"]),
    ("hot_blooded_reversal", "热血逆袭", ["开挂", "天选之子", "主角光环", "血脉觉醒", "金手指", "挂中挂"], "异常优势出现并重新定义可行选择", "exceptional_power", ["展示代价", "限制滥用", "建立新规则"], ["真实失败核心", "无超常设定"]),
    ("hot_blooded_reversal", "热血逆袭", ["我命由我", "不服就干", "人定胜天", "逆天改命", "杀出重围", "以弱胜强"], "角色拒绝接受既定命运或权威结论", "defiance", ["明确价值选择", "推动对抗", "形成宣言动作"], ["角色尚未做决定", "纯生活片段"]),
    ("hot_blooded_reversal", "热血逆袭", ["兄弟齐心", "并肩作战", "团魂", "队友祭天", "羁绊", "背靠背"], "团队关系改变个体在危机中的承受力", "solidarity", ["强化团队", "制造牺牲风险", "转移责任"], ["单人试炼", "关系已破裂"]),
    ("hot_blooded_reversal", "热血逆袭", ["爽文时刻", "打脸", "扬眉吐气", "风水轮流转", "天道好轮回", "报应来了"], "长期压制者在公开场合失去优势", "vindication", ["兑现积压情绪", "改变舆论", "产生新敌人"], ["无公开见证", "尚未铺垫的胜利"]),

    ("lying_flat", "摆烂躺平", ["躺平", "摆烂", "佛系", "随缘", "爱咋咋地", "与我无关"], "角色拒绝继续投入或拒绝承担宏大期待", "withdrawal", ["暴露疲惫", "制造反向选择", "降低叙事噪音"], ["必须立即行动", "角色价值宣言"]),
    ("lying_flat", "摆烂躺平", ["摆烂但有效", "低欲望", "能躺不坐", "懒得解释", "省流", "长话短说"], "角色用最低成本完成足够有效的行动", "minimal_effort", ["塑造聪明懒人", "制造效率反差", "压缩场景"], ["需要情感铺陈", "庄严仪式"]),
    ("lying_flat", "摆烂躺平", ["先睡一觉", "睡醒再说", "困了毁灭吧", "熬夜冠军", "休息一下", "电量不足"], "身体或精神资源不足迫使角色暂停", "fatigue", ["展示代价", "制造错过", "引出照料关系"], ["倒计时最后一分钟", "救援动作峰值"]),
    ("lying_flat", "摆烂躺平", ["摆脱内耗", "不内耗自己", "情绪稳定地发疯", "看开了", "放过自己", "接受现实"], "角色从过度自责或控制中松开一部分", "release", ["完成心理转折", "恢复行动", "改变关系姿态"], ["创伤尚未承认", "需要立即爆发"]),
    ("lying_flat", "摆烂躺平", ["关我什么事", "吃瓜", "围观", "看热闹不嫌事大", "坐等结果", "吃瓜群众"], "旁观者不介入，却掌握了有价值的观察", "observer", ["提供侧面证据", "制造误判", "形成群像镜头"], ["角色是唯一行动者", "秘密需要保密"]),
    ("lying_flat", "摆烂躺平", ["不争不抢", "低调做人", "苟住", "活着就好", "先保命", "稳住别浪"], "角色把生存优先级置于荣誉、速度或胜负之上", "survival_priority", ["建立底线", "制造价值冲突", "解释撤退"], ["必须牺牲才能过关", "公开决战宣言"]),

    ("contrast_posturing", "反差装腔", ["凡尔赛文学", "低调炫富", "装到了", "拿腔拿调", "人前显圣", "优雅永不过时"], "角色以不经意姿态展示能力、资源或优越感", "status_performance", ["制造误判", "展示权力", "暴露虚荣"], ["绝对平等场景", "真正谦逊的告别"]),
    ("contrast_posturing", "反差装腔", ["一本正经地胡说八道", "严肃搞笑", "正经人谁写日记", "表面稳如老狗", "假装镇定", "嘴硬"], "角色用仪式感或严肃口吻掩饰慌乱", "masking", ["制造反差", "表现脆弱", "让他人误判"], ["真实审讯答案", "死亡确认"]),
    ("contrast_posturing", "反差装腔", ["土到极致就是潮", "复古时尚", "老古董", "赛博古法", "古早味", "时髦废土"], "旧形式在新环境里意外有效或显得荒诞", "anachronism", ["强化世界质感", "制造文化冲突", "提供解决方案"], ["时代完全一致", "历史纪实语气"]),
    ("contrast_posturing", "反差装腔", ["表面兄弟", "塑料姐妹花", "笑里藏刀", "阴阳怪气", "茶里茶气", "高情商发言"], "礼貌、亲近或赞美中藏着竞争和攻击", "passive_aggression", ["推进权力博弈", "隐藏威胁", "刻画阵营"], ["真诚和解", "无需对话的打斗"]),
    ("contrast_posturing", "反差装腔", ["看似普通的我", "扫地僧", "深藏不露", "大佬竟在我身边", "隐藏大佬", "扮弱"], "不起眼角色掌握关键能力或情报", "hidden_competence", ["回收细节", "改变信任", "创造反转"], ["能力已公开", "无伏笔硬反转"]),
    ("contrast_posturing", "反差装腔", ["仪式感", "氛围感", "松弛感", "高级感", "故事感", "电影感"], "角色或场景用形式塑造意义，但形式与现实产生偏差", "framing", ["强化场景记忆", "形成意象", "制造错位"], ["信息必须直给", "纯功能动作"]),

    ("shock_silence", "震惊沉默", ["目瞪口呆", "瞳孔地震", "大为震撼", "震撼我妈", "当场石化", "原地懵逼"], "信息或行动超出所有角色预期", "shock", ["放大揭示", "切换视角", "让沉默成为证据"], ["已经预告的结果", "连续使用同一反应"]),
    ("shock_silence", "震惊沉默", ["CPU烧了", "脑子宕机", "系统崩溃", "卡顿", "加载中", "重启一下"], "角色暂时无法把新信息整合进旧模型", "cognitive_overload", ["表现认知代价", "延迟回答", "制造追问"], ["必须立即决策", "流畅战斗连招"]),
    ("shock_silence", "震惊沉默", ["我看不懂但我大受震撼", "这是什么操作", "神仙打架", "降维打击", "怪物新人", "不讲武德"], "旁观者无法理解高水平或非常规行动", "spectator_gap", ["建立强弱差", "制造传闻", "隐藏机制"], ["主视角已理解", "教学段落"]),
    ("shock_silence", "震惊沉默", ["一时语塞", "哑口无言", "无言以对", "沉默震耳欲聋", "空气凝固", "全场安静"], "回应本身会暴露立场，角色选择不说", "strategic_silence", ["保留悬念", "制造群像", "让对方自曝"], ["命令必须明确", "信息核对"]),
    ("shock_silence", "震惊沉默", ["细思极恐", "越想越不对", "后背发凉", "毛骨悚然", "恐怖如斯", "不寒而栗"], "普通细节在重新解释后显露危险含义", "delayed_horror", ["回收伏笔", "强化不安", "改变目标优先级"], ["危险已经完全公开", "轻松收束"]),
    ("shock_silence", "震惊沉默", ["见证历史", "历史性时刻", "名场面", "高能预警", "前方高能", "名场面复刻"], "事件具有公共记忆价值并改变群体叙事", "milestone", ["标记阶段转折", "制造传闻", "形成后果"], ["私人内心戏", "无旁观者"]),

    ("question_roast", "质疑吐槽", ["你细品", "细思极恐", "这合理吗", "凭什么", "为什么是我", "谁能解释一下"], "角色发现规则、分配或解释存在缺口", "challenge", ["推动查证", "暴露矛盾", "迫使权威回应"], ["规则已被证明", "纯抒情"]),
    ("question_roast", "质疑吐槽", ["就这", "就这水平", "也就那样", "不过如此", "小场面", "问题不大"], "角色故意压低威胁或价值以试探对手", "understatement", ["隐藏实力", "制造轻蔑", "抬高后果"], ["确实是终局威胁", "角色没有伪装动机"]),
    ("question_roast", "质疑吐槽", ["吐了", "绷不住", "我直接一个好家伙", "槽多无口", "无力吐槽", "离谱他妈给离谱开门"], "矛盾、荒谬或重复错误堆叠到难以逐项回应", "absurdity", ["压缩复杂吐槽", "制造节奏", "暴露制度问题"], ["悲剧独白", "线索唯一载体"]),
    ("question_roast", "质疑吐槽", ["听我说谢谢你", "谢谢，有被笑到", "你是懂我的", "好一个", "真是谢谢了", "大可不必"], "帮助��解释或善意反而增加了角色负担", "ironic_gratitude", ["表达反讽", "制造关系摩擦", "保留余地"], ["真诚致谢", "牺牲告别"]),
    ("question_roast", "质疑吐槽", ["典中典", "经典重现", "又来了", "熟悉的配方", "老套路", "按套路出牌"], "某类事件按既有模式再次发生", "pattern_recognition", ["提醒读者", "制造自嘲", "暗示可打破"], ["第一次发生", "反套路必须保密"]),
    ("question_roast", "质疑吐槽", ["格局打开", "打开新世界", "换个角度", "不要局限", "脑洞大开", "另辟蹊径"], "角色从局部问题转向更大的解释框架", "reframing", ["推动推理", "创造新解", "提升主题"], ["答案需要保持封闭", "无信息增量"]),

    ("controversy_debate", "争议辩论", ["公说公有理", "各有各的道理", "吵起来了", "战况激烈", "吃瓜围观", "评论区见"], "同一事件支持多个互斥解释", "contested_truth", ["呈现多视角", "制造舆论", "延迟真相"], ["作者已确认唯一事实", "无公共讨论"]),
    ("controversy_debate", "争议辩论", ["网暴", "键盘审判", "道德绑架", "站队", "反转再反转", "舆论风暴"], "群体判断在证据不足时压过了个体事实", "mob_judgment", ["制造社会压力", "推动逃亡", "揭示偏见"], ["隐秘单人事件", "真实审判结论"]),
    ("controversy_debate", "争议辩论", ["真相只有一个", "反转", "反转中的反转", "瓜保熟吗", "实锤", "锤不锤"], "证据链逐步改变公众对事件的理解", "revelation", ["安排证据节奏", "制造追问", "回收误导"], ["信息不可验证", "无调查过程"]),
    ("controversy_debate", "争议辩论", ["双标", "驰名双标", "只许州官放火", "选择性失明", "屁股决定脑袋", "因人而异"], "同一规则因身份、阵营或利益而被不同执行", "hypocrisy", ["暴露制度裂缝", "制造不公", "推动反抗"], ["规则真正一致", "纯私人关系"]),
    ("controversy_debate", "争议辩论", ["挂人", "曝光", "爆料", "内幕", "知情人士", "匿名投稿"], "隐藏信息通过公共渠道改变关系和权力", "leak", ["提供线索", "制造追责", "引发追捕"], ["秘密必须绝对隐藏", "没有传播载体"]),
    ("controversy_debate", "争议辩论", ["吃瓜吃到自己头上", "自食其果", "搬起石头砸脚", "引火烧身", "翻车", "反噬"], "角色利用舆论或规则攻击他人却受到同一机制反击", "backfire", ["形成因果回旋", "推动道德选择", "制造公开代价"], ["尚未埋下行为因果", "无公共机制"]),

    ("gaming_gacha", "游戏抽卡", ["欧皇", "非酋", "保底", "抽卡出奇迹", "十连双黄", "歪了"], "概率、资源和期待共同决定一次关键尝试", "chance", ["表现运气", "制造资源选择", "引出代价"], ["因果必须确定", "严肃现实主义段"]),
    ("gaming_gacha", "游戏抽卡", ["肝帝", "氪金大佬", "白嫖党", "零氪", "月卡党", "爆肝"], "角色以时间、金钱或耐心换取成长资源", "investment", ["刻画阶层", "制造成长差异", "形成交易"], ["资源不可积累", "一次性终局"]),
    ("gaming_gacha", "游戏抽卡", ["副本", "开荒", "团灭", "复活甲", "装备毕业", "掉落"], "团队进入未知风险区并以失败换取经验或物资", "dungeon", ["结构化任务", "制造循环", "标记阶段奖励"], ["没有重复任务", "纯情感告白"]),
    ("gaming_gacha", "游戏抽卡", ["新手保护期", "萌新", "老玩家", "版本答案", "数值膨胀", "削弱了"], "旧经验在新规则或新环境中失效", "meta_shift", ["表现时代变化", "制造适应成本", "推动更新阵营"], ["规则稳定", "角色首次接触"]),
    ("gaming_gacha", "游戏抽卡", ["挂机", "自动战斗", "速通", "竞速", "跳过剧情", "满配"], "角色追求效率而跳过过程，却可能漏掉信息", "optimization", ["制造节奏", "埋下遗漏", "塑造功利性"], ["过程本身是主题", "需要沉浸仪式"]),
    ("gaming_gacha", "游戏抽卡", ["队友祭天", "辅助", "坦克", "输出拉满", "奶妈", "孤狼玩家"], "团队角色分工改变谁承担风险和收益", "party_roles", ["构造协作", "制造牺牲选择", "强化技能互补"], ["单人行动", "关系没有分工"]),

    ("tech_ai", "科技AI", ["赛博朋克", "赛博对账", "电子榨菜", "云养", "数字游民", "互联网嘴替"], "技术媒介改变了记忆、劳动、表达或关系", "mediation", ["转译技术语境", "制造证据", "表现时代质感"], ["无技术世界", "纯古典仪式"]),
    ("tech_ai", "科技AI", ["深度求索", "大模型", "提示词", "幻觉", "AI味", "机器降神"], "工具给出强大但不完全可靠的解释或方案", "uncertain_automation", ["制造辅助与误导", "暴露验证义务", "形成新职业"], ["结论必须绝对可靠", "角色无法接触技术"]),
    ("tech_ai", "科技AI", ["人机协同", "智能驾驶", "自动化", "算法推荐", "信息茧房", "数据画像"], "系统替角色筛选选择，造成便利与偏见并存", "delegated_choice", ["制造隐性控制", "提供线索", "推动反抗"], ["无系统介入", "角色全知"]),
    ("tech_ai", "科技AI", ["断网", "社交媒体", "热搜", "直播间", "弹幕", "评论区"], "公共传播速度改变事件的可见性和压力", "visibility", ["制造舆论后果", "加速误会", "形成群像旁观"], ["信息必须不外泄", "没有公共媒介"]),
    ("tech_ai", "科技AI", ["赛博算命", "电子木鱼", "虚拟人", "元宇宙", "数字分身", "脑机接口"], "身份、信仰或记忆被技术重新包装", "synthetic_identity", ["制造身份疑云", "承载伏笔", "反问真实"], ["身份已确定", "无技术设定"]),
    ("tech_ai", "科技AI", ["代码能跑就行", "程序员修仙", "线上事故", "服务器炸了", "热修复", "版本回滚"], "系统故障迫使角色在不完整条件下救火", "repair", ["制造倒计时", "表现技术债", "连接旧版本伏笔"], ["稳定无故障世界", "纯情感收束"]),

    ("daily_life", "生活场景", ["早八", "起床困难户", "通勤", "堵车", "排队", "迟到"], "日常时间成本侵入更大的任务", "time_friction", ["落地人物", "制造迟到后果", "连接多线"], ["时间停止", "纯梦境"]),
    ("daily_life", "生活场景", ["外卖", "干饭人", "吃饭睡觉打豆豆", "夜宵", "饭点", "续命"], "身体需求与紧张任务发生冲突", "bodily_need", ["增加生活质感", "制造停顿", "建立关系"], ["濒死抢救", "完全无身体需求"]),
    ("daily_life", "生活场景", ["社恐点单", "选择困难症", "纠结", "随便都行", "都可以", "看情况"], "微小选择暴露角色的控制欲、疲惫或关系权力", "decision_fatigue", ["刻画性格", "制造摩擦", "延迟行动"], ["生死决断", "答案唯一"]),
    ("daily_life", "生活场景", ["断舍离", "收纳", "囤货", "库存告急", "家里有矿", "一地鸡毛"], "物品管理与真正重要的资源发生冲突", "material_trace", ["提供道具", "暗示生活状态", "制造搜寻"], ["无物质环境", "纯抽象意识"]),
    ("daily_life", "生活场景", ["天气预报", "突然降温", "暴雨预警", "高温预警", "风雨无阻", "天公不作美"], "环境变化打乱了原计划或暴露了行动痕迹", "environmental_disruption", ["改变路线", "制造倒计时", "增强现场感"], ["室内封闭场景", "天气已被控制"]),
    ("daily_life", "生活场景", ["社交电量", "充电五分钟", "续航焦虑", "低电量模式", "手机没电", "失联"], "沟通工具或个人精力即将耗尽", "depletion", ["制造隔绝", "迫使面对面", "形成失联伏笔"], ["全知通信", "信息必须即时同步"]),

    ("language_template", "语言模板", ["不是……而是……", "我宣布", "请开始你的表演", "有请下一位", "这波啊", "说来话长"], "角色用固定句式把复杂局面压缩成可传播表达", "framing_template", ["形成口头习惯", "提高辨识度", "压缩说明"], ["旁白直接概括", "不可转译的诗性段"]),
    ("language_template", "语言模板", ["你品，你细品", "我不理解", "你就说气不气", "懂？", "听我狡辩", "容我解释"], "角色预判质疑并抢先控制解释框架", "preemptive_defense", ["制造口角", "暴露心虚", "推动追问"], ["真诚自白", "无需解释的动作"]),
    ("language_template", "语言模板", ["首先排除一个错误答案", "大胆假设小心求证", "从结果反推", "证据链闭环", "逻辑自洽", "时间线对不上"], "角色通过模板化推理整理混乱证据", "reasoning", ["推进调查", "显出方法", "制造新疑点"], ["直觉先行的梦境", "无需推理的战斗"]),
    ("language_template", "语言模板", ["我有一个朋友", "有一说一", "客观来说", "讲道理", "实话实说", "不吹不黑"], "角色借匿名或客观口吻说出私人立场", "disguised_opinion", ["隐藏自我", "制造旁敲侧击", "让他人猜测"], ["明确宣誓", "角色独白必须直白"]),
    ("language_template", "语言模板", ["先这样", "回头再说", "改天一定", "以后有机会", "到时候再看", "暂且按下不表"], "角色推迟一个无法立即承担的决定", "deferral", ["制造悬念", "保留退路", "积累债务"], ["倒计时终点", "不可延期的生死选择"]),
    ("language_template", "语言模板", ["你说得对但我不改", "道理我都懂", "听劝但不完全听", "嘴上答应", "先答应下来", "承诺打折"], "角色表面接受建议，实际保留相反行动", "surface_compliance", ["制造误判", "显出自主性", "埋下冲突"], ["正式契约", "角色已完全投诚"]),

    ("identity_role", "角色身份", ["打工人", "社畜", "卷王", "躺平族", "斜杠青年", "自由职业者"], "社会身份决定角色可获得的资源和被期待的行为", "social_role", ["建立阶层", "制造期待", "推动越界"], ["无社会结构", "角色身份已抹除"]),
    ("identity_role", "角色身份", ["社恐", "社牛", "i人", "e人", "老好人", "刺头"], "稳定的交往倾向在压力下被迫改变", "interaction_style", ["区分角色", "制造互补", "暴露成长"], ["角色独处", "纯规则说明"]),
    ("identity_role", "角色身份", ["老油条", "萌新", "过来人", "新人王", "老炮儿", "门外汉"], "经验差距改变谁能先识别风险", "experience_gap", ["制造师徒", "产生误判", "回收经验细节"], ["所有人同等经验", "无新旧关系"]),
    ("identity_role", "角色身份", ["工具人", "背锅侠", "气氛组", "显眼包", "吉祥物", "核心C位"], "群体给角色分配了功能性位置并限制其选择", "assigned_role", ["制造标签压力", "推动夺回主体性", "形成团队戏"], ["独行角色", "身份自由的尾声"]),
    ("identity_role", "角色身份", ["隐藏大佬", "关系户", "富二代", "寒门贵子", "天才选手", "普通人"], "出身或能力标签改变他人对角色的预判", "prejudice", ["制造误判", "讨论公平", "改变关系"], ["身份完全公开且被接受", "无社会评价"]),
    ("identity_role", "角色身份", ["反派洗白", "白月光", "工具反派", "幕后黑手", "无名小卒", "路人甲"], "叙事位置与人物真实欲望不一致", "narrative_position", ["制造视角反转", "回收边角信息", "推动自我定义"], ["角色定位已固定", "纯背景路人"]),

    ("plot_structure", "剧情结构", ["开局一把刀", "高开低走", "低开高走", "先抑后扬", "先扬后抑", "起飞了"], "情节收益与代价的曲线需要被读者感知", "trajectory", ["调节期待", "标记阶段", "制造节奏反差"], ["平稳过渡", "纯对话场景"]),
    ("plot_structure", "剧情结构", ["开门见山", "一上来就王炸", "前方高能", "开局暴击", "黄金三章", "钩子"], "开场需要在低解释成本下制造继续阅读的理由", "opening_hook", ["制造入口", "暴露异常", "推动追问"], ["尾声回忆", "已经完成的章节"]),
    ("plot_structure", "剧情结构", ["挖坑不填", "伏笔", "回收伏笔", "细思极恐", "铺垫", "暗线"], "当前细节需要在后文改变意义或承担因果", "foreshadowing", ["保存信息", "制造期待", "连接双线"], ["一次性笑��", "无后文承接"]),
    ("plot_structure", "剧情结构", ["卡点", "断章", "欲知后事如何", "悬念", "反转", "留白"], "章节结束时必须留下一个具体未决问题", "cliffhanger", ["推动下一章", "控制信息", "形成追读"], ["完整收束章", "人物死亡已落地"]),
    ("plot_structure", "剧情结构", ["水一章", "注水", "快进", "信息量爆炸", "节奏飞起", "拖沓"], "场景信息密度与读者耐心发生冲突", "pacing", ["提醒删改", "安排喘息", "控制密度"], ["正式高潮", "必要沉默"]),
    ("plot_structure", "剧情结构", ["主线", "支线", "双线并行", "支线回归主线", "时间线闭环", "蝴蝶效应"], "不同事件线共享资源、因果或信息边界", "thread_interaction", ["连接线索", "安排错位", "制造回收"], ["单线短篇", "线索互不相干"]),
]


LEGACY_ENTRIES = [
    {
        "id": "living_person_feel", "label": "活人感", "meme_family_id": "living_person_feel", "category": "emotion_reaction", "subcategories": ["anti_template", "characterization"],
        "genre_tags": GENRE_TAGS["emotion_reaction"], "context_id": "general_reaction",
        "dramatic_effect": {"primary": "comedy", "effect_tags": ["comedy", "characterization", "tension_relief"], "intensity": "medium", "recommended_delivery": ["dialogue", "reaction"]},
        "trigger_conditions": [{"type": "scene_state", "id": "scripted_response", "description": "场景出现僵化、套话或程序化反应"}],
        "emotion": "对僵化、套话和程序化反应的反抗", "narrative_function": ["显出人味", "打破模板", "塑造角色"],
        "transforms": ["把不合时宜的反应写成现场行为", "用世界内黑话替代直接复制"],
        "suitable_contexts": ["角色反应", "关系摩擦"], "avoid_contexts": ["严肃死亡场景"], "risk_level": "medium", "max_per_chapter": 1,
        "source_period": "2025", "source": "legacy_curated_candidate", "observed_at": OBSERVED_AT, "status": "candidate"
    },
    {
        "id": "cyber_reconciliation", "label": "赛博对账", "meme_family_id": "cyber_reconciliation", "category": "tech_ai", "subcategories": ["evidence", "data"],
        "genre_tags": GENRE_TAGS["tech_ai"], "context_id": "discovery",
        "dramatic_effect": {"primary": "strong_contrast", "effect_tags": ["strong_contrast", "shock", "foreshadowing"], "intensity": "strong", "recommended_delivery": ["object", "narrative_evidence"]},
        "trigger_conditions": [{"type": "information_state", "id": "record_conflict", "description": "记录、数据和现实经验彼此不一致"}],
        "emotion": "对记录与现实不一致的调侃", "narrative_function": ["制造证据", "推动调查", "缓冲压力"],
        "transforms": ["让角色拿记录、收据和现场痕迹对账", "让笑点同时成为线索"],
        "suitable_contexts": ["发现与调查", "交易与谈判"], "avoid_contexts": ["无信息的动作高潮"], "risk_level": "medium", "max_per_chapter": 1,
        "source_period": "2025", "source": "legacy_curated_candidate", "observed_at": OBSERVED_AT, "status": "candidate"
    },
    {
        "id": "self_toast", "label": "敬自己一杯", "meme_family_id": "self_toast", "category": "self_mockery_failure", "subcategories": ["recovery", "self_reward"],
        "genre_tags": GENRE_TAGS["self_mockery_failure"], "context_id": "recovery",
        "dramatic_effect": {"primary": "tension_relief", "effect_tags": ["tension_relief", "comedy", "warmth"], "intensity": "light", "recommended_delivery": ["action", "object"]},
        "trigger_conditions": [{"type": "scene_state", "id": "small_win", "description": "角色付出代价后取得局部成功"}],
        "emotion": "压力中的自我调侃和短暂自我鼓励", "narrative_function": ["缓冲压力", "确认代价", "恢复行动"],
        "transforms": ["把庆功写成角色给自己留下微小奖励", "让奖励与代价并存"],
        "suitable_contexts": ["失败后的短暂喘息", "恢复与再出发"], "avoid_contexts": ["终局悲剧"], "risk_level": "low", "max_per_chapter": 1,
        "source_period": "2025", "source": "legacy_curated_candidate", "observed_at": OBSERVED_AT, "status": "candidate"
    },
    {
        "id": "no_ambition_meltdown", "label": "没出息式自嘲", "meme_family_id": "no_ambition_meltdown", "category": "self_mockery_failure", "subcategories": ["failure", "social_pressure"],
        "genre_tags": GENRE_TAGS["self_mockery_failure"], "context_id": "failure",
        "dramatic_effect": {"primary": "awkwardness", "effect_tags": ["awkwardness", "comedy", "characterization"], "intensity": "medium", "recommended_delivery": ["dialogue", "reaction"]},
        "trigger_conditions": [{"type": "scene_state", "id": "face_saving", "description": "角色失败后试图保住体面"}],
        "emotion": "尴尬、失败和嘴硬里的自我保护", "narrative_function": ["保护体面", "塑造弱点", "制造反差"],
        "transforms": ["让配角在失败后用自嘲保住体面", "让主角用更冷的方式接住尴尬"],
        "suitable_contexts": ["失败现场", "关系摩擦"], "avoid_contexts": ["高潮决战", "严肃死亡场景"], "risk_level": "medium", "max_per_chapter": 1,
        "source_period": "2025", "source": "legacy_curated_candidate", "observed_at": OBSERVED_AT, "status": "candidate"
    },
    {
        "id": "deep_search", "label": "深度求索", "meme_family_id": "deep_search", "category": "tech_ai", "subcategories": ["investigation", "self_mockery"],
        "genre_tags": GENRE_TAGS["tech_ai"], "context_id": "foreshadowing",
        "dramatic_effect": {"primary": "foreshadowing", "effect_tags": ["foreshadowing", "irony", "strong_contrast"], "intensity": "medium", "recommended_delivery": ["object", "narrative_evidence"]},
        "trigger_conditions": [{"type": "task_state", "id": "truth_search", "description": "角色需要追踪真相、档案或隐藏记录"}],
        "emotion": "把技术或寻找真相写成带自嘲的任务口号", "narrative_function": ["推动调查", "制造口号", "表现执着"],
        "transforms": ["改写为世界内档案、追踪或破解黑话", "不直接暗示现实产品或平台"],
        "suitable_contexts": ["发现与调查", "伏笔与回收"], "avoid_contexts": ["无调查动作的旁白"], "risk_level": "medium", "max_per_chapter": 1,
        "source_period": "2025", "source": "legacy_curated_candidate", "observed_at": OBSERVED_AT, "status": "candidate"
    },
]


def _entry(seed: tuple[str, str, list[str], str, str, list[str], list[str]], label: str, context: tuple[str, str, str, str], index: int, seed_index: int, root_index: int) -> dict[str, Any]:
    category, category_label, _, emotion, trigger_id, functions, avoid = seed
    context_id, context_description, suitable, _ = context
    return {
        "id": f"meme_{category}_{index:04d}",
        "label": label,
        "meme_family_id": f"meme_family_{category}_{seed_index:03d}_{root_index:02d}",
        "category": category,
        "subcategories": [trigger_id, context_id],
        "genre_tags": GENRE_TAGS[category],
        "dramatic_effect": _dramatic_effect(seed, context),
        "context_id": context_id,
        "variant_type": "semantic_context_variant",
        "trigger_conditions": [
            {"type": "scene_state", "id": trigger_id, "description": emotion},
            {"type": "plot_context", "id": context_id, "description": context_description},
        ],
        "emotion": emotion,
        "narrative_function": functions,
        "transforms": [
            f"提取‘{emotion}’的语用功能，改写为角色动作、语气或物件反应",
            "转译为本世界黑话、派系术语或物质隐喻，不保留平台专名",
            f"在‘{suitable}’中最多使用一次，并让另一角色或后果回应",
        ],
        "suitable_contexts": [suitable],
        "avoid_contexts": avoid,
        "risk_level": "high" if category in {"controversy_debate", "romance_relationship", "tech_ai"} else "medium",
        "max_per_chapter": 1,
        "source_period": "2015-2026",
        "source": "curated_semantic_candidate_corpus",
        "observed_at": OBSERVED_AT,
        "source_seed": label.split("·", 1)[0],
        "status": "candidate",
    }


def _dramatic_effect(seed: tuple[str, str, list[str], str, str, list[str], list[str]], context: tuple[str, str, str, str]) -> dict[str, Any]:
    category, _, _, _, _, _, _ = seed
    context_id = context[0]
    primary, secondary, intensity, delivery = CONTEXT_EFFECTS[context_id]
    effects = []
    for effect in [primary, *secondary, *CATEGORY_EFFECTS.get(category, [])]:
        if effect not in effects:
            effects.append(effect)
    return {
        "primary": primary,
        "effect_tags": effects[:4],
        "intensity": intensity,
        "recommended_delivery": delivery,
    }


def build_bank() -> dict[str, Any]:
    entries: list[dict[str, Any]] = list(LEGACY_ENTRIES)
    index = 1
    for seed_index, seed in enumerate(SEEDS, start=1):
        for root_index, root in enumerate(seed[2]):
            for context in CONTEXTS:
                entries.append(_entry(seed, f"{root}·{context[3]}", context, index, seed_index, root_index))
                index += 1
    return {
        "version": "meme-bank-v2",
        "schema_version": "2.0.0",
        "purpose": "语义候选素材池，不是热搜词复制库；只抽取情绪、语用和叙事功能，再由 AI 转译进小说世界。",
        "collection_note": "候选由公开网络语义现象整理为可转译标签，并按剧情场景生成变体；每条仍需结合项目时代、世界观和章节上下文复核。",
        "categories": sorted({seed[0] for seed in SEEDS} | {entry["category"] for entry in LEGACY_ENTRIES}),
        "effect_catalog": EFFECT_CATALOG,
        "category_catalog": [
            {"id": category, "label": label}
            for category, label in sorted({(seed[0], seed[1]) for seed in SEEDS})
        ],
        "policy": {
            "minimum_candidate_entries": 1000,
            "max_per_chapter": 1,
            "must_be_characterized": True,
            "must_be_translated": True,
            "never_use_as_narrator_tag": True,
            "retire_after_days_without_review": 180,
            "do_not_use_if_it_breaks_period_or_world_context": True,
            "candidate_never_enters_canon_automatically": True,
            "density_policy": {
                "chapter": {"max_events": 1, "max_families": 1},
                "arc": {"max_events": 5, "max_chapter_ratio": 0.35},
                "volume": {"max_events": 35, "max_chapter_ratio": 0.25},
                "character": {"max_events_per_10_chapters": 3},
            },
            "fit_policy": {
                "weights": {
                    "trigger_alignment": 0.35,
                    "character_continuity": 0.25,
                    "genre_alignment": 0.15,
                    "category_alignment": 0.10,
                    "effect_alignment": 0.15,
                    "translation_evidence": 0.10,
                },
                "score_range": [0.0, 1.0],
            },
            "review_tolerance": {
                "strict": {"min_fit_score": 0.75, "max_density_overage": 0, "unknown_fit_is_review": True},
                "balanced": {"min_fit_score": 0.55, "max_density_overage": 1, "unknown_fit_is_review": True},
                "lenient": {"min_fit_score": 0.40, "max_density_overage": 2, "unknown_fit_is_review": False},
                "default": "balanced",
            },
        },
        "entries": entries,
    }


if __name__ == "__main__":
    bank = build_bank()
    output = creative_artifact_path("meme_bank.json", "meme_bank")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(bank, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"generated {len(bank['entries'])} candidates -> {output}")
