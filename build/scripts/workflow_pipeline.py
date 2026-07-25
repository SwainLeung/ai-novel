#!/usr/bin/env python3
"""
workflow_pipeline.py — 6步人机协同写作管线

流程:
  Step 1: AI写作     — 按规划生成草稿
  Step 2: 人审初稿   — 人工在编辑器修改
  Step 3: AI对比     — AI对比原文vs人改，标记差异
  Step 4: AI逐项优化 — AI逐项修复问题
  Step 5: 人审批     — 人确认最终版本
  Step 6: 最终定稿   — 标记状态+触发联动

用法:
    python workflow_pipeline.py --step1 <ch>    AI写草稿
    python workflow_pipeline.py --step3 <ch>    AI对比原文vs修改
    python workflow_pipeline.py --step4 <ch>    AI逐项优化
    python workflow_pipeline.py --step6 <ch>    最终定稿
    python workflow_pipeline.py --status <ch>   查看某章的工作流状态
"""

import json, os, re, sys, urllib.request, urllib.error, shutil
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

from nwd_utils import atomic_write_json, atomic_write_text

BASE_DIR = Path(__file__).parent.parent
CHAPTERS_DIR = BASE_DIR / "content" / "chapters"
VERSIONS_DIR = BASE_DIR / "output" / "versions"
WORKFLOW_DB = BASE_DIR / "workspace" / ".workflow_tracker.json"
SCRIPTS_DIR = BASE_DIR / "scripts"

LLM_API_KEY = os.environ.get("AGNES_API_KEY", "")
LLM_BASE_URL = "https://apihub.agnes-ai.com/v1"
LLM_MODEL = "agnes-2.0-flash"
if not LLM_API_KEY:
    hermes_env = Path.home() / ".hermes" / ".env"
    if hermes_env.exists():
        for line in hermes_env.read_text(encoding='utf-8').split('\n'):
            if line.startswith("AGNES_API_KEY="):
                LLM_API_KEY = line.split("=", 1)[1].strip()
                break

STEP_NAMES = {1:'AI写作', 2:'人审初稿', 3:'AI对比', 4:'AI逐项优化', 5:'人审批', 6:'最终定稿'}

def load_json(path):
    if path.exists():
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_json(path, data):
    atomic_write_json(path, data)


def backup_chapter(chapter_path, label):
    if not chapter_path.exists():
        return None
    VERSIONS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = VERSIONS_DIR / f"{chapter_path.stem}_{ts}_{label}.nwd"
    shutil.copy2(chapter_path, backup_path)
    return backup_path

def get_workflow_status(chapter_num):
    """获取某章的工作流状态"""
    wf = load_json(WORKFLOW_DB)
    return wf.get(str(chapter_num), {'step': 1, 'status': 'pending', 'history': []})

def set_workflow_status(chapter_num, step, status='completed', note=''):
    """更新工作流状态"""
    wf = load_json(WORKFLOW_DB)
    if str(chapter_num) not in wf:
        wf[str(chapter_num)] = {'step': 1, 'status': 'pending', 'history': []}
    wf[str(chapter_num)]['step'] = step
    wf[str(chapter_num)]['status'] = status
    wf[str(chapter_num)]['history'].append({
        'step': step, 'step_name': STEP_NAMES.get(step, f'Step{step}'),
        'status': status, 'note': note, 'time': datetime.now().isoformat()
    })
    save_json(WORKFLOW_DB, wf)

# ==================== Step 1: AI写作 ====================

def step1_ai_write(chapter_num):
    """AI写草稿"""
    set_workflow_status(chapter_num, 1, 'running')
    try:
        import subprocess
        result = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "writing_workbench.py"),
             '--chapter', str(chapter_num), '--ai'],
            capture_output=True, text=True, timeout=300,
            env={**os.environ, 'AGNES_API_KEY': LLM_API_KEY}
        )
        if result.returncode != 0:
            error = result.stderr.strip() or result.stdout.strip() or f"exit code {result.returncode}"
            raise RuntimeError(error)
        set_workflow_status(chapter_num, 1, 'completed', 'AI草稿已生成')
        # 自动推进到 Step 2
        set_workflow_status(chapter_num, 2, 'pending', '等待人工审稿')
        return {'ok': True, 'step': 1, 'next': 2, 'message': 'AI完成，等待人工审稿'}
    except Exception as e:
        set_workflow_status(chapter_num, 1, 'failed', str(e))
        return {'ok': False, 'error': str(e)}

# ==================== Step 3: AI对比 ====================

