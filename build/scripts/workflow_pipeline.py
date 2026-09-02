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

import hashlib, json, os, re, sys, urllib.request, urllib.error, shutil
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

from nwd_utils import atomic_write_json, atomic_write_text
from project_context import resolve_context
from chapter_lifecycle import append_lifecycle_event, status_from_workflow
from human_writing_readiness import REQUIRED_FIELDS, confirm_ai_proposal, readiness_for_ai, save_ai_proposal
from legacy_content_registry import chapter_source_context

CONTEXT = resolve_context()
BASE_DIR = CONTEXT.project_root / "build" if CONTEXT.layout == "legacy-root" else CONTEXT.project_root
CHAPTERS_DIR = CONTEXT.chapters_dir
VERSIONS_DIR = CONTEXT.versions_dir
WORKFLOW_DB = CONTEXT.workflow_file
SCRIPTS_DIR = CONTEXT.scripts_dir


def configure_context(project_id=None, project_root=None):
    global CONTEXT, BASE_DIR, CHAPTERS_DIR, VERSIONS_DIR, WORKFLOW_DB, SCRIPTS_DIR
    CONTEXT = resolve_context(project_id, project_root=project_root)
    os.environ["NOVEL_PROJECT_ID"] = CONTEXT.project_id
    os.environ["NOVEL_PROJECT_ROOT"] = str(CONTEXT.project_root)
    BASE_DIR = CONTEXT.project_root / "build" if CONTEXT.layout == "legacy-root" else CONTEXT.project_root
    CHAPTERS_DIR = CONTEXT.chapters_dir
    VERSIONS_DIR = CONTEXT.versions_dir
    WORKFLOW_DB = CONTEXT.workflow_file
    SCRIPTS_DIR = CONTEXT.scripts_dir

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


