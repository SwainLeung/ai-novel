"""Pydantic 数据模型 — 请求/响应 Schema"""
from pydantic import BaseModel, Field
from typing import Optional, Any
from datetime import datetime

# ═══ Chapter ═══
class ChapterSummary(BaseModel):
    chapter: int
    title: str = ''
    cn_chars: int = 0
    dialog_pct: float = 0.0
    has_end_hook: bool = False
    optimized: bool = False
    status: str = 'draft'

class ChapterFile(BaseModel):
    chapter: int
    title: str = ''
    cn_chars: int = 0
    dialog_pct: float = 0.0
    has_end_hook: bool = False
    optimized: bool = False
    status: str = 'draft'
    file_exists: bool = True

class ChapterFull(BaseModel):
    chapter: int
    content: str = ''
    file: Optional[ChapterFile] = None
    published: Optional[Any] = None
    versions: list = []

class ChapterSaveRequest(BaseModel):
    content: str
    label: str = ''

class ChapterSaveResponse(BaseModel):
    chapter: int
    version_id: str = ''
    cn_chars: int = 0
    ok: bool = True

# ═══ Review ═══
class ReviewPleasure(BaseModel):
    count: int = 0
    types: list[str] = []

class ReviewHooks(BaseModel):
    count: int = 0
    types: list[str] = []

class ReviewRhythm(BaseModel):
    paragraphs: int = 0
    avg_para_len: int = 0
    long_paras: int = 0
    short_paras: int = 0
    tension_switches: int = 0

class ReviewIssue(BaseModel):
    level: str = 'INFO'
    msg: str = ''

class SkillCheckItem(BaseModel):
    id: str = ''
    label: str = ''
    pass_: bool = False
    detail: str = ''

class SkillCheckResult(BaseModel):
    passed: int = 0
    total: int = 0
    pct: float = 0.0
    items: list[SkillCheckItem] = []

class StyleCheck(BaseModel):
    wulitou: dict = {}
    nongzhuo: dict = {}
    zhuxin: dict = {}
    escape: bool = False

class ChapterReview(BaseModel):
    chapter: int
    title: str = ''
    score: int = 0
    word_count: int = 0
    dialog_pct: float = 0.0
    dialog_blocks: int = 0
    pleasure: ReviewPleasure = ReviewPleasure()
    hooks: ReviewHooks = ReviewHooks()
    rhythm: ReviewRhythm = ReviewRhythm()
    skill_check: SkillCheckResult = SkillCheckResult()
    style_check: StyleCheck = StyleCheck()
    anti_ai_review_gate: Optional[dict] = None
    issues: list[ReviewIssue] = []
    status: str = 'draft'

# ═══ Quality Summary ═══
class QualityItem(BaseModel):
    chapter: int
    cn_chars: int = 0
    dialog_pct: float = 0.0
    hooks: list[str] = []
    end_hooks: list[str] = []
    optimized: bool = False
    title: str = ''
    exists: bool = True

class QualitySummary(BaseModel):
    chapters: list[QualityItem] = []

# ═══ Dashboard ═══
class PartStats(BaseModel):
    """篇级统计"""
    title: str = ''
    chapter_range: list[int] = [0, 0]
    planned: int = 0
    written: int = 0
    finalized: int = 0
    optimized: int = 0
    chapters: list[ChapterSummary] = []

class VolumeStats(BaseModel):
    """卷级统计"""
    title: str = ''
    parts: list[PartStats] = []

class DashboardData(BaseModel):
    volumes: list[VolumeStats] = []
    total_planned: int = 0
    total_written: int = 0
    total_final: int = 0
    total_optimized: int = 0
    unsynced_count: int = 0
    unsynced: list[int] = []

# ═══ World ═══
class WorldData(BaseModel):
    identity: dict = {}
    power_system: dict = {}
    map_tiers: list = []
    world_structure: dict = {}
    factions: list = []
    timeline: dict = {}
    characters: dict = {}
    arcs: list = []
    framing: dict = {}
    stage_groups: list = []
    golden_finger: dict = {}

# ═══ Threads ═══
class ThreadItem(BaseModel):
    id: str = ''
    name: str = ''
    type: str = ''
    importance: int = 5
    status: str = 'open'
    description: str = ''
    first_hint_chapter: int = 0
    development_chapters: list[int] = []
    revelation_chapter: int = 0
    closure_chapter: int = 0
    characters_involved: list[str] = []
    expected_twist: str = ''
    # computed progress
    progress_pct: float = 0.0
    progress_label: str = ''

class ThreadUpdateRequest(BaseModel):
    id: str
    status: str = 'open'

class ThreadsData(BaseModel):
    threads: list[ThreadItem] = []

# ═══ Error ═══
class ErrorResponse(BaseModel):
    error: str = 'Not Found'
