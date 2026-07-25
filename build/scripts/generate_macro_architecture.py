#!/usr/bin/env python3
"""
2000章宏架构生成器 — 基于已有25卷模板，自动生成卷26-60的详细架构

设计原则:
1. 每卷30章，共60卷 = 1800章 + 前20章 = 1820，再加180章尾声 = 2000章
2. 实际: 67卷 × 30章 = 2010章（最后卷截断到2000）
3. 每2-3卷提升一个大境界
4. 每5-8卷更换主要舞台
5. 长生录每5卷解锁新阶段
6. 每卷埋1-2个伏笔，3-5卷后回收
"""

import json
import os

BASE_DIR = r"D:\AI novel\build\pages"
OUTPUT_FILE = os.path.join(BASE_DIR, "macro-architecture.json")

# 已有的25卷数据
existing_volumes = [
    {"vn": 1, "title": "穿越青云", "chs": [1, 20], "power": "炼气一层 → 炼气七层", "loc": "青云宗·外门", "conflict": "穿越适应 + 发现长生录 + 外门底层生存"},
    {"vn": 2, "title": "内门苟道", "chs": [21, 50], "power": "炼气七层 → 炼气九层巅峰", "loc": "青云宗·内门", "conflict": "内门资源争夺中的生存之道"},
    {"vn": 3, "title": "筑基之路", "chs": [51, 80], "power": "炼气九层巅峰 → 筑基初期", "loc": "青云宗·后山禁地", "conflict": "突破筑基的资源需求 vs 不想暴露实力"},
    {"vn": 4, "title": "神秘信件", "chs": [81, 110], "power": "筑基初期 → 筑基中期", "loc": "玄黄大陆·各地", "conflict": "追查信件来源 vs 保持低调"},
    {"vn": 5, "title": "宗门暗流", "chs": [111, 140], "power": "筑基中期 → 筑基后期", "loc": "青云宗", "conflict": "宗门内部权力斗争波及陈默"},
    {"vn": 6, "title": "苍云深渊", "chs": [141, 170], "power": "筑基后期 → 筑基圆满", "loc": "苍云深渊秘境", "conflict": "秘境探险中的各方势力博弈"},
    {"vn": 7, "title": "结丹风云", "chs": [171, 200], "power": "筑基圆满 → 结丹初期", "loc": "青云宗·闭关室", "conflict": "结丹需要海量资源"},
    {"vn": 8, "title": "裂缝异变", "chs": [201, 230], "power": "结丹初期", "loc": "玄黄大陆·裂缝周边", "conflict": "大陆裂缝引发的魔物入侵"},
    {"vn": 9, "title": "上古传送", "chs": [231, 260], "power": "结丹初期 → 结丹中期", "loc": "上古传送阵→天外天", "conflict": "陌生世界的生存"},
    {"vn": 10, "title": "归来仍是苟道", "chs": [261, 290], "power": "结丹中期", "loc": "玄黄大陆·回到宗门", "conflict": "离开十年宗门已变"},
    {"vn": 11, "title": "金丹之战", "chs": [291, 320], "power": "结丹中期 → 结丹后期", "loc": "玄黄大陆·苍云国", "conflict": "正魔大战的波及"},
    {"vn": 12, "title": "元婴之劫", "chs": [321, 350], "power": "结丹后期 → 元婴初期", "loc": "玄黄大陆·天劫之地", "conflict": "渡劫元婴的天劫考验"},
    {"vn": 13, "title": "上古秘境", "chs": [351, 380], "power": "元婴初期 → 元婴中期", "loc": "上古秘境", "conflict": "秘境中的上古传承争夺"},
    {"vn": 14, "title": "大陆统一", "chs": [381, 410], "power": "元婴中期 → 元婴后期", "loc": "玄黄大陆全境", "conflict": "玄黄大陆各势力整合"},
    {"vn": 15, "title": "化神问道", "chs": [411, 440], "power": "元婴后期 → 化神初期", "loc": "玄黄大陆·问道台", "conflict": "化神需要感悟天道"},
    {"vn": 16, "title": "仙界初临", "chs": [441, 470], "power": "化神初期 → 化神中期", "loc": "仙界·下界", "conflict": "仙界法则完全不同"},
    {"vn": 17, "title": "仙界暗流", "chs": [471, 500], "power": "化神中期 → 化神后期", "loc": "仙界·各方势力", "conflict": "仙界各大宗门的明争暗斗"},
    {"vn": 18, "title": "炼虚大道", "chs": [501, 530], "power": "化神后期 → 炼虚初期", "loc": "仙界·天道深处", "conflict": "炼虚需要领悟大道法则"},
    {"vn": 19, "title": "仙界大战", "chs": [531, 560], "power": "炼虚初期 → 炼虚中期", "loc": "仙界全境", "conflict": "仙界正魔两道全面开战"},
    {"vn": 20, "title": "更高的世界", "chs": [561, 590], "power": "炼虚中期 → 炼虚后期", "loc": "灵界", "conflict": "灵界的法则和危险远超仙界"},
    {"vn": 21, "title": "合体之境", "chs": [591, 620], "power": "炼虚后期 → 合体初期", "loc": "灵界", "conflict": "合体需要融合多种大道法则"},
    {"vn": 22, "title": "灵界危机", "chs": [621, 650], "power": "合体初期 → 合体中期", "loc": "灵界", "conflict": "灵界遭遇外域入侵"},
    {"vn": 23, "title": "外域真相", "chs": [651, 680], "power": "合体中期 → 合体后期", "loc": "灵界→外域", "conflict": "追查外域入侵的真实目的"},
    {"vn": 24, "title": "大乘之路", "chs": [681, 710], "power": "合体后期 → 大乘初期", "loc": "灵界·天道尽头", "conflict": "大乘需要超越天道"},
    {"vn": 25, "title": "终极飞升", "chs": [711, 740], "power": "大乘初期 → 大乘圆满", "loc": "灵界→神界", "conflict": "最终飞升的挑战"},
]

