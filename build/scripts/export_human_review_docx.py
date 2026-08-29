#!/usr/bin/env python3
"""Export every 1-300 episode and its review package as a DOCX file."""

from __future__ import annotations

import html
import json
import re
import zipfile
from io import BytesIO
from pathlib import Path

import sys
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from nwd_utils import iter_chapter_files
from project_context import resolve_context
from project_naming import parse_chapter_filename


CONTEXT = resolve_context()
CHAPTERS = CONTEXT.chapters_dir
REPORTS = CONTEXT.stats_dir
OUTPUT = CONTEXT.human_review_dir


def configure_context(project_id=None, project_root=None):
    global CONTEXT, CHAPTERS, REPORTS, OUTPUT
    CONTEXT = resolve_context(project_id, project_root=project_root)
    CHAPTERS = CONTEXT.chapters_dir
    REPORTS = CONTEXT.stats_dir
    OUTPUT = CONTEXT.human_review_dir


def parse_nwd(path: Path) -> tuple[str, str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    title_match = re.search(r"(?ms)^\[Title\]\s*\n?(.*?)\n\s*\[ChapterMeta\]", text)
    body_match = re.search(r"(?ms)^\[Body\]\s*(.*)$", text)
    title = (title_match.group(1).strip() if title_match else path.stem)
    body = (body_match.group(1).strip() if body_match else "")
    return title, body


def report_for(path: Path) -> dict:
    parsed = parse_chapter_filename(path)
    if not parsed:
        return {"report_missing": True}
    number, episode, _ = parsed
    report_path = CONTEXT.quality_file(number, episode)
    path = report_path
    if not path.exists():
        return {"report_missing": True}
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"report_missing": True, "report_error": str(exc)}


def text(value: object) -> str:
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, indent=2)
    return str(value if value is not None else "")


def p(text_value: str, *, bold: bool = False, size: int = 22) -> str:
    value = html.escape(text_value, quote=False)
    props = f"<w:b/><w:sz w:val=\"{size}\"/>" if bold else f"<w:sz w:val=\"{size}\"/>"
    return f"<w:p><w:r><w:rPr>{props}</w:rPr><w:t xml:space=\"preserve\">{value}</w:t></w:r></w:p>"


def build_docx(title: str, body: str, report: dict) -> bytes:
    gate = report.get("anti_ai_review_gate", {}) or {}
    remediation = report.get("remediation_plan", {}) or {}
    lines = [
        p("人工复审包", bold=True, size=32),
        p(title, bold=True, size=28),
        p("状态：" + text(report.get("workflow_status", "needs_human_review"))),
        p("风险分：" + text(gate.get("risk_score", "未知")) + "；自然度：" + text(gate.get("naturalness_score", "未知"))),
        p("质量门禁：" + text(gate.get("gate", "未知"))),
        p("—— 正文 ——", bold=True, size=26),
    ]
    for paragraph in body.splitlines():
        if paragraph.strip():
            lines.append(p("    " + paragraph.strip()))
    lines.extend([
        p("—— AI 定向修复动作 ——", bold=True, size=26),
        p(text(remediation.get("ai_actions", "未生成"))),
        p("—— 人工升级原因 ——", bold=True, size=26),
        p(text(remediation.get("human_escalation_reasons", "未生成"))),
        p("—— A/B/C 人工方案 ——", bold=True, size=26),
        p(text(remediation.get("human_options", "未生成"))),
        p("—— 执行路线 ——", bold=True, size=26),
        p(text(remediation.get("execution_route", "未生成"))),
        p("—— 证据与问题 ——", bold=True, size=26),
        p(text(report.get("issues", []))),
    ])
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:body>' + "".join(lines) + "</w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '</Types>'
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        '</Relationships>'
    )
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("word/document.xml", document)
    return buffer.getvalue()


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Export project-scoped human review DOCX files")
    parser.add_argument("--project-id")
    parser.add_argument("--project-root", type=Path)
    parser.add_argument("--chapters")
    args = parser.parse_args()
    configure_context(args.project_id, args.project_root)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    selected = None
    if args.chapters:
        from nwd_utils import parse_chapter_range
        selected = parse_chapter_range(args.chapters)
    files = [path for path in iter_chapter_files(CHAPTERS, selected)
             if 1 <= (parse_chapter_filename(path) or (0, "", ""))[0] <= 300]
    exported = []
    for path in files:
        title, body = parse_nwd(path)
        report = report_for(path)
        parsed = parse_chapter_filename(path)
        number, episode, _ = parsed
        output = CONTEXT.review_file(number, episode)
        output.write_bytes(build_docx(title, body, report))
        exported.append({"source": path.name, "output": str(output), "bytes": output.stat().st_size})
    manifest = OUTPUT / (f"{CONTEXT.project_id}__human-review-manifest.json" if CONTEXT.canonical_naming else "manifest.json")
    manifest.write_text(json.dumps({"project_id": CONTEXT.project_id, "title": CONTEXT.title, "count": len(exported), "files": exported}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "ready", "count": len(exported), "output": str(OUTPUT), "manifest": str(manifest)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
