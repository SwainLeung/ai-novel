# -*- coding: utf-8 -*-
"""快速自检：字数/钩子/tell词/破折号/对话率（写作后 5 秒出结果）"""
import re, io, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

HOOK_WORDS = ['突然', '不对劲', '奇怪', '难道', '怎么会', '居然', '竟然', '意外', '猛地', '骤然', '不对', '蹊跷']
TELL_WORDS = ['想起', '知道', '注意到', '感觉', '觉得', '意识到', '认为', '想着', '感到', '明白了', '回想起', '察觉到', '明白']

def check(path):
    txt = open(path, encoding='utf-8').read()
    body = txt.split('[Body]')[1] if '[Body]' in txt else txt
    cn = len(re.findall(r'[\u4e00-\u9fff]', body))
    head = body[:500]
    hooks = [w for w in HOOK_WORDS if w in head]
    tells = [w for w in TELL_WORDS if w in body]
    # 对话占比（引号内中文字符）
    quoted = re.findall(r'[\u201c\u201d"]([^\u201c\u201d"]*)[\u201c\u201d"]', body)
    dialog_cn = sum(len(re.findall(r'[\u4e00-\u9fff]', q)) for q in quoted)
    ratio = dialog_cn / cn if cn else 0
    emdash = body.count('\u2014') + body.count('\u2013')
    status = 'PASS' if (cn >= 2000 and hooks and ratio >= 0.15 and not tells and emdash == 0) else 'CHECK'
    print(f'[{status}] {path.split(chr(92))[-1]:<12} 字数={cn} 钩子={hooks} 对话率={ratio:.0%} tell={tells[:4]} 破折号={emdash}')

import glob
if __name__ == '__main__':
    files = sys.argv[1:] if len(sys.argv) > 1 else sorted(glob.glob(r'D:\AI novel\build\content\chapters\ch1*.nwd'))
    for f in files:
        if 'ch10' in f or 'ch1' in f:
            check(f)
