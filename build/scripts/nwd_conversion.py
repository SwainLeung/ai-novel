#!/usr/bin/env python3
"""nwd_conversion.py - ChapterBlueprint <-> .nwd 双向转换工具"""

import argparse
import json
from typing import Dict, Any


def parse_nwd_metadata(nwd_content: str) -> Dict[str, Any]:
    metadata = {}
    current_section = None
    
    for line in nwd_content.split(chr(10)):
        stripped = line.strip()
        if stripped == "[Title]":
            current_section = "title"
            continue
        elif stripped == "[ChapterMeta]":
            current_section = "chapter_meta"
            continue
        elif stripped == "[Body]":
            break
        
        if current_section == "chapter_meta" and ":" in stripped:
            key, value = stripped.split(":", 1)
            key = key.strip()
            value = value.strip()
            try:
                value = int(value)
            except ValueError:
                pass
            metadata[key] = value
    
    return metadata


def blueprint_to_nwd(blueprint: Dict[str, Any], chapter_text: str = "") -> str:
    title = blueprint.get("title", f"第{blueprint.get('chapter_number', '?')}章")
    meta_lines = [f"chapter_number:{blueprint.get('chapter_number', '?')}",
                  f"volume:{blueprint.get('volume', 1)}",
                  f"part:{blueprint.get('part', 1)}"]
    
    for field in ["suspense_density", "foreshadowing_ops", "cognitive_twist_level", 
                  "chapter_function", "emotional_arc"]:
        if field in blueprint:
            meta_lines.append(f"{field}:{blueprint[field]}")
    
    if "mission_constraints" in blueprint and "word_budget" in blueprint["mission_constraints"]:
        wb = blueprint["mission_constraints"]["word_budget"]
        meta_lines.append(f"word_target:{wb.get("min", 2000)}-{wb.get("max", 3000)}")
    
    body = chapter_text or "# 此章节待生成"
    return "[Title]\n" + title + "\n\n[ChapterMeta]\n" + chr(10).join(meta_lines) + "\n\n[Body]\n" + body


def nwd_to_blueprint(nwd_content: str, default_chapter: int = 1) -> Dict[str, Any]:
    metadata = parse_nwd_metadata(nwd_content)
    bp = {
        "title": metadata.get("title", f"第{default_chapter}章"),
        "chapter_number": metadata.get("chapter_number", default_chapter),
        "volume": metadata.get("volume", 1),
        "part": metadata.get("part", 1),
        "suspense_density": metadata.get("suspense_density", "gradual"),
        "foreshadowing_ops": metadata.get("foreshadowing_ops", ""),
        "cognitive_twist_level": metadata.get("cognitive_twist_level", 1),
        "chapter_function": metadata.get("chapter_function", "progression"),
        "mission_constraints": {
            "must_include": [], "must_not_include": [],
            "word_budget": {"min": 2000, "max": 3000},
            "pov_character": metadata.get("pov_character", "主角")
        },
        "brief_summary": "",
        "director_script": "",
        "is_generated": False,
        "is_finalized": False,
        "quality_score": None,
        "extra": {}
    }
    if "word_target" in metadata:
        try:
            wt = str(metadata["word_target"])
            if "-" in wt:
                parts = wt.split("-")
                bp["mission_constraints"]["word_budget"] = {"min": int(parts[0]), "max": int(parts[1])}
        except:
            pass
    return bp


def main():
    parser = argparse.ArgumentParser(description="ChapterBlueprint <-> .nwd 转换器")
    parser.add_argument("mode", choices=["to_nwd", "from_nwd"])
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    
    if args.mode == "to_nwd":
        with open(args.input, "r", encoding="utf-8") as f:
            blueprint = json.load(f)
        nwd_content = blueprint_to_nwd(blueprint)
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(nwd_content)
        print(f"Generated {args.output}")
    else:
        with open(args.input, "r", encoding="utf-8") as f:
            nwd_content = f.read()
        blueprint = nwd_to_blueprint(nwd_content)
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(blueprint, f, ensure_ascii=False, indent=2)
        print(f"Parsed {args.output}")


if __name__ == "__main__":
    main()
