#!/usr/bin/env python3
"""Project registry and isolated filesystem context for multi-novel workflows.

The writing pipeline is reusable; a project context supplies the novel-specific
identity, source files, state, and output locations.  The existing repository root
is registered as a compatibility project so old commands keep working, while new
projects get an isolated ``projects/<project_id>`` tree.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

from project_naming import (
    chapter_key,
    chapter_filename,
    context_manifest_filename,
    quality_filename,
    review_filename,
    validate_project_id,
)


SCRIPT_DIR = Path(__file__).resolve().parent
REPOSITORY_ROOT = SCRIPT_DIR.parents[1]
REGISTRY_FILE = REPOSITORY_ROOT / "projects" / "registry.json"
DEFAULT_LEGACY_ID = "legacy-current"
DEFAULT_WORKSPACE_ID = "workspace-default"


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return default


def _safe_id(value: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9._-]+", "-", value.strip().lower()).strip(".-")
    if not value:
        raise ValueError("project_id 不能为空")
    return validate_project_id(value)


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def default_registry() -> Dict[str, Any]:
    return {
        "schema_version": "project-registry-v1",
        "description": "多小说项目注册表；管线必须通过 project_id 解析作品上下文。",
        "projects": {
            DEFAULT_WORKSPACE_ID: {
                "project_id": DEFAULT_WORKSPACE_ID,
                "display_name": "未配置作品工作区",
                "root": "projects/_workspace",
        "layout": "project-v2",
                "status": "unconfigured",
                "note": "仅作为无显式 project_id 时的安全空上下文；正式写作必须创建并选择具体作品。",
            },
            DEFAULT_LEGACY_ID: {
                "project_id": DEFAULT_LEGACY_ID,
                "display_name": "迁移兼容作品（旧根目录）",
                "root": ".",
                "layout": "legacy-root",
                "status": "compatibility",
                "note": "仅用于兼容既有资料；新作品不得写入此上下文。",
            }
        },
    }


def load_registry() -> Dict[str, Any]:
    registry = _read_json(REGISTRY_FILE, None)
    if not isinstance(registry, dict) or not isinstance(registry.get("projects"), dict):
        registry = default_registry()
        _write_json(REGISTRY_FILE, registry)
    elif DEFAULT_WORKSPACE_ID not in registry["projects"]:
        registry["projects"][DEFAULT_WORKSPACE_ID] = {
            "project_id": DEFAULT_WORKSPACE_ID,
            "display_name": "未配置作品工作区",
            "root": "projects/_workspace",
            "layout": "project-v2",
            "status": "unconfigured",
            "note": "无显式 project_id 时的安全空上下文；正式写作必须选择具体作品。",
        }
        _write_json(REGISTRY_FILE, registry)
    return registry


def save_registry(registry: Dict[str, Any]) -> None:
    registry["schema_version"] = "project-registry-v1"
    _write_json(REGISTRY_FILE, registry)


@dataclass(frozen=True)
class ProjectContext:
    project_id: str
    project_root: Path
    display_name: str
    layout: str
    profile_file: Path
    soul_file: Path
    settings_file: Path
    chapters_dir: Path
    pages_dir: Path
    dict_dir: Path
    memory_dir: Path
    workspace_dir: Path
    output_dir: Path
    drafts_dir: Path
    human_review_dir: Path
    exports_dir: Path
    stats_dir: Path
    repair_dir: Path
    manifest_file: Path
    ledger_file: Path
    full_plan_file: Path
    arc_file: Path
    thread_file: Path
    volume_file: Path
    rules_dir: Path
    constitution_file: Path
    framing_file: Path
    characters_file: Path
    world_file: Path
    templates_dir: Path
    versions_dir: Path
    context_manifests_dir: Path
    scripts_dir: Path
    world_model_file: Path
    memory_bank_file: Path
    workflow_file: Path
    published_file: Path
    sync_tracker_file: Path

    @property
    def canonical_naming(self) -> bool:
        return self.layout == "project-v2"

    def chapter_file(self, number: int, episode: str = "") -> Path:
        return self.chapters_dir / chapter_filename(number, episode, legacy=not self.canonical_naming)

    def legacy_chapter_file(self, number: int, episode: str = "") -> Path:
        """Return the historical chapter path for compatibility reads."""
        return self.chapters_dir / chapter_filename(number, episode, legacy=True)

    def existing_chapter_file(self, number: int, episode: str = "") -> Path:
        """Prefer the project's canonical path, then accept a legacy file."""
        canonical = self.chapter_file(number, episode)
        if canonical.exists() or not self.canonical_naming:
            return canonical
        legacy = self.legacy_chapter_file(number, episode)
        return legacy if legacy.exists() else canonical

    def chapter_stem(self, number: int, episode: str = "") -> str:
        if self.canonical_naming:
            return chapter_key(number, episode)
        suffix = str(episode or "").lower()
        return f"ch{number:03d}{suffix}"

    def quality_file(self, number: int, episode: str = "") -> Path:
        return self.stats_dir / quality_filename(number, episode, legacy=not self.canonical_naming)

    def review_file(self, number: int, episode: str = "") -> Path:
        return self.human_review_dir / review_filename(number, episode, legacy=not self.canonical_naming)

    def context_manifest_file(self, number: int) -> Path:
        return self.context_manifests_dir / context_manifest_filename(number, legacy=not self.canonical_naming)

    def version_file(self, number: int, label: str, timestamp: str, episode: str = "") -> Path:
        """Build an attributable version filename for this project's layout."""
        stem = self.chapter_stem(number, episode)
        if self.canonical_naming:
            return self.versions_dir / f"{stem}__{label}-{timestamp}.nwd"
        return self.versions_dir / f"{stem}_{timestamp}_{label}.nwd"

    def comparison_file(self, number: int, episode: str = "") -> Path:
        stem = self.chapter_stem(number, episode)
        return self.versions_dir / (
            f"{stem}__comparison.json" if self.canonical_naming
            else f"{stem}_comparison.json"
        )

    @property
    def profile(self) -> Dict[str, Any]:
        data = _read_json(self.profile_file, {})
        return data if isinstance(data, dict) else {}

    @property
    def title(self) -> str:
        return str(self.profile.get("title") or self.display_name)

    @property
    def genre(self) -> str:
        return str(self.profile.get("genre") or "未定义类型")

    @property
    def style_profile(self) -> Dict[str, Any]:
        value = self.profile.get("style_profile", {})
        return value if isinstance(value, dict) else {}

    def ensure_dirs(self) -> None:
        for path in (
            self.chapters_dir, self.pages_dir, self.dict_dir, self.memory_dir,
            self.workspace_dir, self.output_dir, self.drafts_dir, self.exports_dir,
            self.stats_dir, self.repair_dir, self.rules_dir, self.templates_dir,
            self.versions_dir, self.context_manifests_dir, self.human_review_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)

    def describe(self) -> Dict[str, Any]:
        return {
            "project_id": self.project_id,
            "display_name": self.display_name,
            "title": self.title,
            "genre": self.genre,
            "theme": self.profile.get("theme", ""),
            "style_profile": self.style_profile,
            "layout": self.layout,
            "project_root": str(self.project_root),
            "profile_file": str(self.profile_file),
            "chapters_dir": str(self.chapters_dir),
            "output_dir": str(self.output_dir),
            "drafts_dir": str(self.drafts_dir),
            "human_review_dir": str(self.human_review_dir),
            "canonical_naming": self.canonical_naming,
        }


