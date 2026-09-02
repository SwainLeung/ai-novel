# New Novel Studio

`build/new_novel_studio/` is a separate local UI for creating and opening multiple new novels. It runs on `127.0.0.1:8766`; the legacy Dashboard stays on `127.0.0.1:8765` and is linked only as a compatibility workspace.

The studio reads the project registry and creates new records through `project_context.register_project`. It rejects `legacy-current` and `workspace-default`, creates only `project-v2` workspaces under `projects/<project_id>/`, and shows the project root for each opened workspace. Browser-side multiple-open state is limited to project IDs in local storage; it does not merge manuscripts, canon, or legacy Dashboard state.

The creation panel is a five-step guided flow: creative positioning, creative recommendation and selection, world-building and power systems, construction targets, and review. In addition to the project profile, it atomically persists `planning/<project_id>__creation-brief.json`. The brief is explicitly `candidate` and `not_canon`; human review is required before it can influence a planning manifest, prose, canon, or publication.

After the initial positioning step, the studio calls its local `/api/creative-recommendations` endpoint. It returns explainable, `candidate / not_canon` options for an opening hook, world pressure, protagonist drive, central conflict, and signature motif. Selecting one option fills the related seed field and persists that explicit selection in the creation brief. The recommender does not call an external model.

The guided flow also includes a dedicated world-building and power-system step. It stores a candidate world order, factions, power source, progression, costs, limitations, and explicitly selected local candidates in both the creation brief and `world/<project_id>__world-setup-candidate.json`. This data is never promoted to canon automatically.

Start it by double-clicking `build/new_novel_studio/start_new_novel_studio.bat`. To create a Desktop shortcut, run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File D:\AI novel\build\new_novel_studio\install_desktop_shortcut.ps1
```

The generic shortcut opens the New Book Dashboard landing page. For one-click activation of a specific new book, create a per-project Desktop shortcut:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File D:\AI novel\build\new_novel_studio\install_project_dashboard_shortcut.ps1 -ProjectId nd260830
```

It opens `/?project=nd260830`, which loads that project's creation brief and candidate world setup into the activated-project dashboard summary. Only `project-v2` projects can be activated there.

For a full peer writing Dashboard that uses the same `build/dashboard/server.py` logic as the legacy Dashboard, install the project Dashboard shortcut instead:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File D:\AI novel\build\dashboard\install_project_dashboard_shortcut.ps1 -ProjectId nd260830
```

This prepares `workspace/<project_id>__dashboard-runtime.json` and `workspace/<project_id>__dashboard-db.json`, assigns a project-specific port starting at `8767`, and launches the dashboard using the system Python environment. The project-v2 NovelDB mapping points only to that project's chapters, world, planning, workflow, memory, stats, and export files; `legacy-current` remains on port `8765` and never shares those stores.

The launcher reuses an existing listener on port 8766, otherwise starts the server hidden and opens the browser. Verify with:

```powershell
python build/scripts/test_new_novel_studio.py
```
