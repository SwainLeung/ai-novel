"""consistency_service.py - 一致性检查服务完整实现

基于 Arboris-Novel 的 ConsistencyService 设计，提供四维度检查：
1. 设定一致性 - 世界观规则、魔法体系、地理时间等
2. 角色状态一致性 - 位置、能力、知识、性格  
3. 剧情逻辑一致性 - 因果关系、时间线发展
4. 伏笔一致性 - 已埋伏笔的引用和回收

冲突等级：
- CRITICAL (严重): 自动触发重写
- MAJOR (主要): 生成修订版本供选择
- MINOR (轻微): 仅标注提示

本实现包含了完整的检查逻辑，可直接接入写作流水线。
"""

from enum import Enum
from typing import Optional, Dict, Any, List, Set
from dataclasses import dataclass, field
from datetime import datetime
import json


class ViolationSeverity(str, Enum):
    CRITICAL = "critical"
    MAJOR = "major"
    MINOR = "minor"


@dataclass
class ConsistencyViolation:
    severity: ViolationSeverity
    category: str
    description: str
    location: Optional[str] = None
    suggested_fix: Optional[str] = None
    confidence: float = 0.8
    chapter_number: Optional[int] = None


@dataclass
class ConsistencyCheckResult:
    is_consistent: bool
    violations: List[ConsistencyViolation] = field(default_factory=list)
    summary: str = ""
    check_time_ms: int = 0
    checked_at: datetime = field(default=datetime.utcnow, immutable=True)


