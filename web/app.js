(() => {
  "use strict";

  const host = window.fantarealExtension;
  const state = { mode: "general", file: null };
  const $ = (selector) => document.querySelector(selector);
  const elements = {
    status: $("#host-status"),
    title: $("#input-title"),
    hint: $("#input-hint"),
    pick: $("#pick-button"),
    fileCard: $("#file-card"),
    fileName: $("#file-name"),
    fileSize: $("#file-size"),
    convert: $("#convert-button"),
    error: $("#error"),
    warning: $("#warning"),
    empty: $("#empty-state"),
    summary: $("#summary"),
    artifacts: $("#artifacts"),
    count: $("#result-count"),
    preview: $("#preview"),
    previewImage: $("#preview-image")
  };

  function setMessage(element, message) {
    element.textContent = message || "";
    element.hidden = !message;
  }

  function formatBytes(bytes) {
    if (!Number.isFinite(bytes)) return "";
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  }

  function modeConfig() {
    if (state.mode === "worldbook") {
      return { title: "选择 Lorebook JSON", accept: ["application/json", ".json", ".jsonc"] };
    }
    return {
      title: state.mode === "role" ? "选择纯角色卡 PNG" : "选择 SillyTavern PNG",
      accept: ["image/png"]
    };
  }

  function resetResult() {
    elements.empty.hidden = false;
    elements.summary.hidden = true;
    elements.artifacts.replaceChildren();
    elements.count.textContent = "0 artifacts";
    elements.preview.hidden = true;
    setMessage(elements.error, "");
    setMessage(elements.warning, "");
  }

  function selectMode(mode) {
    state.mode = mode;
    state.file = null;
    document.querySelectorAll(".tab").forEach((tab) => {
      tab.classList.toggle("active", tab.dataset.mode === mode);
    });
    const config = modeConfig();
    elements.title.textContent = config.title;
    elements.fileCard.hidden = true;
    resetResult();
  }

  async function pickInput() {
    if (!host) {
      setMessage(elements.error, "当前页面没有连接 Fantareal Extension Host，不能读取本地文件。");
      return;
    }
    setMessage(elements.error, "");
    try {
      const file = await host.pickInput({ accept: modeConfig().accept });
      if (!file) return;
      state.file = file;
      elements.fileName.textContent = file.name || file.path;
      elements.fileSize.textContent = formatBytes(Number(file.size));
      elements.fileCard.hidden = false;
      resetResult();
    } catch (error) {
      setMessage(elements.error, error.message || String(error));
    }
  }

  function renderSummary(result) {
    const parts = [];
    if (result.entryCount !== undefined) parts.push(`<strong>${result.entryCount}</strong> 条世界书记录`);
    if (result.tavernSpec) parts.push(`SillyTavern ${result.tavernSpec} ${result.tavernSpecVersion || ""}`);
    if (Array.isArray(result.sections)) {
      const available = result.sections.filter((section) => section.hasContent);
      parts.push(`<strong>${available.length}</strong> 类可识别内容`);
    }
    elements.summary.innerHTML = parts.join(" · ") || "转换已完成。";
    elements.summary.hidden = false;
  }

  function warningText(result) {
    const warnings = {
      empty_card: "没有检测到可转换的角色卡或世界书内容。",
      empty_worldbook: "世界书中没有可转换的 entries。",
      additional_content: "角色卡还包含其他内容，建议使用通用转换。",
      worldbook_or_extension_only: "没有足够的角色信息，但检测到了世界书或 extension 数据。"
    };
    return warnings[result.warning] || (result.warning ? String(result.warning) : "");
  }

  function renderArtifacts(artifacts) {
    elements.artifacts.replaceChildren();
    artifacts.forEach((artifact) => {
      const item = document.createElement("article");
      item.className = "artifact";
      const copy = document.createElement("div");
      const name = document.createElement("strong");
      name.textContent = artifact.suggestedName;
      const kind = document.createElement("small");
      kind.textContent = artifact.kind;
      copy.append(name, kind);
      const publish = document.createElement("button");
      publish.type = "button";
      publish.textContent = artifact.kind.startsWith("fantareal.") ? "导入 Fantareal" : "另存为";
      publish.addEventListener("click", async () => {
        publish.disabled = true;
        try {
          await host.publishArtifact(artifact);
          publish.textContent = "已提交";
        } catch (error) {
          setMessage(elements.error, error.message || String(error));
          publish.disabled = false;
        }
      });
      item.append(copy, publish);
      elements.artifacts.append(item);
    });
    elements.count.textContent = `${artifacts.length} artifacts`;
  }

  async function convert() {
    if (!host || !state.file) return;
    elements.convert.disabled = true;
    elements.convert.textContent = "转换中…";
    setMessage(elements.error, "");
    try {
      const method = state.mode === "worldbook" ? "converter.convertWorldbook" : "converter.convertCard";
      const params = state.mode === "worldbook"
        ? { input: state.file.path }
        : { input: state.file.path, mode: state.mode };
      const result = await host.invoke(method, params);
      elements.empty.hidden = true;
      renderSummary(result);
      renderArtifacts(Array.isArray(result.artifacts) ? result.artifacts : []);
      setMessage(elements.warning, warningText(result));
      if (state.file.previewUrl && state.mode !== "worldbook") {
        elements.previewImage.src = state.file.previewUrl;
        elements.preview.hidden = false;
      }
    } catch (error) {
      setMessage(elements.error, error.message || String(error));
    } finally {
      elements.convert.disabled = false;
      elements.convert.textContent = "开始转换";
    }
  }

  document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => selectMode(tab.dataset.mode));
  });
  elements.pick.addEventListener("click", pickInput);
  elements.convert.addEventListener("click", convert);

  if (host) {
    elements.status.textContent = "已连接宿主";
    elements.status.classList.add("ready");
  } else {
    elements.status.textContent = "仅预览模式";
  }
})();
