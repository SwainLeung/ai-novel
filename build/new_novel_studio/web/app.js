const state = {
  projects: [],
  step: 1,
  recommendations: null,
  creativeSelections: {},
  worldRecommendations: null,
  worldSelections: {},
  activeProjectId: new URLSearchParams(window.location.search).get("project") || localStorage.getItem("newNovelStudio.activeProjectId") || "",
  activeProjectDetails: null,
  openIds: new Set(JSON.parse(localStorage.getItem("newNovelStudio.openIds") || "[]")),
};

const $ = (selector) => document.querySelector(selector);
const form = $("#create-form");
const fields = (name) => form.elements.namedItem(name);

function escapeHtml(value) {
  return String(value || "").replace(/[&<>'"]/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;" }[char]));
}

function showMessage(message, isError = false) {
  const element = $("#form-message");
  element.textContent = message;
  element.classList.toggle("error", isError);
}

function saveOpenIds() {
  localStorage.setItem("newNovelStudio.openIds", JSON.stringify([...state.openIds]));
}

function projectById(projectId) {
  return state.projects.find((project) => project.project_id === projectId);
}

function updateProjectUrl(projectId = "") {
  const url = new URL(window.location.href);
  if (projectId) url.searchParams.set("project", projectId);
  else url.searchParams.delete("project");
  window.history.replaceState({}, "", url);
}

function detailValue(value, fallback = "尚未设置") {
  return escapeHtml(String(value || "").trim() || fallback);
}

function renderActiveProject() {
  const container = $("#active-project-dashboard");
  const detail = state.activeProjectDetails;
  if (!detail) {
    container.hidden = true;
    return;
  }
  const project = detail.project;
  const brief = detail.creation_brief || {};
  const overview = brief.overview || {};
  const seed = brief.story_seed || {};
  const world = brief.world_building || {};
  const power = world.power_system || {};
  $("#active-project-title").textContent = project.title;
  $("#active-project-meta").textContent = `${project.project_id} · ${project.genre || overview.genre || "未定义题材"} · ${detail.activation.isolation}`;
  $("#active-project-summary").innerHTML = [
    ["主角", `<strong>${detailValue(seed.protagonist_name)}</strong><p>${detailValue(seed.protagonist_goal)}</p>`, ""],
    ["创建状态", `<strong>${detailValue(brief.status)}</strong><p>${detailValue(brief.canon_status)}</p>`, ""],
    ["力量体系", `<strong>${detailValue(power.source)}</strong><p>${detailValue(power.levels)}</p>`, "wide"],
    ["世界规则", `<p>${detailValue(world.world_rules)}</p>`, "wide"],
    ["当前边界", `<p>${detailValue(brief.review_boundary)}</p>`, "wide"],
  ].map(([label, body, className]) => `<article class="active-summary-card ${className}"><span>${label}</span>${body}</article>`).join("");
  container.hidden = false;
}

async function activateProject(projectId) {
  const project = projectById(projectId);
  if (!project?.is_new_book_workspace) throw new Error("只能在新书 Dashboard 激活 project-v2 项目");
  const response = await fetch(`/api/projects/${encodeURIComponent(projectId)}`);
  const detail = await response.json();
  if (!response.ok) throw new Error(detail.error || "无法加载项目 Dashboard");
  state.activeProjectId = projectId;
  state.activeProjectDetails = detail;
  state.openIds.add(projectId);
  localStorage.setItem("newNovelStudio.activeProjectId", projectId);
  saveOpenIds();
  updateProjectUrl(projectId);
  renderOpenProjects();
  renderActiveProject();
}

function deactivateProject() {
  state.activeProjectId = "";
  state.activeProjectDetails = null;
  localStorage.removeItem("newNovelStudio.activeProjectId");
  updateProjectUrl();
  renderActiveProject();
}

function formData() {
  return Object.fromEntries(new FormData(form));
}

function syncCreativeSelections() {
  fields("creative_selections").value = JSON.stringify({ choices: Object.values(state.creativeSelections) });
}

function syncWorldSelections() {
  fields("world_power_selections").value = JSON.stringify({ choices: Object.values(state.worldSelections) });
}

function previewValue(value, fallback = "尚未填写") {
  return escapeHtml(String(value || "").trim() || fallback);
}

function renderPreview() {
  const data = formData();
  const targets = `${previewValue(data.planned_volumes, "10")} 卷 · ${previewValue(data.chapters_per_volume, "20")} 章/卷 · ${previewValue(data.target_words_per_chapter, "2500")} 字/章`;
  $("#creation-preview").innerHTML = [
    ["作品身份", `<strong>${previewValue(data.title)}</strong><p>${previewValue(data.project_id)} · ${previewValue(data.genre)} · ${previewValue(data.theme)}</p>`, ""],
    ["创作尺度", `<strong>${targets}</strong><p>${previewValue(data.pov)} · ${previewValue(data.pacing)} · 对话 ${previewValue(data.dialogue_ratio)}</p>`, ""],
    ["一句话卖点", `<p>${previewValue(data.premise)}</p>`, "wide"],
    ["故事种子", `<p><strong>${previewValue(data.protagonist_name)}</strong>：${previewValue(data.protagonist_goal)}</p><p>舞台：${previewValue(data.world_setting)}</p><p>冲突：${previewValue(data.central_conflict)}</p>`, "wide"],
    ["风格边界", `<p>语言：${previewValue(data.tone)}<br>禁止项：${previewValue(data.taboos, "无")}<br>意象：${previewValue(data.motifs, "未设定")}</p>`, "wide"],
    ["已遴选创意", `<p>${previewValue(Object.values(state.creativeSelections).map((choice) => `${choice.category_label}：${choice.title}`).join("；"), "尚未选择，仍可只使用手动填写内容")}</p>`, "wide"],
    ["世界观与力量体系", `<p>背景：${previewValue(data.era_context)}<br>规则：${previewValue(data.world_rules)}<br>势力：${previewValue(data.factions)}<br>力量：${previewValue(data.power_source)}<br>等级：${previewValue(data.power_levels)}<br>代价 / 限制：${previewValue(data.power_cost)} / ${previewValue(data.power_limit)}</p>`, "wide"],
    ["已遴选世界候选", `<p>${previewValue(Object.values(state.worldSelections).map((choice) => `${choice.category_label}：${choice.title}`).join("；"), "尚未选择，仍可只使用手动填写内容")}</p>`, "wide"],
  ].map(([label, body, className]) => `<article class="preview-card ${className}"><span>${label}</span>${body}</article>`).join("");
}

function applyCreativeChoice(choice) {
  Object.entries(choice.apply || {}).forEach(([fieldName, value]) => {
    const field = fields(fieldName);
    if (!field || !value) return;
    if (fieldName === "motifs" && field.value.trim() && !field.value.includes(value)) {
      field.value = `${field.value.trim()}, ${value}`;
    } else {
      field.value = value;
    }
  });
}

function renderRecommendations() {
  const container = $("#recommendation-list");
  if (!state.recommendations) {
    container.replaceChildren();
    return;
  }
  container.innerHTML = state.recommendations.categories.map((category) => `
    <section class="recommendation-group">
      <div class="recommendation-group-head"><h4>${escapeHtml(category.label)}</h4><p>${escapeHtml(category.reason)}</p></div>
      <div class="recommendation-options">
        ${category.options.map((option) => {
          const selected = state.creativeSelections[category.id]?.option_id === option.id;
          return `<button type="button" class="recommendation-option ${selected ? "selected" : ""}" data-category="${escapeHtml(category.id)}" data-option="${escapeHtml(option.id)}"><strong>${escapeHtml(option.title)}</strong><small>${escapeHtml(option.detail)}</small></button>`;
        }).join("")}
      </div>
    </section>
  `).join("");
  container.querySelectorAll(".recommendation-option").forEach((button) => {
    button.addEventListener("click", () => {
      const category = state.recommendations.categories.find((item) => item.id === button.dataset.category);
      const option = category?.options.find((item) => item.id === button.dataset.option);
      if (!category || !option) return;
      state.creativeSelections[category.id] = {
        category_id: category.id,
        category_label: category.label,
        option_id: option.id,
        title: option.title,
        detail: option.detail,
        apply: option.apply,
      };
      applyCreativeChoice(option);
      syncCreativeSelections();
      renderRecommendations();
      $("#recommendation-message").textContent = `已选择“${category.label} · ${option.title}”，并回填相关故事种子。`;
    });
  });
}

async function requestRecommendations() {
  const button = $("#recommend-button");
  const message = $("#recommendation-message");
  button.disabled = true;
  message.textContent = "正在根据已选关键要素生成本地候选…";
  try {
    const response = await fetch("/api/creative-recommendations", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(formData()),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "创意推荐生成失败");
    state.recommendations = result;
    state.creativeSelections = {};
    syncCreativeSelections();
    renderRecommendations();
    message.textContent = "候选已生成：每类至多选一项，也可以不选，继续手动填写。";
  } catch (error) {
    message.textContent = error.message || "创意推荐生成失败，可继续手动填写。";
  } finally {
    button.disabled = false;
  }
}

function applyWorldChoice(choice) {
  Object.entries(choice.apply || {}).forEach(([fieldName, value]) => {
    const field = fields(fieldName);
    if (!field || !value) return;
    if (fieldName === "factions" && field.value.trim() && !field.value.includes(value)) {
      field.value = `${field.value.trim()}, ${value}`;
    } else {
      field.value = value;
    }
  });
}

function renderWorldRecommendations() {
  const container = $("#world-recommendation-list");
  if (!state.worldRecommendations) {
    container.replaceChildren();
    return;
  }
  container.innerHTML = state.worldRecommendations.categories.map((category) => `
    <section class="recommendation-group">
      <div class="recommendation-group-head"><h4>${escapeHtml(category.label)}</h4><p>${escapeHtml(category.reason)}</p></div>
      <div class="recommendation-options">
        ${category.options.map((option) => {
          const selected = state.worldSelections[category.id]?.option_id === option.id;
          return `<button type="button" class="recommendation-option ${selected ? "selected" : ""}" data-world-category="${escapeHtml(category.id)}" data-world-option="${escapeHtml(option.id)}"><strong>${escapeHtml(option.title)}</strong><small>${escapeHtml(option.detail)}</small></button>`;
        }).join("")}
      </div>
    </section>
  `).join("");
  container.querySelectorAll(".recommendation-option").forEach((button) => {
    button.addEventListener("click", () => {
      const category = state.worldRecommendations.categories.find((item) => item.id === button.dataset.worldCategory);
      const option = category?.options.find((item) => item.id === button.dataset.worldOption);
      if (!category || !option) return;
      state.worldSelections[category.id] = {
        category_id: category.id,
        category_label: category.label,
        option_id: option.id,
        title: option.title,
        detail: option.detail,
        apply: option.apply,
      };
      applyWorldChoice(option);
      syncWorldSelections();
      renderWorldRecommendations();
      $("#world-recommendation-message").textContent = `已选择“${category.label} · ${option.title}”，并回填世界观或力量体系字段。`;
    });
  });
}

async function requestWorldRecommendations() {
  const button = $("#world-recommend-button");
  const message = $("#world-recommendation-message");
  button.disabled = true;
  message.textContent = "正在根据题材、主题和已选故事种子生成本地候选…";
  try {
    const response = await fetch("/api/world-power-recommendations", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(formData()),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "世界与力量推荐生成失败");
    state.worldRecommendations = result;
    state.worldSelections = {};
    syncWorldSelections();
    renderWorldRecommendations();
    message.textContent = "候选已生成：每类至多选一项，也可以完全手动填写。";
  } catch (error) {
    message.textContent = error.message || "世界与力量推荐生成失败，可继续手动填写。";
  } finally {
    button.disabled = false;
  }
}

function setStep(step) {
  state.step = Math.max(1, Math.min(5, step));
  document.querySelectorAll(".wizard-step").forEach((section) => {
    section.hidden = Number(section.dataset.step) !== state.step;
  });
  document.querySelectorAll("[data-step-dot]").forEach((item) => {
    const itemStep = Number(item.dataset.stepDot);
    item.classList.toggle("active", itemStep === state.step);
    item.classList.toggle("done", itemStep < state.step);
  });
  $("#step-label").textContent = `第 ${state.step} / 5 步`;
  $("#previous-button").hidden = state.step === 1;
  $("#next-button").hidden = state.step === 5;
  $("#submit-button").hidden = state.step !== 5;
  $("#next-button").textContent = ["继续：创意推荐 →", "继续：世界与力量 →", "继续：构建参数 →", "继续：预览确认 →"][state.step - 1] || "";
  if (state.step === 5) renderPreview();
  showMessage("");
}

function validateCurrentStep() {
  const step = document.querySelector(`.wizard-step[data-step="${state.step}"]`);
  const required = [...step.querySelectorAll("input[required], textarea[required], select[required]")];
  return required.every((field) => field.reportValidity());
}

function renderOpenProjects() {
  const container = $("#open-projects");
  const projects = [...state.openIds].map(projectById).filter(Boolean);
  $("#open-count").textContent = String(projects.length);
  container.innerHTML = projects.length ? projects.map((project) => `
    <div class="open-item"><strong>${escapeHtml(project.title)}</strong><span>${escapeHtml(project.project_id)} · ${escapeHtml(project.root)}</span></div>
  `).join("") : '<p class="empty">创建后或从作品库中打开一本或多本新书。</p>';
}

async function copyProjectCommand(project) {
  const command = `python build\\scripts\\project_manager.py show ${project.project_id}`;
  try {
    await navigator.clipboard.writeText(command);
    showMessage(`已复制 ${project.project_id} 的项目命令。`);
  } catch {
    showMessage(`请复制此命令：${command}`);
  }
}

function renderLibrary() {
  const container = $("#project-library");
  const template = $("#project-template");
  container.replaceChildren();
  state.projects.forEach((project) => {
    const fragment = template.content.cloneNode(true);
    const card = fragment.querySelector(".project-card");
    card.classList.toggle("legacy", project.is_legacy || !project.is_new_book_workspace);
    fragment.querySelector(".project-status").textContent = project.is_legacy ? "旧书兼容" : project.is_new_book_workspace ? "新书构建域" : project.status;
    fragment.querySelector(".project-id").textContent = project.project_id;
    fragment.querySelector(".project-title").textContent = project.title;
    fragment.querySelector(".project-name").textContent = [project.display_name, project.genre, project.theme].filter(Boolean).join(" · ");
    fragment.querySelector(".project-root").textContent = project.root;
    const openButton = fragment.querySelector(".open-button");
    openButton.disabled = !project.is_new_book_workspace;
    openButton.textContent = project.is_legacy ? "仅旧书 Dashboard" : project.is_new_book_workspace ? "进入 Dashboard" : "未配置工作区";
    openButton.addEventListener("click", () => activateProject(project.project_id).catch((error) => showMessage(error.message, true)));
    fragment.querySelector(".copy-button").addEventListener("click", () => copyProjectCommand(project));
    container.append(fragment);
  });
}

async function refreshProjects() {
  const response = await fetch("/api/projects");
  if (!response.ok) throw new Error("无法读取项目注册表");
  state.projects = (await response.json()).projects;
  state.openIds = new Set([...state.openIds].filter((projectId) => projectById(projectId)?.is_new_book_workspace));
  if (state.activeProjectId && !projectById(state.activeProjectId)?.is_new_book_workspace) deactivateProject();
  saveOpenIds();
  renderLibrary();
  renderOpenProjects();
}

$("#next-button").addEventListener("click", async () => {
  if (!validateCurrentStep()) return;
  if (state.step === 1) await requestRecommendations();
  if (state.step === 2) await requestWorldRecommendations();
  setStep(state.step + 1);
});

$("#previous-button").addEventListener("click", () => setStep(state.step - 1));

document.querySelectorAll(".choice-chip").forEach((button) => {
  button.addEventListener("click", () => {
    fields("genre").value = button.dataset.genre || "";
    fields("tone").value = button.dataset.tone || fields("tone").value;
    document.querySelectorAll(".choice-chip").forEach((chip) => chip.classList.toggle("selected", chip === button));
  });
});

$("#recommend-button").addEventListener("click", () => requestRecommendations());
$("#world-recommend-button").addEventListener("click", () => requestWorldRecommendations());

form.addEventListener("input", () => {
  if (state.step === 4) renderPreview();
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (state.step !== 5) return;
  const payload = formData();
  showMessage("正在创建隔离项目与候选创建简报…");
  try {
    const response = await fetch("/api/projects", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "创建失败");
    await refreshProjects();
    await activateProject(result.project.project_id);
    $("#creation-result").hidden = false;
    $("#creation-result").innerHTML = `<h3>已建立独立工作区：${escapeHtml(result.project.title)}</h3><p>项目档案与候选创建简报已保存。下一步可在“当前打开的作品”中继续构建世界观、人物和规划；它们仍需人工审阅后才能进入正式链路。</p><code>${escapeHtml(result.project.creation_brief_path)}</code>`;
    form.reset();
    state.recommendations = null;
    state.creativeSelections = {};
    state.worldRecommendations = null;
    state.worldSelections = {};
    syncCreativeSelections();
    syncWorldSelections();
    renderRecommendations();
    renderWorldRecommendations();
    $("#recommendation-message").textContent = "完成第 1 步后，系统会自动生成第一组候选。你也可以在修改定位后重新生成。";
    $("#world-recommendation-message").textContent = "进入此步后会自动生成候选。你可以只选其中一部分，并继续手动调整。";
    setStep(1);
  } catch (error) {
    showMessage(error.message || "创建失败", true);
  }
});

$("#refresh-button").addEventListener("click", () => refreshProjects().catch((error) => showMessage(error.message, true)));
$("#active-scroll-button").addEventListener("click", () => $("#wizard-title").scrollIntoView({ behavior: "smooth", block: "start" }));
$("#deactivate-button").addEventListener("click", deactivateProject);

setStep(1);
refreshProjects()
  .then(() => state.activeProjectId ? activateProject(state.activeProjectId) : renderActiveProject())
  .catch((error) => { $("#project-library").innerHTML = `<p class="empty">${escapeHtml(error.message)}</p>`; });
