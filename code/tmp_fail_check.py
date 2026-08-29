# -*- coding: utf-8 -*-
"""临时脚本：查看 ch081/082/086/091/093/097/099 质量报告问题"""
import json, io, sys, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
d = r'D:\AI novel\build\output\stats'
for n in [81, 82, 86, 91, 93, 97, 99]:
    f = os.path.join(d, f'ch{n:03d}_quality.json')
    r = json.load(open(f, encoding='utf-8'))
    print(f'=== ch{n} {r["word_count"]}字 {r["score"]}分 ===')
    for i in r['issues']:
        print(f'  [{i["level"]}] {i["category"]}: {i["message"]}')
    gate = r.get('anti_ai_review_gate', {})
    if gate:
        print(f'  Gate: {gate.get("level")} risk={gate.get("risk_score")}')
        for e in gate.get('evidence', [])[:4]:
            print(f'    - {e}')
