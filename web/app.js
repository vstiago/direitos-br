/** Orquestrador modular Zero-PII do direitos-br com carregamento dinâmico por rota. */

import { createCommandPalette, normalizeSearchText } from "./vendor/ecobr/eco-shell.js";
import { initEcoPrefs } from "./vendor/ecobr/prefs.js";
import {
  ensureResources,
  getDomainEngine,
  getRendererChunk,
  getRequiredResourcesForCalc,
  hasRequiredResources,
  loadDomainBundle,
  loadPresetsModule,
  loadRendererChunk,
  loadReportActions,
  loadSharedState,
  loadShareState,
} from "./app/loaders.js";
import {
  CALC_META,
  DEFAULT_HERO_H1,
  DEFAULT_HERO_SUBTITLE,
  DEFAULT_PAGE_TITLE,
  HASH_SUBMODE_MAP,
  PARAM_BAR_PANELS,
  TAB_HASH_ALIASES,
  getActiveSubmodeValue,
  getSubmodeValueForCalc,
  resolveCanonicalSlugForTarget,
} from "./app/meta.js";
import {
  APP_BASE_URL,
  AVISO_LEGAL,
  appState,
  el,
  formatBrlStr,
  getPathnameSlug,
  getSelectedRefDate,
  loadParamsLite,
  renderErrorBox,
  resetPanelFieldsToDefaults,
} from "./app/state.js";

const DISPATCH = {
  "tab-btn-familia": ["render-familia-social.js", "renderFamiliaResults", null],
  "tab-btn-emprego": ["render-familia-social.js", "renderEmpregoResults", null],
  "tab-btn-seguro": ["render-trabalho-inss.js", "renderSeguroResults", null],
  "tab-btn-abono": ["render-trabalho-inss.js", "renderAbonoResults", null],
  "tab-btn-inss": ["render-trabalho-inss.js", "renderInssResults", "syncInssGroupVisibility"],
  "tab-btn-irrf": ["render-trabalho-inss.js", "renderIrrfResults", null],
  "tab-btn-clt": ["render-trabalho-inss.js", "renderCltResults", "syncCltGroupVisibility"],
  "tab-btn-mei": ["render-trabalho-inss.js", "renderMeiPjResults", "syncMeiGroupVisibility"],
  "tab-btn-pronaf": ["render-moradia-campo-credito.js", "renderPronafResults", "syncCampoGroupVisibility"],
  "tab-btn-credito": ["render-moradia-campo-credito.js", "renderCreditoResults", "syncCreditoGroupVisibility"],
  "tab-btn-mcmv": ["render-moradia-campo-credito.js", "renderMcmvResults", "syncMoradiaGroupVisibility"],
  "tab-btn-educacao": ["render-cidadania-edu-pcd.js", "renderEducacaoResults", "syncEduGroupVisibility"],
  "tab-btn-pcd": ["render-cidadania-edu-pcd.js", "renderPcdResults", "syncPcdGroupVisibility"],
  "tab-btn-regionais": ["render-cidadania-edu-pcd.js", "renderRegionaisResults", "syncRegionaisGroupVisibility"],
  "tab-btn-consumidor": ["render-consumidor-saude.js", "renderConsumidorResults", "syncConsumidorGroupVisibility"],
  "tab-btn-saude": ["render-consumidor-saude.js", "renderSaudeResults", "syncSaudeGroupVisibility"],
  "tab-btn-financeiro": ["render-fin-trib-justica.js", "renderFinanceiroResults", "syncFinanceiroGroupVisibility"],
  "tab-btn-tributario": ["render-fin-trib-justica.js", "renderTributarioResults", "syncTributarioGroupVisibility"],
  "tab-btn-justica": ["render-fin-trib-justica.js", "renderJusticaResults", "syncJusticaGroupVisibility"],
};

let paramsPromise = null;
let sharedStorePromise = null;
let activeTriageKey = null;

const isSinglePageMode = () => document.body?.dataset?.pageMode === "single";
const safeTry = (fn) => Promise.resolve().then(fn).catch(() => null);

function ensureParamsLoaded() {
  if (appState.paramsBundle) return Promise.resolve(appState.paramsBundle);
  if (!paramsPromise) {
    paramsPromise = fetch(new URL("data/params.json", APP_BASE_URL))
      .then((resp) => {
        if (!resp.ok) throw new Error(`Falha ao carregar data/params.json (HTTP ${resp.status}).`);
        return resp.json();
      })
      .then((data) => {
        appState.paramsBundle = data;
        return data;
      })
      .catch((err) => {
        paramsPromise = null;
        throw err;
      });
  }
  return paramsPromise;
}

