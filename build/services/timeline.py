"""
timeline.py - 故事时间线与因果链管理系统
"""

from datetime import datetime
from typing import Optional, List, Dict, Set, Any
from dataclasses import dataclass, field
from enum import Enum


class EventType(str, Enum):
    MAJOR = "major"
    MINOR = "minor"
    BACKGROUND = "background"


class CausationType(str, Enum):
    EVENT = "event"
    ACTION = "action"
    DECISION = "decision"
    EXTERNAL = "external"


class ChainStatus(str, Enum):
    PENDING = "pending"
    RESOLVED = "resolved"
    ABANDONED = "abandoned"


@dataclass
class TimelineEvent:
    event_id: str
    chapter_number: int
    story_time: str
    story_date: Optional[str] = None
    time_elapsed: Optional[str] = None
    event_type: EventType = EventType.MINOR
    event_title: str = ""
    event_description: str = ""
    involved_characters: List[str] = field(default_factory=list)
    location: Optional[str] = None
    caused_by_event_id: Optional[str] = None
    leads_to_event_ids: List[str] = field(default_factory=list)
    importance: int = 5
    is_turning_point: bool = False
    created_at: datetime = field(default=datetime.utcnow, immutable=True)
    extra: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id, "chapter_number": self.chapter_number,
            "story_time": self.story_time, "story_date": self.story_date,
            "time_elapsed": self.time_elapsed,
            "event_type": self.event_type.value, "event_title": self.event_title,
            "event_description": self.event_description,
            "involved_characters": self.involved_characters, "location": self.location,
            "caused_by_event_id": self.caused_by_event_id,
            "leads_to_event_ids": self.leads_to_event_ids,
            "importance": self.importance, "is_turning_point": self.is_turning_point,
            "created_at": self.created_at.isoformat(), "extra": self.extra
        }


@dataclass
class CausalChain:
    chain_id: str
    cause_type: CausationType = CausationType.ACTION
    cause_description: str = ""
    cause_chapter: int = 0
    effect_type: EventType = EventType.EVENT
    effect_description: str = ""
    effect_chapter: Optional[int] = None
    involved_characters: List[str] = field(default_factory=list)
    cause_event_id: Optional[str] = None
    effect_event_id: Optional[str] = None
    status: ChainStatus = ChainStatus.PENDING
    resolution_description: Optional[str] = None
    importance: int = 5
    created_at: datetime = field(default=datetime.utcnow, immutable=True)
    extra: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "chain_id": self.chain_id, "cause_type": self.cause_type.value,
            "cause_description": self.cause_description, "cause_chapter": self.cause_chapter,
            "effect_type": self.effect_type.value, "effect_description": self.effect_description,
            "effect_chapter": self.effect_chapter, "involved_characters": self.involved_characters,
            "cause_event_id": self.cause_event_id, "effect_event_id": self.effect_event_id,
            "status": self.status.value, "resolution_description": self.resolution_description,
            "importance": self.importance, "created_at": self.created_at.isoformat(),
            "extra": self.extra
        }
