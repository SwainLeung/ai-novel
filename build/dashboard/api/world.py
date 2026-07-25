"""API — 世界观/角色"""
from fastapi import APIRouter
from noveldb import NovelDB
from schemas import WorldData

router = APIRouter(prefix='/api')
db = NovelDB()

@router.get('/world', response_model=WorldData)
def get_world():
    """世界观数据（合并 world.json + framing.json）"""
    w = db.get_world()
    chars = db.get_characters()
    return WorldData(
        identity=w.get('identity', {}),
        power_system=w.get('power_system', {}),
        map_tiers=w.get('map_tiers', w.get('world_structure', {}).get('tiers', [])),
        world_structure=w.get('world_structure', {}),
        factions=w.get('factions', []),
        timeline=w.get('timeline', {}),
        characters={
            'protagonist': chars.get('protagonist', {}),
            'main_characters': chars.get('main_characters', {}),
        },
        arcs=db._read_json('arc_outline', {}).get('arcs', []),
        framing=w.get('framing', {}),
        stage_groups=w.get('stage_groups', []),
        golden_finger=w.get('golden_finger', {}),
    )

@router.get('/chapters')
def get_chapters(start: int = 1, end: int = 20):
    """章节列表"""
    return db.get_chapter_list(start, end)
