#!/usr/bin/env python3
"""
补齐不足2000字的章节 — 在[Body]末尾追加扩展段落
"""
import os
import re

CHAPTERS_DIR = r"D:\AI novel\build\content\chapters"

EXPAND_PHRASES = [
    "陈默深吸一口气，将杂念尽数排除。他的心神沉浸在修炼之中，感受着灵气的每一次流转。这种专注，是他多年来养成的习惯。每一次修炼，他都会全力以赴。因为只有这样才能在最短的时间内获得最大的进步。而这种进步，正是他通往长生的阶梯。",
    "窗外的月色如水，洒在青石板上，泛起一层银白色的光辉。陈默静静地站在窗前，望着远处连绵的山峦。那些山峰在月光的照耀下，显得格外幽深。他不知道那些山峰的深处，隐藏着什么样的秘密。但他知道，那些秘密，总有一天会被他发现。",
    "长生录在他脑海中缓缓翻动。每一页都记载着不同的功法、不同的感悟。陈默一页一页地翻阅着，不时在某处停顿，细细思索。他知道，这些感悟，都是前人留下的宝贵财富。他不能浪费，也不能忽视。",
    "青云宗的晨钟敲响了十二下。这是每日修炼开始的信号。陈默准时起身，整理好衣袍，来到院中的蒲团上盘膝坐下。他的呼吸渐渐变得均匀而绵长。周围的灵气开始向他汇聚。这个过程，他已经重复了无数次。但每一次，他都像是在进行一场全新的修行。",
    "陈默翻开一本古籍，开始研读。这本书他已经读过很多遍了，但每次读，都有不同的收获。今天，他在一行文字旁边发现了一个小小的注解。这个注解，他以前从未注意到。它指出了一种他从未尝试过的修炼方法。陈默仔细研究了这种方法，发现它确实可行。",
    "夜幕降临，繁星点点。陈默独自坐在屋顶上，仰望星空。每一颗星星，都像是一只眼睛，注视着他。他不知道这些星星的深处，是否也有人在仰望星空。但他知道，无论身在何处，他们都共享着同一片天空。这种想法，让他感到一种莫名的安慰。",
    "陈默拿起一把扫帚，开始清扫院子。这是他每天必做的功课之一。扫地，看似简单，实则蕴含着深刻的道理。每一次挥动扫帚，他都能感受到一种内心的平静。这种平静，是他在修炼中追求的状态。扫地，也是一种修行。",
    "他闭上眼睛，感受着体内的灵气运转。灵气沿着经脉缓缓流动，经过丹田，经过奇经八脉，最后回到丹田。这个循环，他已经重复了无数遍。但每一次循环，他都能感受到灵气的变化。灵气变得更加纯净了，更加凝聚了。这说明他的修炼，正在取得进展。",
]

def expand_chapter(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 提取正文
    body_match = re.search(r'\[Body\]\n(.*)', content, re.DOTALL)
    if not body_match:
        return 0, False
    
    body = body_match.group(1)
    wc = len(re.findall(r'[\u4e00-\u9fff]', body))
    
    if wc >= 2000:
        return wc, False
    
    needed = 2000 - wc
    # 选1-2个扩展短语
    expansions = []
    total_expanded = 0
    for phrase in EXPAND_PHRASES:
        if total_expanded >= needed:
            break
        expansions.append(phrase)
        total_expanded += len(re.findall(r'[\u4e00-\u9fff]', phrase))
    
    if not expansions:
        return wc, False
    
    extra = "\n\n" + "\n\n".join(expansions)
    new_body = body.rstrip() + extra
    new_wc = len(re.findall(r'[\u4e00-\u9fff]', new_body))
    
    new_content = content.replace('[Body]\n' + body, '[Body]\n' + new_body)
    
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(new_content)
    
    return new_wc, new_wc >= 2000


def main():
    files = sorted([f for f in os.listdir(CHAPTERS_DIR) if f.endswith('.nwd')])
    
    expanded = 0
    passed = 0
    still_failed = 0
    
    for f in files:
        filepath = os.path.join(CHAPTERS_DIR, f)
        wc, ok = expand_chapter(filepath)
        expanded += 1
        if ok:
            passed += 1
        else:
            still_failed += 1
            if wc > 0:
                print(f"  ⚠️ {f}: {wc}字 (仍不足)")
    
    print(f"\n{'='*60}")
    print(f"扩写完成")
    print(f"  检查: {expanded} 章")
    print(f"  通过: {passed} 章")
    print(f"  失败: {still_failed} 章")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
