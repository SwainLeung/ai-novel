#!/usr/bin/env python3
"""
Director Agent — AI 统筹规划管线编排器

五步递进管线，每步输出作为下一步输入：
Step 1: 书级框架 + 世界观顶层设计
Step 2: 角色全谱系
Step 3: 4篇×5大章×100小章 规划
Step 4: 线索网络
Step 5: Memory Bank 骨架

用法:
    python director.py                  # 从头开始全部五步
    python director.py --step 2         # 从第2步开始（续跑）
    python director.py --dry-run        # 预览但不执行
    python director.py --prompt-only    # 只生成提示词，不调用AI
"""

import json
import hashlib
import os
import sys
import re
import time
from pathlib import Path

# ==================== 路径配置 ====================

BASE_DIR = Path(__file__).parent.parent.parent  # D:\AI novel
DIRECTOR_DIR = BASE_DIR / "build" / "director"
PROMPTS_DIR = DIRECTOR_DIR / "prompts"
OUTPUT_DIR = DIRECTOR_DIR / "output"
CHECKPOINT_FILE = OUTPUT_DIR / "_checkpoint.json"

# 最终产物路径
FINAL_OUTPUTS = {
    1: BASE_DIR / "build" / "pages" / "framing.json",
    2: BASE_DIR / "build" / "dict" / "characters.json",
    3: BASE_DIR / "build" / "pages" / "arc-outline.json",
    4: BASE_DIR / "build" / "pages" / "plot-threads.json",
    5: BASE_DIR / "build" / "workspace" / "memory_bank.json",
}

STEP_NAMES = {
    1: "书级框架 + 世界观顶层设计",
    2: "角色全谱系",
    3: "4篇×5大章×100小章 规划",
    4: "线索网络",
    5: "Memory Bank 骨架",
}

# ==================== LLM API ====================

LLM_API_KEY = os.environ.get("AGNES_API_KEY", "")
LLM_BASE_URL = "https://apihub.agnes-ai.com/v1"
LLM_MODEL = os.environ.get("LLM_MODEL", "agnes-2.0-flash")