def _context_from_record(project_id: str, record: Dict[str, Any]) -> ProjectContext:
    raw_root = Path(str(record.get("root", ".")))
    project_root = raw_root if raw_root.is_absolute() else (REPOSITORY_ROOT / raw_root)
    project_root = project_root.resolve()
    layout = str(record.get("layout", "project-v2"))

    if layout == "legacy-root":
        build = project_root / "build"
        profile_file = project_root / "project.profile.json"
        soul_file = project_root / "novel.SOUL.md"
        settings_file = build / "settings.json"
        chapters_dir = build / "content" / "chapters"
        pages_dir = build / "pages"
        dict_dir = build / "dict"
        memory_dir = build / "memory"
        workspace_dir = build / "workspace"
        output_dir = build / "output"
        drafts_dir = project_root / "drafts"
        human_review_dir = drafts_dir / "human_review"
        exports_dir = output_dir / "exports"
        stats_dir = output_dir / "stats"
        repair_dir = output_dir / "repair"
        rules_dir = project_root / "build" / "rules"
        constitution_file = rules_dir / "constitution.json"
        framing_file = pages_dir / "framing.json"
        characters_file = dict_dir / "characters.json"
        world_file = dict_dir / "world.json"
        templates_dir = build / "templates"
        versions_dir = output_dir / "versions"
        context_manifests_dir = workspace_dir / "context_manifests"
        scripts_dir = project_root / "build" / "scripts"
        world_model_file = build / "world_model" / "world_model.json"
        memory_bank_file = workspace_dir / "memory_bank.json"
        workflow_file = workspace_dir / ".workflow_tracker.json"
        published_file = workspace_dir / ".published_versions.json"
        sync_tracker_file = workspace_dir / ".sync_tracker.json"
    elif layout == "project-v2":
        profile_file = project_root / "config" / f"project.{project_id}.json"
        soul_file = project_root / "config" / f"soul.{project_id}.md"
        settings_file = project_root / "config" / f"settings.{project_id}.json"
        chapters_dir = project_root / "content" / "chapters"
        pages_dir = project_root / "planning"
        dict_dir = project_root / "world"
        memory_dir = project_root / "memory"
        workspace_dir = project_root / "workspace"
        output_dir = project_root / "output"
        drafts_dir = project_root / "drafts"
        exports_dir = output_dir / "exports" / project_id
        stats_dir = output_dir / "stats" / project_id
        repair_dir = output_dir / "repair" / project_id
        rules_dir = project_root / "rules"
        constitution_file = rules_dir / f"{project_id}__constitution.json"
        framing_file = pages_dir / f"{project_id}__framing.json"
        characters_file = dict_dir / f"{project_id}__characters.json"
        world_file = dict_dir / f"{project_id}__world.json"
        templates_dir = project_root / "templates" / project_id
        versions_dir = output_dir / "versions" / project_id
        context_manifests_dir = workspace_dir / "context" / project_id
        scripts_dir = REPOSITORY_ROOT / "build" / "scripts"
        world_model_file = dict_dir / f"{project_id}__world-model.json"
        human_review_dir = drafts_dir / "human-review" / project_id
        memory_bank_file = workspace_dir / f"{project_id}__memory-bank.json"
        workflow_file = workspace_dir / f"{project_id}__workflow.json"
        published_file = workspace_dir / f"{project_id}__published.json"
        sync_tracker_file = workspace_dir / f"{project_id}__sync-tracker.json"
    else:
        profile_file = project_root / "project.json"
        soul_file = project_root / "config" / "soul.md"
        settings_file = project_root / "config" / "settings.json"
        chapters_dir = project_root / "content" / "chapters"
        pages_dir = project_root / "planning"
        dict_dir = project_root / "world"
        memory_dir = project_root / "memory"
        workspace_dir = project_root / "workspace"
        output_dir = project_root / "output"
        drafts_dir = project_root / "drafts"
        human_review_dir = drafts_dir / "human_review"
        exports_dir = output_dir / "exports"
        stats_dir = output_dir / "stats"
        repair_dir = output_dir / "repair"
        rules_dir = project_root / "rules"
        constitution_file = rules_dir / "constitution.json"
        framing_file = pages_dir / "framing.json"
        characters_file = dict_dir / "characters.json"
        world_file = dict_dir / "world.json"
        templates_dir = project_root / "templates"
        versions_dir = output_dir / "versions"
        context_manifests_dir = workspace_dir / "context_manifests"
        scripts_dir = REPOSITORY_ROOT / "build" / "scripts"
        world_model_file = dict_dir / "world_model.json"
        memory_bank_file = workspace_dir / "memory_bank.json"
        workflow_file = workspace_dir / ".workflow_tracker.json"
        published_file = workspace_dir / ".published_versions.json"
        sync_tracker_file = workspace_dir / ".sync_tracker.json"

    return ProjectContext(
        project_id=project_id,
        project_root=project_root,
        display_name=str(record.get("display_name") or project_id),
        layout=layout,
        profile_file=profile_file,
        soul_file=soul_file,
        settings_file=settings_file,
        chapters_dir=chapters_dir,
        pages_dir=pages_dir,
        dict_dir=dict_dir,
        memory_dir=memory_dir,
        workspace_dir=workspace_dir,
        output_dir=output_dir,
        drafts_dir=drafts_dir,
        human_review_dir=human_review_dir,
        exports_dir=exports_dir,
        stats_dir=stats_dir,
        repair_dir=repair_dir,
        manifest_file=pages_dir / (f"{project_id}__story-plan-manifest.json" if layout == "project-v2" else "story-plan-manifest.json"),
        ledger_file=memory_dir / "longterm" / (f"{project_id}__foreshadowing-ledger.json" if layout == "project-v2" else "foreshadowing-ledger.json"),
        full_plan_file=pages_dir / (f"{project_id}__full-book-chapter-plan.json" if layout == "project-v2" else "full-book-chapter-plan.json"),
        arc_file=pages_dir / (f"{project_id}__arc-outline.json" if layout == "project-v2" else "arc-outline.json"),
        thread_file=pages_dir / (f"{project_id}__plot-threads.json" if layout == "project-v2" else "plot-threads.json"),
        volume_file=pages_dir / (f"{project_id}__volume-outline.json" if layout == "project-v2" else "volume-outline.json"),
        rules_dir=rules_dir,
        constitution_file=constitution_file,
        framing_file=framing_file,
        characters_file=characters_file,
        world_file=world_file,
        templates_dir=templates_dir,
        versions_dir=versions_dir,
        context_manifests_dir=context_manifests_dir,
        scripts_dir=scripts_dir,
        world_model_file=world_model_file,
        memory_bank_file=memory_bank_file,
        workflow_file=workflow_file,
        published_file=published_file,
        sync_tracker_file=sync_tracker_file,
    )