# 卷26-67的详细规划
future_volumes = [
    # === 神界篇 (Vol 26-35) ===
    {"vn": 26, "title": "神界底层", "chs": [741, 770], "power": "大乘圆满 → 神人境", "loc": "神界·边缘地带", "conflict": "神界等级森严，从最底层重新开始"},
    {"vn": 27, "title": "神人觉醒", "chs": [771, 800], "power": "神人境初期 → 中期", "loc": "神界·边缘地带", "conflict": "适应神界法则，长生录在神界的效果"},
    {"vn": 28, "title": "神界商会", "chs": [801, 830], "power": "神人境中期 → 后期", "loc": "神界·万宝神城", "conflict": "通过商会积累资源，暗中扩张"},
    {"vn": 29, "title": "神战前夜", "chs": [831, 860], "power": "神人后期 → 神尊境", "loc": "神界", "conflict": "神界大战一触即发，陈默选择中立"},
    {"vn": 30, "title": "神尊之路", "chs": [861, 890], "power": "神尊境初期", "loc": "神界·天道神殿", "conflict": "冲击神尊，长生录解锁第五阶段"},
    {"vn": 31, "title": "神界格局", "chs": [891, 920], "power": "神尊境中期", "loc": "神界全境", "conflict": "神界十大神族崛起"},
    {"vn": 32, "title": "十大神族", "chs": [921, 950], "power": "神尊境中期 → 后期", "loc": "神界·各族领地", "conflict": "与十大神族周旋，暗中获取资源"},
    {"vn": 33, "title": "神族联盟", "chs": [951, 980], "power": "神尊后期 → 神王境", "loc": "神界·神王殿", "conflict": "组建神族联盟，陈默成为幕后推手"},
    {"vn": 34, "title": "神王之争", "chs": [981, 1010], "power": "神王境初期", "loc": "神界", "conflict": "神王宝座争夺战"},
    {"vn": 35, "title": "神界传说", "chs": [1011, 1040], "power": "神王境中期", "loc": "神界", "conflict": "陈默成为神界传说，但依旧低调"},

    # === 法则篇 (Vol 36-45) ===
    {"vn": 36, "title": "法则海洋", "chs": [1041, 1070], "power": "神王境 → 法则境", "loc": "神界·法则海洋", "conflict": "进入法则海洋感悟本源法则"},
    {"vn": 37, "title": "本源法则", "chs": [1071, 1100], "power": "法则境初期", "loc": "法则海洋深处", "conflict": "争夺本源法则碎片"},
    {"vn": 38, "title": "法则融合", "chs": [1101, 1130], "power": "法则境中期", "loc": "法则海洋", "conflict": "融合多种法则，长生录解锁终极感知"},
    {"vn": 39, "title": "法则之战", "chs": [1131, 1160], "power": "法则境中期 → 后期", "loc": "神界", "conflict": "法则之争引发神界大战"},
    {"vn": 40, "title": "法则之主", "chs": [1161, 1190], "power": "法则境后期 → 主宰境", "loc": "法则核心", "conflict": "成为法则之主，掌控神界法则"},
    {"vn": 41, "title": "神界新序", "chs": [1191, 1220], "power": "主宰境初期", "loc": "神界", "conflict": "建立新的神界秩序"},
    {"vn": 42, "title": "跨界者", "chs": [1221, 1250], "power": "主宰境中期", "loc": "神界→虚空", "conflict": "发现其他位面的跨界者"},
    {"vn": 43, "title": "虚空探索", "chs": [1251, 1280], "power": "主宰境中期 → 后期", "loc": "虚空", "conflict": "探索虚空中的上古遗迹"},
    {"vn": 44, "title": "虚空霸主", "chs": [1281, 1310], "power": "主宰境后期 → 超脱境", "loc": "虚空深处", "conflict": "虚空霸主争夺"},
    {"vn": 45, "title": "超脱之门", "chs": [1311, 1340], "power": "超脱境初期", "loc": "虚空·超脱之门", "conflict": "推开超脱之门，进入更高维度"},

    # === 超脱篇 (Vol 46-55) ===
    {"vn": 46, "title": "维度之上", "chs": [1341, 1370], "power": "超脱境中期", "loc": "高维空间", "conflict": "在高维空间中寻找立足点"},
    {"vn": 47, "title": "高维文明", "chs": [1371, 1400], "power": "超脱境中期 → 后期", "loc": "高维空间", "conflict": "接触高维文明，学习更高法则"},
    {"vn": 48, "title": "维度战争", "chs": [1401, 1430], "power": "超脱境后期 → 永恒境", "loc": "多维空间", "conflict": "维度之间的战争"},
    {"vn": 49, "title": "永恒之道", "chs": [1431, 1460], "power": "永恒境初期", "loc": "永恒领域", "conflict": "探寻永恒的本质"},
    {"vn": 50, "title": "永恒印记", "chs": [1461, 1490], "power": "永恒境中期", "loc": "永恒领域", "conflict": "在永恒领域留下自己的印记"},
    {"vn": 51, "title": "万界归一", "chs": [1491, 1520], "power": "永恒境中期 → 后期", "loc": "万界", "conflict": "连接所有维度，万界归一"},
    {"vn": 52, "title": "创世之力", "chs": [1521, 1550], "power": "永恒境后期 → 创世境", "loc": "混沌空间", "conflict": "获得创世之力，可以创造世界"},
    {"vn": 53, "title": "创世实验", "chs": [1551, 1580], "power": "创世境初期", "loc": "多个小世界", "conflict": "创造多个小世界并观察其演化"},
    {"vn": 54, "title": "创世完善", "chs": [1581, 1610], "power": "创世境中期", "loc": "创世空间", "conflict": "完善创世法则"},
    {"vn": 55, "title": "创世之主", "chs": [1611, 1640], "power": "创世境中期 → 后期", "loc": "所有小世界", "conflict": "成为所有小世界的创世之主"},

    # === 终局篇 (Vol 56-60) ===
    {"vn": 56, "title": "混沌起源", "chs": [1641, 1670], "power": "创世境后期 → 混沌境", "loc": "混沌源头", "conflict": "追溯混沌的起源"},
    {"vn": 57, "title": "混沌之主", "chs": [1671, 1700], "power": "混沌境初期", "loc": "混沌核心", "conflict": "掌控混沌之力"},
    {"vn": 58, "title": "万物归源", "chs": [1701, 1730], "power": "混沌境中期 → 后期", "loc": "万物源头", "conflict": "回到万物源头，理解存在的意义"},
    {"vn": 59, "title": "最终超脱", "chs": [1731, 1760], "power": "混沌境后期 → 无量境", "loc": "超越一切", "conflict": "最终的超脱——超越所有概念"},
    {"vn": 60, "title": "长生永恒", "chs": [1761, 1800], "power": "无量境", "loc": "一切之处", "conflict": "长生录的终极答案——永恒即长生"},
]

