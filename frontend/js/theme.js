/**
 * RiceGuard AI appearance: color mode + background themes + custom color.
 */
(function (global) {
  const MODE_KEY = "riceguard_color_mode";
  const BG_KEY = "riceguard_bg_theme";
  const COLOR_KEY = "riceguard_bg_color";

  const BG_THEMES = [
    { id: "field", label: "Rice field", hint: "Photo backdrop" },
    { id: "meadow", label: "Meadow", hint: "Soft green mesh" },
    { id: "sunrise", label: "Sunrise", hint: "Warm gold haze" },
    { id: "mist", label: "Mist", hint: "Cool morning fog" },
    { id: "canopy", label: "Canopy", hint: "Deep forest cover" },
    { id: "plain", label: "Minimal", hint: "Clean solid wash" },
    { id: "custom", label: "Custom color", hint: "Pick any color" },
  ];

  const MODES = [
    { id: "light", label: "Light", icon: "☀️" },
    { id: "dark", label: "Dark", icon: "🌙" },
    { id: "system", label: "System", icon: "💻" },
  ];

  const PRESET_COLORS = ["#eef6ef", "#dff3e4", "#fff6db", "#e8f2f0", "#dbeafe", "#fce7f3", "#1a2e22", "#0f172a", "#3b1f0f", "#146c3a"];

  function safeGet(key, fallback) {
    try {
      return localStorage.getItem(key) || fallback;
    } catch (_) {
      return fallback;
    }
  }

  function safeSet(key, value) {
    try {
      localStorage.setItem(key, value);
    } catch (_) { /* ignore */ }
  }

  function getColorMode() {
    const mode = safeGet(MODE_KEY, "system");
    return MODES.some((m) => m.id === mode) ? mode : "system";
  }

  function getBgTheme() {
    const bg = safeGet(BG_KEY, "field");
    return BG_THEMES.some((t) => t.id === bg) ? bg : "field";
  }

  function getCustomBgColor() {
    const value = safeGet(COLOR_KEY, "#eef6ef");
    return /^#[0-9a-fA-F]{6}$/.test(value) ? value : "#eef6ef";
  }

  function systemPrefersDark() {
    return global.matchMedia && global.matchMedia("(prefers-color-scheme: dark)").matches;
  }

  function resolveTheme(mode) {
    const m = mode || getColorMode();
    if (m === "dark") return "dark";
    if (m === "light") return "light";
    return systemPrefersDark() ? "dark" : "light";
  }

  function applyTheme() {
    const mode = getColorMode();
    const bg = getBgTheme();
    const custom = getCustomBgColor();
    const resolved = resolveTheme(mode);
    const root = document.documentElement;
    root.setAttribute("data-color-mode", mode);
    root.setAttribute("data-theme", resolved);
    root.setAttribute("data-bg", bg);
    root.style.colorScheme = resolved;
    root.style.setProperty("--custom-bg", custom);
    syncThemeControls();
  }

  function setColorMode(mode) {
    if (!MODES.some((m) => m.id === mode)) return;
    safeSet(MODE_KEY, mode);
    applyTheme();
  }

  function setBgTheme(id) {
    if (!BG_THEMES.some((t) => t.id === id)) return;
    safeSet(BG_KEY, id);
    applyTheme();
  }

  function setCustomBgColor(color) {
    if (!/^#[0-9a-fA-F]{6}$/.test(color)) return;
    safeSet(COLOR_KEY, color);
    safeSet(BG_KEY, "custom");
    applyTheme();
  }

  function modeButtonsHTML() {
    const current = getColorMode();
    return MODES.map((m) => `
      <button type="button" class="theme-chip ${current === m.id ? "is-active" : ""}"
        data-theme-mode="${m.id}" aria-pressed="${current === m.id}">
        <span class="theme-chip-ico" aria-hidden="true">${m.icon}</span>
        <span>${m.label}</span>
      </button>`).join("");
  }

  function bgButtonsHTML() {
    const current = getBgTheme();
    return BG_THEMES.filter((t) => t.id !== "custom").map((t) => `
      <button type="button" class="bg-swatch bg-swatch--${t.id} ${current === t.id ? "is-active" : ""}"
        data-bg-theme="${t.id}" title="${t.label}" aria-pressed="${current === t.id}">
        <span class="bg-swatch-label">${t.label}</span>
        <span class="bg-swatch-hint">${t.hint}</span>
      </button>`).join("");
  }

  function customColorHTML() {
    const color = getCustomBgColor();
    const active = getBgTheme() === "custom" ? "is-active" : "";
    const presets = PRESET_COLORS.map((c) => `
      <button type="button" class="color-dot ${color === c && getBgTheme() === "custom" ? "is-active" : ""}"
        data-bg-color="${c}" style="--dot:${c}" title="${c}" aria-label="Background ${c}"></button>`).join("");
    return `
      <div class="custom-bg-panel ${active}">
        <div class="custom-bg-row">
          <label class="custom-bg-picker">
            <span>Custom color</span>
            <input type="color" data-bg-color-input value="${color}" aria-label="Pick background color" />
          </label>
          <input class="form-control custom-bg-hex" data-bg-color-hex value="${color}" maxlength="7" spellcheck="false" />
          <button type="button" class="btn btn-primary" data-bg-color-apply>Apply</button>
        </div>
        <div class="color-dot-row">${presets}</div>
      </div>`;
  }

  function appearancePanelHTML() {
    return `
      <section class="card appearance-card reveal">
        <div class="appearance-head">
          <div>
            <p class="kicker">Appearance</p>
            <h3>Customize look &amp; feel</h3>
            <p class="muted">Switch Light / Dark / System mode, choose a preset backdrop, or set any background color.</p>
          </div>
        </div>
        <div class="appearance-block">
          <h4>Color mode</h4>
          <div class="theme-mode-row" data-theme-modes>
            ${modeButtonsHTML()}
          </div>
        </div>
        <div class="appearance-block">
          <h4>Background theme</h4>
          <div class="bg-swatch-grid" data-bg-themes>
            ${bgButtonsHTML()}
          </div>
        </div>
        <div class="appearance-block">
          <h4>Custom background color</h4>
          ${customColorHTML()}
        </div>
      </section>`;
  }

  function popoverHTML() {
    return `
      <div class="theme-popover" id="themePopover" hidden>
        <div class="theme-popover-head">
          <strong>Theme &amp; background</strong>
          <button type="button" class="theme-popover-close" data-theme-close aria-label="Close">×</button>
        </div>
        <p class="theme-popover-label">Color mode</p>
        <div class="theme-mode-row" data-theme-modes>
          ${modeButtonsHTML()}
        </div>
        <p class="theme-popover-label">Background</p>
        <div class="bg-swatch-grid bg-swatch-grid--compact" data-bg-themes>
          ${bgButtonsHTML()}
        </div>
        <p class="theme-popover-label">Custom color</p>
        ${customColorHTML()}
      </div>`;
  }

  function syncThemeControls() {
    const mode = getColorMode();
    const bg = getBgTheme();
    const color = getCustomBgColor();
    document.querySelectorAll("[data-theme-mode]").forEach((btn) => {
      const on = btn.getAttribute("data-theme-mode") === mode;
      btn.classList.toggle("is-active", on);
      btn.setAttribute("aria-pressed", String(on));
    });
    document.querySelectorAll("[data-bg-theme]").forEach((btn) => {
      const on = btn.getAttribute("data-bg-theme") === bg;
      btn.classList.toggle("is-active", on);
      btn.setAttribute("aria-pressed", String(on));
    });
    document.querySelectorAll("[data-bg-color-input]").forEach((input) => { input.value = color; });
    document.querySelectorAll("[data-bg-color-hex]").forEach((input) => { input.value = color; });
    document.querySelectorAll(".custom-bg-panel").forEach((el) => {
      el.classList.toggle("is-active", bg === "custom");
    });
    document.querySelectorAll("[data-bg-color]").forEach((btn) => {
      btn.classList.toggle("is-active", bg === "custom" && btn.getAttribute("data-bg-color") === color);
    });
    const toggle = document.getElementById("themeToggle");
    if (toggle) {
      const resolved = resolveTheme(mode);
      toggle.setAttribute("aria-label", `Theme: ${mode} (${resolved})`);
      toggle.dataset.resolved = resolved;
      const label = toggle.querySelector(".theme-toggle-label");
      const icon = toggle.querySelector(".theme-toggle-ico");
      if (icon) icon.textContent = resolved === "dark" ? "🌙" : "☀️";
      if (label) label.textContent = "Theme";
    }
  }

  function bindColorControls(scope) {
    scope.querySelectorAll("[data-bg-color]").forEach((btn) => {
      btn.addEventListener("click", () => setCustomBgColor(btn.getAttribute("data-bg-color")));
    });
    scope.querySelectorAll("[data-bg-color-input]").forEach((input) => {
      input.addEventListener("input", () => setCustomBgColor(input.value));
    });
    scope.querySelectorAll("[data-bg-color-apply]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const hex = scope.querySelector("[data-bg-color-hex]")?.value?.trim();
        if (hex) setCustomBgColor(hex.startsWith("#") ? hex : `#${hex}`);
      });
    });
    scope.querySelectorAll("[data-bg-color-hex]").forEach((input) => {
      input.addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
          e.preventDefault();
          const hex = input.value.trim();
          setCustomBgColor(hex.startsWith("#") ? hex : `#${hex}`);
        }
      });
    });
  }

  function bindThemePanel(root) {
    const scope = root || document;
    scope.querySelectorAll("[data-theme-mode]").forEach((btn) => {
      btn.addEventListener("click", () => setColorMode(btn.getAttribute("data-theme-mode")));
    });
    scope.querySelectorAll("[data-bg-theme]").forEach((btn) => {
      btn.addEventListener("click", () => setBgTheme(btn.getAttribute("data-bg-theme")));
    });
    bindColorControls(scope);
  }

  function closePopover() {
    const pop = document.getElementById("themePopover");
    if (pop) pop.hidden = true;
    document.getElementById("themeToggle")?.setAttribute("aria-expanded", "false");
  }

  function togglePopover() {
    const pop = document.getElementById("themePopover");
    if (!pop) return;
    const open = pop.hidden;
    pop.hidden = !open;
    document.getElementById("themeToggle")?.setAttribute("aria-expanded", String(open));
  }

  function mountTopbarTheme(container) {
    if (!container || container.querySelector("#themeToggle")) return;
    const wrap = document.createElement("div");
    wrap.className = "theme-control";
    wrap.innerHTML = `
      <button type="button" class="theme-toggle-btn" id="themeToggle" aria-haspopup="true" aria-expanded="false" title="Customize theme">
        <span class="theme-toggle-ico" aria-hidden="true">☀️</span>
        <span class="theme-toggle-label">Theme</span>
      </button>
      ${popoverHTML()}
    `;
    container.prepend(wrap);
    wrap.querySelector("#themeToggle").addEventListener("click", (e) => {
      e.stopPropagation();
      togglePopover();
    });
    wrap.querySelector("[data-theme-close]")?.addEventListener("click", closePopover);
    bindThemePanel(wrap);
    syncThemeControls();
  }

  function mountPublicTheme(container) {
    if (!container || container.querySelector("#themeToggle")) return;
    const wrap = document.createElement("div");
    wrap.className = "theme-control theme-control--public";
    wrap.innerHTML = `
      <button type="button" class="theme-toggle-btn" id="themeToggle" aria-haspopup="true" aria-expanded="false" title="Customize theme">
        <span class="theme-toggle-ico" aria-hidden="true">☀️</span>
        <span class="theme-toggle-label">Theme</span>
      </button>
      ${popoverHTML()}
    `;
    container.appendChild(wrap);
    wrap.querySelector("#themeToggle").addEventListener("click", (e) => {
      e.stopPropagation();
      togglePopover();
    });
    wrap.querySelector("[data-theme-close]")?.addEventListener("click", closePopover);
    bindThemePanel(wrap);
    syncThemeControls();
  }

  function initTheme() {
    applyTheme();
    if (global.matchMedia) {
      global.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
        if (getColorMode() === "system") applyTheme();
      });
    }
    document.addEventListener("click", (e) => {
      const pop = document.getElementById("themePopover");
      if (!pop || pop.hidden) return;
      if (!e.target.closest(".theme-control")) closePopover();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") closePopover();
    });
    const publicAuth = document.querySelector(".site-auth");
    if (publicAuth) mountPublicTheme(publicAuth);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initTheme);
  } else {
    initTheme();
  }

  global.RiceGuardTheme = {
    BG_THEMES,
    MODES,
    getColorMode,
    getBgTheme,
    getCustomBgColor,
    resolveTheme,
    setColorMode,
    setBgTheme,
    setCustomBgColor,
    applyTheme,
    appearancePanelHTML,
    bindThemePanel,
    mountTopbarTheme,
    syncThemeControls,
  };
})(window);
