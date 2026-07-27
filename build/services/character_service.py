"""
character_service.py - 角色状态管理服务

提供 API 供写作流水线（NovelForge/director）查询和更新角色状态。
主要功能包括：
- 加载/保存角色状态到持久化存储（SQLite/JSON）
- 跨章角色一致性检查
- 角色登场提示
- 状态变更自动记录
"""

from typing import Dict, Optional, List
import json
import os

from .character_state import CharacterState, HealthStatus, RelationshipType


class CharacterService:
    """角色状态管理服务单例"""
    
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self.characters: Dict[str, CharacterState] = {}
        self.state_storage_dir = os.path.join(r"D:\AI novel", "build", "memory", "char_states")
        os.makedirs(self.state_storage_dir, exist_ok=True)
    
    def load_character(self, character_id: str, base_name: str, 
                       chapter_number: int = 0) -> CharacterState:
        """加载或初始化一个角色状态"""
        if character_id not in self.characters:
            cs = CharacterState(character_id, base_name)
            cs.first_appearance_chapter = chapter_number
            cs.chapters_appeared.append(chapter_number)
            self.characters[character_id] = cs
            return cs
        return self.characters[character_id]
    
    def save_state(self, character_id: str):
        """将单个角色的状态保存到文件"""
        if character_id in self.characters:
            cs = self.characters[character_id]
            filepath = os.path.join(self.state_storage_dir, f"{character_id}.json")
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(cs.to_dict(), f, ensure_ascii=False, indent=2)
    
    def save_all_states(self):
        """保存所有角色状态到磁盘"""
        for cid in self.characters:
            self.save_state(cid)
    
    def get_character_summary(self, character_id: str, chapter: int) -> Optional[str]:
        """获取角色的当前状态摘要，用于写作上下文"""
        if character_id in self.characters:
            return self.characters[character_id].get_character_summary(chapter)
        return None
    
    def check_character_presence(self, character_id: str, chapter: int) -> bool:
        """检查角色是否已在指定章节前登场"""
        if character_id in self.characters:
            return chapter in self.characters[character_id].chapters_appeared or                    self.characters[character_id].first_appearance_chapter <= chapter
        return False
    
    def get_active_characters(self, chapter: int) -> List[str]:
        """获取指定章节时所有活跃的角色列表"""
        return [cid for cid, cs in self.characters.items() 
                if cs.is_active and cs.last_appearance_chapter >= chapter - 50]
    
    def get_character_development_arc(self, character_id: str) -> List[Dict]:
        """获取角色的发展弧线（能力变化历史）"""
        if character_id in self.characters:
            return self.characters[character_id].power_changes
        return []