def chapter_sha256(path):
    """Return a stable content binding for a human approval record."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def record_human_approval(chapter_num, reviewer_id, note, *, source="workflow", content=None):
    """Record a named human decision before final/published transitions.

    AI reports remain advisory. The approval is bound to the exact chapter or
    version text a human reviewed, so later edits invalidate the decision.
    """
    reviewer_id = str(reviewer_id or "").strip()
    note = str(note or "").strip()
    if len(reviewer_id) < 2:
        raise ValueError("human approval requires a reviewer_id")
    if not note:
        raise ValueError("human approval requires a review note")
    chapter_path = CONTEXT.existing_chapter_file(chapter_num)
    if content is None:
        if not chapter_path.exists():
            raise ValueError("chapter file does not exist")
        content_hash = chapter_sha256(chapter_path)
    else:
        content_hash = hashlib.sha256(str(content).encode("utf-8")).hexdigest()
    set_workflow_status(chapter_num, 5, "completed", f"human approval recorded: {reviewer_id}")
    workflow = load_json(WORKFLOW_DB)
    entry = workflow.setdefault(str(chapter_num), {"step": 5, "status": "completed", "history": []})
    approval = {
        "approved": True,
        "reviewer_id": reviewer_id,
        "note": note,
        "source": source,
        "content_sha256": content_hash,
        "approved_at": datetime.now().isoformat(),
    }
    entry["human_approval"] = approval
    save_json(WORKFLOW_DB, workflow)
    return approval


def current_human_approval(chapter_num):
    """Return a valid approval only when it still matches the current text."""
    workflow = load_json(WORKFLOW_DB)
    approval = workflow.get(str(chapter_num), {}).get("human_approval")
    if not isinstance(approval, dict) or not approval.get("approved"):
        return False, "human approval is required before finalization", None
    chapter_path = CONTEXT.existing_chapter_file(chapter_num)
    if not chapter_path.exists():
        return False, "chapter file does not exist", approval
    if approval.get("content_sha256") != chapter_sha256(chapter_path):
        return False, "chapter changed after human approval; review it again", approval
    return True, "named human approval is current", approval


def run_quality_preflight(chapter_num):
    """Run the chapter gate and return its persisted report.

    The workflow must inspect the report before allowing Step 6 to publish;
    previously Step 6 marked a chapter final even when the gate had blocked it.
    """
    readiness = readiness_for_ai(CONTEXT, chapter_num)
    if not readiness["ready"]:
        return {
            "workflow_status": "needs_human_review",
            "ai_readiness": readiness,
        }
    import subprocess

    result = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "quality_gate_v2.py"),
         "--chapters", str(chapter_num)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        env={**os.environ, "Path": os.environ.get("Path", "")},
    )
    report_path = CONTEXT.quality_file(chapter_num)
    report = load_json(report_path)
    report["preflight_process_returncode"] = result.returncode
    report["preflight_stdout_tail"] = (result.stdout or "")[-1000:]
    report["preflight_stderr_tail"] = (result.stderr or "")[-1000:]
    report["ai_readiness"] = readiness
    return report


def preflight_allows_finalize(report):
    """Return whether the report is safe to pass from Step 5 to Step 6."""
    if not report:
        return False, "质量门禁没有生成报告"
    # A failed preflight subprocess makes every downstream field unreliable.
    # Surface this operational failure before semantic readiness checks so
    # callers receive the decisive, actionable block reason.
    if report.get("preflight_process_returncode", 0) != 0:
        return False, "质量门禁进程失败，禁止定稿"
    readiness = report.get("ai_readiness", {})
    if not readiness.get("ready", False):
        missing = " / ".join(readiness.get("missing", []))
        detail = f": {missing}" if missing else ""
        return False, f"AI assistance requires an AI-proposed, human-confirmed readiness brief{detail}"
    if report.get("workflow_status") == "blocked":
        return False, "质量门禁仍为 blocked"
    if report.get("style_consistency_gate", {}).get("status") == "FAIL":
        return False, "风格一致性门禁失败"
    if not report.get("word_count_gate", {}).get("passed", False):
        return False, "字数门禁未通过"
    persona_review = report.get("ai_persona_review", {})
    if not persona_review.get("approved", False):
        remediation = report.get("remediation_plan", {})
        reasons = "；".join(remediation.get("human_escalation_reasons", [])) or "AI review has open advisories"
        return True, f"quality checks passed; AI advisory requires human judgment: {reasons}"
    return True, "quality checks passed; named human approval is still required"


def backup_chapter(chapter_path, label):
    if not chapter_path.exists():
        return None
    VERSIONS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    chapter_match = re.search(r"(\d+)", chapter_path.stem)
    chapter_num = int(chapter_match.group(1)) if chapter_match else 0
    backup_path = CONTEXT.version_file(chapter_num, label, ts)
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
    previous_state = wf[str(chapter_num)].get('chapter_state', 'draft')
    wf[str(chapter_num)]['step'] = step
    wf[str(chapter_num)]['status'] = status
    chapter_state = status_from_workflow(step, status)
    wf[str(chapter_num)]['chapter_state'] = chapter_state
    wf[str(chapter_num)]['history'].append({
        'step': step, 'step_name': STEP_NAMES.get(step, f'Step{step}'),
        'status': status, 'note': note, 'time': datetime.now().isoformat()
    })
    save_json(WORKFLOW_DB, wf)
    if previous_state != chapter_state:
        append_lifecycle_event(CONTEXT, {
            'chapter': chapter_num,
            'from_state': previous_state,
            'to_state': chapter_state,
            'workflow_step': step,
            'workflow_status': status,
            'note': note,
        })


def require_human_readiness(chapter_num, step):
    """Stop an AI-assisted step until a named human 5W1H brief is complete."""
    readiness = readiness_for_ai(CONTEXT, chapter_num)
    if readiness["ready"]:
        return None
    missing = " / ".join(readiness.get("missing", []))
    reason = f"AI assistance blocked: complete human 5W1H readiness is required ({missing})"
    set_workflow_status(chapter_num, step, "needs_human_review", reason)
    return {"ok": False, "step": step, "blocked": True, "error": reason, "readiness": readiness}


def _parse_json_object(text):
    candidate = str(text or "").strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", candidate, flags=re.IGNORECASE | re.DOTALL)
    if fenced:
        candidate = fenced.group(1)
    elif candidate.startswith("```"):
        candidate = re.sub(r"^```(?:json)?\s*|\s*```$", "", candidate, flags=re.IGNORECASE)
    start, end = candidate.find("{"), candidate.rfind("}")
    if start < 0 or end < start:
        raise ValueError("AI readiness response did not contain a JSON object")
    payload = candidate[start:end + 1]
    try:
        value = json.loads(payload)
    except json.JSONDecodeError as original_error:
        repaired: list[str] = []
        in_string = False
        inner_quote_open = False
        index = 0
        while index < len(payload):
            char = payload[index]
            if char == "\\" and in_string and index + 1 < len(payload):
                repaired.extend((char, payload[index + 1]))
                index += 2
                continue
            if char != '"':
                repaired.append(char)
                index += 1
                continue
            if not in_string:
                in_string = True
                inner_quote_open = False
                repaired.append(char)
                index += 1
                continue
            lookahead = index + 1
            while lookahead < len(payload) and payload[lookahead].isspace():
                lookahead += 1
            next_char = payload[lookahead] if lookahead < len(payload) else ""
            if next_char in {":", ",", "}", "]", ""}:
                in_string = False
                inner_quote_open = False
                repaired.append(char)
            else:
                repaired.append("“" if not inner_quote_open else "”")
                inner_quote_open = not inner_quote_open
            index += 1
        try:
            value = json.loads("".join(repaired))
        except json.JSONDecodeError:
            raise original_error
    if not isinstance(value, dict):
        raise ValueError("AI readiness response must be a JSON object")
    return value


def _request_readiness_json(prompt: str) -> dict:
    payload = json.dumps({
        "model": LLM_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 4096,
    }).encode()
    req = urllib.request.Request(f"{LLM_BASE_URL}/chat/completions", payload)
    req.add_header("Content-Type", "application/json")
    req.add_header("Authorization", f"Bearer {LLM_API_KEY}")
    response = urllib.request.urlopen(req, timeout=120)
    content = json.loads(response.read())["choices"][0]["message"]["content"]
    return _parse_json_object(content)


def propose_ai_readiness(chapter_num, requested_by, intent, *, readiness_notes=None):
    """Ask AI for a 5W1H candidate; human confirmation activates it."""
    intent = str(intent or "").strip()
    if not intent:
        raise ValueError("AI readiness proposal requires a human request or writing intent")
    readiness_notes = {
        key: str((readiness_notes or {}).get(key, "")).strip()
        for key in REQUIRED_FIELDS
        if str((readiness_notes or {}).get(key, "")).strip()
    }
    chapter_path = CONTEXT.existing_chapter_file(chapter_num)
    chapter_text = chapter_path.read_text(encoding="utf-8")[:3500] if chapter_path.exists() else "(new chapter; no draft yet)"
    legacy_context = chapter_source_context(CONTEXT, chapter_num).get("record")
    prompt = f"""You are assisting a human novelist. Based on the human request and current chapter context, propose a concise writing-readiness brief. Do not write prose and do not claim final authority. Return JSON only with these non-empty required fields: who, what, when, where, why, how, pov_voice, emotional_shift, canon_constraints, decision_stakes, output_boundary, human_review_target. You may also add optional advisory fields: style_guidance, audience_hook, research_boundaries, risk_flags. Keep every field concise (normally under 120 Chinese characters) so the JSON is complete. Values must never contain unescaped ASCII double quotes: use Chinese quotation marks instead.