async function ensureSharedStore() {
  if (appState.sharedStore) return appState.sharedStore;
  if (!sharedStorePromise) {
    sharedStorePromise = loadSharedState()
      .then(({ createSharedStateStore }) => {
        appState.sharedStore = createSharedStateStore({
          storage: typeof window !== "undefined" ? window.localStorage : null,
        });
        const chk = el("chk-session-sync");
        if (chk) chk.checked = appState.sharedStore.isSyncEnabled();
        return appState.sharedStore;
      })
      .catch((err) => {
        sharedStorePromise = null;
        throw err;
      });
  }
  return sharedStorePromise;
}

function makeSpan(cls, prefix, strongText) {
  const span = document.createElement("span");
  if (cls) span.className = cls;
  if (prefix != null) span.append(document.createTextNode(String(prefix)));
  if (strongText != null) {
    const strong = document.createElement("strong");
    strong.textContent = String(strongText);
    span.append(strong);
  }
  return span;
}

function renderParamBanner() {
  const banner = el("param-banner");
  if (!banner || !appState.paramsBundle) return;
  try {
    const { params: p, refDate } = loadParamsLite(appState.paramsBundle, getSelectedRefDate());
    const badge = p.meta.provisional
      ? makeSpan("badge-prov", "PROVISÓRIO")
      : makeSpan("pill", `Vigência ${p.meta.effective_from}`);
    banner.replaceChildren(
      makeSpan("pill", `Versão ${p.meta.version}`),
      document.createTextNode(" "),
      badge,
      document.createTextNode(" "),
      makeSpan("", "Data: ", refDate),
      document.createTextNode(" "),
      makeSpan("", "Salário Mínimo: ", formatBrlStr(p.salario_minimo.valor)),
      document.createTextNode(" "),
      makeSpan("", "Teto INSS: ", formatBrlStr(p.inss.teto_contribuicao_beneficio)),
      document.createTextNode(" "),
      makeSpan("", "IRPF isenção: ", formatBrlStr(p.irpf.isencao_total_mensal_ate)),
      document.createTextNode(" "),
      makeSpan("", p.meta.source_summary),
    );
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err ?? "Erro inesperado.");
    banner.replaceChildren(makeSpan("error-box", msg));
  }
}

function syncGroupVisibilityForCalc(calcKey, submode) {
  const entry = DISPATCH[calcKey];
  if (!entry?.[2]) return;
  try {
    const mod = getRendererChunk(entry[0]);
    mod[entry[2]]?.(submode);
    if (calcKey === "tab-btn-credito") mod.syncMovePerfilCompatibility?.();
  } catch {
    // Renderizador será sincronizado após carregamento.
  }
}

function syncCardByAttr(cardId, datasetKey, slug) {
  const card = el(cardId);
  if (card) card.hidden = !slug || card.dataset[datasetKey] !== slug;
}

function syncActiveCalcExtensions() {
  const key = appState.activeCalcKey;
  if (!key || !CALC_META[key]) return;
  const slug = resolveCanonicalSlugForTarget(key, getActiveSubmodeValue());
  const sel = el("quick-calc-select");
  if (slug) {
    if (sel && Array.from(sel.options).some((o) => o.value === slug)) sel.value = slug;
    syncCardByAttr("calc-reference-card", "refSlug", slug);
    syncCardByAttr("calc-related-card", "relatedSlug", slug);
  }
  const titleEl = el("active-calc-title");
  if (titleEl) {
    if (!titleEl.dataset.initialTitle && titleEl.textContent.trim()) {
      titleEl.dataset.initialTitle = titleEl.textContent.trim();
    }
    if (slug && slug === document.body?.dataset?.initialCalc && titleEl.dataset.initialTitle) {
      titleEl.textContent = titleEl.dataset.initialTitle;
    } else {
      const label = sel && slug ? Array.from(sel.options).find((o) => o.value === slug)?.textContent : "";
      titleEl.textContent = label || CALC_META[key].title;
    }
    titleEl.hidden = false;
  }
  appState.webMcpController?.syncActiveSlug?.(slug || null);
}

function snapshotDefaultFormValues() {
  appState.defaultFormSnapshot.clear();
  document.querySelectorAll(".tab-panel input, .tab-panel select, .tab-panel textarea").forEach((n) => {
    if (!n.id || n.closest("#members-container")) return;
    const isBool = n.type === "checkbox" || n.type === "radio";
    appState.defaultFormSnapshot.set(n.id, { kind: isBool ? "checked" : "value", value: isBool ? Boolean(n.checked) : n.value });
  });
}

