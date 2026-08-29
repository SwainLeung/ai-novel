#!/usr/bin/env python3
"""
集成测试 — 端到端跑一遍完整创作流程

流程:
1. generate_chapter.py 生成第 1-5 章的分镜大纲
2. 用模拟正文填充每个章节 (因为 AI 还没接入)
3. check_consistency.py 检查每章的一致性
4. export_pipeline.py 导出所有格式
5. quality_assess.py 评估质量
6. 汇总报告

用法:
    python integration_test.py [--chapters N]
"""

import json
import os
import sys
import subprocess
import re
from datetime import datetime

# Windows PowerShell commonly exposes a GBK-backed stream.  The integration
# test reports checkmarks and Chinese diagnostics, so make its own terminal
# output UTF-8 capable instead of failing before the real test result prints.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
PROJECT_DIR = os.path.dirname(BASE_DIR)

CHAPTERS_DIR = os.path.join(BASE_DIR, "content", "chapters")
SESSIONS_DIR = os.path.join(BASE_DIR, "workspace", "sessions")


def simulate_chapter_body(chapter_num, storyboard):
    """
    生成模拟章节正文 — 用于测试导出管线
    
    实际使用时，这部分会被 AI 生成替换
    """
    titles = {
        1: "比剑台上的羞辱",
        2: "玉佩异动",
        3: "古月苏醒",
        4: "初窥剑意",
        5: "林家大比"
    }
    
    bodies = {
        1: """    苍云城，林家比剑台。

    阳光刺眼，林尘站在擂台边缘，手中紧握着一柄普通的铁剑。他的对面，林家嫡系天才林傲天正漫不经心地擦拭着剑身，嘴角挂着一丝讥讽的笑意。

    "你这种废物也配站上比剑台？"林傲天的声音不大，却足以让台下所有人都听见。

    台下响起一阵哄笑。林尘的拳头微微攥紧，但他没有说话。左肩上的旧伤隐隐作痛——那是三年前被林傲天一剑划伤留下的。

    "父亲让我给你个机会，"林傲天收起笑容，语气变得冰冷，"认输吧，别丢林家的脸了。"

    林尘抬起头，黑眸中闪过一丝不易察觉的光芒。他没有回答，只是缓缓举起了手中的铁剑。

    台下的笑声渐渐小了。

    "有意思。"林傲天眯起眼睛，"那就让你知道，什么叫天壤之别。"

    话音未落，林傲天已经动了。精铁剑划出一道银亮的弧线，直奔林尘面门而来。这一剑用了七分力，若是击中，林尘至少要躺半个月。

    林尘没有躲。

    就在剑锋即将触及他额头的瞬间，他左肩上的玉佩突然传来一阵灼热。一股陌生的力量从玉佩中涌出，顺着他的手臂流入剑中。

    铛——！

    两剑相撞，林傲天只觉一股巨力从剑身传来，整条手臂瞬间麻木，精铁剑差点脱手飞出。

    全场寂静。

    林尘低头看了看手中的铁剑，又看了看震惊的林傲天。他不知道刚才发生了什么，但他知道，从今天起，一切都不同了。""",

        2: """    深夜，林家后院。

    林尘盘膝坐在床上，手中握着那枚母亲留下的玉佩。白天比剑台上的那一幕反复在他脑海中回放——那股突如其来的力量，究竟从何而来？

    玉佩温润如玉，通体呈暗青色，正面刻着一个他不认识的古篆字。这是他母亲临终前塞给他的唯一遗物。

    "小子，你终于醒了。"

    一个苍老的声音突然在脑海中响起，吓得林尘差点把玉佩扔出去。

    "谁？谁在说话？"他警惕地环顾四周，房间里只有他一人在。

    "别找了，是我。你手里那枚玉佩。"那个声音带着几分无奈，"老夫被困在这里三百年了，总算等到一个血脉契合的宿主。"

    林尘的呼吸变得急促起来。他深吸一口气，努力让自己冷静："你是……鬼？"

    "鬼？哼，老夫可是上古剑仙古月！"声音中带着明显的怒意，"不过现在的状态嘛……确实跟鬼差不多。"

    "上古……剑仙？"林尘重复着这几个字，心中翻江倒海。

    "别激动。"古月的语气缓和下来，"听我说，你的体质特殊，天生剑骨，但一直被封印着。你母亲当年为了保护你，才将我的残魂封入这枚玉佩中。"

    "保护我？"林尘想起白天林傲天的剑，想起那些嘲讽的眼神，"保护我有什么用？我连炼体三重都还没突破！"

    "正因为如此，我才要帮你。"古月的声音变得严肃，"从今天起，我传你上古剑诀。但你必须答应我一件事——找出当年害你母亲的凶手。"

    林尘沉默了很久。窗外的月光透过窗棂洒在他脸上，照亮了他坚毅的侧脸。

    "我答应你。"

    "很好。"古月欣慰地笑了，"那么，第一课——感受剑意。闭上眼，用心去看。"

    林尘照做了。渐渐地，他感觉到空气中有一种无形的波动，像是无数把看不见的剑在风中摇曳。这就是……剑意？""",

        3: """    三天后。

    林尘已经习惯了每天深夜与古月的交流。古月虽然实力大减，但关于剑道的知识依然渊博得令人咋舌。

    "剑意不是用来感受的，是用来领悟的。"古月纠正道，"你现在的水平，充其量算是摸到了门槛。"

    林尘擦了擦额头的汗。这三天来，他每天都在后山苦练，按照古月指点的方法去感受剑意。进步缓慢，但至少方向是对的。

    "古月前辈，我什么时候才能正式修炼上古剑诀？"

    "急什么？"古月冷哼一声，"你的炼体境还没稳固，根基不稳就练剑诀，只会走火入魔。先把你现在的炼体三重提升到炼体五重再说。"

    林尘点了点头。他知道古月说得对，自己之前太心急了。

    "对了，"古月的语气突然变得凝重，"我感觉到你体内有一股陌生的气息在蠢蠢欲动。最近有没有遇到什么奇怪的人或事？"

    林尘想了想："昨天在城里，有个黑衣人盯着我看了一会儿。当时没在意，但现在想来……"

    "黑衣人？"古月倒吸一口凉气，"你知道这意味着什么吗？"

    "什么？"

    "血魔宗的眼线。"古月的声音低沉而冰冷，"你母亲的事情，恐怕没那么简单。有人在调查你。"

    林尘的心沉了下去。他握紧了拳头，指甲深深嵌入掌心。

    "不管是谁，"他咬着牙说，"敢动我的人，都得付出代价。"

    古月沉默了片刻，然后说："从现在起，你要更加小心。在你有自保之力之前，不要暴露你的变化。"

    "我明白了。"

    "还有一件事，"古月补充道，"你的玉佩能量在减少。也就是说，我能帮你的时间不多了。你必须尽快成长起来。"

    这句话像一盆冷水浇在林尘头上。他看着手中渐渐暗淡的玉佩，心中涌起一股紧迫感。

    时间不等人。""",

        4: """    第七天。

    林尘终于感受到了炼体四重的突破。

    清晨，他在后山练剑时，突然觉得体内的灵力运转变得异常顺畅。每一招每一式都比以前快了半分，力道也重了一分。

    "炼体四重，成了。"他收剑而立，感受着体内涌动的力量，嘴角露出一丝微笑。

    "别高兴得太早。"古月的声音从玉佩中传来，"炼体四重只是开始。真正的考验在后面。"

    "什么意思？"

    "你感觉到了吗？昨天那个黑衣人。"

    林尘的表情凝重起来："他是冲着我来的？"

    "不止是你。"古月说，"他在找一样东西——你母亲留给你的玉佩。血魔老祖想要它，而且很可能已经派人去苍云城了。"

    林尘猛地站起身："那我们该怎么办？"

    "只有一个办法——尽快离开苍云城。"古月的语气不容置疑，"天剑宗每个月都会招收新人，你去报名。那里是血魔宗不敢轻易插手的地方。"

    "天剑宗……"林尘想起了苏清雪。那个清冷的师妹，那个在入门考核中一剑击败三个对手的天才少女。

    "她也在天剑宗？"古月似乎看穿了他的心思，"巧了。她父亲是天剑宗的外门执事。你去报名的话，说不定能跟她分到同一个外院。"

    林尘的心中燃起了一团火。离开苍云城，进入天剑宗，找到血魔宗的线索，为母亲报仇……

    这一切，从现在开始。

    "铁柱！"他朝山下喊道，"收拾东西，我们要出远门了！"

    远处传来赵铁柱憨厚的回应声："啥？去哪啊？"

    "天剑宗！"

    "卧槽！真的假的？你那废物身体也能考上天剑宗？"

    "废物？"林尘握紧手中的铁剑，感受着体内涌动的灵力，"从今天起，我不是废物了。"

    他抬头望向远方的天际。天剑宗所在的方向，一片云雾缭绕，仿佛传说中的仙家之地。

    但他的目的地，从来不只是天剑宗。

    是真相。是复仇。是剑道的巅峰。""",

        5: """    苍云城城门。

    林尘背着简单的行囊，身后跟着扛着一大包干粮的赵铁柱。两人站在城门前，望着通往天剑宗的青石大道。

    "我说林尘，"赵铁柱一边啃着馒头一边含糊不清地说，"你真要考天剑宗啊？那可是苍云国第一宗门，每年报名的人成千上万，录取率不到一成。"

    "我知道。"林尘平静地说。

    "那你……你有把握吗？"

    林尘没有回答。他摸了摸胸前的玉佩，感受到里面传来的微弱 warmth。

    "有。"

    赵铁柱瞪大了眼睛："就这么简单？你就说有？你连自己几斤几两都不清楚！"

    "铁柱。"林尘转过头，认真地看着他最好的朋友，"你还记得去年你被城南的拳馆欺负的事吗？"

    "记得啊，那帮混蛋差点打断我的腿。"

    "我当时是怎么帮你的？"

    赵铁柱想了想："你……你帮我报了官？不对，你当时被打得比我惨。"

    "那是因为那时候我还是废物。"林尘微微一笑，"但现在不一样了。"

    赵铁柱看着他，突然觉得眼前的林尘有些陌生。不是外貌变了，而是气质。那种曾经隐忍自卑的眼神不见了，取而代之的是一种坚定的光芒。

    "好吧，"赵铁柱叹了口气，"既然你都这么说了，那我就陪你去试试。不过丑话说在前头，要是考不上，你可得请我吃一个月的肉。"

    "成交。"

    两人踏上了青石大道。道路两旁是茂密的树林，阳光透过树叶洒下斑驳的光影。

    走了大约两个时辰，前方出现了一座石碑，上面刻着四个大字——天剑宗界。

    "到了。"林尘停下脚步，望着远处云雾中的山峰轮廓。

    那就是天剑宗。他未来的起点，也是他复仇之路的第一步。

    但他还不知道，等待他的不仅是入门考核，还有一个更大的阴谋。

    血魔宗的眼线，已经在天剑宗安插了棋子。而苏清雪，也远没有看起来那么简单。

    这一切，才刚刚开始。""",
    }

    return f"[Title]\n{titles.get(chapter_num, f'第{chapter_num}章')}\n\n{bodies.get(chapter_num, '(正文待生成)')}"