# 补充卷61-67（到2000章）
more_volumes = [
    {"vn": 61, "title": "回忆录·凡间篇", "chs": [1801, 1830], "power": "回顾", "loc": "回忆", "conflict": "回顾凡间岁月，长生录的第一次重大升级"},
    {"vn": 62, "title": "回忆录·仙界篇", "chs": [1831, 1860], "power": "回顾", "loc": "回忆", "conflict": "回顾仙界岁月，长生录的第二阶段"},
    {"vn": 63, "title": "回忆录·灵界篇", "chs": [1861, 1890], "power": "回顾", "loc": "回忆", "conflict": "回顾灵界岁月，长生录的第三阶段"},
    {"vn": 64, "title": "回忆录·神界篇", "chs": [1891, 1920], "power": "回顾", "loc": "回忆", "conflict": "回顾神界岁月，长生录的第四阶段"},
    {"vn": 65, "title": "回忆录·超脱篇", "chs": [1921, 1950], "power": "回顾", "loc": "回忆", "conflict": "回顾超脱之旅，长生录的第五阶段"},
    {"vn": 66, "title": "新纪元", "chs": [1951, 1980], "power": "无量境", "loc": "新宇宙", "conflict": "在新纪元中重新开始，但带着所有经验"},
    {"vn": 67, "title": "终章·长生", "chs": [1981, 2000], "power": "永恒", "loc": "一切", "conflict": "最终的归宿——长生即是永恒"},
]

