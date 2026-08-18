"""共享的旧版章节长度策略。

正文生成、人工扩写和质量门禁必须使用同一套中文字符口径，避免
“生成说完成、检查却用另一种字数”造成短章漏网。
"""

import re

MIN_CHINESE_CHARS = 2000
DEFAULT_TARGET_CHINESE_CHARS = 2500
MAX_CHINESE_CHARS = 3000
MAX_RECOVERY_ROUNDS = 3


def count_cn_chars(text):
    return len(re.findall(r'[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]', text or ''))


def extract_body(nwd_content):
    match = re.search(r'(?ms)^\[Body\]\s*(.*)$', nwd_content or '')
    return match.group(1).strip() if match else ''


def replace_body(nwd_content, body):
    match = re.search(r'(?ms)^(\[Body\]\s*).*$', nwd_content or '')
    if not match:
        return nwd_content
    return f'{nwd_content[:match.start(1)]}{match.group(1)}{body.strip()}\n'


def target_from_plan(plan):
    raw = (plan or {}).get('word_target')
    if isinstance(raw, (int, float)):
        return max(int(raw), MIN_CHINESE_CHARS)
    if isinstance(raw, str):
        numbers = [int(value) for value in re.findall(r'\d+', raw)]
        if numbers:
            return max(sum(numbers) // len(numbers), MIN_CHINESE_CHARS)
    return DEFAULT_TARGET_CHINESE_CHARS
