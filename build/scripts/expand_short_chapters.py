#!/usr/bin/env python3
"""补齐不足 2000 个中文字符的章节。

只允许基于当前正文尾部进行 AI 续写，不再拼接固定模板段落；
如果没有可用模型，脚本保留未完成状态并返回失败，避免“凑够字数”污染正文。
"""

import os
import re

from chapter_length_policy import (
    MAX_RECOVERY_ROUNDS,
    MIN_CHINESE_CHARS,
    count_cn_chars,
    extract_body,
    replace_body,
    target_from_plan,
)
from writing_workbench import LLM_API_KEY, call_llm


CHAPTERS_DIR = r"D:\AI novel\build\content\chapters"


def expand_chapter(filepath, target=2500):
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    body = extract_body(content)
    wc = count_cn_chars(body)
    if wc >= MIN_CHINESE_CHARS:
        return wc, True
    if not LLM_API_KEY:
        return wc, False

    for round_no in range(1, MAX_RECOVERY_ROUNDS + 1):
        missing = max(MIN_CHINESE_CHARS - wc, target - wc)
        prompt = f"""这是一章网络小说的未完成正文，目前有 {wc} 个中文字符。
最低要求是 {MIN_CHINESE_CHARS} 个，至少补足 {missing} 个有效中文字符。
请从结尾继续写：推进当前冲突，加入具体动作/对话/选择/结果，并形成新的章末压力。
禁止复述、总结、空泛环境描写、固定模板和与当前剧情无关的填充；只输出续写正文。

正文结尾：
{body[-1600:]}
"""
        response = call_llm([
            {"role": "system", "content": "你是章节修复编辑，只续写有效剧情，不重启章节。"},
            {"role": "user", "content": prompt},
        ], max_tokens=8000, temperature=0.75)
        if response.startswith('[ERROR') or response.startswith('[HTTP'):
            break
        addition = extract_body(response) if '[Body]' in response else response.strip()
        addition = re.sub(r'^\[Title\].*?(?=\n\[Body\]|$)', '', addition, flags=re.S).strip()
        added = count_cn_chars(addition)
        if not addition or added == 0:
            break
        body = f"{body.rstrip()}\n\n{addition}".strip()
        wc = count_cn_chars(body)
        if wc >= MIN_CHINESE_CHARS:
            break

    if wc != count_cn_chars(extract_body(content)):
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(replace_body(content, body))
    return wc, wc >= MIN_CHINESE_CHARS


def main():
    files = sorted([f for f in os.listdir(CHAPTERS_DIR) if f.endswith('.nwd')])
    expanded = 0
    passed = 0
    still_failed = 0

    for filename in files:
        filepath = os.path.join(CHAPTERS_DIR, filename)
        wc, ok = expand_chapter(filepath)
        expanded += 1
        if ok:
            passed += 1
        else:
            still_failed += 1
            if wc > 0:
                print(f"  ⚠ {filename}: {wc} 个中文字符（仍不足）")

    print(f"\n{'=' * 60}")
    print("章节长度恢复完成")
    print(f"  检查: {expanded} 章")
    print(f"  达标: {passed} 章")
    print(f"  未完成: {still_failed} 章")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