if not LLM_API_KEY:
    # 尝试从 .hermes/.env 读取 AGNES_API_KEY
    hermes_env = Path.home() / ".hermes" / ".env"
    if hermes_env.exists():
        with open(hermes_env, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line.startswith("AGNES_API_KEY="):
                    LLM_API_KEY = line.split("=", 1)[1].strip()
                    break

if not LLM_API_KEY:
    print("ERROR: AGNES_API_KEY 未设置。请导出环境变量或在 ~/.hermes/.env 中配置。")
    sys.exit(1)


sys.stdout.reconfigure(encoding='utf-8')


def call_llm(messages, model=None, max_tokens=32000, temperature=0.7):
    """调用 LLM API，返回响应文本"""
    import urllib.request
    import urllib.error

    model = model or LLM_MODEL
    url = f"{LLM_BASE_URL}/chat/completions"
    payload = json.dumps({
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }).encode('utf-8')

    req = urllib.request.Request(url, data=payload, method='POST')
    req.add_header('Content-Type', 'application/json')
    req.add_header('Authorization', f'Bearer {LLM_API_KEY}')

    max_retries = 3
    for attempt in range(max_retries):
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                result = json.loads(resp.read().decode('utf-8'))
                return result['choices'][0]['message']['content']
        except Exception as e:
            print(f"  API 调用失败 (尝试 {attempt + 1}/{max_retries}): {e}")
            if attempt < max_retries - 1:
                wait = (attempt + 1) * 5
                print(f"  等待 {wait} 秒后重试...")
                time.sleep(wait)
            else:
                raise


def extract_json(text):
    """从 LLM 回复中提取第一个 JSON 块"""
    # 尝试直接解析
    text = text.strip()
    if text.startswith('{') and text.endswith('}'):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

    # 尝试查找 ```json ... ``` 代码块
    json_match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', text, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group(1).strip())
        except json.JSONDecodeError:
            pass

    # 尝试查找最外层的 { ... }
    brace_match = re.search(r'\{[\s\S]*\}', text)
    if brace_match:
        try:
            return json.loads(brace_match.group())
        except json.JSONDecodeError:
            pass

    raise ValueError(f"无法从回复中提取 JSON:\n{text[:500]}...")


def load_prompt(step_num):
    """加载提示词文件"""
    prompt_file = PROMPTS_DIR / f"{step_num:02d}-*.md"
    import glob
    files = list(PROMPTS_DIR.glob(f"{step_num:02d}-*.md"))
    if not files:
        raise FileNotFoundError(f"未找到 Step {step_num} 的提示词文件")
    with open(files[0], 'r', encoding='utf-8') as f:
        return f.read()


def load_step_input(step_num):
    """加载上一步的输出作为当前步的输入上下文"""
    if step_num == 1:
        return ""
    
    inputs = []
    for s in range(1, step_num):
        output_file = OUTPUT_DIR / f"step-{s}.json"
        if output_file.exists():
            with open(output_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            inputs.append(f"## Step {s} 输出 ({STEP_NAMES[s]})\n```json\n{json.dumps(data, ensure_ascii=False, indent=2)}\n```")
    
    return "\n\n".join(inputs)


def save_step_output(step_num, data):
    """保存当前步的输出"""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_file = OUTPUT_DIR / f"step-{step_num}.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"  ✓ Step {step_num} 输出已保存: {output_file}")


def save_final_output(step_num, data):
    """保存最终产物到目标路径"""
    if step_num in FINAL_OUTPUTS:
        target = FINAL_OUTPUTS[step_num]
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"  ✓ 最终产物已保存: {target}")


def save_checkpoint(step_num):
    """保存检查点"""
    def digest(value: str) -> str:
        return hashlib.sha256(value.encode('utf-8')).hexdigest()

    step_output = OUTPUT_DIR / f"step-{step_num}.json"
    prompt = load_prompt(step_num)
    prior_inputs = load_step_input(step_num)
    checkpoint = {
        "schema_version": "director-checkpoint-v2",
        "last_completed_step": step_num,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "project_id": os.environ.get("NOVEL_PROJECT_ID", "legacy-current"),
        "project_root": str(BASE_DIR.resolve()),
        "model": LLM_MODEL,
        "prompt_sha256": digest(prompt),
        "input_sha256": digest(prior_inputs),
        "output_sha256": digest(step_output.read_text(encoding='utf-8') if step_output.exists() else ""),
        "source_files": [str(path.resolve()) for path in sorted(PROMPTS_DIR.glob(f"{step_num:02d}-*.md"))],
    }
    with open(CHECKPOINT_FILE, 'w', encoding='utf-8') as f:
        json.dump(checkpoint, f, ensure_ascii=False, indent=2)


def load_checkpoint():
    """加载检查点，返回已完成的步数"""
    if CHECKPOINT_FILE.exists():
        with open(CHECKPOINT_FILE, 'r', encoding='utf-8') as f:
            return json.load(f).get("last_completed_step", 0)
    return 0


def load_checkpoint_record():
    if not CHECKPOINT_FILE.exists():
        return {}
    try:
        with open(CHECKPOINT_FILE, 'r', encoding='utf-8') as f:
            value = json.load(f)
        return value if isinstance(value, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def checkpoint_matches_current(record):
    """Reject silent resume when project, prompt or prior input changed."""
    if not record:
        return False, "检查点不存在或无法解析"
    step_num = int(record.get("last_completed_step", 0) or 0)
    if step_num < 1 or step_num >= 5:
        return True, "无须校验或已完成全部步骤"

    def digest(value: str) -> str:
        return hashlib.sha256(value.encode('utf-8')).hexdigest()

    expected_project = os.environ.get("NOVEL_PROJECT_ID", "legacy-current")
    if record.get("project_id") != expected_project:
        return False, "project_id 与当前上下文不一致"
    if record.get("project_root") != str(BASE_DIR.resolve()):
        return False, "project_root 与当前上下文不一致"
    try:
        prompt = load_prompt(step_num)
        prior_inputs = load_step_input(step_num)
    except (FileNotFoundError, OSError) as exc:
        return False, f"检查点输入不可用：{exc}"
    if record.get("prompt_sha256") != digest(prompt):
        return False, "提示词已变化"
    if record.get("input_sha256") != digest(prior_inputs):
        return False, "上游输出已变化"
    output_path = OUTPUT_DIR / f"step-{step_num}.json"
    output_hash = digest(output_path.read_text(encoding='utf-8') if output_path.exists() else "")
    if record.get("output_sha256") != output_hash:
        return False, "检查点产物已变化或缺失"
    return True, "检查点与当前输入一致"


def run_step(step_num, dry_run=False, prompt_only=False):
    """执行单步"""
    print(f"\n{'='*60}")
    print(f"Step {step_num}: {STEP_NAMES[step_num]}")
    print(f"{'='*60}")

    # 构建消息
    system_prompt = load_prompt(step_num)
    previous_output = load_step_input(step_num)

    user_prompt = previous_output if previous_output else "请根据提示词生成完整的 JSON 输出。确保输出包含所有必填字段，使用正确的 JSON 格式。"
    
    messages = [
        {"role": "system", "content": f"你是小说创作 AI Director。严格遵循以下提示词生成 JSON 输出。\n\n{system_prompt}"},
        {"role": "user", "content": user_prompt},
    ]

    if dry_run:
        print(f"\n[DRY RUN] 将发送以下消息:")
        print(f"  System: {len(messages[0]['content'])} chars")
        if len(messages) > 1:
            print(f"  User with context: {len(messages[1]['content'])} chars")
        print(f"\n  将保存到: {OUTPUT_DIR / f'step-{step_num}.json'}")
        return None

    if prompt_only:
        prompt_file = OUTPUT_DIR / f"step-{step_num}-prompt.txt"
        full_prompt = f"=== System ===\n{messages[0]['content']}\n\n=== User ===\n{messages[-1]['content'] if len(messages) > 1 else '(无额外输入)'}"
        with open(prompt_file, 'w', encoding='utf-8') as f:
            f.write(full_prompt)
        print(f"  ✓ 提示词已保存: {prompt_file}")
        return None

    # 根据步骤调整 max_tokens
    step_max_tokens = {1: 16000, 2: 16000, 3: 64000, 4: 16000, 5: 16000}
    max_tokens = step_max_tokens.get(step_num, 32000)

    # 调用 API
    print(f"  调用 LLM API (max_tokens={max_tokens})...")
    try:
        response = call_llm(messages, max_tokens=max_tokens)
        print(f"  收到回复: {len(response)} chars")
    except Exception as e:
        print(f"  ✗ API 调用失败: {e}")
        raise

    # 提取 JSON
    print(f"  提取 JSON...")
    data = extract_json(response)
    print(f"  ✓ JSON 解析成功: {len(json.dumps(data, ensure_ascii=False))} chars")

    # 保存
    save_step_output(step_num, data)
    save_final_output(step_num, data)
    save_checkpoint(step_num)

    # 预览摘要
    print(f"\n  ── 摘要 ──")
    if step_num == 1:
        print(f"  项目: {data.get('_meta', {}).get('project', 'N/A')}")
        print(f"  卖点: {data.get('framing', {}).get('unique_selling_point', 'N/A')}")
        print(f"  力量体系: {len(data.get('power_system', {}).get('levels', []))} 个境界")
        print(f"  地图层级: {len(data.get('map_tiers', []))} 层")
    elif step_num == 2:
        print(f"  主角: {data.get('protagonist', {}).get('name', 'N/A')}")
        allies = data.get('main_characters', {}).get('allies', [])
        enemies = data.get('main_characters', {}).get('antagonists', [])
        print(f"  盟友: {len(allies)} 个, 反派: {len(enemies)} 个")
        total = sum(len(v) for v in data.get('main_characters', {}).values())
        print(f"  主要角色总计: {total} 个")
    elif step_num == 3:
        arcs = data.get('arcs', [])
        stages_total = sum(len(a.get('stages', [])) for a in arcs)
        chapters_total = sum(
            sum(len(s.get('chapter_plans', [])) for s in a.get('stages', []))
            for a in arcs
        )
        print(f"  大篇: {len(arcs)} 篇, 大章: {stages_total} 章, 小章: {chapters_total} 章")
    elif step_num == 4:
        threads = data.get('threads', [])
        main_threads = [t for t in threads if t.get('type') == 'main']
        print(f"  主线: {len(main_threads)} 条, 总线索: {len(threads)} 条")
        foreshadows = data.get('foreshadowing_checks', [])
        print(f"  伏笔检查点: {len(foreshadows)} 个")
    elif step_num == 5:
        chars = list(data.get('characters', {}).keys())
        print(f"  角色: {len(chars)} 个 ({', '.join(chars[:5])}...)")
        print(f"  世界观状态: {len(data.get('world_state', {}).get('significant_events', []))} 个事件")
        print(f"  待回收伏笔: {len(data.get('foreshadowing_pending', []))} 个")

    return data


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Director Agent — AI 统筹规划管线")
    parser.add_argument("--step", type=int, default=1, help="从第几步开始 (1-5)")
    parser.add_argument("--dry-run", action="store_true", help="预览但不调用API")
    parser.add_argument("--prompt-only", action="store_true", help="只生成提示词不调用API")
    args = parser.parse_args()

    start_step = args.step
    dry_run = args.dry_run
    prompt_only = args.prompt_only

    # 创建目录
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (BASE_DIR / "build" / "pages" / "chapter-plans").mkdir(parents=True, exist_ok=True)

    # 从检查点续跑
    if start_step == 1:
        checkpoint = load_checkpoint_record()
        last = int(checkpoint.get("last_completed_step", 0) or 0)
        if last > 0 and not dry_run:
            matches, reason = checkpoint_matches_current(checkpoint)
            if not matches:
                print(f"检查点未通过 provenance 校验：{reason}；将从 Step 1 开始。")
            else:
                print(f"发现有效检查点：已完成 Step {last}")
                proceed = input(f"是否从 Step {last + 1} 继续? (y/n): ").strip().lower()
                if proceed == 'y':
                    start_step = last + 1

    print(f"\n{'#'*60}")
    print(f"# Director Agent — AI 统筹规划管线")
    print(f"# 模式: {'DRY RUN' if dry_run else 'PROMPT ONLY' if prompt_only else 'EXECUTION'}")
    print(f"# 起始步: Step {start_step}")
    print(f"{'#'*60}\n")

    for step in range(start_step, 6):
        run_step(step, dry_run=dry_run, prompt_only=prompt_only)
        if not dry_run and not prompt_only and step < 5:
            print(f"\n  → Step {step} 完成，准备进入 Step {step + 1}...\n")

    if dry_run:
        print(f"\n{'~'*40}")
        print(f"Dry Run 完成，共预览 {6 - start_step} 步")
        print(f"执行 `python director.py` 开始实际生成")
    elif prompt_only:
        print(f"\n{'~'*40}")
        print("提示词已生成，使用实际 LLM 客户端发送提示词文件即可")
    else:
        print(f"\n{'='*60}")
        print(f"✓ 全部步骤完成！")
        print(f"{'='*60}")
        print(f"\n最终产物清单:")
        for step in range(1, 6):
            target = FINAL_OUTPUTS[step]
            exists = "✓" if target.exists() else "✗"
            name = STEP_NAMES[step]
            print(f"  {exists} {target.relative_to(BASE_DIR)}  ← {name}")
        print(f"\n下一步：")
        print(f"  1. 用 `python director.py --step N` 从中断处续跑")
        print(f"  2. 在 `build/director/output/` 查看中间产物")
        print(f"  3. 开始写第1章：`build/content/chapters/ch001.nwd`")


if __name__ == "__main__":
    main()