function renderSessionSyncBar(customStatus = "") {
  const bar = el("session-sync-bar");
  if (!bar) return;
  const active = Boolean(appState.activeCalcKey && CALC_META[appState.activeCalcKey]);
  const store = appState.sharedStore;
  const chips = store ? store.getSummaryChips() : [];
  bar.hidden = !active || !store;
  if (!active || !store) return;
  const chk = el("chk-session-sync");
  if (chk) chk.checked = store.isSyncEnabled();
  const statusEl = el("session-sync-status");
  if (statusEl) {
    statusEl.textContent =
      customStatus ||
      (chips.length
        ? "Dados comuns reaproveitados automaticamente nesta sessão."
        : "Dados comuns preenchidos aqui são reaproveitados nas outras calculadoras.");
  }
  const chipsEl = el("session-sync-chips");
  if (chipsEl) {
    chipsEl.replaceChildren(...chips.map((c) => makeSpan("session-chip", String(c))));
  }
}

async function applySharedPrefillForPanel(panelId) {
  const panelEl = el(panelId);
  if (!panelEl) return;
  const store = await safeTry(ensureSharedStore);
  if (!store) {
    renderSessionSyncBar();
    return;
  }
  const ids = [];
  panelEl.querySelectorAll("input, select, textarea").forEach((n) => {
    if (n.id && !n.closest("#members-container")) ids.push(n.id);
  });
  const { updates, reusedLabels } = store.computePanelPrefill(ids);
  if (updates.length) {
    const prev = appState.isProgrammaticUpdate;
    appState.isProgrammaticUpdate = true;
    try {
      for (const u of updates) {
        const node = el(u.id);
        if (node) node[u.type === "bool" ? "checked" : "value"] = u.type === "bool" ? Boolean(u.value) : String(u.value);
      }
    } finally {
      appState.isProgrammaticUpdate = prev;
    }
  }
  renderSessionSyncBar(reusedLabels.length ? `Reaproveitado: ${reusedLabels.join(", ")}.` : "");
}

function resetAllSessionState() {
  appState.sharedStore?.clear();
  appState.pinnedScenario = null;
  appState.isProgrammaticUpdate = true;
  try {
    for (const [id, spec] of appState.defaultFormSnapshot.entries()) {
      const node = el(id);
      if (node) node[spec.kind === "checked" ? "checked" : "value"] = spec.value;
    }
  } finally {
    appState.isProgrammaticUpdate = false;
  }
  renderSessionSyncBar("Sessão limpa. Campos restaurados para os valores padrão.");
  if (appState.activeCalcKey === "tab-btn-familia" || appState.activeCalcKey === "tab-btn-emprego") {
    void safeTry(async () => {
      const mod = await loadRendererChunk("render-familia-social.js");
      mod.hydrateMembersFromArray([]);
      await recomputeAll();
    });
  } else {
    void recomputeAll();
  }
}

async function recomputeAll() {
  const calcKey = appState.activeCalcKey;
  if (!calcKey || !CALC_META[calcKey]) return;
  const token = ++appState.recomputeToken;
  const submode = getSubmodeValueForCalc(calcKey);
  const req = getRequiredResourcesForCalc(calcKey, submode);
  if (!appState.paramsBundle || !hasRequiredResources(req)) {
    const resEl = el(CALC_META[calcKey].resultsId);
    if (resEl && !resEl.querySelector(".sheet-header, .program-list, .rule-row")) {
      resEl.innerHTML =
        '<div class="sheet-header"><h2>Carregando simulador…</h2></div>' +
        '<p style="color:var(--ink-secondary);margin:8px 0 0">Preparando regras e cálculos desta área…</p>';
    }
    try {
      await Promise.all([ensureParamsLoaded(), ensureResources(req)]);
    } catch (err) {
      renderErrorBox(resEl, err);
      return;
    }
  }
  if (token !== appState.recomputeToken || appState.activeCalcKey !== calcKey) return;

  renderParamBanner();
  syncGroupVisibilityForCalc(calcKey, submode);
  const entry = DISPATCH[calcKey];
  if (entry) getRendererChunk(entry[0])[entry[1]]();
  syncActiveCalcExtensions();

  const actions = await safeTry(loadReportActions);
  if (!actions || token !== appState.recomputeToken || appState.activeCalcKey !== calcKey) return;
  actions.bindReportModals();
  await actions.refreshActiveReportChrome(token);
}

