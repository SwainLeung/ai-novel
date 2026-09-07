#!/usr/bin/env python3
"""Candidate-only Readiness, outline, and draft batch for chapters 101-200."""
from __future__ import annotations
import argparse, json, os, tempfile, time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from candidate_content_quality import audit_candidate_assets
from candidate_output_metrics import record_generation
from candidate_draft_variation import episode, outline_fields, render_candidate_draft
from human_writing_readiness import REQUIRED_FIELDS, _load, _save, brief_hash, confirm_ai_proposal, readiness_for_ai, readiness_path
from project_context import resolve_context

CHAPTERS = range(101, 201)
PHASES = ((101,110,"茶棚施粥","借施粥试探魏都底层人情","受助者反咬梁飞凡以赈济收买人心"),(111,120,"义庄借尸","借无名尸案追查廷尉如何把人情变成告密筹码","尸身出现只属于蒙面大侠的旧伤"),(121,130,"市井买凶","让恶质子公开悬赏，逼出市井掮客","刺杀契书写着梁飞凡的善行"),(131,140,"账房人情","沿借贷关系追查廷尉线人","福伯被列为可处置的人情"),(141,150,"善行累进","让蒙面大侠的救人善意转化为可用修为，并追查谁在借此操控舆论","大侠清白证据意外指向质子府暗道"),(151,160,"暗巷救人","救出被两方放弃的证人","证人见过梁飞凡的第三张脸"),(161,170,"旧友扣门","旧识求助逼主角选择利用还是救人","旧友交出两张身份错时出现的信物"),(171,180,"双面人情","让同一人情事件在前后时段分别牵动恶质子和蒙面大侠","善意名单被改成处决名单"),(181,190,"满城误判","利用全城误判掩护证据转移","蒙面大侠被当作梁飞凡共犯"),(191,200,"人情成局","分别结算两条纯增益轨道并留下更深的身份因果","一次好意令全城误判加深"))

def now() -> str: return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
def read(path: Path) -> dict[str, Any]:
    try: value=json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError,json.JSONDecodeError): return {}
    return value if isinstance(value,dict) else {}
