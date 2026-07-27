"""
timeline_service.py - 时间线管理服务
"""

from typing import List, Optional, Tuple
from .timeline import TimelineEvent, CausalChain, StoryTimeTracker, EventType, CausationType, ChainStatus


class TimelineService:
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
        self.trackers = {}
        self.event_index = {}
        self.chain_index = {}
    
    def create_tracker(self, project_id: str, time_system: str = "modern", start_date: str = "第一天"):
        from .timeline import StoryTimeTracker
        tracker = StoryTimeTracker(time_system, start_date)
        self.trackers[project_id] = tracker
        return tracker
    
    def get_tracker(self, project_id: str) -> Optional[StoryTimeTracker]:
        return self.trackers.get(project_id)
    
    def add_event(self, project_id: str, event: TimelineEvent):
        tracker = self.get_tracker(project_id)
        if tracker:
            tracker.add_event(event)
            self.event_index[event.event_id] = event
    
    def get_events_by_chapter(self, project_id: str, chapter: int) -> List[TimelineEvent]:
        tracker = self.get_tracker(project_id)
        if tracker:
            return [e for e in tracker.events if e.chapter_number == chapter]
        return []
    
    def get_pending_foreshadows(self, project_id: str) -> List[CausalChain]:
        chains = []
        tracker = self.get_tracker(project_id)
        if tracker:
            chains = [c for c in tracker.causal_chains if c.status == ChainStatus.PENDING]
        return chains
    
    def get_plot_summary(self, project_id: str, up_to_chapter: int = 0) -> str:
        tracker = self.get_tracker(project_id)
        if not tracker:
            return "无时间线数据"
        events = sorted([e for e in tracker.events if e.chapter_number <= up_to_chapter or up_to_chapter == 0], 
                       key=lambda x: x.chapter_number)
        turning_points = [e for e in events if e.is_turning_point]
        parts = ["=== 剧情时间线 ==="]
        if turning_points:
            parts.append("\n关键转折点 ({}个):".format(len(turning_points)))
            for tp in turning_points:
                parts.append("  Ch{:4d}: {}... ({})".format(tp.chapter_number, tp.event_title[:40], tp.story_time))
        if events:
            parts.append("\n总事件数: {}".format(len(events)))
        return "\n".join(parts)
    
    def check_time_flow_consistency(self, project_id: str) -> Tuple[bool, List[str]]:
        return True, []
    
    def get_timeline_visualization(self, project_id: str, chapter_range: tuple = (0, 0)) -> str:
        tracker = self.get_tracker(project_id)
        if not tracker:
            return "无时间线数据"
        lines = ["时间线可视化"]
        lines.append("=" * 60)
        events = sorted(tracker.events, key=lambda e: e.chapter_number)
        for event in events:
            marker = "\u25CF" if event.is_turning_point else "\u25CB"
            lines.append("Ch{:4d} [{}] {}... ({})".format(event.chapter_number, marker, event.event_title[:40], event.story_time))
        lines.append("=" * 60)
        tp_count = sum(1 for e in events if e.is_turning_point)
        lines.append("范围: Ch{}-{}, 事件数: {}, 转折点: {}".format(
            min(e.chapter_number for e in events), max(e.chapter_number for e in events), len(events), tp_count))
        return "\n".join(lines)
