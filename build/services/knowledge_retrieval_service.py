"""
knowledge_retrieval_service.py - RAG上下文检索服务
"""

from typing import List, Dict, Optional, Any
from dataclasses import dataclass, field
from enum import Enum


class ContextFilterType(str, Enum):
    CONFLICT_CHECK = "conflict_check"
    VALUE_SCORING = "value_scoring"
    STRUCTURE整理 = "structure整理"
    POV_CUT = "pov_cut"


@dataclass
class RetrievedChunk:
    content: str
    chapter_number: int
    chunk_type: str
    relevance_score: float
    source_character: Optional[str] = None
    is_visible_to_pov: bool = True


@dataclass
class FilteredContext:
    plot_fuel: List[RetrievedChunk] = field(default_factory=list)
    character_info: List[RetrievedChunk] = field(default_factory=list)
    world_fragments: List[RetrievedChunk] = field(default_factory=list)
    narrative_techniques: List[RetrievedChunk] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    
    def to_prompt_context(self) -> str:
        parts = []
        if self.plot_fuel:
            parts.append("【情节燃料】")
            for chunk in self.plot_fuel[:5]:
                parts.append(f"- {chunk.content[:100]}... (章节{chunk.chapter_number}, 相关性{chunk.relevance_score:.2f})")
        if self.character_info:
            parts.append("【人物维度】")
            for chunk in self.character_info[:3]:
                parts.append(f"- {chunk.content[:100]}")
        if self.world_fragments:
            parts.append("【世界碎片】")
            for chunk in self.world_fragments[:3]:
                parts.append(f"- {chunk.content[:100]}")
        if self.warnings:
            parts.append("⚠️ 冲突警告:")
            for w in self.warnings:
                parts.append(f"  - {w}")
        return "\n\n".join(parts) if parts else "暂无可用上下文信息"


class KnowledgeRetrievalService:
    def __init__(self, project_memory: dict, canon_data: dict, vector_index=None, embedding_service=None):
        self.project_memory = project_memory
        self.canon_data = canon_data
        self.vector_index = vector_index
        self.embedding_service = embedding_service
    
    def generate_search_keywords(self, chapter_blueprint: Dict) -> List[str]:
        keywords = []
        suspense = chapter_blueprint.get('suspense_density')
        if suspense:
            keywords.extend([f"suspense_{suspense}", "悬念"])
        foreshadow_ops = chapter_blueprint.get('foreshadowing_ops', '')
        if foreshadow_ops:
            for op in foreshadow_ops.split(','):
                keywords.extend([f"foreshadow_{op.strip()}", "伏笔", f"{op.strip()}"])
        twist_level = chapter_blueprint.get('cognitive_twist_level')
        if twist_level:
            keywords.append(f"twist_level_{twist_level}")
        func = chapter_blueprint.get('chapter_function')
        if func:
            keywords.append(f"func_{func}")
        emotional_arc = chapter_blueprint.get('emotional_arc')
        if emotional_arc:
            keywords.append(emotional_arc)
        pov = chapter_blueprint.get('mission_constraints', {}).get('pov_character')
        if pov:
            keywords.extend([pov, f"{pov}_perspective"])
        return keywords[:10]
    
    def retrieve_context(self, keywords: List[str], top_k: int = 5) -> List[RetrievedChunk]:
        # placeholder implementation
        retrieved = []
        if self.project_memory.get('plot_arcs'):
            for i, (k, v) in enumerate(self.project_memory['plot_arcs'].items())[:top_k]:
                retrieved.append(RetrievedChunk(
                    content=f"剧情线: {str(v)[:200]}",
                    chapter_number=-1, chunk_type="plot",
                    relevance_score=0.8 + (i % 3) * 0.1, is_visible_to_pov=True
                ))
        return retrieved[:top_k]
    
    def filter_context(self, chunks: List[RetrievedChunk], pov_character: str, 
                       global_summary: str) -> FilteredContext:
        filtered = FilteredContext()
        for chunk in chunks:
            if self._check_pov_visibility(chunk, pov_character):
                relevance = chunk.relevance_score
                if chunk.chunk_type == "plot" and relevance > 0.6:
                    filtered.plot_fuel.append(chunk)
                elif chunk.chunk_type == "character" and relevance > 0.7:
                    filtered.character_info.append(chunk)
                elif chunk.chunk_type == "world" and relevance > 0.6:
                    filtered.world_fragments.append(chunk)
                elif chunk.chunk_type == "narrative" and relevance > 0.5:
                    filtered.narrative_techniques.append(chunk)
        return filtered
    
    def _check_pov_visibility(self, chunk: RetrievedChunk, pov: str) -> bool:
        if chunk.source_character and chunk.source_character != pov:
            return False
        return True
    
    def get_filtered_context_for_chapter(self, chapter_blueprint: Dict, 
                                          pov_character: str,
                                          global_summary: str,
                                          max_chunks: int = 10) -> FilteredContext:
        keywords = self.generate_search_keywords(chapter_blueprint)
        raw_chunks = self.retrieve_context(keywords, top_k=max_chunks * 2)
        filtered = self.filter_context(raw_chunks, pov_character, global_summary)
        filtered.plot_fuel = filtered.plot_fuel[:max_chunks//4]
        filtered.character_info = filtered.character_info[:max_chunks//4]
        filtered.world_fragments = filtered.world_fragments[:max_chunks//4]
        filtered.narrative_techniques = filtered.narrative_techniques[:max_chunks//4]
        return filtered
