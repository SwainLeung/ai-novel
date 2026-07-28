"""API — 世界观/角色/World Model"""
import sys
from pathlib import Path
from fastapi import APIRouter
from noveldb import NovelDB
from schemas import WorldData

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / 'scripts'
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
from world_model_adapter import sync_model, write_context_manifest
from continuation_postcheck import run_postcheck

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


@router.get('/world-model')
def get_world_model():
    """同步并返回统一 World Model 摘要。"""
    model = sync_model()
    states = {}
    for item in model.get('entities', []) + model.get('systems', []):
        key = f"{item.get('status', 'unknown')}:{item.get('visibility', 'unknown')}"
        states[key] = states.get(key, 0) + 1
    return {
        'schema_version': model.get('schema_version'),
        'model_version': model.get('model_version'),
        'summary': model.get('summary', {}),
        'states': states,
        'sources': model.get('sources', []),
    }


@router.get('/chapter/{ch}/context-manifest')
def get_context_manifest(ch: int):
    return write_context_manifest(ch)


@router.get('/chapter/{ch}/postcheck')
def get_postcheck(ch: int):
    return run_postcheck(ch)
