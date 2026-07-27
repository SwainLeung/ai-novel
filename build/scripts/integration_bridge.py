"""
integration_bridge.py - Arboris-Novel 特性与现有系统的桥接模块
负责将新吸收的 Arboris 特性整合到当前 D:\AI novel 工作流中。
"""

from typing import Dict, Optional, Any, List
import json
import os

from .rules.constitution_model import ConstitutionModel
from .services.character_state import CharacterState, CharacterService  
from .services.timeline import TimelineEvent, StoryTimeTracker
from .memory.project_memory import ProjectMemory


class WorldToConstitutionBridge:
    @staticmethod
    def load_world(world_json_path: str) -> Dict[str, Any]:
        with open(world_json_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    @staticmethod
    def convert_to_constitution(world_data: Dict[str, Any], 
                                project_name: str = "无名项目") -> Dict[str, Any]:
        constitution = {
            "core_theme": world_data.get("identity", {}).get("theme", ""),
            "genre": world_data.get("power_system", {}).get("name", "").split("\u2022")[0] if world_data.get("power_system") else "",
            "core_conflict": world_data.get("golden_finger", {}).get("personality", "")[:200] if world_data.get("golden_finger") else "",
            "story_direction": world_data.get("identity", {}).get("selling_point", "")[:200],
            "core_values": world_data.get("identity", {}).get("style_evolution", "").split("\u2192")[-1] if world_data.get("identity") else "",
            "pov_type": "第三人称有限",
            "pov_character": world_data.get("key_characters", {}).get("protagonist", {}).get("name", "主角"),
            "pov_restrictions": "不写其他角色的内心想法",
            "target_age_group": "成年读者",
            "reading_level": "通俗小说",
            "violence_rating": "适度",
            "romance_rating": "适度",
            "overall_tone": world_data.get("identity", {}).get("tone", ""),
            "realism_level": "修仙现实混合",
            "language_style": world_data.get("identity", {}).get("style_detail", "")[:100],
            "world_type": world_data.get("world_structure", {}).get("name", ""),
            "power_system": json.dumps(world_data.get("power_system", {})),
            "world_rules": world_data.get("world_structure", {}).get("world_rules", {}),
            "forbidden_content": ["血腥过度描写", "色情内容"],
            "allowed_character_types": ["主角", "配角", "反派", "路人"],
            "character_power_limits": "根据修炼体系等级",
            "allowed_relationship_types": ["结拜", "师徒", "敌对", "暧昧"],
            "allowed_plot_types": ["升级", "打脸", "秘境", "宗门"],
            "twist_frequency": "中等",
            "foreshadowing_rules": "重要伏笔需提前至少5章铺垫",
            "time_span": "数百年（含时间跳跃）",
            "geographical_scope": world_data.get("world_structure", {}).get("tiers", [])[:3],
            "time_flow": "线性+时间跳跃"
        }
        return constitution
    
    @staticmethod
    def migrate_world_to_constitution(world_path: str, output_path: str) -> None:
        world_data = WorldToConstitutionBridge.load_world(world_path)
        constitution = WorldToConstitutionBridge.convert_to_constitution(world_data)
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(constitution, f, ensure_ascii=False, indent=2)
        print(f"\u2713 Migrated world to Constitution: {output_path}")


class CharacterBridge:
    @staticmethod
    def initialize_characters(characters_json: Dict[str, Any], 
                             first_chapter: int = 1) -> Dict[str, CharacterState]:
        character_service = CharacterService()
        states = {}
        
        protagonist = characters_json.get("protagonist", {})
        if protagonist:
            cs = CharacterState(
                character_id=protagonist.get("id", "mc"),
                base_name=protagonist.get("name", "主角")
            )
            cs.first_appearance_chapter = first_chapter
            states[cs.character_id] = cs
            character_service.characters[cs.character_id] = cs
        
        for ally in characters_json.get("allies", []):
            cs = CharacterState(
                character_id=ally.get("id", ally["name"]),
                base_name=ally["name"]
            )
            cs.first_appearance_chapter = ally.get("arc", [0, 0])[0] or first_chapter
            states[cs.character_id] = cs
            character_service.characters[cs.character_id] = cs
        
        return states


class ChapterBridge:
    @staticmethod
    def enrich_with_arboris_fields(plan: Dict[str, Any]) -> Dict[str, Any]:
        tension = plan.get("tension_target", 5)
        if tension >= 7:
            suspense = "explosive"
        elif tension >= 5:
            suspense = "gradual"
        else:
            suspense = "relaxed"
        
        blueprint = {
            **plan,
            "suspense_density": suspense,
            "foreshadowing_ops": "plant",
            "cognitive_twist_level": min(5, max(1, tension // 2)),
            "chapter_function": "progression" if plan.get("style") == "mortal" else "climax",
            "emotional_arc": "",
            "beat_sheet": None,
            "mission_constraints": {
                "must_include": [],
                "must_not_include": [],
                "word_budget": {"min": 2000, "max": 3000},
                "pov_character": plan.get("pov", "陈默")
            }
        }
        return blueprint


class PromptWorkflowBridge:
    @staticmethod
    def integrate_into_workflows(workflow_dir: str, prompts_dir: str) -> None:
        prompt_mapping = {
            "concept": "concept.md",
            "screenwriting": "outline_generation.md",
            "writing": "writer_persona.md",
            "evaluation": "evaluation.md",
            "extraction": "extraction.md",
            "optimization": "optimize_rhythm.md"
        }
        for workflow_step, prompt_file in prompt_mapping.items():
            src = os.path.join(prompts_dir, prompt_file)
            dest = os.path.join(workflow_dir, f"{workflow_step}.md")
            if os.path.exists(src) and not os.path.exists(dest):
                try:
                    with open(src, 'r', encoding='utf-8') as sf:
                        content = sf.read()
                    with open(dest, 'w', encoding='utf-8') as df:
                        df.write(content)
                    print(f"\u2713 Mapped {prompt_file} to workflow step: {workflow_step}")
                except Exception as e:
                    print(f"\u2717 Error copying {prompt_file}: {e}")


class NWDConversionBridge:
    @staticmethod
    def nwd_to_chapter_blueprint(nwd_content: str) -> Dict[str, Any]:
        blueprint = {
            "chapter_number": 1,
            "title": "",
            "volume": 1,
            "part": 1,
            "suspense_density": "gradual",
            "foreshadowing_ops": "",
            "cognitive_twist_level": 1,
            "chapter_function": "progression",
            "emotional_arc": "",
            "beat_sheet": None,
            "mission_constraints": {}
        }
        lines = nwd_content.split('\n')
        in_body = False
        for line in lines:
            if line.strip() == "[Body]":
                in_body = True
                continue
            if in_body and ':' in line:
                try:
                    key, val = line.split(':', 1)
                    if 'tension' in key.lower():
                        blueprint['cognitive_twist_level'] = int(val.strip())
                except:
                    pass
        return blueprint
    
    @staticmethod
    def blueprint_to_nwd(bp: Dict[str, Any], chapter_text: str) -> str:
        title = bp.get("title", f"第{bp.get('chapter_number', '?')}章")
        wc = bp.get("mission_constraints", {}).get("word_budget", {"min": 2000, "max": 3000})
        nwd_lines = [
            "[Title]",
            title,
            "",
            "[ChapterMeta]",
            f"chapter_number:{bp.get('chapter_number', '?')}",
            f"volume:{bp.get('volume', 1)}",
            f"part:{bp.get('part', 1)}",
            f"suspense_density:{bp.get('suspense_density', 'gradual')}",
            f"foreshadowing_ops:{bp.get('foreshadowing_ops', '')}",
            f"cognitive_twist_level:{bp.get('cognitive_twist_level', 1)}",
            f"chapter_function:{bp.get('chapter_function', 'progression')}",
            f"word_target:{wc['min']}-{wc['max']}",
            "",
            "[Body]",
            chapter_text
        ]
        return "\n".join(nwd_lines)
