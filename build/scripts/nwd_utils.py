#!/usr/bin/env python3
"""Shared helpers for .nwd chapter pipeline scripts."""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Iterable

from project_naming import chapter_filename, parse_chapter_filename


SECTION_RE = re.compile(r"^\[(\w+)\](?:\s*(.*))?$")
CHAPTER_FILE_RE = re.compile(r"^(?:ch(\d+)|chapter-(\d{4}))([ab])?\.nwd$", re.IGNORECASE)


def chapter_number_from_path(path: Path) -> int:
    parsed = parse_chapter_filename(path)
    if parsed:
        return parsed[0]
    match = re.search(r"(\d+)", path.stem)
    return int(match.group(1)) if match else 0


def chapter_sort_key(path: Path) -> tuple[int, int]:
    parsed = parse_chapter_filename(path)
    if not parsed:
        return chapter_number_from_path(path), 0
    episode_order = {"": 0, "a": 1, "b": 2}.get(parsed[1], 0)
    return parsed[0], episode_order


def parse_chapter_range(spec: str | None) -> set[int] | None:
    if not spec:
        return None

    selected: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start_raw, end_raw = part.split("-", 1)
            start = int(start_raw)
            end = int(end_raw)
            if end < start:
                start, end = end, start
            selected.update(range(start, end + 1))
        else:
            selected.add(int(part))
    return selected


def iter_chapter_files(chapters_dir: Path | str, selected: set[int] | None = None) -> list[Path]:
    root = Path(chapters_dir)
    files = []
    for path in list(root.glob("ch*.nwd")) + list(root.glob("chapter-*.nwd")):
        chapter_num = chapter_number_from_path(path)
        if selected is None or chapter_num in selected:
            files.append(path)
    return sorted(files, key=chapter_sort_key)


def chapter_path(chapters_dir: Path | str, number: int, episode: str = "", *, legacy: bool = False) -> Path:
    return Path(chapters_dir) / chapter_filename(number, episode, legacy=legacy)


def parse_nwd_sections(path: Path | str) -> dict:
    text = Path(path).read_text(encoding="utf-8")
    sections: dict[str, str] = {}
    current: str | None = None
    buffer: list[str] = []

    for line in text.splitlines():
        match = SECTION_RE.match(line.strip())
        if match:
            if current is not None:
                sections[current] = "\n".join(buffer).strip()
            current = match.group(1)
            inline = match.group(2).strip()
            buffer = [inline] if inline else []
            continue
        if current is not None:
            buffer.append(line)

    if current is not None:
        sections[current] = "\n".join(buffer).strip()

    chapter_meta = sections.get("ChapterMeta", "")
    meta = dict(sections)
    fields: dict[str, str] = {}
    for line in chapter_meta.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip()

    chapter_num = 0
    if "chapter_number" in fields:
        try:
            chapter_num = int(fields["chapter_number"])
        except ValueError:
            chapter_num = 0
    if not chapter_num:
        chapter_num = chapter_number_from_path(Path(path))

    title = ""
    if sections.get("Title"):
        title = sections["Title"].splitlines()[0].strip()
    if not title:
        title = f"第{chapter_num}章"

    meta["chapter_number"] = chapter_num
    meta["title"] = title
    meta["body"] = sections.get("Body", "")
    meta["_fields"] = fields
    return meta


def count_cn_chars(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", text or ""))


def atomic_write_text(path: Path | str, text: str, encoding: str = "utf-8") -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding=encoding) as handle:
            handle.write(text)
        os.replace(tmp_name, target)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def atomic_write_json(path: Path | str, data, *, indent: int = 2) -> None:
    atomic_write_text(Path(path), json.dumps(data, ensure_ascii=False, indent=indent))