def step3_ai_compare(chapter_num):
    """AI对比原文 vs 人工修改"""
    # 获取上一个AI版本和当前人工版本
    vers = sorted(VERSIONS_DIR.glob(f"ch{chapter_num:03d}_*.nwd"), reverse=True)
    if len(vers) < 2:
        return {'ok': False, 'error': '没有足够版本进行对比（需要AI版+人工修改版）'}
    
    ai_version = None
    human_version = None
    for v in vers:
        meta_file = v.with_suffix('.meta.json')
        meta = load_json(meta_file) if meta_file.exists() else {}
        label = meta.get('label', '')
        if 'AI' in label or 'ai' in str(v):
            ai_version = v
        else:
            human_version = v
    
    if not ai_version or not human_version:
        # 简单取最后两版
        ai_version = vers[-1] if len(vers) >= 2 else vers[0]
        human_version = vers[0]
    
    ai_text = ai_version.read_text(encoding='utf-8')
    human_text = human_version.read_text(encoding='utf-8')
    
    # 调用 LLM 进行对比分析
    prompt = f"""对比以下同一章节的AI初版和人工修改版，输出对比报告：

## AI初版
```text
{ai_text[:3000]}
```

## 人工修改版
```text
{human_text[:3000]}
```

请输出JSON格式：
{{
  "differences": [
    {{"type": "add/delete/modify", "location": "段落位置", "summary": "修改概要", "reason": "可能的原因"}}
  ],
  "ai_issues_found": ["AI初版中存在的问题"],
  "human_improvements": ["人工修改的亮点"],
  "suggested_fixes": ["可以继续优化的点"]
}}
"""
    messages = [{"role": "user", "content": prompt}]
    payload = json.dumps({'model': LLM_MODEL, 'messages': messages, 'max_tokens': 8000}).encode()
    req = urllib.request.Request(f"{LLM_BASE_URL}/chat/completions", payload)
    req.add_header('Content-Type', 'application/json')
    req.add_header('Authorization', f'Bearer {LLM_API_KEY}')
    
    try:
        resp = urllib.request.urlopen(req, timeout=120)
        result = json.loads(resp.read())['choices'][0]['message']['content']
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    
    # 保存对比报告
    report_path = VERSIONS_DIR / f"ch{chapter_num:03d}_comparison.json"
    report = {'chapter': chapter_num, 'ai_version': ai_version.name,
              'human_version': human_version.name, 'analysis': result}
    save_json(report_path, report)
    
    set_workflow_status(chapter_num, 3, 'completed', 'AI对比完成')
    set_workflow_status(chapter_num, 4, 'pending', '等待AI逐项优化')
    
    return {'ok': True, 'step': 3, 'next': 4, 'report': result[:500]}

# ==================== Step 4: AI逐项优化 ====================

def step4_ai_optimize(chapter_num):
    """AI根据对比报告逐项优化"""
    ch_path = CHAPTERS_DIR / f"ch{chapter_num:03d}.nwd"
    if not ch_path.exists():
        return {'ok': False, 'error': '章节文件不存在'}
    
    current_text = ch_path.read_text(encoding='utf-8')
    
    prompt = f"""你是专业小说编辑，请对以下章节进行逐项优化：

{current_text[:5000]}

优化要求：
1. 去AI味：混合长短句，加入独特表达
2. 强化钩子：结尾悬念要自然
3. 润色对话：让对话更符合人物性格
4. 修正节奏：长短段交替

输出完整的新章节（包含[Title][ChapterMeta][Body]三部分）。
"""
    messages = [{"role": "user", "content": prompt}]
    payload = json.dumps({'model': LLM_MODEL, 'messages': messages, 'max_tokens': 16000}).encode()
    req = urllib.request.Request(f"{LLM_BASE_URL}/chat/completions", payload)
    req.add_header('Content-Type', 'application/json')
    req.add_header('Authorization', f'Bearer {LLM_API_KEY}')
    
    try:
        resp = urllib.request.urlopen(req, timeout=300)
        result = json.loads(resp.read())['choices'][0]['message']['content']
    except Exception as e:
        return {'ok': False, 'error': str(e)}
    
    # 提取优化后的内容
    optimized = result
    if '[Title]' not in optimized:
        optimized = f"{current_text[:200]}\n\n{optimized}"
    
    # 保存为优化版
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    opt_path = VERSIONS_DIR / f"ch{chapter_num:03d}_{ts}_optimized.nwd"
    backup_chapter(ch_path, "pre_optimized")
    atomic_write_text(opt_path, optimized)
    
    # 同时更新工作文件
    atomic_write_text(ch_path, optimized)
    
    set_workflow_status(chapter_num, 4, 'completed', 'AI优化完成')
    set_workflow_status(chapter_num, 5, 'pending', '等待人工审批')
    
    cn = len(re.findall(r'[\u4e00-\u9fff]', optimized))
    return {'ok': True, 'step': 4, 'next': 5, 'cn_chars': cn}