def resolve_context(
    project_id: Optional[str] = None,
    *,
    project_root: Optional[str | Path] = None,
    create_registry: bool = True,
) -> ProjectContext:
    registry = load_registry() if create_registry else default_registry()
    if project_root is not None:
        root = Path(project_root).resolve()
        if project_id:
            selected_id = _safe_id(project_id)
            selected_record = registry.get("projects", {}).get(selected_id)
            if isinstance(selected_record, dict):
                selected_root = Path(str(selected_record.get("root", ".")))
                selected_root = selected_root if selected_root.is_absolute() else REPOSITORY_ROOT / selected_root
                if selected_root.resolve() != root:
                    raise ValueError(
                        f"project_id={selected_id} 与 project_root={root} 不匹配"
                    )
        for candidate_id, record in registry.get("projects", {}).items():
            candidate_root = Path(str(record.get("root", ".")))
            candidate_root = candidate_root if candidate_root.is_absolute() else REPOSITORY_ROOT / candidate_root
            if candidate_root.resolve() == root:
                return _context_from_record(candidate_id, record)
        project_id = project_id or _safe_id(root.name)
        return _context_from_record(project_id, {
            "project_id": project_id,
            "display_name": project_id,
            "root": str(root),
            "layout": "project-v1",
        })

    selected = project_id or os.environ.get("NOVEL_PROJECT_ID", "").strip()
    if not selected:
        legacy_root = os.environ.get("NOVEL_PROJECT_ROOT", "").strip()
        if legacy_root:
            return resolve_context(project_root=legacy_root, create_registry=create_registry)
        selected = DEFAULT_WORKSPACE_ID
    selected = _safe_id(selected)
    record = registry.get("projects", {}).get(selected)
    if not isinstance(record, dict):
        raise KeyError(f"未知 project_id={selected}；请先创建或注册项目。")
    return _context_from_record(selected, record)


