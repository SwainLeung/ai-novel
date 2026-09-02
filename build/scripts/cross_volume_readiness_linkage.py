#!/usr/bin/env python3
"""Candidate-only cross-volume Readiness handoff and downstream refresh markers."""
from __future__ import annotations
import argparse, hashlib, json, os, tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from human_writing_readiness import _load, _save, readiness_path
from project_context import resolve_context

def now() -> str: return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00','Z')
def read(path:Path)->dict[str,Any]:
    try: data=json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError,json.JSONDecodeError): return {}
    return data if isinstance(data,dict) else {}
def write(path:Path,data:dict[str,Any])->None:
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile('w',encoding='utf-8',dir=path.parent,delete=False) as h: json.dump(data,h,ensure_ascii=False,indent=2);h.write('\n');tmp=Path(h.name)
    try: os.replace(tmp,path)
    finally: tmp.unlink(missing_ok=True)
def sha(path:Path)->str:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else ''
def contract_path(context:Any)->Path: return context.workspace_dir/f'{context.project_id}__cross-volume-readiness-contracts.json'
def draft_path(context:Any,chapter:int)->Path:
    suffix='golden-three-candidate' if chapter<=3 else ('volume-one-candidate' if chapter<=100 else 'volume-two-candidate')
    return context.drafts_dir/'candidates'/f'chapter-{chapter:04d}__{suffix}.md'
def outline(context:Any,volume:int)->dict[str,Any]: return read(context.pages_dir/f'{context.project_id}__volume-{volume}-detailed-outline-candidates.json')

def build_handoff(project_id:str, reviewer_id:str)->dict[str,Any]:
    context=resolve_context(project_id); reviewer_id=str(reviewer_id).strip()
    if len(reviewer_id)<2: raise ValueError('named reviewer is required')
    db=_load(readiness_path(context)); records=db.get('chapters',{})
    for chapter in (100,101):
        if not records.get(str(chapter),{}).get('human_confirmation',{}).get('confirmed') or records[str(chapter)].get('writing_detection',{}).get('state')!='locked': raise ValueError(f'chapter {chapter} readiness must be confirmed and locked')
    o1={x.get('chapter'):x for x in outline(context,1).get('chapters',[]) if isinstance(x,dict)}; o2={x.get('chapter'):x for x in outline(context,2).get('chapters',[]) if isinstance(x,dict)}
    end_hook=str(o1.get(100,{}).get('end_hook','卷末未结事项待人工补充'))
    target_goal=str(o2.get(101,{}).get('goal','第2卷开局承接待人工补充'))
    contract={'id':'handoff-v1-ch100-to-v2-ch101','project_id':context.project_id,'source_volume':1,'source_chapter':100,'target_volume':2,'target_chapter':101,'status':'candidate','canon_status':'not_canon','reviewer_id':reviewer_id,'confirmed_at':now(),'source_draft_sha256':sha(draft_path(context,100)),'target_draft_sha256':sha(draft_path(context,101)),'open_obligations':[end_hook],'target_requirements':[target_goal,'承接善恶两账的未结代价','承接梁飞凡双身份的魏都误判'], 'boundary':'Human-confirmed candidate handoff only; no canon, formal chapter, or publication transition.'}
    payload={'schema_version':'cross-volume-readiness-contracts-v1','project_id':context.project_id,'status':'candidate','canon_status':'not_canon','contracts':[contract]};write(contract_path(context),payload)
    source=records['100'];source['downstream_impacts']={'chapters':list(range(101,111)),'contract_id':contract['id'],'source_draft_sha256':contract['source_draft_sha256'],'status':'active'}
    for chapter in range(101,111):
        rec=records[str(chapter)]; rec['upstream_dependencies']={'source_chapter':100,'contract_id':contract['id'],'source_draft_sha256':contract['source_draft_sha256'],'open_obligations':contract['open_obligations'],'status':'active' if chapter==101 else 'watch'}
    _save(readiness_path(context),db)
    return contract

def propagate_candidate_change(project_id:str, source_chapter:int, source_hash:str, reviewer_id:str, note:str)->dict[str,Any]:
    context=resolve_context(project_id); db=_load(readiness_path(context)); records=db.get('chapters',{})
    targets=list(range(source_chapter+1,min(201,source_chapter+11)))
    if source_chapter==100: targets=list(range(101,111))
    marked=[]
    for chapter in targets:
        rec=records.get(str(chapter))
        if not isinstance(rec,dict): continue
        rec['candidate_draft_refresh']={'status':'needs_human_readiness_review','source_chapter':source_chapter,'source_draft_sha256':source_hash,'triggered_at':now(),'triggered_by':reviewer_id,'reason':f'上游候选草稿第{source_chapter}章已修改：{note}','boundary':'Marker only; does not rewrite this chapter\'s human-approved Readiness.'}
        marked.append(chapter)
    _save(readiness_path(context),db)
    return {'source_chapter':source_chapter,'marked_chapters':marked,'status':'needs_human_readiness_review' if marked else 'no_downstream_records'}

def audit(project_id:str)->dict[str,Any]:
    context=resolve_context(project_id); contracts=read(contract_path(context)).get('contracts',[]); db=_load(readiness_path(context)); rec=db.get('chapters',{}); errors=[]
    c=next((x for x in contracts if x.get('id')=='handoff-v1-ch100-to-v2-ch101'),None)
    if not c: errors.append('missing volume-one to volume-two handoff contract')
    if not rec.get('100',{}).get('downstream_impacts',{}).get('chapters'): errors.append('chapter 100 lacks downstream impacts')
    if not rec.get('101',{}).get('upstream_dependencies',{}).get('contract_id'): errors.append('chapter 101 lacks handoff dependency')
    return {'project_id':context.project_id,'passed':not errors,'errors':errors,'contract_count':len(contracts),'boundary':'candidate/not_canon'}

def main()->int:
    p=argparse.ArgumentParser();p.add_argument('--project-id',required=True);p.add_argument('--reviewer-id',required=True);p.add_argument('--audit',action='store_true');a=p.parse_args();r=audit(a.project_id) if a.audit else build_handoff(a.project_id,a.reviewer_id);print(json.dumps(r,ensure_ascii=False,indent=2));return 0 if r.get('passed',True) else 1
if __name__=='__main__': raise SystemExit(main())