# ==================== Step 6: 最终定稿 ====================

def step6_finalize(chapter_num):
    """最终定稿：标记状态+运行质量门禁+触发联动"""
    ch_path = CHAPTERS_DIR / f"ch{chapter_num:03d}.nwd"
    if not ch_path.exists():
        return {'ok': False, 'error': '章节文件不存在'}
    
    # 标记状态
    text = ch_path.read_text(encoding='utf-8')
    text = re.sub(r'status:\w+', 'status:final', text)
    backup_chapter(ch_path, "pre_published")
    atomic_write_text(ch_path, text)
    
    # 创建发布版本快照
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    pub_path = VERSIONS_DIR / f"ch{chapter_num:03d}_{ts}_published.nwd"
    atomic_write_text(pub_path, text)
    
    # 更新发布标记
    pub_marker = BASE_DIR / "workspace" / ".published_versions.json"
    pub_data = load_json(pub_marker)
    pub_data[str(chapter_num)] = f"ch{chapter_num:03d}_{ts}_published"
    save_json(pub_marker, pub_data)
    
    # 运行质量门禁
    import subprocess
    try:
        subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "quality_gate_v2.py"),
             '--chapters', str(chapter_num)],
            capture_output=True, timeout=30,
            env={**os.environ, 'Path': os.environ.get('Path','')}
        )
    except:
        pass
    
    # 同步到 memory_bank
    try:
        subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "update_from_chapter.py"),
             str(ch_path)],
            capture_output=True, timeout=30,
            env={**os.environ, 'Path': os.environ.get('Path','')}
        )
    except:
        pass
    
    set_workflow_status(chapter_num, 6, 'completed', '最终定稿')
    
    cn = len(re.findall(r'[\u4e00-\u9fff]', text))
    return {'ok': True, 'step': 6, 'cn_chars': cn, 'message': '✅ 定稿完成'}


# ==================== 状态查看 ====================

def show_status(chapter_num):
    """查看某章的完整工作流状态"""
    wf = get_workflow_status(chapter_num)
    
    print(f"\n{'='*55}")
    print(f"  工作流状态 — ch{chapter_num:03d}")
    print(f"{'='*55}")
    
    for step in range(1, 7):
        name = STEP_NAMES[step]
        # 从历史中查找
        status = 'pending'
        for h in wf.get('history', []):
            if h['step'] == step:
                status = h['status']
                break
        if step == wf.get('step', 1) and wf.get('status') == 'running':
            status = 'running'
        
        icon = {'completed':'✅','running':'🔄','pending':'⏳','failed':'❌'}.get(status, '⏳')
        status_text = {'completed':'完成','running':'进行中','pending':'待执行','failed':'失败'}.get(status, status)
        print(f"  {icon} Step {step}: {name} — {status_text}")
    
    print(f"\n  当前步骤: Step {wf.get('step', 1)} ({STEP_NAMES.get(wf.get('step', 1), '?')})")


# ==================== 主入口 ====================

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("用法:")
        print("  python workflow_pipeline.py --step1 <ch>    AI写草稿")
        print("  python workflow_pipeline.py --step3 <ch>    AI对比原文vs修改")
        print("  python workflow_pipeline.py --step4 <ch>    AI逐项优化")
        print("  python workflow_pipeline.py --step6 <ch>    最终定稿")
        print("  python workflow_pipeline.py --status <ch>   查看工作流状态")
    elif sys.argv[1] == '--step1':
        r = step1_ai_write(int(sys.argv[2]))
        print(json.dumps(r, ensure_ascii=False, indent=2))
    elif sys.argv[1] == '--step3':
        r = step3_ai_compare(int(sys.argv[2]))
        print(json.dumps(r, ensure_ascii=False, indent=2))
    elif sys.argv[1] == '--step4':
        r = step4_ai_optimize(int(sys.argv[2]))
        print(json.dumps(r, ensure_ascii=False, indent=2))
    elif sys.argv[1] == '--step6':
        r = step6_finalize(int(sys.argv[2]))
        print(json.dumps(r, ensure_ascii=False, indent=2))
    elif sys.argv[1] == '--status':
        show_status(int(sys.argv[2]))