function showHub({ updateHash = true, scrollTop = true } = {}) {
  const hub = el("calc-hub");
  if (!hub) {
    if (typeof window !== "undefined" && window.location) window.location.assign(APP_BASE_URL.href);
    return;
  }
  appState.activeCalcKey = null;
  appState.recomputeToken += 1;
  document.querySelectorAll(".tab-panel").forEach((p) => { p.hidden = true; });
  hub.hidden = false;
  if (el("hero-section")) el("hero-section").hidden = false;
  if (el("active-calc-bar")) el("active-calc-bar").hidden = true;
  if (el("param-bar")) el("param-bar").hidden = true;
  const titleEl = el("active-calc-title");
  if (titleEl) { titleEl.hidden = true; titleEl.textContent = ""; }
  el("print-dossier-header")?.replaceChildren();
  el("print-dossier-footer")?.replaceChildren();
  renderSessionSyncBar();
  syncCardByAttr("calc-reference-card", "refSlug", null);
  syncCardByAttr("calc-related-card", "relatedSlug", null);

  const heroH1 = document.querySelector(".hero h1");
  const heroSub = document.querySelector(".hero .hero-subtitle");
  if (heroH1) heroH1.textContent = DEFAULT_HERO_H1;
  if (heroSub) heroSub.textContent = DEFAULT_HERO_SUBTITLE;
  document.title = DEFAULT_PAGE_TITLE;

  if (appState.activeReportToolbarEl || !el("eco-compare-slot")?.hidden) {
    void safeTry(() => loadReportActions().then((m) => m.refreshActiveReportChrome(appState.recomputeToken)));
  } else if (el("active-report-toolbar")) {
    el("active-report-toolbar").hidden = true;
  }
  if (updateHash && window.history?.pushState) {
    if (window.location.hash || window.location.pathname !== APP_BASE_URL.pathname) {
      window.history.pushState(null, "", APP_BASE_URL.pathname + window.location.search);
    }
  }
  appState.webMcpController?.syncActiveSlug?.(null);
  if (scrollTop && typeof window !== "undefined") window.scrollTo({ top: 0, behavior: "smooth" });
}

async function activateTab(calcKey, { updateHash = true, scrollTop = true, skipPrefill = false } = {}) {
  const meta = CALC_META[calcKey];
  if (!meta) return;
  const panelEl = el(meta.panelId);
  const submode = getSubmodeValueForCalc(calcKey);
  const canonicalSlug = resolveCanonicalSlugForTarget(calcKey, submode);
  const diffSingleSlug = isSinglePageMode() && canonicalSlug && canonicalSlug !== document.body?.dataset?.initialCalc;
  if (!panelEl || diffSingleSlug) {
    if (canonicalSlug && typeof window !== "undefined") window.location.assign(new URL(`${canonicalSlug}/`, APP_BASE_URL).href);
    return;
  }

  const token = ++appState.recomputeToken;
  appState.activeCalcKey = calcKey;
  document.querySelectorAll(".tab-panel").forEach((p) => { p.hidden = p.id !== meta.panelId; });
  if (el("calc-hub")) el("calc-hub").hidden = true;
  if (el("hero-section")) el("hero-section").hidden = true;
  if (el("active-calc-bar")) el("active-calc-bar").hidden = false;
  if (el("active-calc-breadcrumb")) el("active-calc-breadcrumb").textContent = `${meta.category} › ${meta.title}`;
  if (el("param-bar")) el("param-bar").hidden = !PARAM_BAR_PANELS.has(meta.panelId);
  document.title = `${meta.title} — direitos-br`;
  syncActiveCalcExtensions();

  if (!skipPrefill) await applySharedPrefillForPanel(meta.panelId);
  else {
    await safeTry(ensureSharedStore);
    renderSessionSyncBar();
  }
  if (token !== appState.recomputeToken || appState.activeCalcKey !== calcKey) return;

  const targetHash = `#${canonicalSlug || meta.hash}`;
  if (updateHash && typeof window !== "undefined" && !isSinglePageMode() && window.location.hash !== targetHash && !window.location.hash.includes("&s=")) {
    window.history.replaceState(null, "", targetHash);
  }
  if (scrollTop && typeof window !== "undefined") window.scrollTo({ top: 0, behavior: "smooth" });
  await recomputeAll();
}

async function applyTabPreset(presetId) {
  const presets = await safeTry(loadPresetsModule);
  const nextSubmode = presets?.applyPresetFields(presetId, { appState, el });
  if (nextSubmode === null || nextSubmode === undefined) return;
  if (appState.activeCalcKey) syncGroupVisibilityForCalc(appState.activeCalcKey, nextSubmode || getSubmodeValueForCalc(appState.activeCalcKey));
  await recomputeAll();
}

