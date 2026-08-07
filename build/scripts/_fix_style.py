# -*- coding: utf-8 -*-
"""批量替换风格违规句式（修复第三批章节的 style 检测问题）"""
import io

base = r'D:\AI novel\build\content\chapters\ch'

reps = {
    '022': [('这说明，那个', '那个'), ('这说明什么', '这算什么')],
    '025': [('这就是他要的效果。', '他要的就是这个效果。'), ('这就是他要的局面。', '他要的就是这个局面。')],
    '027': [('他感到自己正在滑下去', '他正在滑下去'), ('他感到头晕', '头晕'), ('这说明，回传的开关', '回传的开关')],
    '029': [('这说明，动他保险柜的人', '动他保险柜的人')],
}

for f, rs in reps.items():
    path = base + f + '.nwd'
    with io.open(path, 'r', encoding='utf-8') as fh:
        t = fh.read()
    for a, b in rs:
        t = t.replace(a, b)
    with io.open(path, 'w', encoding='utf-8') as fh:
        fh.write(t)
    print(f, 'ok')
