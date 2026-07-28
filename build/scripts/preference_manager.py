#!/usr/bin/env python3
"""
preference_manager.py - 偏好管理系统

基于 chinese-novelist-skill 的 user-preferences.json 结构设计，支持跨会话
学习用户的小说创作偏好。
"""

import json
import os
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List


class PreferenceManager:
    """偏好管理器，加载并持久化用户创作偏好"""
    
    def __init__(self, pref_path: Optional[str] = None):
        default_path = Path(__file__).resolve().parents[2] / "build" / "memory" / "preferences" / "user-preferences.json"
        self.pref_path = str(Path(pref_path) if pref_path else default_path)
        self.data = self._load()
    
    def _load(self) -> Dict[str, Any]:
        """加载偏好文件，不存在则创建默认值"""
        if os.path.exists(self.pref_path):
            try:
                with open(self.pref_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                pass
        
        return {
            "version": 1,
            "updatedAt": datetime.now().strftime("%Y-%m-%d"),
            "preferences": {
                "favoriteGenres": [],
                "preferredProtagonist": "",
                "preferredPerspective": "",
                "preferredTone": "",
                "typicalChapterCount": None,
                "styleReferences": [],
                "dislikes": [],
                "creationHistory": []
            },
            "metadata": {
                "lastAccessTime": None,
                "autoCreateOnFirstUse": True
            }
        }
    
    def _save(self):
        """保存偏好文件"""
        Path(self.pref_path).parent.mkdir(parents=True, exist_ok=True)
        self.data["updatedAt"] = datetime.now().strftime("%Y-%m-%d")
        self.data["metadata"]["lastAccessTime"] = datetime.now().isoformat()
        with open(self.pref_path, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)
    
    def add_genre_pref(self, genre: str) -> bool:
        """添加题材偏好，避免重复"""
        prefs = self.data["preferences"]["favoriteGenres"]
        if genre not in prefs:
            prefs.append(genre)
            self._save()
            return True
        return False
    
    def set_protagonist_type(self, ptype: str):
        """设置主角类型偏好"""
        self.data["preferences"]["preferredProtagonist"] = ptype
        self._save()
    
    def set_perspective(self, perspective: str):
        """设置视角偏好"""
        self.data["preferences"]["preferredPerspective"] = perspective
        self._save()
    
    def set_tone(self, tone: str):
        """设置基调偏好"""
        self.data["preferences"]["preferredTone"] = tone
        self._save()
    
    def set_typical_chapter_count(self, count: int):
        """设置习惯章节数"""
        self.data["preferences"]["typicalChapterCount"] = count
        self._save()
    
    def add_style_reference(self, author: str):
        """添加风格参考作者"""
        refs = self.data["preferences"]["styleReferences"]
        if author not in refs:
            refs.append(author)
            self._save()
    
    def add_dislike(self, item: str):
        """添加禁忌偏好"""
        dislikes = self.data["preferences"]["dislikes"]
        if item not in dislikes:
            dislikes.append(item)
            self._save()
    
    def get_suggested_genres(self, all_genres: List[str], limit: int = 5) -> List[str]:
        """获取建议题材列表，优先显示偏好中的题材"""
        prefs = self.data["preferences"]["favoriteGenres"]
        suggested = [g for g in prefs if g in all_genres]
        remaining = [g for g in all_genres if g not in prefs]

        from random import shuffle
        shuffle(remaining)
        remaining_slots = max(0, limit - len(suggested))
        return suggested[:limit] + remaining[:remaining_slots]
    
    def create_project_directory(self, timestamp: str, novel_name: str) -> str:
        """按标准创建项目目录格式"""
        return f"{timestamp}-{novel_name}"
    
    def resume_incomplete_project(self, base_path: str) -> Optional[Dict]:
        """检测是否有未完成项目（中断续写）"""
        if not os.path.exists(base_path):
            return None
        
        try:
            items = os.listdir(base_path)
            for item in items:
                item_path = os.path.join(base_path, item)
                if os.path.isdir(item_path):
                    plan_file = os.path.join(item_path, "02-写作计划.json")
                    if os.path.exists(plan_file):
                        with open(plan_file, 'r', encoding='utf-8') as f:
                            plan = json.load(f)
                        if plan.get("status") in ("in_progress", "validating"):
                            return {
                                "projectName": item,
                                "novelName": plan.get("novelName", ""),
                                "totalChapters": plan.get("totalChapters", 0),
                                "completedChapters": sum(1 for c in plan.get("chapters", []) 
                                                          if c.get("status") == "completed"),
                                "projectPath": item_path,
                                "plan": plan
                            }
        except (json.JSONDecodeError, IOError, OSError):
            pass
        
        return None


if __name__ == "__main__":
    pm = PreferenceManager()
    print(f"Preferences loaded: {len(pm.data['preferences']['favoriteGenres'])} genres preferred")