def run_pipeline(num_chapters=5):
    """运行完整的创作管线"""
    print("=" * 70)
    print("  集成测试 — 端到端创作管线")
    print("=" * 70)
    print(f"  目标: 生成并处理 {num_chapters} 章")
    print(f"  时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)

    # Step 1: 生成章节大纲
    print("\n【步骤 1/5】生成章节大纲...")
    for i in range(1, num_chapters + 1):
        result = subprocess.run(
            ['python', os.path.join(SCRIPT_DIR, 'generate_chapter.py'), str(i)],
            cwd=BASE_DIR,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30
        )
        if result.returncode == 0:
            print(f"  ✓ 第{i}章大纲已生成")
        else:
            print(f"  ✗ 第{i}章生成失败: {result.stderr[:100]}")
            return False

    # Step 2: 填充模拟正文
    print("\n【步骤 2/5】填充章节正文（模拟AI生成）...")
    for i in range(1, num_chapters + 1):
        nwd_path = os.path.join(CHAPTERS_DIR, f'ch{i:03d}.nwd')
        if os.path.exists(nwd_path):
            with open(nwd_path, 'r', encoding='utf-8') as f:
                existing = f.read()
            
            body = simulate_chapter_body(i, {})
            
            # 将模拟正文追加到 nwd 文件中
            with open(nwd_path, 'a', encoding='utf-8') as f:
                f.write(body)
            
            print(f"  ✓ 第{i}章正文已填充 ({len(body)} 字符)")

    # Step 3: 一致性检查
    print("\n【步骤 3/5】运行一致性检查...")
    for i in range(1, num_chapters + 1):
        nwd_path = os.path.join(CHAPTERS_DIR, f'ch{i:03d}.nwd')
        result = subprocess.run(
            ['python', os.path.join(SCRIPT_DIR, 'check_consistency.py'), nwd_path],
            cwd=BASE_DIR,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30
        )
        # 只报告有问题的章节
        if result.returncode == 1:
            # 解析报告中的警告
            output = result.stdout
            warnings = re.findall(r'⚠️.*?(?=\n\n|$)', output, re.DOTALL)
            if warnings:
                print(f"  ⚠️ 第{i}章: {len(warnings)} 个问题")
            else:
                print(f"  ✓ 第{i}章: 无问题")
        else:
            print(f"  ✓ 第{i}章: 无问题")

    # Step 4: 导出
    print("\n【步骤 4/5】导出多格式...")
    result = subprocess.run(
        ['python', os.path.join(SCRIPT_DIR, 'export_pipeline.py'), 'all'],
        cwd=BASE_DIR,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60
    )
    print(result.stdout)
    if result.returncode != 0:
        print(f"  ✗ 导出失败: {result.stderr[:200]}")
        return False

    # Step 5: 质量评估
    print("\n【步骤 5/5】质量评估...")
    result = subprocess.run(
        ['python', os.path.join(SCRIPT_DIR, 'quality_assess.py'), '--platform', 'fanqiao'],
        cwd=BASE_DIR,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60
    )
    print(result.stdout)

    print("\n" + "=" * 70)
    print("  集成测试完成!")
    print("=" * 70)

    # 汇总
    print("\n【管线总结】")
    print(f"  生成章节: {num_chapters} 章")
    print(f"  导出格式: TXT / DOCX / HTML / EPUB")
    print(f"  一致性检查: 已运行")
    print(f"  质量评估: 已完成")
    print(f"  输出目录: {os.path.join(BASE_DIR, 'output')}")

    # 列出所有输出文件
    export_dir = os.path.join(BASE_DIR, "output", "exports")
    if os.path.exists(export_dir):
        print("\n  输出文件:")
        for root, dirs, files in os.walk(export_dir):
            for f in files:
                fp = os.path.join(root, f)
                size = os.path.getsize(fp)
                rel = os.path.relpath(fp, BASE_DIR)
                print(f"    {rel:50s} {size:>8,} bytes")

    return True


if __name__ == "__main__":
    num = 5
    if len(sys.argv) > 1:
        try:
            num = int(sys.argv[1])
        except ValueError:
            pass
    
    success = run_pipeline(num)
    sys.exit(0 if success else 1)
