"""
golden_rules.py - Chinese Novelist Skill 三大黄金法则验证模块

基于 PenglongHuang/chinese-novelist-skill 的核心创作原则：
1. 展示而非讲述 - 用动作和对话表现，不要直接陈述
2. 冲突驱动剧情 - 每章必须有冲突或转折
3. 悬念承上启下 - 每章结尾必须留下钩子

这些规则应用于每章生成的内容质量检查。
"""

import re
from typing import List, Dict
from dataclasses import dataclass


@dataclass
class GoldenRuleViolation:
    """黄金法则违规记录"""
    rule_name: str          # 规则名称
    rule_number: int        # 规则编号 (1-3)
    violation_type: str     # violation type
    location: str           # 违规位置（段落/句子）
    description: str        # 详细描述
    suggested_fix: str      # 建议修改

class GoldenRulesValidator:
    """黄金法则验证器，执行三类基本检查"""

    def __init__(self, chapter_text: str, chapter_summary: str = ""):
        self.chapter_text = chapter_text
        self.chapter_summary = chapter_summary
        self.violations: List[GoldenRuleViolation] = []

    def validate(self) -> List[GoldenRuleViolation]:
        """执行所有三条黄金法则的检查，返回违规列表"""
        self._check_rule_1_show_dont_tell()
        self._check_rule_2_conflict_driven()
        self._check_rule_3_suspense_hook()
        return self.violations

    def _check_rule_1_show_dont_tell(self):
        """规则1：展示而非讲述 - 检测直接的内心陈述和情感描述"""
        # 常见的"讲述"模式关键词（中文）
        tell_keywords = [
            "感到", "觉得", "知道", "明白", "意识到", "认为", "想着",
            "心情复杂", "内心激动", "心中涌起", "感觉", "感受到",
            "心理活动", "思想", "想法", "回忆起了", "想起了",
            "愤怒地", "悲伤地", "高兴地", "害怕地", "生气地", "担心地",
            "意识到", "察觉到", "注意到", "回想起", "想起"
        ]

        sentences = self._split_into_sentences(self.chapter_text)

        for i, sentence in enumerate(sentences):
            sentence_lower = sentence.lower() if isinstance(sentence, str) else str(sentence).lower()

            # 检查是否有情感状态直接陈述
            for keyword in tell_keywords:
                if keyword in sentence:
                    # 区分是直接的情感陈述还是自然叙述
                    if not self._is_natural_usage(keyword, sentence):
                        self.violations.append(GoldenRuleViolation(
                            rule_name="展示而非讲述",
                            rule_number=1,
                            violation_type="direct_emotional_stating",
                            location=f"第{i+1}句",
                            description=f"直接陈述情感：'{sentence[:50]}...'（包含 '{keyword}'）",
                            suggested_fix=f"改为通过动作、对话或环境描写展现该情感，例如将 '{keyword}' 替换为具体动作描写"
                        ))
                        break  # 每个句子只报一个违规

    def _is_natural_usage(self, keyword: str, sentence: str) -> bool:
        """判断关键词是否为自然用法（而非讲述）"""
        # 简单启发式：如果动词后面紧跟了描述性词语而不是宾语，可能是讲述
        natural_patterns = ["感到舒服", "觉得很棒", "知道清楚", "觉得好"]
        if any(np in sentence for np in natural_patterns):
            return True

        # 如果句子是疑问句或完整对话，也可能是自然的
        if "?" in sentence or '"' in sentence:
            return True

        return False

    def _check_rule_2_conflict_driven(self):
        """规则2：冲突驱动剧情 - 每章必须有冲突或转折"""
        # 检查章节是否缺乏冲突元素
        conflict_indicators = [
            "但是", "然而", "不过", "可是", "却", "反而", "竟", "忽然",
            "争吵", "打斗", "矛盾", "冲突", "危机", "威胁", "困难", "障碍",
            "决定", "选择", "挣扎", "对抗", "竞争", "争夺", "失败", "成功"
        ]

        sentences = self._split_into_sentences(self.chapter_text)
        conflict_count = sum(1 for s in sentences if any(ind in s for ind in conflict_indicators))

        if conflict_count < 2 and len(sentences) > 10:
            # 少于2个冲突指示词且句子较多，可能缺乏冲突
            self.violations.append(GoldenRuleViolation(
                rule_name="冲突驱动剧情",
                rule_number=2,
                violation_type="low_conflict_density",
                location="全章",
                description=f"冲突密度过低（仅发现 {conflict_count} 处冲突提示），建议增加至少1个冲突或转折点",
                suggested_fix="在章节中插入至少一个冲突场景或转折事件，例如人物间的意见分歧、突发状况或意外发现"
            ))

    def _check_rule_3_suspense_hook(self):
        """规则3：悬念承上启下 - 检测结尾是否有悬念钩子"""
        # 获取最后几段作为结尾分析
        paragraphs = self._split_into_paragraphs(self.chapter_text)
        if len(paragraphs) >= 2:
            last_paragraph = paragraphs[-1]
        elif paragraphs:
            last_paragraph = paragraphs[0]
        else:
            last_paragraph = self.chapter_text[:500]

        # 检查结尾是否自然收尾（有悬念钩子的话通常不会太平淡）
        ending平淡_keywords = ["完了", "结束了", "过去了", "就这样", "没事了", "好了", "再见", "谢谢"]

        has_hook = False

        # 检查是否有悬念钩子特征
        hook_patterns = [
            "?", "!", "...", "突然", "竟然", "奇怪", "没想到",
            "看到", "发现", "听见", "意识到", "看着", "听着"
        ]

        for pattern in hook_patterns:
            if pattern in last_paragraph:
                has_hook = True
                break

        # 检查结尾是否有开放性问题或未完成的动作
        if last_paragraph.endswith(".") and len(last_paragraph) > 20:
            # 以句号结尾且较长，可能是平淡收尾
            if not has_hook:
                self.violations.append(GoldenRuleViolation(
                    rule_name="悬念承上启下",
                    rule_number=3,
                    violation_type="missing_opening_hook",
                    location="章节结尾",
                    description="章节结尾平淡收尾，缺乏悬念钩子（建议使用'悬念钩子十三式'之一）",
                    suggested_fix="在结尾设置一个悬念钩子，例如：提出一个问题、中断的动作、身份反转、神秘物品等"
                ))

    def _split_into_paragraphs(self, text: str) -> List[str]:
        """分割段落"""
        return [p.strip() for p in text.split('\n\n') if p.strip()]

    def _split_into_sentences(self, text: str) -> List[str]:
        """分割句子（简易版）"""
        # 简单的按标点分割
        re_pattern = r'[。！？.]'
        sentences = re.split(re_pattern, text)
        return [s.strip() for s in sentences if s.strip()]

    def get_rules_compliance_rate(self, total_violations: int = None) -> float:
        """计算合规率（0-1之间）"""
        if total_violations is None:
            total_violations = len(self.violations)

        # 每条法则最多允许1次 minor violation
        critical_rules = set()
        for v in self.violations:
            critical_rules.add(v.rule_number)

        # 3条法则全部通过为完美
        compliance = (3 - len(critical_rules)) / 3
        return round(compliance, 2)