def write(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile("w",encoding="utf-8",dir=path.parent,delete=False) as h:
        json.dump(value,h,ensure_ascii=False,indent=2); h.write("\n"); temp=Path(h.name)
    try: os.replace(temp,path)
    finally: temp.unlink(missing_ok=True)
def write_text(path: Path, value: str) -> None:
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile("w",encoding="utf-8",dir=path.parent,delete=False) as h: h.write(value); temp=Path(h.name)
    try: os.replace(temp,path)
    finally: temp.unlink(missing_ok=True)
def phase(chapter:int):
    return next(item for item in PHASES if item[0]<=chapter<=item[1])
def paths(context:Any) -> dict[str,Path]:
    p=context.project_id
    return {"blueprint":context.pages_dir/f"{p}__initial-blueprint-candidates.json","summary":context.workspace_dir/f"{p}__volume-2-readiness-candidates.json","outline":context.pages_dir/f"{p}__volume-2-detailed-outline-candidates.json","audit":context.workspace_dir/f"{p}__volume-2-candidate-audit.json"}
def volume(context:Any) -> dict[str,Any]:
    item=next((x for x in read(paths(context)["blueprint"]).get("volumes",[]) if x.get("volume")==2),None)
    if not isinstance(item,dict) or item.get("chapter_range")!=[101,200]: raise ValueError("volume-two candidate blueprint is unavailable")
    return item
def brief(chapter:int, item:dict[str,Any]) -> dict[str,str]:
    _,_,name,goal,hook=phase(chapter)
    return {"who":"梁飞凡（梁国质子）/福伯/魏都人情网络中的受助者、债主与耳目","what":f"第2卷《人情做局》：{goal}","when":f"魏都质子监禁期间，第2卷第{chapter}章","where":"魏都质子府、茶棚、钱庄、暗巷和可回收的人情网络","why":item["candidate_purpose"],"how":"白日仅维持恶质子面相并积累恶名值，夜里仅以蒙面侠客救人并积累善意值；两张身份不可同时现身，却可在同一事件的不同阶段留下因果纠葛。","pov_voice":"第三人称限知，不提前公开旁人未知的双身份真相。","emotional_shift":"从把人情当工具，推进到掌握错时切换身份、让同一事件形成双面因果。","canon_constraints":"双身份、魏都监禁与纯增益善恶值系统均仅为 candidate 约束；不得自动转正 canon。","decision_stakes":f"本次人情选择会改变身份线索的因果走向：{hook}。系统只提供正向结算。","output_boundary":"仅生成候选 Readiness、详细纲要和候选草稿；不定稿、不发布、不复制到 content/chapters。","human_review_target":"核对人情线是否具体、双身份是否互斥出场又因果纠葛、恶名→寿命与善意→修为是否准确。","style_guidance":"快节奏、利益交换与身份反差驱动；避免系统惩罚式救场。","audience_hook":hook,"research_boundaries":"不新增未经审阅的历史、武学等级或政治事实。","risk_flags":"人情关系不得变万能人脉；双身份不得同时同场；候选内容不得冒充 canon。"}
def outline(chapter:int) -> dict[str,Any]:
    start,_,name,goal,hook=phase(chapter); suffix=("借债","错信","反咬","暗账","留门","失手","回礼","逼供","翻面","旧票")[(chapter-101)%10]
    variation=episode(chapter,name,goal,"魏都人情网络的债主、耳目与廷尉线人",hook,2)
    return {"chapter":chapter,"title":f"{name}·{suffix}","phase":name,**outline_fields(chapter,variation),"variation":variation,"status":"candidate","canon_status":"not_canon","volume":2}
def draft(project_id:str, chapter:int, item:dict[str,Any]) -> str:
    variation=item.get("variation") if isinstance(item.get("variation"),dict) else episode(chapter,str(item.get("phase","候选推进")),str(item.get("goal","推进线索")),"当前相位阻力",str(item.get("end_hook","留下新钩子")),2)
    return render_candidate_draft(project_id,chapter,str(item["title"]),variation,"volume-two-candidate-generator + repetition-guard-v1")
def meta(path:Path) -> dict[str,str] | None:
    if not path.exists(): return None
    raw=path.read_text(encoding="utf-8-sig")
    if not raw.startswith("---\n"): return None
    parts=raw.split("---\n",2)
    if len(parts)!=3: return None
    data={k.strip():v.strip() for line in parts[1].splitlines() if ":" in line for k,v in [line.split(":",1)]}; data["body"]=parts[2].strip(); return data
def generate(project_id:str, reviewer_id:str) -> dict[str,Any]:
    context=resolve_context(project_id); reviewer_id=str(reviewer_id).strip()
    if len(reviewer_id)<2: raise ValueError("a named human reviewer is required")
    v=volume(context); db=_load(readiness_path(context)); records=db.setdefault("chapters",{}); stamp=now()
    for chapter in CHAPTERS:
        b=brief(chapter,v); records[str(chapter)]={"chapter":chapter,"generation":{"status":"candidate_generated","generated_at":stamp,"source":"volume-two-candidate-template-v1","candidate_only":True,"canon_status":"not_canon"},"proposal":{"source":"volume-two-candidate-template-v1","requested_by":reviewer_id,"intent":b["what"],"model":"local-candidate-template-v1","proposed_at":stamp,"brief":b,"human_input":{"volume_two_directive":"按第1卷候选工作流继续生成第101-200章"},"brief_sha256":brief_hash(b),"candidate_only":True,"canon_status":"not_canon","source_volume":2,"source_chapter":chapter},"human_confirmation":None,"writing_detection":None}
    _save(readiness_path(context),db)
    for chapter in CHAPTERS: confirm_ai_proposal(context,chapter,reviewer_id,"Human direction: generate chapters 101-200 candidate Readiness and drafts; keep candidate/not_canon.")
    if any(not readiness_for_ai(context,c).get("ready") for c in CHAPTERS): raise ValueError("volume-two readiness did not lock")
    outlines=[outline(c) for c in CHAPTERS]; ps=paths(context); write(ps["outline"],{"schema_version":"volume-2-detailed-outline-candidates-v1","project_id":context.project_id,"selected_volume":2,"chapter_range":[101,200],"generated_at":stamp,"status":"candidate","canon_status":"not_canon","chapter_count":100,"chapters":outlines})
    made=kept=0
    for item in outlines:
        path=context.drafts_dir/"candidates"/f"chapter-{item['chapter']:04d}__volume-two-candidate.md"; old=meta(path)
        if old and old.get("last_human_editor"): kept+=1; continue
        started=time.perf_counter(); body=draft(context.project_id,item["chapter"],item); write_text(path,body)
        record_generation(context,batch="volume-two-candidates",chapter=item["chapter"],source="volume-two-candidate-generator + repetition-guard-v1",body=body,elapsed_ms=(time.perf_counter()-started)*1000.0); made+=1
    quality=audit_candidate_assets(context.project_id,ps["outline"],{chapter:context.drafts_dir/"candidates"/f"chapter-{chapter:04d}__volume-two-candidate.md" for chapter in CHAPTERS})
    if quality["status"]!="ready": raise ValueError(f"candidate content quality gate failed: {len(quality['issues'])} issue(s)")
    result={"project_id":context.project_id,"volume":2,"chapter_range":[101,200],"reviewer_id":reviewer_id,"status":"candidate","canon_status":"not_canon","readiness_count":100,"locked_count":100,"detailed_outline_count":100,"drafts_generated":made,"drafts_preserved":kept,"content_quality":quality}; write(ps["summary"],result); return result
def audit(project_id:str) -> dict[str,Any]:
    context=resolve_context(project_id); outlines={x["chapter"]:x for x in read(paths(context)["outline"]).get("chapters",[]) if isinstance(x,dict)}; records=_load(readiness_path(context)).get("chapters",{}); errors=[]
    for c in CHAPTERS:
        r=records.get(str(c),{}); b=r.get("proposal",{}).get("brief",{}); d=meta(context.drafts_dir/"candidates"/f"chapter-{c:04d}__volume-two-candidate.md"); o=outlines.get(c)
        if any(not str(b.get(k," ")).strip() for k in REQUIRED_FIELDS) or not r.get("human_confirmation",{}).get("confirmed") or r.get("writing_detection",{}).get("state")!="locked": errors.append(f"chapter {c}: readiness")
        if not o or o.get("status")!="candidate" or o.get("canon_status")!="not_canon": errors.append(f"chapter {c}: outline")
        if not d or d.get("project_id")!=context.project_id or d.get("status")!="candidate" or d.get("canon_status")!="not_canon" or not d.get("body") or d.get("title")!=o.get("title"): errors.append(f"chapter {c}: draft")
    quality=audit_candidate_assets(context.project_id,paths(context)["outline"],{chapter:context.drafts_dir/"candidates"/f"chapter-{chapter:04d}__volume-two-candidate.md" for chapter in CHAPTERS})
    if quality["status"]!="ready": errors.append(f"candidate content quality gate: {len(quality['issues'])} issue(s)")
    result={"project_id":context.project_id,"volume":2,"chapter_count":100,"passed":not errors,"errors":errors,"content_quality":quality,"boundary":"candidate/not_canon"}; write(paths(context)["audit"],result); return result
def main() -> int:
    p=argparse.ArgumentParser(); p.add_argument("--project-id",required=True); p.add_argument("--reviewer-id",required=True); p.add_argument("--audit",action="store_true"); a=p.parse_args(); result=audit(a.project_id) if a.audit else generate(a.project_id,a.reviewer_id); print(json.dumps(result,ensure_ascii=False,indent=2)); return 0 if result.get("passed",True) else 1
if __name__=="__main__": raise SystemExit(main())