def register_project(
    project_id: str,
    display_name: str,
    *,
    title: Optional[str] = None,
    genre: str = "未定义类型",
    theme: str = "",
    style_profile: Optional[Dict[str, Any]] = None,
    root: Optional[str | Path] = None,
) -> ProjectContext:
    project_id = _safe_id(project_id)
    registry = load_registry()
    projects = registry.setdefault("projects", {})
    if project_id in projects:
        raise FileExistsError(f"项目已存在：{project_id}")
    project_root = Path(root).resolve() if root else (REPOSITORY_ROOT / "projects" / project_id).resolve()
    projects[project_id] = {
        "project_id": project_id,
        "display_name": display_name,
        "root": str(project_root.relative_to(REPOSITORY_ROOT)).replace("\\", "/")
        if project_root.is_relative_to(REPOSITORY_ROOT) else str(project_root),
        "layout": "project-v2",
        "status": "active",
    }
    save_registry(registry)
    context = _context_from_record(project_id, projects[project_id])
    context.ensure_dirs()
    _write_json(context.profile_file, {
        "schema_version": "project-profile-v2",
        "project_id": project_id,
        "title": title or display_name,
        "display_name": display_name,
        "genre": genre,
        "theme": theme,
        "style_profile": style_profile or {
            "voice": "",
            "pacing": "",
            "sentence_texture": "",
            "dialogue_ratio": "",
            "taboos": [],
            "signature_motifs": [],
        },
        "pipeline_contract": {
            "canon_fields": ["core", "character_choice", "causal_result", "thread_obligations"],
            "style_fields": ["voice", "pacing", "sentence_texture", "dialogue_ratio", "taboos"],
            "output_fields": ["chapters", "plans", "memory", "reviews", "exports", "drafts"],
        },
        "naming_contract": {
            "layout": "project-v2",
            "chapter_pattern": "chapter-0001[ab].nwd",
            "quality_pattern": "chapter-0001[ab].quality.json",
            "review_pattern": "chapter-0001[ab].human-review.docx",
            "project_artifact_prefix": f"p-{project_id}__",
        },
    })
    context.soul_file.parent.mkdir(parents=True, exist_ok=True)
    if not context.soul_file.exists():
        context.soul_file.write_text(
            f"# {display_name}\n\n主题：{theme}\n类型：{genre}\n\n请以 project_id={project_id} 为唯一作品上下文。\n",
            encoding="utf-8",
        )
    if not context.settings_file.exists():
        _write_json(context.settings_file, {
            "schema_version": "project-settings-v2",
            "project_id": project_id,
            "settings": {
                "project": title or display_name,
                "genre": genre,
                "theme": theme,
            },
        })
    return context


def list_projects() -> list[Dict[str, Any]]:
    registry = load_registry()
    result = []
    for project_id, record in registry.get("projects", {}).items():
        context = _context_from_record(project_id, record)
        result.append({**record, "resolved_root": str(context.project_root), "title": context.title})
    return result
