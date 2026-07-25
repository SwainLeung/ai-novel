#!/usr/bin/env python3
"""填充第一篇第一章的 100 节细纲（缺失的补齐，旧的重写）"""
import json, os, re, sys, urllib.request, urllib.error
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

BASE=Path(__file__).parent.parent
ARC_FILE=BASE/"pages"/"arc-outline.json"
OUTPUT_FILE=BASE/"director"/"output"/"step-3.json"

API_KEY=os.environ.get("AGNES_API_KEY","")
API_URL="https://apihub.agnes-ai.com/v1"
MODEL="agnes-2.0-flash"
if not API_KEY:
    he=Path.home()/".hermes"/".env"
    if he.exists():
        for l in he.read_text(encoding='utf-8').split('\n'):
            if l.startswith("AGNES_API_KEY="):
                API_KEY=l.split("=",1)[1].strip(); break

def load_json(p):
    if p.exists():
        with open(p,'r',encoding='utf-8') as f: return json.load(f)
    return {}
def save_json(p,d):
    p.parent.mkdir(parents=True,exist_ok=True)
    with open(p,'w',encoding='utf-8') as f: json.dump(d,f,ensure_ascii=False,indent=2)

def call_llm(prompt, max_tok=32000):
    messages=[{"role":"system","content":"你是网文大纲生成器。输出严格JSON。"},{"role":"user","content":prompt}]
    payload=json.dumps({'model':MODEL,'messages':messages,'max_tokens':max_tok,'temperature':0.7}).encode()
    req=urllib.request.Request(f"{API_URL}/chat/completions",payload)
    req.add_header('Content-Type','application/json')
    req.add_header('Authorization',f'Bearer {API_KEY}')
    try:
        resp=urllib.request.urlopen(req,timeout=300)
        return json.loads(resp.read())['choices'][0]['message']['content']
    except urllib.error.HTTPError as e:
        return f"ERROR: {e.code} {e.read().decode()[:200]}"

# 获取当前第一章大章的框架
outline=load_json(ARC_FILE)
stage1=outline['arcs'][0]['stages'][0]
cr=stage1['chapter_range']  # [1,100]
title=stage1['title']
conflict=stage1['main_conflict']
existing=stage1.get('chapter_plans',[]) or stage1.get('detailed_chapters',[])

print(f"大章: {title}")
print(f"范围: ch{cr[0]}-ch{cr[1]}")
print(f"已有: {len(existing)} 节")

# 分批生成，每批 10 节
batch_size=10
all_plans={}
for p in existing: all_plans[p['ch']]=p

def generate_batch(start_ch):
    end_ch=min(start_ch+batch_size-1,cr[1])
    existing_context="\n".join([f"ch{p['ch']}: {p.get('title_suggestion','')} ({p.get('plot_type','')})" for ch,p in sorted(all_plans.items()) if p['ch']<start_ch][-10:])
    prompt=f"""为以下小说生成第{start_ch}到第{end_ch}章的逐章细纲（共{end_ch-start_ch+1}章）。

小说框架：
- 书名：长生纪：从凡人到万古
- 当前大章: {title}
- 核心冲突: {conflict}
- 主角: 陈长生（穿越者，金手指·岁月沉淀面板）
- 境界: 淬体九重→炼气一层
- 开局: 青牛镇→玄天宗外门

关键设定：
1. 反套路：前500字从冲突中间切入，不用"头痛醒来"式开场
2. 钩子：每章结尾用不同钩子类型（悬念断裂/信息揭晓/新威胁/背叛/发现）
3. 爽点：每章至少1个（打脸/升级/获得宝物/顿悟/对决/救援）
4. 节奏：战斗用短句，日常用细节描写

已有章节规划（供参考避免重复）：
{existing_context}

输出JSON数组，每个元素：{{"ch":int,"title_suggestion":"章名","plot_type":"开场/发展/冲突/高潮/过渡","word_target":"2500-3000","tension_target":5,"scenes":[{{"scene":1,"type":"场景类型","content_hint":"内容提示","word_estimate":800}}],"required_characters":["陈长生"],"required_locations":["青牛镇","玄天宗"],"foreshadowing_to_plant":["伏笔项"],"hooks_for_next":"章末钩子"}}
"""
    result=call_llm(prompt)
    if result.startswith("ERROR"):
        print(f"  ✗ ch{start_ch} batch failed: {result}")
        return False
    # parse JSON from result
    try:
        # try to extract array
        arr_match=re.search(r'\[[\s\S]*\]',result)
        if arr_match:
            data=json.loads(arr_match.group())
        else:
            data=json.loads(result)
        if isinstance(data,list):
            for p in data:
                all_plans[p['ch']]=p
            print(f"  ✓ ch{start_ch}-{end_ch}: +{len(data)} plans")
            return True
        else:
            print(f"  ✗ not a list: {str(data)[:100]}")
            return False
    except json.JSONDecodeError as e:
        print(f"  ✗ JSON parse error: {e}")
        print(f"  Response: {result[:200]}...")
        return False

# 从第1章开始，分批生成缺失的
for batch_start in range(cr[0], cr[1]+1, batch_size):
    existing_in_batch=sum(1 for ch in all_plans if batch_start<=ch<batch_start+batch_size)
    if existing_in_batch<batch_size:
        print(f"\n生成 ch{batch_start}-{min(batch_start+batch_size-1,cr[1])} (已有{existing_in_batch})...")
        generate_batch(batch_start)
    else:
        print(f"  ✓ ch{batch_start} batch 已有 {existing_in_batch} 节，跳过")

print(f"\n总规划: {len(all_plans)} 节")

# 更新 arc-outline.json
if 'chapter_plans' in stage1:
    stage1['chapter_plans']=[all_plans[ch] for ch in sorted(all_plans)]
elif 'detailed_chapters' in stage1:
    stage1['detailed_chapters']=[all_plans[ch] for ch in sorted(all_plans)]

save_json(ARC_FILE, outline)
save_json(OUTPUT_FILE, outline)
print(f"已保存到 arc-outline.json + step-3.json")