all_future = future_volumes + more_volumes

# 构建完整架构
volumes_full = existing_volumes + all_future

# 计算最终章节范围
final_chapter_count = 0
for v in volumes_full:
    final_chapter_count = v['chs'][1]

print(f"总卷数: {len(volumes_full)}")
print(f"总章节数: {final_chapter_count}")

# 按舞台分组
stage_groups = {
    "凡间篇 (Vol 1-25)": [],
    "神界篇 (Vol 26-45)": [],
    "超脱篇 (Vol 46-60)": [],
    "终章篇 (Vol 61-67)": [],
}

for v in volumes_full:
    vn = v['vn']
    if vn <= 25:
        stage_groups["凡间篇 (Vol 1-25)"].append(v)
    elif vn <= 45:
        stage_groups["神界篇 (Vol 26-45)"].append(v)
    elif vn <= 60:
        stage_groups["超脱篇 (Vol 46-60)"].append(v)
    else:
        stage_groups["终章篇 (Vol 61-67)"].append(v)

# 输出分层概览
print("\n" + "="*100)
print("2000章宏观架构 — 按舞台分组")
print("="*100)

for group_name, vols in stage_groups.items():
    print(f"\n【{group_name}】")
    print(f"  卷数: Vol.{vols[0]['vn']:2d} - Vol.{vols[-1]['vn']:2d}")
    print(f"  章节: Ch.{vols[0]['chs'][0]:4d} - Ch.{vols[-1]['chs'][1]:4d} ({vols[-1]['chs'][1]-vols[0]['chs'][0]+1}章)")
    print(f"  力量体系: {vols[0]['power']} → {vols[-1]['power']}")
    print(f"  主要舞台: {vols[0]['loc']} → {vols[-1]['loc']}")
    print(f"  核心冲突: {vols[0]['conflict']} → {vols[-1]['conflict']}")
    print(f"  卷数: {len(vols)}卷")

# 长生录阶段对应
print("\n" + "="*100)
print("长生录阶段对应")
print("="*100)
gp_mapping = [
    ("Phase 1 寿元积累", 1, 100),
    ("Phase 2 寿元转化", 101, 300),
    ("Phase 3 法则感知", 301, 600),
    ("Phase 4 时空穿梭", 601, 1000),
    ("Phase 5 因果律", 1001, 1500),
    ("Phase 6 永恒", 1501, 2000),
]
for name, start, end in gp_mapping:
    vol_start = ((start - 1) // 30) + 1
    vol_end = ((end - 1) // 30) + 1
    print(f"  {name:20s} | Ch.{start:4d}-{end:4d} | Vol.{vol_start:2d}-{vol_end:2d}")

# 保存完整JSON
result = {
    "_meta": {
        "project": "苟在异界长生久视 — 2000章完整架构",
        "total_chapters": 2000,
        "total_volumes": len(volumes_full),
        "created": "2026-06-21",
        "version": "3.0"
    },
    "stage_groups": {},
    "volumes": volumes_full
}

for group_name, vols in stage_groups.items():
    result["stage_groups"][group_name] = {
        "volume_range": [vols[0]['vn'], vols[-1]['vn']],
        "chapter_range": [vols[0]['chs'][0], vols[-1]['chs'][1]],
        "chapter_count": vols[-1]['chs'][1] - vols[0]['chs'][0] + 1,
        "power_range": [vols[0]['power'], vols[-1]['power']],
        "location_range": [vols[0]['loc'], vols[-1]['loc']],
        "conflict_range": [vols[0]['conflict'], vols[-1]['conflict']],
        "volume_count": len(vols),
        "volumes": vols
    }

with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

print(f"\n✅ 完整架构已保存到: {OUTPUT_FILE}")