async function applyHashOrShareState(rawHash, { updateHash = false, scrollTop = false } = {}) {
  const cleaned = String(rawHash || "").replace(/^#/, "").trim();
  if (!cleaned || cleaned.toLowerCase() === "inicio" || cleaned.toLowerCase() === "hub") {
    showHub({ updateHash: false, scrollTop: false });
    return;
  }

  let parsedShare = null;
  if (cleaned.includes("s=")) {
    const shareMod = await safeTry(loadShareState);
    const res = shareMod?.parseShareFragment(`#${cleaned}`);
    if (res?.ok) parsedShare = res;
  }

  const baseToken = (parsedShare?.tabHash || cleaned.split("&")[0] || "").toLowerCase();
  const submodeRule = HASH_SUBMODE_MAP[baseToken];
  const calcKey = TAB_HASH_ALIASES[baseToken] || (CALC_META[`tab-btn-${baseToken}`] ? `tab-btn-${baseToken}` : null);
  if (!calcKey) {
    if (!isSinglePageMode()) showHub({ updateHash: false, scrollTop: false });
    return;
  }
  const targetSlug = resolveCanonicalSlugForTarget(calcKey, submodeRule?.value || "");
  if (!el(CALC_META[calcKey].panelId) || (isSinglePageMode() && targetSlug && targetSlug !== document.body?.dataset?.initialCalc)) {
    const dest = targetSlug && !parsedShare ? new URL(`${targetSlug}/`, APP_BASE_URL) : new URL(`#${cleaned}`, APP_BASE_URL);
    window.location.assign(dest.href);
    return;
  }

  await safeTry(ensureSharedStore);
  appState.isProgrammaticUpdate = true;
  try {
    if (submodeRule && el(submodeRule.selectId)) el(submodeRule.selectId).value = submodeRule.value;
    if (parsedShare) {
      const refSel = el("ref-date-select");
      if (parsedShare.refDate && refSel && Array.from(refSel.options).some((o) => o.value === parsedShare.refDate)) {
        refSel.value = parsedShare.refDate;
      }
      const actions = await safeTry(loadReportActions);
      actions?.hydrateParsedShareFields(calcKey, parsedShare, resetPanelFieldsToDefaults);
      if (Array.isArray(parsedShare.members) && parsedShare.members.length) {
        const famMod = await safeTry(() => loadRendererChunk("render-familia-social.js"));
        famMod?.hydrateMembersFromArray(parsedShare.members);
      }
    }
  } finally {
    appState.isProgrammaticUpdate = false;
  }

  await activateTab(calcKey, { updateHash, scrollTop, skipPrefill: Boolean(parsedShare) });
}

function bindCitizenUxControls() {
  el("chk-session-sync")?.addEventListener("change", (ev) => {
    void safeTry(async () => {
      const store = await ensureSharedStore();
      store.setSyncEnabled(ev.target.checked);
      renderSessionSyncBar();
    });
  });
  el("btn-new-session")?.addEventListener("click", resetAllSessionState);

  const triagePanel = el("hub-triage-panel");
  const triageBtns = Array.from(document.querySelectorAll(".triage-btn[data-triage]"));
  triageBtns.forEach((btn) => {
    btn.addEventListener("click", async () => {
      const key = btn.dataset.triage;
      if (activeTriageKey === key && triagePanel && !triagePanel.hidden) {
        triagePanel.hidden = true;
        activeTriageKey = null;
        btn.setAttribute("aria-expanded", "false");
        return;
      }
      triageBtns.forEach((b) => b.setAttribute("aria-expanded", b === btn ? "true" : "false"));
      activeTriageKey = key;
      const mod = await safeTry(loadPresetsModule);
      if (!mod) { if (triagePanel) triagePanel.hidden = true; return; }
      mod.renderTriageOptions(key, triagePanel);
    });
  });

  triagePanel?.addEventListener("click", (ev) => {
    const btn = ev.target.closest?.("[data-triage-tab]");
    if (!btn) return;
    if (btn.dataset.triageSelect && btn.dataset.triageValue && el(btn.dataset.triageSelect)) {
      el(btn.dataset.triageSelect).value = btn.dataset.triageValue;
    }
    void activateTab(btn.dataset.triageTab, { updateHash: true, scrollTop: true });
  });

  window.addEventListener("beforeprint", () => {
    void safeTry(() => loadReportActions().then((m) => m.refreshPrintDossierOnly(appState.recomputeToken)));
  });
}

function bindHubAndNavigation() {
  const searchInput = el("hub-search");
  const clearBtn = el("btn-clear-search");
  const resetBtn = el("btn-reset-search");
  const emptyBox = el("hub-empty");
  const statusEl = el("hub-search-status");
  const filterChips = Array.from(document.querySelectorAll(".hub-filter-chip[data-hub-filter]"));
  const cards = Array.from(document.querySelectorAll(".hub-card[data-open-calc]"));
  const groups = Array.from(document.querySelectorAll(".hub-group[data-hub-cat]"));
  let activeCategory = "all";

  const applyHubFilters = () => {
    const query = normalizeSearchText(searchInput?.value || "");
    const tokens = query ? query.split(/\s+/).filter(Boolean) : [];
    if (clearBtn) clearBtn.hidden = !query;
    let visible = 0;
    cards.forEach((card) => {
      const cat = card.closest(".hub-group")?.dataset?.hubCat || "";
      const hay = normalizeSearchText(`${card.textContent || ""} ${card.dataset.searchTerms || ""}`);
      const show = (activeCategory === "all" || cat === activeCategory) && tokens.every((t) => hay.includes(t));
      card.hidden = !show;
      if (show) visible += 1;
    });
    groups.forEach((g) => { g.hidden = !g.querySelector(".hub-card:not([hidden])"); });
    if (emptyBox) emptyBox.hidden = visible > 0 || cards.length === 0;
    if (statusEl && cards.length > 0) {
      statusEl.textContent = !query && activeCategory === "all"
        ? `Exibindo ${visible} de ${cards.length} calculadoras · Pressione / para buscar`
        : `Exibindo ${visible} de ${cards.length} calculadoras`;
    }
  };

  const resetSearch = () => {
    if (searchInput) searchInput.value = "";
    activeCategory = "all";
    filterChips.forEach((c) => {
      const isAll = c.dataset.hubFilter === "all";
      c.classList.toggle("is-active", isAll);
      c.setAttribute("aria-pressed", String(isAll));
    });
    applyHubFilters();
    searchInput?.focus();
  };

  if (searchInput) {
    searchInput.addEventListener("input", applyHubFilters);
    searchInput.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape" && searchInput.value) { ev.preventDefault(); resetSearch(); }
    });
    document.addEventListener("keydown", (ev) => {
      if (ev.key !== "/" || ev.ctrlKey || ev.metaKey || ev.altKey || ev.shiftKey) return;
      const hubEl = el("calc-hub");
      if (!hubEl || hubEl.hidden || document.querySelector("dialog[open]")) return;
      const t = ev.target;
      if (t instanceof HTMLElement && (t.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(t.tagName))) return;
      ev.preventDefault();
      searchInput.focus();
    });
    applyHubFilters();
  }
  clearBtn?.addEventListener("click", resetSearch);
  resetBtn?.addEventListener("click", resetSearch);
  filterChips.forEach((chip) => {
    chip.addEventListener("click", () => {
      activeCategory = chip.dataset.hubFilter || "all";
      filterChips.forEach((c) => {
        const active = c === chip;
        c.classList.toggle("is-active", active);
        c.setAttribute("aria-pressed", String(active));
      });
      applyHubFilters();
    });
  });

  cards.forEach((card) => {
    card.addEventListener("click", () => {
      if (card.dataset.submodeSelect && card.dataset.submodeValue && el(card.dataset.submodeSelect)) {
        el(card.dataset.submodeSelect).value = card.dataset.submodeValue;
      }
      void activateTab(card.dataset.openCalc, { updateHash: true, scrollTop: true });
    });
  });

  document.querySelectorAll(".footer-directory a[data-open-slug]").forEach((link) => {
    link.addEventListener("click", (ev) => {
      if (ev.defaultPrevented || ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey || ev.button !== 0) return;
      const slug = link.dataset.openSlug;
      if (!slug) return;
      ev.preventDefault();
      void applyHashOrShareState(`#${slug}`, { updateHash: true, scrollTop: true });
    });
  });

  el("btn-back-hub")?.addEventListener("click", () => showHub({ updateHash: true, scrollTop: true }));
  el("brand-home-link")?.addEventListener("click", (ev) => {
    if (isSinglePageMode() || ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return;
    ev.preventDefault();
    showHub({ updateHash: true, scrollTop: true });
  });
  el("btn-jump-result")?.addEventListener("click", () => {
    const meta = CALC_META[appState.activeCalcKey];
    if (meta) el(meta.resultsId)?.scrollIntoView({ behavior: "smooth", block: "start" });
  });

  const quickSelect = el("quick-calc-select");
  quickSelect?.addEventListener("change", () => {
    if (quickSelect.value) void applyHashOrShareState(`#${quickSelect.value}`, { updateHash: true, scrollTop: true });
  });

  const cardKwBySlug = new Map();
  cards.forEach((c) => {
    const slug = resolveCanonicalSlugForTarget(c.dataset.openCalc, c.dataset.submodeValue || "");
    if (slug && c.dataset.searchTerms) cardKwBySlug.set(slug, c.dataset.searchTerms);
  });
  const baseItems = Array.from(quickSelect?.options || []).map((opt) => ({
    id: opt.value,
    title: opt.textContent?.trim() || opt.value,
    category: opt.parentElement?.label || "direitos-br",
    keywords: cardKwBySlug.get(opt.value) || "",
  }));

  const cmdTrigger = el("btn-cmd-palette");
  const palette = createCommandPalette({
    items: baseItems,
    triggerEl: cmdTrigger,
    placeholder: "Buscar calculadora, direito ou assunto…",
    onSelect: (item) => { if (item?.id) void applyHashOrShareState(`#${item.id}`, { updateHash: true, scrollTop: true }); },
  });

  let paletteEnriched = false;
  const enrichPaletteKeywords = () => {
    if (paletteEnriched) return;
    paletteEnriched = true;
    void loadPresetsModule()
      .then(({ PALETTE_FALLBACK_KEYWORDS }) => {
        palette.setItems(baseItems.map((item) => ({ ...item, keywords: item.keywords || PALETTE_FALLBACK_KEYWORDS[item.id] || "" })));
      })
      .catch(() => { paletteEnriched = false; });
  };
  cmdTrigger?.addEventListener("click", enrichPaletteKeywords);
  document.addEventListener("keydown", (ev) => {
    if ((ev.ctrlKey || ev.metaKey) && String(ev.key || "").toLowerCase() === "k") enrichPaletteKeywords();
  });

  const syncFromHash = () => {
    const h = String(window.location.hash || "").trim();
    const low = h.replace(/^#/, "").trim().toLowerCase();
    if (!low || low === "inicio" || low === "hub") {
      const pathSlug = getPathnameSlug();
      if (pathSlug && TAB_HASH_ALIASES[pathSlug]) void applyHashOrShareState(`#${pathSlug}`, { updateHash: false, scrollTop: true });
      else showHub({ updateHash: false, scrollTop: true });
    } else {
      void applyHashOrShareState(h, { updateHash: false, scrollTop: true });
    }
  };
  window.addEventListener("hashchange", syncFromHash);
  window.addEventListener("popstate", syncFromHash);
}

function bindEvents() {
  el("ref-date-select")?.addEventListener("change", () => { renderParamBanner(); void recomputeAll(); });
  const mainEl = el("main-content");
  if (mainEl) {
    const onPanelInput = (ev) => {
      const target = ev.target;
      if (!target?.closest(".tab-panel") || target.closest("#members-container") || target.closest("[data-report-toolbar]")) return;
      const isChange = ev.type === "change";
      const isDiscrete = target.tagName === "SELECT" || target.type === "checkbox" || target.type === "radio";
      if ((!isChange && isDiscrete) || appState.isProgrammaticUpdate) return;
      if (target.id && appState.sharedStore) {
        const val = target.type === "checkbox" || target.type === "radio" ? Boolean(target.checked) : target.value;
        appState.sharedStore.capture(target.id, val, { isUserEdit: true });
        renderSessionSyncBar();
      }
      if (isChange && appState.activeCalcKey && target.id?.endsWith("-mode")) {
        syncGroupVisibilityForCalc(appState.activeCalcKey, target.value);
      }
      if (target.id === "move-perfil") syncGroupVisibilityForCalc(appState.activeCalcKey, el("credito-mode")?.value || "move_brasil");
      void recomputeAll();
    };
    mainEl.addEventListener("input", onPanelInput);
    mainEl.addEventListener("change", onPanelInput);
    mainEl.addEventListener("click", (ev) => {
      const presetBtn = ev.target.closest?.("[data-tab-preset]");
      if (presetBtn) { void applyTabPreset(presetBtn.dataset.tabPreset); return; }
      if (ev.target.closest?.("#btn-print-report")) {
        void safeTry(async () => {
          const a = await loadReportActions();
          a.bindReportModals();
          await a.triggerPrintDossier();
        });
      }
    });
  }

  const familyMod = () => safeTry(() => loadRendererChunk("render-familia-social.js"));
  el("btn-add-member")?.addEventListener("click", async () => {
    const mod = await familyMod();
    if (!mod) return;
    mod.addDefaultMember();
    mod.captureHouseholdIncome(renderSessionSyncBar);
    void recomputeAll();
  });

  const membersEl = el("members-container");
  if (membersEl) {
    const onMemberEvent = async (target) => {
      const mod = await familyMod();
      if (mod?.syncMemberFromControl(target, renderSessionSyncBar)) void recomputeAll();
    };
    membersEl.addEventListener("input", (ev) => {
      if (ev.target.dataset?.mfield && ev.target.tagName !== "SELECT") void onMemberEvent(ev.target);
    });
    membersEl.addEventListener("change", (ev) => {
      if (ev.target.dataset?.mfield || ev.target.dataset?.mcheck) void onMemberEvent(ev.target);
    });
    membersEl.addEventListener("click", async (ev) => {
      const rmBtn = ev.target.closest?.("[data-remove-member]");
      if (!rmBtn) return;
      const mod = await familyMod();
      if (mod?.removeMemberAt(Number(rmBtn.dataset.removeMember), renderSessionSyncBar)) void recomputeAll();
    });
  }

  [["preset-caso-1", "caso1"], ["preset-caso-2", "caso2"], ["preset-caso-3", "caso3"]].forEach(([btnId, k]) => {
    el(btnId)?.addEventListener("click", async () => {
      const mod = await familyMod();
      if (!mod) return;
      await safeTry(ensureSharedStore);
      mod.loadDemoCase(k, {
        onRecompute: () => {
          mod.captureHouseholdIncome(renderSessionSyncBar);
          void recomputeAll();
        },
      });
    });
  });
}

function registerServiceWorker() {
  if ("serviceWorker" in navigator && window.location.protocol.startsWith("http")) {
    navigator.serviceWorker
      .register(new URL("sw.js", APP_BASE_URL).href, { scope: APP_BASE_URL.pathname, updateViaCache: "none" })
      .catch(() => {});
  }
}

async function init() {
  const footerDisclaimer = el("footer-disclaimer");
  if (footerDisclaimer) footerDisclaimer.textContent = AVISO_LEGAL;
  registerServiceWorker();
  snapshotDefaultFormValues();
  initEcoPrefs({
    cycle: "tri",
    legacyFontKey: "direitos-br:font-scale",
    themeButton: el("btn-theme-toggle"),
    fontDecBtn: el("btn-font-dec"),
    fontResetBtn: el("btn-font-reset"),
    fontIncBtn: el("btn-font-inc"),
  });
  bindHubAndNavigation();
  bindEvents();
  bindCitizenUxControls();

  const initialHash = String(window.location.hash || "").trim();
  const initialRoute = document.body?.dataset?.initialCalc || getPathnameSlug();
  const target = initialHash ? `#${initialHash.replace(/^#/, "")}` : initialRoute ? `#${initialRoute.toLowerCase()}` : "";

  if (target) await applyHashOrShareState(target, { updateHash: false, scrollTop: false });
  else {
    showHub({ updateHash: false, scrollTop: false });
    void safeTry(() => ensureParamsLoaded().then(() => renderParamBanner()));
  }

  const webMcpContext =
    (typeof document !== "undefined" && document.modelContext) ||
    (typeof navigator !== "undefined" && navigator.modelContext) ||
    null;
  if (webMcpContext && typeof webMcpContext.registerTool === "function") {
    Promise.all([
      ensureParamsLoaded(),
      import(new URL("webmcp.js?v=0.25.0", APP_BASE_URL)),
      ...["consumidor", "saude", "financeiro", "tributario", "justica"].map(loadDomainBundle),
    ])
      .then(([_params, { createWebMcpController }, cons, sau, fin, trib, just]) => {
        appState.webMcpController = createWebMcpController({
          modelContext: webMcpContext,
          bundles: { params: appState.paramsBundle, consumidor: cons, saude: sau, financeiro: fin, tributario: trib, justica: just },
          openCalculator: (slug) => { void applyHashOrShareState(`#${slug}`, { updateHash: true, scrollTop: false }); },
          getActiveSlug: () =>
            appState.activeCalcKey ? resolveCanonicalSlugForTarget(appState.activeCalcKey, getActiveSubmodeValue()) : null,
        });
        void appState.webMcpController.init?.(
          appState.activeCalcKey ? resolveCanonicalSlugForTarget(appState.activeCalcKey, getActiveSubmodeValue()) : null,
        );
      })
      .catch(() => {});
  }
}

document.addEventListener("DOMContentLoaded", () => { void init(); });

export { getDomainEngine, recomputeAll };