Human request: {intent}
Human-provided Readiness notes (treat these as constraints and fill any gaps; do not copy blank values):
{json.dumps(readiness_notes, ensure_ascii=False) if readiness_notes else "(none)"}
Historical manuscript / outline context (evidence only; use it to generate a new AI Readiness candidate, never treat it as approved Readiness):
{json.dumps(legacy_context, ensure_ascii=False) if legacy_context else "(not indexed; rely on current chapter context)"}
Current chapter context:
{chapter_text}
"""
    try:
        brief = _request_readiness_json(prompt)
        missing = [key for key in REQUIRED_FIELDS if not str(brief.get(key, "")).strip()]
        if missing:
            repair_prompt = f"""Return JSON only. Complete the following AI-generated Readiness candidate. Every required key must be present and non-empty: {', '.join(REQUIRED_FIELDS)}. Keep existing facts, add concise values only for missing fields, and use Chinese quotation marks inside values instead of ASCII double quotes.

Missing fields: {', '.join(missing)}
Candidate: {json.dumps(brief, ensure_ascii=False)}
Historical source context: {json.dumps(legacy_context, ensure_ascii=False) if legacy_context else "(not indexed)"}
"""
            brief = _request_readiness_json(repair_prompt)
    except Exception as exc:
        raise RuntimeError(f"AI readiness proposal failed: {exc}") from exc
    return save_ai_proposal(
        CONTEXT,
        chapter_num,
        requested_by,
        intent,
        brief,
        model=LLM_MODEL,
        human_input=readiness_notes,
    )

# ==================== Step 1: AI写作 ====================

def step1_ai_write(chapter_num):
    """AI写草稿"""
    blocked = require_human_readiness(chapter_num, 1)
    if blocked:
        return blocked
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
    blocked = require_human_readiness(chapter_num, 3)
    if blocked:
        return blocked
    # 获取上一个AI版本和当前人工版本
    stem = CONTEXT.chapter_stem(chapter_num)
    patterns = [f"{stem}__*.nwd", f"{stem}_*.nwd"]
    if CONTEXT.canonical_naming:
        patterns.append(f"ch{chapter_num:03d}_*.nwd")
    vers = sorted(
        {path for pattern in patterns for path in VERSIONS_DIR.glob(pattern)},
        reverse=True,
    )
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
    report_path = CONTEXT.comparison_file(chapter_num)
    report = {'chapter': chapter_num, 'ai_version': ai_version.name,
              'human_version': human_version.name, 'analysis': result}
    save_json(report_path, report)
    
    set_workflow_status(chapter_num, 3, 'completed', 'AI对比完成')
    set_workflow_status(chapter_num, 4, 'pending', '等待AI逐项优化')
    
    return {'ok': True, 'step': 3, 'next': 4, 'report': result[:500]}

# ==================== Step 4: AI逐项优化 ====================

def step4_ai_optimize(chapter_num):
    """AI根据对比报告逐项优化"""
    blocked = require_human_readiness(chapter_num, 4)
    if blocked:
        return blocked
    ch_path = CONTEXT.existing_chapter_file(chapter_num)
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
    opt_path = CONTEXT.version_file(chapter_num, "optimized", ts)
    backup_chapter(ch_path, "pre_optimized")
    atomic_write_text(opt_path, optimized)
    
    # Keep AI output as a candidate. A human must selectively apply or replace
    # it before the working chapter and its approval binding can change.
    set_workflow_status(chapter_num, 4, 'completed', f'AI candidate saved: {opt_path.name}')
    set_workflow_status(chapter_num, 5, 'pending', '等待人工审批')
    
    cn = len(re.findall(r'[\u4e00-\u9fff]', optimized))
    return {'ok': True, 'step': 4, 'next': 5, 'cn_chars': cn, 'candidate_path': str(opt_path)}

# ==================== Step 6: 最终定稿 ====================

def step6_finalize(chapter_num):
    """最终定稿：标记状态+运行质量门禁+触发联动"""
    ch_path = CONTEXT.existing_chapter_file(chapter_num)
    if not ch_path.exists():
        return {'ok': False, 'error': '章节文件不存在'}

    human_approved, approval_reason, approval = current_human_approval(chapter_num)
    if not human_approved:
        set_workflow_status(chapter_num, 5, 'needs_human_review', f'定稿前人工确认缺失：{approval_reason}')
        return {
            'ok': False,
            'step': 6,
            'blocked': True,
            'error': approval_reason,
            'human_approval': approval,
        }

    try:
        report = run_quality_preflight(chapter_num)
        allowed, reason = preflight_allows_finalize(report)
        if not allowed:
            set_workflow_status(chapter_num, 6, 'blocked', f'定稿前门禁阻断：{reason}')
            return {
                'ok': False,
                'step': 6,
                'blocked': True,
                'error': reason,
                'quality_report': report,
            }
    except Exception as exc:
        set_workflow_status(chapter_num, 6, 'failed', f'定稿前门禁异常：{exc}')
        return {'ok': False, 'error': str(exc)}
    
    # 先完成联动回写，回写失败时不能留下 final/published 半完成状态。
    import subprocess
    try:
        sync_result = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "update_from_chapter.py"), str(ch_path)],
            capture_output=True, text=True, timeout=60,
            env={**os.environ, 'Path': os.environ.get('Path','')}
        )
        if sync_result.returncode != 0:
            detail = (sync_result.stderr or sync_result.stdout or "同步回写失败").strip()[-1000:]
            set_workflow_status(chapter_num, 6, 'blocked', f'定稿前回写失败：{detail}')
            return {'ok': False, 'step': 6, 'blocked': True, 'error': detail}
    except Exception as exc:
        set_workflow_status(chapter_num, 6, 'failed', f'定稿前回写异常：{exc}')
        return {'ok': False, 'step': 6, 'error': str(exc)}

    # 所有门禁和联动成功后，才写入 final 与 published 快照。
    text = ch_path.read_text(encoding='utf-8')
    text = re.sub(r'status:\w+', 'status:final', text)
    backup_chapter(ch_path, "pre_published")
    atomic_write_text(ch_path, text)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    pub_path = CONTEXT.version_file(chapter_num, "published", ts)
    atomic_write_text(pub_path, text)

    pub_marker = CONTEXT.published_file
    pub_data = load_json(pub_marker)
    pub_data[str(chapter_num)] = pub_path.stem
    save_json(pub_marker, pub_data)
    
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
    project_id = None
    project_root = None
    if '--project-id' in sys.argv:
        index = sys.argv.index('--project-id')
        project_id = sys.argv[index + 1]
        del sys.argv[index:index + 2]
    if '--project-root' in sys.argv:
        index = sys.argv.index('--project-root')
        project_root = sys.argv[index + 1]
        del sys.argv[index:index + 2]
    configure_context(project_id, project_root)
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
    elif sys.argv[1] == '--approve':
        if len(sys.argv) < 5:
            raise SystemExit('usage: --approve <chapter> <reviewer_id> <note>')
        r = record_human_approval(int(sys.argv[2]), sys.argv[3], ' '.join(sys.argv[4:]))
        print(json.dumps({'ok': True, 'human_approval': r}, ensure_ascii=False, indent=2))
    elif sys.argv[1] == '--propose-readiness':
        if len(sys.argv) < 5:
            raise SystemExit('usage: --propose-readiness <chapter> <requester_id> <writing intent>')
        r = propose_ai_readiness(int(sys.argv[2]), sys.argv[3], ' '.join(sys.argv[4:]))
        print(json.dumps({'ok': True, 'readiness_proposal': r}, ensure_ascii=False, indent=2))
    elif sys.argv[1] == '--confirm-readiness':
        if len(sys.argv) < 5:
            raise SystemExit('usage: --confirm-readiness <chapter> <reviewer_id> <confirmation note>')
        r = confirm_ai_proposal(CONTEXT, int(sys.argv[2]), sys.argv[3], ' '.join(sys.argv[4:]))
        print(json.dumps({'ok': True, 'readiness_confirmation': r}, ensure_ascii=False, indent=2))
    elif sys.argv[1] == '--status':
        show_status(int(sys.argv[2]))
    elif sys.argv[1] == '--preflight':
        report = run_quality_preflight(int(sys.argv[2]))
        allowed, reason = preflight_allows_finalize(report)
        print(json.dumps({'allowed': allowed, 'reason': reason, 'report': report}, ensure_ascii=False, indent=2))
