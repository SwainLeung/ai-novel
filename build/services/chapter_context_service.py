"""
chapter_context_service.py - 章节上下文协调器

整合 RAG 检索和前文摘要，组装成章节写作所需的完整上下文包。
"""

from typing import Dict, Optional
from .knowledge_retrieval_service import KnowledgeRetrievalService, FilteredContext
from .character_service import CharacterService


class ChapterContextService:
    """章节上下文协调器
    
    负责组装章节生成所需的全部上下文信息，包括：
    1. 前情摘要（global summary）
    2. RAG检索结果（filtered context）
    3. 角色当前状态
    4. 上一章结尾衔接点
    """
    
    def __init__(self, knowledge_svc: KnowledgeRetrievalService,
                 char_svc: CharacterService, project_memory: dict):
        self.knowledge_svc = knowledge_svc
        self.char_svc = char_svc
        self.project_memory = project_memory
    
    def build_context_package(self, chapter_num: int, chapter_blueprint: Dict,
                              pov_character: str, previous_chapter_text: str = "") -> Dict[str, Any]:
        """
        构建完整的章节写作上下文包
        
        返回格式可直接作为 LLM 写作的 prompt 上下文
        """
        # 1. 获取全局摘要
        global_summary = self.project_memory.get('global_summary', "")
        
        # 2. RAG检索上下文
        filtered_context = self.knowledge_svc.get_filtered_context_for_chapter(
            chapter_blueprint=chapter_blueprint,
            pov_character=pov_character,
            global_summary=global_summary
        )
        
        # 3. 角色当前状态
        character_states = {}
        for char_id in self.char_svc.get_active_characters(chapter_num):
            summary = self.char_svc.get_character_summary(char_id, chapter_num)
            if summary:
                character_states[char_id] = summary
        
        # 4. 上一章结尾（衔接点）
        last_chapter_end = previous_chapter_text[-500:] if len(previous_chapter_text) > 500 else previous_chapter_text
        
        # 5. 构建最终上下文包
        context_package = {
            "meta": {
                "current_chapter": chapter_num,
                "pov_character": pov_character,
                "generated_at": None,  # 运行时填充
                "context_length": sum(len(c) for c in [
                    global_summary, 
                    filtered_context.to_prompt_context(),
                    character_states
                ])
            },
            "sections": {
                "global_summary": global_summary[:500] if global_summary else "",
                "filtered_context": filtered_context.to_prompt_context(),
                "character_states": character_states,
                "last_chapter_end": last_chapter_end,
                "chapter_blueprint": chapter_blueprint
            }
        }
        
        return context_package
