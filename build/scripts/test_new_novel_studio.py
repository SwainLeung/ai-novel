#!/usr/bin/env python3
"""Focused checks for the isolated multi-project new novel studio."""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
STUDIO = ROOT / "new_novel_studio"
sys.path[:0] = [str(SCRIPTS), str(STUDIO)]

import project_context
from server import create_project, create_server, creative_recommendations, list_project_summaries, project_details, world_power_recommendations


def with_test_registry(temp: Path):
    original_root = project_context.REPOSITORY_ROOT
    original_registry = project_context.REGISTRY_FILE
    project_context.REPOSITORY_ROOT = temp
    project_context.REGISTRY_FILE = temp / "projects" / "registry.json"
    return original_root, original_registry


def restore_registry(original_root: Path, original_registry: Path) -> None:
    project_context.REPOSITORY_ROOT = original_root
    project_context.REGISTRY_FILE = original_registry


def test_create_project_isolated_from_legacy() -> None:
    with tempfile.TemporaryDirectory() as raw:
        temp = Path(raw)
        original_root, original_registry = with_test_registry(temp)
        try:
            created = create_project({
                "project_id": "glass-city", "title": "Glass City", "genre": "mystery", "theme": "identity",
                "premise": "A courier finds a city that remembers every lie.", "protagonist_name": "Mira",
                "protagonist_goal": "Find her vanished brother", "world_setting": "A flooded vertical city",
                "central_conflict": "Memory can be purchased but not returned", "planned_volumes": "6",
                "chapters_per_volume": "18", "target_words_per_chapter": "2800", "taboos": "romance; prophecy",
                "creative_selections": json.dumps({"choices": [{"category": "opening_hook", "option_id": "hook-evidence"}]}),
                "world_rules": "Public rules mask resource control", "factions": "keepers, runners", "power_source": "contracts",
                "power_levels": "sense > use > master", "power_cost": "lost memories", "power_limit": "one use per day",
                "world_power_selections": json.dumps({"choices": [{"category": "power_source", "option_id": "source-contract"}]}),
            })
            assert created["is_new_book_workspace"] is True
            assert created["is_legacy"] is False
            assert created["root"] == str(temp / "projects" / "glass-city")
            assert (temp / "projects" / "glass-city" / "config" / "project.glass-city.json").is_file()
            brief = json.loads(Path(created["creation_brief_path"]).read_text(encoding="utf-8"))
            assert brief["status"] == "candidate"
            assert brief["canon_status"] == "not_canon"
            assert brief["story_seed"]["protagonist_name"] == "Mira"
            assert brief["construction_targets"]["planned_volumes"] == 6
            assert brief["construction_targets"]["taboos"] == ["romance", "prophecy"]
            assert brief["creative_selection"]["status"] == "selected_candidate"
            assert brief["creative_selection"]["choices"][0]["option_id"] == "hook-evidence"
            assert brief["world_building"]["canon_status"] == "not_canon"
            assert brief["world_building"]["power_system"]["source"] == "contracts"
            world_candidate = json.loads(Path(created["world_candidate_path"]).read_text(encoding="utf-8"))
            assert world_candidate["status"] == "candidate"
            assert world_candidate["world_building"]["selected_candidates"]["choices"][0]["option_id"] == "source-contract"
            detail = project_details("glass-city")
            assert detail["project"]["project_id"] == "glass-city"
            assert detail["creation_brief"]["story_seed"]["protagonist_name"] == "Mira"
            assert detail["activation"]["dashboard_url"] == "/?project=glass-city"
            legacy = next(item for item in list_project_summaries() if item["project_id"] == "legacy-current")
            assert legacy["is_legacy"] is True
            try:
                create_project({"project_id": "legacy-current", "title": "Unsafe"})
            except ValueError as exc:
                assert "reserved" in str(exc)
            else:
                raise AssertionError("reserved legacy id must be rejected")
        finally:
            restore_registry(original_root, original_registry)


def test_http_api_creates_project_v2_only() -> None:
    with tempfile.TemporaryDirectory() as raw:
        temp = Path(raw)
        original_root, original_registry = with_test_registry(temp)
        server = create_server("127.0.0.1", 0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            port = server.server_address[1]
            request = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/projects",
                data=json.dumps({"project_id": "night-train", "title": "Night Train"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=5) as response:
                payload = json.loads(response.read())
            assert payload["project"]["project_id"] == "night-train"
            assert payload["project"]["is_new_book_workspace"] is True
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/projects", timeout=5) as response:
                projects = json.loads(response.read())["projects"]
            assert any(item["project_id"] == "night-train" for item in projects)
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/projects/night-train", timeout=5) as response:
                detail = json.loads(response.read())
            assert detail["activation"]["project_id"] == "night-train"
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
            restore_registry(original_root, original_registry)


def test_creative_recommendations_are_local_candidates_and_api_selectable() -> None:
    recommended = creative_recommendations({"title": "Glass City", "genre": "科幻惊悚", "theme": "identity", "target_audience": "adult"})
    assert recommended["source"] == "local-explainable-recommendation-v1"
    assert recommended["candidate_status"] == "candidate"
    assert recommended["canon_status"] == "not_canon"
    assert len(recommended["categories"]) == 5
    assert recommended["categories"][0]["options"][0]["apply"]

    server = create_server("127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = server.server_address[1]
        request = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/creative-recommendations",
            data=json.dumps({"title": "Glass City", "genre": "悬疑"}).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST",
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            payload = json.loads(response.read())
        assert payload["categories"][0]["id"] == "opening_hook"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_world_power_recommendations_are_candidate_only() -> None:
    recommended = world_power_recommendations({"genre": "东方奇幻", "theme": "选择与代价"})
    assert recommended["source"] == "local-explainable-world-power-recommendation-v1"
    assert recommended["candidate_status"] == "candidate"
    assert recommended["canon_status"] == "not_canon"
    assert {item["id"] for item in recommended["categories"]} == {"world_order", "power_source", "power_cost", "power_progression"}


if __name__ == "__main__":
    test_create_project_isolated_from_legacy()
    test_http_api_creates_project_v2_only()
    test_creative_recommendations_are_local_candidates_and_api_selectable()
    test_world_power_recommendations_are_candidate_only()
    print("new_novel_studio=PASS")
