# -*- coding: utf-8 -*-
"""查看 ch077/079/083/095/100 的黄金法则违规明细"""
import io, sys, re
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.path.insert(0, r'D:\AI novel\build\rules')
from golden_rules import GoldenRulesValidator

for n in (77, 79, 83, 95, 100):
    path = rf'D:\AI novel\build\content\chapters\ch{n:03d}.nwd'
    txt = open(path, encoding='utf-8').read()
    body = txt.split('[Body]')[1]
    v = GoldenRulesValidator(body)
    viol = v.validate()
    rate = v.get_rules_compliance_rate()
    print(f'=== ch{n:03d} compliance={rate:.2f} ===')
    for item in viol:
        print(f'  [{item.rule_name}] {item.violation_type} @{item.location}: {item.description[:130]}')
    print()
