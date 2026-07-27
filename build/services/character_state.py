"""
character_state.py - 角色状态实时追踪系统

基于 Arboris-Novel CharacterState 模型，为每个活跃角色维护运行时状态。
状态在每章生成/定稿后自动更新，为人物一致性检查和对话生成提供数据支持。
"""

from datetime import datetime
from typing import Optional, List, Dict, Any, Set
from dataclasses import dataclass, field
from enum import Enum


class HealthStatus(str, Enum):
    HEALTHY = "healthy"
    INJURED = "injured"
    CRITICAL = "critical"
    DEAD = "dead"


class RelationshipType(str, Enum):
    ALLIANCE = "alliance"
    ENEMY = "enemy"
    FRIEND = "friend"
    ROMANTIC = "romantic"
    MASTER_SLAVE = "master_slave"
    NEUTRAL = "neutral"


@dataclass
class CharacterInventoryItem:
    name: str
    quantity: int = 1
    quality: str = "normal"
    acquired_chapter: int = 0
    discarded_chapter: Optional[int] = None


@dataclass
class CharacterRelationship:
    target_id: str
    relationship_type: RelationshipType
    intimacy_score: int = 0
    last_interaction_chapter: int = 0
    description: str = ""


@dataclass
class CharacterGoal:
    goal_id: str
    title: str
    description: str
    priority: int = 1
    status: str = "active"
    progress: float = 0.0
    deadline_chapter: Optional[int] = None
    success_message: Optional[str] = None
    failure_message: Optional[str] = None


class CharacterState:
    """CharacterState 容器——记录角色在故事进行过程中的动态变化"""
    
    def __init__(self, character_id: str, base_name: str):
        self.character_id = character_id
        self.base_name = base_name
        self.current_location: Optional[str] = None
        self.chapters_appeared: List[int] = []
        self.is_active: bool = True
        self.health_status: HealthStatus = HealthStatus.HEALTHY
        self.injuries: List[str] = []
        self.power_level: Optional[str] = None
        self.power_changes: List[Dict] = []
        self.inventory: Dict[str, CharacterInventoryItem] = {}
        self.inventory_changes: List[Dict] = []
        self.known_secrets: Set[str] = set()
        self.new_knowledge_per_chapter: Dict[int, List[str]] = {}
        self.relationships: Dict[str, CharacterRelationship] = {}
        self.current_goals: Dict[str, CharacterGoal] = {}
        self.goal_progress: Dict[str, float] = {}
        self.first_appearance_chapter: Optional[int] = None
        self.last_appearance_chapter: Optional[int] = None
        self.created_at: datetime = datetime.utcnow()
        self.updated_at: datetime = datetime.utcnow()
    
    def update_location(self, location: str, chapter: int):
        self.current_location = location
        self.last_appearance_chapter = chapter
    
    def add_to_inventory(self, item: CharacterInventoryItem, chapter: int):
        self.inventory[item.name] = item
        self.inventory_changes.append({
            "chapter": chapter, "action": "add", "item": item.name,
            "quantity": item.quantity
        })
        self.updated_at = datetime.utcnow()
    
    def remove_from_inventory(self, item_name: str, chapter: int, quantity: int = 1):
        if item_name in self.inventory:
            self.inventory[item_name].quantity -= quantity
            if self.inventory[item_name].quantity <= 0:
                del self.inventory[item_name]
            self.inventory_changes.append({
                "chapter": chapter, "action": "remove", "item": item_name,
                "quantity": quantity
            })
        self.updated_at = datetime.utcnow()
    
    def add_relationship(self, target_id: str, rel_type: RelationshipType, 
                         intimacy: int = 0, chapter: int = 0, desc: str = ""):
        self.relationships[target_id] = CharacterRelationship(
            target_id=target_id, relationship_type=rel_type,
            intimacy=intimacy, last_interaction_chapter=chapter if chapter > 0 else (self.last_appearance_chapter or 0),
            description=desc
        )
        self.updated_at = datetime.utcnow()
    
    def set_goal(self, goal_id: str, title: str, description: str, 
                 priority: int = 1, deadline: Optional[int] = None):
        self.current_goals[goal_id] = CharacterGoal(
            goal_id=goal_id, title=title, description=description,
            priority=priority, deadline_chapter=deadline
        )
        self.goal_progress[goal_id] = 0.0
        self.updated_at = datetime.utcnow()
    
    def update_goal_progress(self, goal_id: str, progress: float, chapter: int):
        if goal_id in self.current_goals:
            self.current_goals[goal_id].progress = min(1.0, max(0.0, progress))
            self.current_goals[goal_id].status = "completed" if progress >= 1.0 else "active"
            self.goal_progress[goal_id] = progress
            self.updated_at = datetime.utcnow()
    
    def get_character_summary(self, chapter: int) -> str:
        parts = [f"{self.base_name} (ID: {self.character_id})"]
        if self.current_location:
            parts.append(f"位置: {self.current_location}")
        if self.power_level:
            parts.append(f"修为: {self.power_level}")
        if self.health_status != HealthStatus.HEALTHY:
            parts.append(f"状态: {self.health_status.value}")
        if self.inventory:
            parts.append(f"物品: {len(self.inventory)}件")
        main_rels = [r for r in self.relationships.values() if r.intimacy_score > 50]
        if main_rels:
            rel_names = ", ".join([r.target_id[:10] for r in main_rels])
            parts.append(f"关系: {rel_names}")
        return " | ".join(parts)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "character_id": self.character_id, "base_name": self.base_name,
            "current_location": self.current_location,
            "chapters_appeared": self.chapters_appeared, "is_active": self.is_active,
            "health_status": self.health_status.value if self.health_status else None,
            "injuries": self.injuries, "power_level": self.power_level,
            "power_changes": self.power_changes,
            "inventory": {k: v.__dict__ for k, v in self.inventory.items()},
            "inventory_changes": self.inventory_changes,
            "known_secrets": list(self.known_secrets),
            "relationships": {k: v.__dict__ for k, v in self.relationships.items()},
            "goals": {k: v.__dict__ for k, v in self.current_goals.items()},
            "first_appearance": self.first_appearance_chapter,
            "last_appearance": self.last_appearance_chapter,
            "updated_at": self.updated_at.isoformat()
        }
