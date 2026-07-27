"""
consistency_service.py - 一致性检查框架骨架

基于 Arboris-Novel 的 consistency_service.py 设计，提供四维度检查：
1. 设定一致性 - 世界观规则、魔法体系、地理时间等
2. 角色状态一致性 - 位置、能力、知识、性格
3. 剧情逻辑一致性 - 因果关系、时间线发展
4. 伏笔一致性 - 已埋伏笔的引用和回收

冲突等级：
- CRITICAL (严重): 自动触发重写
- MAJOR (主要): 生成修订版本供选择
- MINOR (轻微): 仅标注提示

本文件为骨架，实际实现将在后续P1阶段完成。
"""

from enum import Enum
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from datetime import datetime


class ViolationSeverity(str, Enum):
    CRITICAL = "critical"
    MAJOR = "major"
    MINOR = "minor"


@dataclass
class ConsistencyViolation:
    """一致性冲突描述"""
    severity: ViolationSeverity
    category: str  # setting/character/plot/foreshadowing
    description: str
    location: Optional[str] = None
    suggested_fix: Optional[str] = None
    confidence: float = 0.8


@dataclass
class ConsistencyCheckResult:
    """检查结果容器"""
    is_consistent: bool
    violations: List[ConsistencyViolation] = field(default_factory=list)
    summary: str = ""
    check_time_ms: int = 0


class ConsistencyService:
    """一致性检查服务引擎
    
    使用时需注入以下依赖：
    - constitution: NovelConstitution 实例（小说宪法）
    - project_memory: ProjectMemory 实例（跨章记忆）
    - current_char_states: dict[character_id, CharacterState]（当前角色状态）
    - global_summary: str（全局摘要）
    - chapter_text: str（待检查的章节文本）
    """
    
    def __init__(self, constitution: dict = None, memory: dict = None):
        self.constitution = constitution or {}
        self.memory = memory or {}
    
    def check(self, constitution: dict, memory: dict, 
              char_states: dict, chapter_text: str,
              global_summary: str = "") -> ConsistencyCheckResult:
        """执行完整一致性检查"""
        violations = []
        
        # 1. 设定一致性检查
        violations.extend(self._check_setting_constitution(constitution, chapter_text))
        
        # 2. 角色状态一致性检查  
        violations.extend(self._check_character_consistency(char_states, chapter_text))
        
        # 3. 剧情逻辑一致性检查
        violations.extend(self._check_plot_logic(memory, chapter_text, global_summary))
        
        # 4. 伏笔一致性检查
        violations.extend(self._check_foreshadowing(memory, chapter_text))
        
        # 汇总
        is_consistent = len([v for v in violations if v.severity in (ViolationSeverity.CRITICAL, VibrationSeverity.MAJOR)]) == 0
        summary = f"检查完成：发现 {len(violations)} 个问题 ({sum(1 for v in violations if v.severity==ViolationSeverity.CRITICAL)} critical, {sum(1 for v in violations if v.severity==ViolationSeverity.MAJOR)} major)"
        
        return ConsistencyCheckResult(
            is_consistent=is_consistent,
            violations=violations,
            summary=summary
        )
    
    def _check_setting_constitution(self, constitution: dict, text: str) -> List[ConsistencyViolation]:
        """检查设定一致性 - stub待实现"""
        return []
    
    def _check_character_consistency(self, char_states: dict, text: str) -> List[ConsistencyViolation]:
        """检查角色状态一致性 - stub待实现"""
        return []
    
    def _check_plot_logic(self, memory: dict, text: str, summary: str) -> List[ConsistencyViolation]:
        """检查剧情逻辑一致性 - stub待实现"""
        return []
    
    def _check_foreshadowing(self, memory: dict, text: str) -> List[ConsistencyViolation]:
        """检查伏笔一致性 - stub待实现"""
        return []