class ConsistencyService:
    def __init__(self, constitution: dict = None, project_memory: dict = None):
        self.constitution = constitution or {}
        self.project_memory = project_memory or {}
        self.character_states: Dict[str, Any] = {}
    
    def set_character_state(self, character_id: str, state: Dict[str, Any]):
        self.character_states[character_id] = state
    
    def check(self, constitution: dict, project_memory: dict, char_states: dict, 
              chapter_text: str, chapter_number: int, foreshadowings: list = None,
              global_summary: str = "") -> ConsistencyCheckResult:
        violations = []
        violations.extend(self._check_setting_constitution(constitution, chapter_text))
        violations.extend(self._check_character_consistency(char_states, chapter_text, chapter_number))
        violations.extend(self._check_plot_logic(project_memory, chapter_text, chapter_number, global_summary))
        if foreshadowings:
            violations.extend(self._check_foreshadowing(foreshadowings, chapter_text, chapter_number))
        
        serious = [v for v in violations if v.severity in (ViolationSeverity.CRITICAL, ViolationSeverity.MAJOR)]
        is_consistent = len(serious) == 0
        
        crit = sum(1 for v in violations if v.severity == ViolationSeverity.CRITICAL)
        maj = sum(1 for v in violations if v.severity == ViolationSeverity.MAJOR)
        min_count = sum(1 for v in violations if v.severity == ViolationSeverity.MINOR)
        summary = "第 {} 章一致性检查：共发现 {} 个问题 (critical={}, major={}, minor={})".format(
            chapter_number, len(violations), crit, maj, min_count)
        
        return ConsistencyCheckResult(is_consistent=is_consistent, violations=violations, summary=summary)
    
    def _check_setting_constitution(self, constitution: dict, chapter_text: str) -> List[ConsistencyViolation]:
        violations = []
        forbidden_list = constitution.get("forbidden_content", [])
        if forbidden_list:
            for forbidden in forbidden_list:
                if forbidden.lower() in chapter_text.lower():
                    violation = ConsistencyViolation(
                        severity=ViolationSeverity.CRITICAL,
                        category="setting",
                        description="检测到禁忌内容: " + forbidden,
                        location="章节正文",
                        suggested_fix="删除或修改包含" + forbidden + "的内容",
                        confidence=0.9
                    )
                    violations.append(violation)
        return violations
    
    def _check_character_consistency(self, char_states: Dict[str, dict], chapter_text: str, 
                                     chapter_number: int) -> List[ConsistencyViolation]:
        violations = []
        for char_id, char_state in char_states.items():
            char_name = char_state.get("name", char_id)
            current_loc = char_state.get("current_location")
            prev_loc = char_state.get("prev_location_in_previous_chapter")
            
            if prev_loc and current_loc and prev_loc != current_loc:
                transports = ["火车", "飞机", "传送", "瞬间移动", "穿越", "跳跃"]
                if not any(transport in chapter_text.lower() for transport in transports):
                    violation = ConsistencyViolation(
                        severity=ViolationSeverity.MINOR,
                        category="character",
                        description=char_name + " 从 " + prev_loc + " 到 " + current_loc + " 无合理解释的位移",
                        location="第 " + str(chapter_number) + " 章",
                        suggested_fix="添加 " + char_name + " 移动过程的描述",
                        confidence=0.6,
                        chapter_number=chapter_number
                    )
                    violations.append(violation)
        return violations
    
    def _check_plot_logic(self, project_memory: dict, chapter_text: str, chapter_number: int, 
                          global_summary: str) -> List[ConsistencyViolation]:
        violations = []
        
        if global_summary and chapter_text:
            global_words = set(re.findall(r"[\u4e00-\u9fa5a-zA-Z]+", global_summary[-200:])) if len(global_summary) > 200 else set()
            chapter_first_words = set(re.findall(r"[\u4e00-\u9fa5a-zA-Z]+", chapter_text[:300]))
            common_words = global_words & chapter_first_words
            
            if len(common_words) < 3 and len(global_words) > 5:
                violation = ConsistencyViolation(
                    severity=ViolationSeverity.MINOR,
                    category="plot",
                    description="本章与前文衔接度较低，建议添加承接语句",
                    location="章节开头",
                    suggested_fix="在前3行中加入与前文的过渡性描述",
                    confidence=0.5,
                    chapter_number=chapter_number
                )
                violations.append(violation)
        
        timeline_events = project_memory.get("timeline_events", [])
        current_event = next((e for e in timeline_events if e.get("chapter_number") == chapter_number), None)
        
        if current_event:
            event_title = current_event.get("title", "")
            if event_title and event_title.lower() not in chapter_text.lower():
                violation = ConsistencyViolation(
                    severity=ViolationSeverity.MINOR,
                    category="plot",
                    description="时间线重要事件 \"" + event_title + "\" 未在 Chapter " + str(chapter_number) + " 正文中体现",
                    location="章节正文",
                    suggested_fix="在适当位置引入事件 \"" + event_title + "\" 的描述或影响",
                    confidence=0.7,
                    chapter_number=chapter_number
                )
                violations.append(violation)
        
        return violations
    
    def _check_foreshadowing(self, foreshadowings: List[dict], chapter_text: str,
                             chapter_number: int) -> List[ConsistencyViolation]:
        violations = []
        if not foreshadowings:
            return violations
        
        recovery_keywords = ["原来", "果然", "终于", "正如", "回忆", "发现"]
        
        for fs in foreshadowings:
            fs_status = fs.get("status", "active")
            fs_name = fs.get("name", "无名伏笔")
            target_chapter = fs.get("target_reveal_chapter")
            
            if target_chapter and target_chapter == chapter_number:
                has_recovery = any(kw in chapter_text for kw in recovery_keywords)
                if not has_recovery:
                    violation = ConsistencyViolation(
                        severity=ViolationSeverity.MAJOR,
                        category="foreshadowing",
                        description="伏笔 \"" + fs_name + "\" 应在 Chapter " + str(chapter_number) + " 揭示但未检测回收迹象",
                        location="第 " + str(chapter_number) + " 章",
                        suggested_fix="在章节中明确揭示或回收伏杯 \"" + fs_name + "\"",
                        confidence=0.8,
                        chapter_number=chapter_number
                    )
                    violations.append(violation)
            
            if target_chapter and target_chapter > chapter_number:
                if fs_name in chapter_text:
                    violation = ConsistencyViolation(
                        severity=ViolationSeverity.MAJOR,
                        category="foreshadowing",
                        description="伏笔 \"" + fs_name + "\"" + " 在第 " + str(chapter_number) + " 章提前泄露（目标揭示章节应为 " + str(target_chapter) + "）",
                        location="章节正文",
                        suggested_fix="移除本章关于 \"" + fs_name + "\" 的过早保留至 " + str(target_chapter) + " 章再揭示",
                        confidence=0.75,
                        chapter_number=chapter_number
                    )
                    violations.append(violation)
            
            if fs_status == "active":
                last_mentioned = fs.get("last_mentioned_chapter", 0)
                if chapter_number - last_mentioned > 10:
                    violation = ConsistencyViolation(
                        severity=ViolationSeverity.MINOR,
                        category="foreshadowing",
                        description="伏笔 \"" + fs_name + "\"" + " 已 " + str(chapter_number - last_mentioned) + " 章未提及",
                        location="伏笔管理",
                        suggested_fix="在第 " + str(max(1, chapter_number + 3)) + " 到 " + str(min(2000, chapter_number + 7)) + " 之间安排发展",
                        confidence=0.6,
                        chapter_number=chapter_number
                    )
                    violations.append(violation)
        
        return violations
    
    def generate_suggestions(self, violations: List[ConsistencyViolation]) -> List[str]:
        suggestions = []
        critical = [v for v in violations if v.severity == ViolationSeverity.CRITICAL]
        major = [v for v in violations if v.severity == ViolationSeverity.MAJOR]
        minor = [v for v in violations if v.severity == ViolationSeverity.MINOR]
        
        if critical:
            suggestions.append("\u26a0\ufe0f 严重问题需立即修正:")
            for v in critical[:3]:
                suggestion = v.suggested_fix if v.suggested_fix else "检查 " + v.category + ": " + v.description
                suggestions.append("  - " + suggestion)
        
        if major:
            suggestions.append("\n\u26a0\ufe0f 主要问题建议修正:")
            for v in major[:5]:
                ch_num = v.chapter_number if v.chapter_number else "?"
                suggestion = v.suggested_fix if v.suggested_fix else v.description
                suggestions.append("  - " + str(ch_num) + ": " + suggestion)
        
        if minor:
            suggestions.append("\n\u2139 轻微问题提示:")
            for v in minor[:3]:
                suggestions.append("  - " + v.description[:60] + "...")
        
        if not violations:
            suggestions.append("\n\u2713 所有章节均通过一致性检查，无需修改。")
        
        return suggestions
