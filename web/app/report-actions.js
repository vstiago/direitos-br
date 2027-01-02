/**
 * Ações sob demanda para barra de relatório, comparação A×B, compartilhamento/QR, PNG, protocolo e dossiê impresso.
 */

import {
  getDomainEngine,
  loadCompareCore,
  loadQrCode,
  loadReportTools,
  loadShareState,
} from "./loaders.js";
import { CALC_META, TAB_CANONICAL_HASH, TAB_HASH_ALIASES, getActiveSubmodeValue } from "./meta.js";
import {
  APP_BASE_URL,
  AVISO_LEGAL,
  appState,
  el,
  getSelectedRefDate,
} from "./state.js";

function isControlHiddenInside(node, stopAt) {
  let cur = node;
  while (cur && cur !== stopAt) {
    if (cur.hasAttribute && cur.hasAttribute("hidden")) return true;
    if (cur.style && cur.style.display === "none") return true;
    cur = cur.parentElement;
  }
  return false;
}

export function collectActiveFieldsMap(panelEl) {
  const fields = {};
  if (!panelEl) return fields;
  panelEl.querySelectorAll("input, select, textarea").forEach((node) => {
    if (
      !node.id ||
      node.closest("#members-container") ||
      node.closest("[data-report-toolbar]") ||
      node.type === "button" ||
      node.type === "submit" ||
      node.type === "reset" ||
      node.type === "hidden" ||
      isControlHiddenInside(node, panelEl)
    ) {
      return;
    }
    fields[node.id] =
      node.type === "checkbox" || node.type === "radio" ? Boolean(node.checked) : node.value;
  });
  return fields;
}

export function getAllowedFieldIdsByTab() {
  if (appState.cachedAllowedFieldsByTab) return appState.cachedAllowedFieldsByTab;
  const byCalc = new Map();
  const map = Object.create(null);
  for (const [calcKey, meta] of Object.entries(CALC_META)) {
    const panel = el(meta.panelId);
    const ids = new Set();
    if (panel) {
      panel.querySelectorAll("input, select, textarea").forEach((node) => {
        if (node.id && !node.closest("#members-container") && !node.closest("[data-report-toolbar]")) {
          ids.add(node.id);
        }
      });
    }
    byCalc.set(calcKey, ids);
    map[meta.hash] = ids;
    map[TAB_CANONICAL_HASH[calcKey] || meta.hash] = ids;
  }
  for (const [alias, calcKey] of Object.entries(TAB_HASH_ALIASES)) {
    if (byCalc.has(calcKey)) map[alias] = byCalc.get(calcKey);
  }
  appState.cachedAllowedFieldsByTab = map;
  return map;
}

function getDefaultFieldsMap() {
  const map = {};
  for (const [id, spec] of appState.defaultFormSnapshot.entries()) {
    map[id] = spec.value;
  }
  return map;
}

export function getCurrentCanonicalTabHash() {
  const activeCalcKey = appState.activeCalcKey;
  if (!activeCalcKey || !CALC_META[activeCalcKey]) return "";
  const canonicalBase = TAB_CANONICAL_HASH[activeCalcKey] || CALC_META[activeCalcKey].hash;
  if (activeCalcKey === "tab-btn-familia") return "bolsa-familia";
  if (activeCalcKey === "tab-btn-clt") {
    const mode = el("clt-mode")?.value;
    if (mode === "fgts_saque_aniversario") return "fgts-saque-aniversario";
    if (mode === "ferias") return "ferias";
    if (mode === "decimo_terceiro") return "decimo-terceiro";
    if (mode === "empregado_domestico") return "empregado-domestico";
    if (mode === "adicionais_clt") return "adicionais-clt";
    return "rescisao";
  }
  if (activeCalcKey === "tab-btn-mcmv") {
    const mode = el("moradia-mode")?.value;
    if (mode === "reforma") return "reforma-casa-brasil";
    if (mode === "inquilinato") return "inquilinato";
    if (mode === "distrato") return "distrato-imovel";
    return "mcmv";
  }
  if (activeCalcKey === "tab-btn-inss") {
    const mode = el("inss-mode")?.value;
    if (mode === "incapacidade") return "incapacidade";
    if (mode === "maternidade") return "maternidade";
    if (mode === "pensao_morte") return "pensao-morte";
    return "inss";
  }
  if (activeCalcKey === "tab-btn-mei") return el("mei-mode")?.value === "clt_pj" ? "clt-vs-pj" : "mei";
  if (activeCalcKey === "tab-btn-pronaf") return el("campo-mode")?.value === "paa" ? "paa" : "pronaf";
  if (activeCalcKey === "tab-btn-credito") return el("credito-mode")?.value === "move_brasil" ? "move-brasil" : "acredita";
  if (activeCalcKey === "tab-btn-educacao") return el("edu-mode")?.value === "pe_de_meia_lic" ? "licenciaturas" : "prouni-fies";
  if (activeCalcKey === "tab-btn-pcd") {
    const pcdMode = el("pcd-mode")?.value;
    if (pcdMode === "veiculo_pcd") return "veiculo-pcd";
    if (pcdMode === "prioridades_meia_entrada") return "prioridades-meia-entrada";
    return "passe-livre-pcd";
  }
  if (activeCalcKey === "tab-btn-regionais") {
    const regMode = el("regionais-mode")?.value;
    if (regMode === "seguro_defeso") return "seguro-defeso";
    if (regMode === "transito_ctb") return "transito-ctb";
    return "cnh-social";
  }
  if (activeCalcKey === "tab-btn-consumidor") {
    const consMode = el("cons-mode")?.value || "cdc";
    return consMode === "antt" ? "onibus-antt" : consMode;
  }
  if (activeCalcKey === "tab-btn-saude") {
    const mode = el("saude-mode")?.value;
    if (mode === "rename") return "rename";
    if (mode === "falta_sus") return "falta-sus";
    return "farmacia-popular";
  }
  if (activeCalcKey === "tab-btn-financeiro") {
    const mode = el("fin-mode")?.value;
    if (mode === "juros_bancarios") return "juros-bancarios";
    if (mode === "ranking_bancos_bcb") return "ranking-bancos-bcb";
    if (mode === "rotativo_consignado") return "rotativo-consignado";
    if (mode === "superendividamento") return "superendividamento";
    if (mode === "negativacao") return "negativacao";
    return "pix-med";
  }
  if (activeCalcKey === "tab-btn-tributario") {
    const mode = el("trib-mode")?.value;
    if (mode === "irpf_anual") return "irpf-anual";
    if (mode === "cashback_reforma") return "cashback-reforma";
    return "ir-doenca-grave";
  }
  if (activeCalcKey === "tab-btn-justica") {
    return el("just-mode")?.value === "pensao_alimenticia" ? "pensao-alimenticia" : "gratuidade-justica";
  }
  return canonicalBase;
}

function showModalDialog(dialogEl) {
  if (!dialogEl) return;
  if (typeof dialogEl.showModal === "function") {
    if (!dialogEl.open) dialogEl.showModal();
  } else {
    dialogEl.setAttribute("open", "");
  }
}

function closeModalDialog(dialogEl) {
  if (!dialogEl) return;
  if (typeof dialogEl.close === "function" && dialogEl.open) {
    dialogEl.close();
  } else {
    dialogEl.removeAttribute("open");
  }
}

export async function copyTextToClipboard(text, btn = null, successLabel = "Copiado!") {
  let ok = false;
  try {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      await navigator.clipboard.writeText(text);
      ok = true;
    }
  } catch {
    ok = false;
  }
  if (!ok) {
    try {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      ok = document.execCommand("copy");
      ta.remove();
    } catch {
      ok = false;
    }
  }
  if (ok && btn) {
    const orig = btn.textContent;
    btn.textContent = successLabel;
    setTimeout(() => {
      btn.textContent = orig;
    }, 2000);
  }
  return ok;
}

export async function getActiveCalcContext(collectPanelParametersFn = null) {
  const activeCalcKey = appState.activeCalcKey;
  if (!activeCalcKey || !CALC_META[activeCalcKey]) return null;
  const collectPanelParameters =
    collectPanelParametersFn || (await loadReportTools()).collectPanelParameters;
  const meta = CALC_META[activeCalcKey];
  const panelEl = el(meta.panelId);
  const resultEl = el(meta.resultsId);
  const refSelect = el("ref-date-select");
  const refDateLabel =
    refSelect && refSelect.selectedOptions?.[0]
      ? refSelect.selectedOptions[0].textContent
      : getSelectedRefDate();

  const paramsList = collectPanelParameters(panelEl);
  if (activeCalcKey === "tab-btn-familia" || activeCalcKey === "tab-btn-emprego") {
    paramsList.push({
      id: "_membros_count",
      label: "Membros da família",
      value: String(appState.membersState.length),
    });
    appState.membersState.slice(0, 6).forEach((m, idx) => {
      paramsList.push({
        id: `_m_${idx}`,
        label: `Integrante #${idx + 1}`,
        value: `${m.idade} anos · renda R$ ${m.renda_mensal || "0.00"}`,
      });
    });
  }

  const submode = getActiveSubmodeValue();
  const safeGet = (file, prop) => {
    try {
      return getDomainEngine(file)?.[prop] || null;
    } catch {
      return null;
    }
  };

  let legalNotice = AVISO_LEGAL;
  if (activeCalcKey === "tab-btn-consumidor") {
    legalNotice = safeGet("consumidor.js", "AVISO_LEGAL_CONSUMIDOR") || AVISO_LEGAL;
  }
  if (activeCalcKey === "tab-btn-saude") {
    legalNotice = safeGet("saude.js", "AVISO_LEGAL_SAUDE") || AVISO_LEGAL;
  }
  if (activeCalcKey === "tab-btn-financeiro") {
    legalNotice = safeGet("financeiro.js", "AVISO_LEGAL_FINANCEIRO") || AVISO_LEGAL;
  }
  if (activeCalcKey === "tab-btn-tributario") {
    legalNotice = safeGet("tributario.js", "AVISO_LEGAL_TRIBUTARIO") || AVISO_LEGAL;
  }
  if (activeCalcKey === "tab-btn-justica") {
    legalNotice = safeGet("justica.js", "AVISO_LEGAL_JUSTICA") || AVISO_LEGAL;
  }
  if (activeCalcKey === "tab-btn-mcmv" && (submode === "inquilinato" || submode === "distrato")) {
    legalNotice = safeGet("contratos_trabalho.js", "AVISO_LEGAL_IMOBILIARIO") || AVISO_LEGAL;
  }
  if (
    activeCalcKey === "tab-btn-clt" &&
    (submode === "empregado_domestico" || submode === "adicionais_clt")
  ) {
    legalNotice = safeGet("contratos_trabalho.js", "AVISO_LEGAL_TRABALHO_COMPLEMENTAR") || AVISO_LEGAL;
  }
  if (submode === "antt" || submode === "transito_ctb" || submode === "prioridades_meia_entrada") {
    legalNotice = safeGet("mobilidade_cidadania.js", "AVISO_LEGAL_MOBILIDADE_CIDADANIA") || AVISO_LEGAL;
  }

  return {
    calcKey: TAB_CANONICAL_HASH[activeCalcKey] || meta.hash,
    submode,
    canonicalHash: getCurrentCanonicalTabHash(),
    meta,
    panelEl,
    resultEl,
    refDateLabel,
    paramsList,
    legalNotice,
    generatedAtLabel: new Date().toLocaleDateString("pt-BR"),
  };
}

export async function buildCurrentShareUrl(ctxOverride = null) {
  const ctx = ctxOverride || (await getActiveCalcContext());
  if (!ctx) return "";
  const { encodeShareFragment } = await loadShareState();
  const fields = collectActiveFieldsMap(ctx.panelEl);
  const includeMembers =
    appState.activeCalcKey === "tab-btn-familia" || appState.activeCalcKey === "tab-btn-emprego";
  const fragment = encodeShareFragment({
    tabHash: ctx.canonicalHash || ctx.meta.hash,
    refDate: getSelectedRefDate(),
    fields,
    members: includeMembers ? appState.membersState : null,
    allowedFieldIds: Object.keys(fields),
    defaultFields: getDefaultFieldsMap(),
  });
  return `${APP_BASE_URL.href}${fragment}`;
}

export function hydrateParsedShareFields(calcKey, parsedShare) {
  if (!parsedShare || !CALC_META[calcKey]) return;
  const allowed = getAllowedFieldIdsByTab()[CALC_META[calcKey].hash];
  for (const [id, val] of Object.entries(parsedShare.fields || {})) {
    if (allowed && !allowed.has(id)) continue;
    const node = el(id);
    if (!node) continue;
    if (node.type === "checkbox" || node.type === "radio") node.checked = Boolean(val);
    else node.value = String(val ?? "");
    appState.sharedStore?.markEdited(id);
  }
}

export async function refreshPrintDossierOnly(expectedToken = null) {
  const headerEl = el("print-dossier-header");
  const footerEl = el("print-dossier-footer");
  const activeKey = appState.activeCalcKey;
  const isStale = () =>
    (expectedToken !== null && appState.recomputeToken !== expectedToken) ||
    appState.activeCalcKey !== activeKey;
  if (!activeKey || !CALC_META[activeKey]) {
    if (headerEl) headerEl.replaceChildren();
    if (footerEl) footerEl.replaceChildren();
    return;
  }
  try {
    const { collectPanelParameters, populatePrintDossier } = await loadReportTools();
    if (isStale()) return;
    const ctx = await getActiveCalcContext(collectPanelParameters);
    if (isStale()) return;
    if (!ctx) {
      if (headerEl) headerEl.replaceChildren();
      if (footerEl) footerEl.replaceChildren();
      return;
    }
    let shareUrl = "";
    if (appState.includeQrOnPrint) {
      try {
        shareUrl = await buildCurrentShareUrl(ctx);
      } catch {
        shareUrl = "";
      }
      if (isStale()) return;
    }
    populatePrintDossier({
      headerEl,
      footerEl,
      calcTitle: ctx.meta.title,
      calcCategory: ctx.meta.category,
      refDateLabel: ctx.refDateLabel,
      paramsSummary: ctx.paramsList,
      shareUrl,
      includeQr: appState.includeQrOnPrint,
      legalNotice: ctx.legalNotice,
      generatedAtLabel: ctx.generatedAtLabel,
    });
  } catch {
    // Ignora falha transitória ao atualizar dossiê de impressão.
  }
}

export async function copyCurrentSummary() {
  try {
    const { buildPlainTextSummary, collectPanelParameters } = await loadReportTools();
    const ctx = await getActiveCalcContext(collectPanelParameters);
    if (!ctx || !ctx.resultEl) return false;
    const text = buildPlainTextSummary({
      calcTitle: ctx.meta.title,
      refDateLabel: ctx.refDateLabel,
      paramsSummary: ctx.paramsList,
      resultEl: ctx.resultEl,
      disclaimer: ctx.legalNotice,
      generatedAtLabel: ctx.generatedAtLabel,
    });
    return copyTextToClipboard(text);
  } catch {
    return false;
  }
}

export function bindReportModals() {
  if (appState._reportModalsBound) return;
  appState._reportModalsBound = true;

  const shareModal = el("share-modal");
  const closeShare = el("btn-close-share-modal");
  const copyShare = el("btn-copy-share-url");
  const downloadCardBtn = el("btn-download-share-card");
  if (closeShare) {
    closeShare.addEventListener("click", () => closeModalDialog(shareModal));
  }
  if (shareModal) {
    shareModal.addEventListener("click", (ev) => {
      if (ev.target === shareModal) closeModalDialog(shareModal);
    });
  }
  if (copyShare) {
    copyShare.addEventListener("click", async () => {
      const val = el("share-url-input")?.value || "";
      if (val) await copyTextToClipboard(val, copyShare, "Link copiado ✓");
    });
  }
  if (downloadCardBtn) {
    downloadCardBtn.addEventListener("click", async () => {
      const shareNoteEl = el("share-qr-note");
      try {
        const { collectPanelParameters, downloadDireitosShareCardPng } = await loadReportTools();
        const ctx = await getActiveCalcContext(collectPanelParameters);
        if (!ctx) return;
        const slug = ctx.canonicalHash || ctx.calcKey || "resumo";
        const activeTitle =
          el("active-calc-title")?.textContent?.trim() || ctx.meta.title;
        const shortLegal =
          ctx.resultEl?.querySelector(".program-legal")?.textContent?.trim() ||
          "Regras federais vigentes · direitos-br";
        let shareUrl = "";
        try {
          shareUrl = await buildCurrentShareUrl(ctx);
        } catch {
          shareUrl = "";
        }
        const res = downloadDireitosShareCardPng({
          doc: document,
          calcTitle: activeTitle,
          calcCategory: ctx.meta.category,
          refDateLabel: ctx.refDateLabel,
          resultEl: ctx.resultEl,
          legalNotice: shortLegal,
          slug,
          shareUrl,
        });
        if (res?.ok) {
          downloadCardBtn.textContent = "Imagem baixada ✓";
          setTimeout(() => {
            downloadCardBtn.textContent = "Baixar imagem resumo (PNG)";
          }, 2200);
        } else {
          const msg = res?.error || "Não foi possível gerar a imagem resumo.";
          downloadCardBtn.textContent = "Erro ao gerar PNG";
          if (shareNoteEl) shareNoteEl.textContent = msg;
          setTimeout(() => {
            downloadCardBtn.textContent = "Baixar imagem resumo (PNG)";
          }, 2200);
        }
      } catch (err) {
        downloadCardBtn.textContent = "Erro ao gerar PNG";
        if (shareNoteEl) {
          shareNoteEl.textContent =
            err?.message || "Não foi possível gerar a imagem resumo neste navegador.";
        }
        setTimeout(() => {
          downloadCardBtn.textContent = "Baixar imagem resumo (PNG)";
        }, 2200);
      }
    });
  }

  const protocolModal = el("protocol-modal");
  const closeProtocol = el("btn-close-protocol-modal");
  const copyProtocol = el("btn-copy-protocol");
  if (closeProtocol) {
    closeProtocol.addEventListener("click", () => closeModalDialog(protocolModal));
  }
  if (protocolModal) {
    protocolModal.addEventListener("click", (ev) => {
      if (ev.target === protocolModal) closeModalDialog(protocolModal);
    });
  }
  if (copyProtocol) {
    copyProtocol.addEventListener("click", async () => {
      const val = el("protocol-draft-text")?.value || "";
      if (val) await copyTextToClipboard(val, copyProtocol, "Texto copiado ✓");
    });
  }
}

export async function openShareModal() {
  bindReportModals();
  const modal = el("share-modal");
  const urlInput = el("share-url-input");
  const qrContainer = el("share-qr-container");
  const qrNote = el("share-qr-note");
  if (!modal) return;

  try {
    const [{ createQrSvgElement }, url] = await Promise.all([loadQrCode(), buildCurrentShareUrl()]);
    if (urlInput) urlInput.value = url;
    if (qrContainer) {
      qrContainer.replaceChildren();
      try {
        const svg = createQrSvgElement(document, url, {
          size: 196,
          label: "QR Code offline com os parâmetros da simulação",
        });
        qrContainer.appendChild(svg);
        if (qrNote) {
          qrNote.textContent =
            "Escaneie em outro aparelho ou compartilhe o link. Tudo vai salvo direto no endereço da página.";
        }
      } catch {
        const msg = document.createElement("p");
        msg.className = "share-qr-note";
        msg.textContent =
          "Configuração muito grande para QR Code; utilize o botão Copiar link abaixo.";
        qrContainer.appendChild(msg);
        if (qrNote) qrNote.textContent = "";
      }
    }
  } catch (err) {
    if (urlInput) urlInput.value = "";
    if (qrContainer) qrContainer.replaceChildren();
    if (qrNote) {
      qrNote.textContent =
        err instanceof Error ? err.message : "Não foi possível gerar o link.";
    }
  }
  showModalDialog(modal);
}

export async function openProtocolModal() {
  bindReportModals();
  const modal = el("protocol-modal");
  const textarea = el("protocol-draft-text");
  if (!modal || !textarea) return;
  try {
    const { buildProtocolDraft, collectPanelParameters } = await loadReportTools();
    const ctx = await getActiveCalcContext(collectPanelParameters);
    if (!ctx) return;
    textarea.value = buildProtocolDraft({
      calcKey: ctx.calcKey,
      submode: ctx.submode,
      calcTitle: ctx.meta.title,
      refDateLabel: ctx.refDateLabel,
      paramsSummary: ctx.paramsList,
      resultEl: ctx.resultEl,
    });
  } catch (err) {
    textarea.value = err instanceof Error ? err.message : "Não foi possível gerar o rascunho.";
  }
  showModalDialog(modal);
}

export async function triggerPrintDossier() {
  try {
    await refreshPrintDossierOnly(appState.recomputeToken);
  } catch {
    // Imprime mesmo se o cabeçalho auxiliar falhar ao montar.
  }
  window.print();
}

function getActiveReportToolbarEl() {
  if (!appState.activeReportToolbarEl) {
    appState.activeReportToolbarEl = el("active-report-toolbar");
  }
  return appState.activeReportToolbarEl;
}

export function getCompareScopeKey(ctx) {
  if (!ctx) return "";
  return `${ctx.calcKey || ""}:${ctx.submode || ""}`;
}

export function extractKpiSnapshot(ctx, { createScenarioSnapshot } = {}) {
  if (!ctx || !ctx.resultEl) return null;
  const boxes = Array.from(ctx.resultEl.querySelectorAll(".kpi-box"));
  const metrics = [];
  const usedKeys = new Set();
  for (const box of boxes) {
    const label = String(box.querySelector(".kpi-label")?.textContent || "")
      .replace(/\s+/g, " ")
      .trim();
    const rawVal = String(box.querySelector(".kpi-value")?.textContent || "")
      .replace(/\s+/g, " ")
      .trim();
    if (!label || !rawVal) continue;
    const baseKey =
      label
        .toLowerCase()
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .replace(/[^a-z0-9]+/g, "_")
        .replace(/^_|_$/g, "") || `kpi_${metrics.length + 1}`;
    let key = baseKey;
    let suffix = 2;
    while (usedKeys.has(key)) {
      key = `${baseKey}_${suffix++}`;
    }
    usedKeys.add(key);

    const moneyMatch = rawVal.match(/^([+-])?\s*R\$\s*([+-])?\s*([\d.]+,\d{2})/);
    if (moneyMatch) {
      const sign = moneyMatch[1] === "-" || moneyMatch[2] === "-" ? "-" : "";
      const valStr = `${sign}${moneyMatch[3].replaceAll(".", "").replace(",", ".")}`;
      metrics.push({ key, label, kind: "money", value: valStr, better: "neutral" });
      continue;
    }
    const pctMatch = rawVal.match(/^([+-]?(?:\d{1,3}(?:\.\d{3})*,\d+|\d+(?:[.,]\d+)?))\s*%$/);
    if (pctMatch) {
      const rawNum = pctMatch[1].replace(/^\+/, "");
      const valStr = rawNum.includes(",")
        ? rawNum.replaceAll(".", "").replace(",", ".")
        : rawNum;
      metrics.push({ key, label, kind: "pct", value: valStr, better: "neutral" });
      continue;
    }
    const intMatch = rawVal.match(/^([+-]?\d+)$/);
    if (intMatch) {
      metrics.push({
        key,
        label,
        kind: "int",
        value: intMatch[1].replace(/^\+/, ""),
        better: "neutral",
      });
    }
  }
  return createScenarioSnapshot({
    id: getCompareScopeKey(ctx),
    label: ctx.meta?.title || "Simulação",
    summary: ctx.refDateLabel || "",
    metrics,
  });
}

export async function renderCompareSlot(ctx = null, expectedToken = null) {
  const slotEl = el("eco-compare-slot");
  const mainHost = el("main-content");
  const activeKey = appState.activeCalcKey;
  if (!slotEl) return;
  const scopeKey = getCompareScopeKey(ctx);
  if (!appState.pinnedScenario || !ctx || !ctx.resultEl || appState.pinnedScenario.scopeKey !== scopeKey) {
    slotEl.hidden = true;
    slotEl.innerHTML = "";
    if (mainHost && slotEl.parentElement !== mainHost) {
      mainHost.appendChild(slotEl);
    }
    return;
  }
  const { compareScenarios, createScenarioSnapshot, renderCompareTable } = await loadCompareCore();
  if ((expectedToken !== null && appState.recomputeToken !== expectedToken) || appState.activeCalcKey !== activeKey) {
    return;
  }
  const currentSnapshot = extractKpiSnapshot(ctx, { createScenarioSnapshot });
  if (!currentSnapshot) {
    slotEl.hidden = true;
    slotEl.innerHTML = "";
    return;
  }
  const comparison = compareScenarios(appState.pinnedScenario.snapshot, currentSnapshot);
  if (!comparison.rows.length) {
    slotEl.hidden = true;
    slotEl.innerHTML = "";
    return;
  }
  const anchor = ctx.resultEl.closest?.(".split-grid") || ctx.resultEl;
  if (anchor.parentElement && slotEl.previousElementSibling !== anchor) {
    anchor.after(slotEl);
  }
  renderCompareTable(slotEl, comparison, {
    titleA: `Cenário A (${appState.pinnedScenario.label})`,
    titleB: `Cenário B (Atual · ${ctx.refDateLabel || "vigente"})`,
    heading: `Comparação A×B · ${ctx.meta?.title || ""}`,
    doc: document,
  });
  slotEl.hidden = false;
}

export async function mountActiveReportToolbar(ctx = null, expectedToken = null) {
  bindReportModals();
  const hostEl = getActiveReportToolbarEl();
  const activeKey = appState.activeCalcKey;
  if (!hostEl) return;
  const [{ mountReportToolbar, buildDireitosCalendar2027Ics, triggerIcsDownload }, { createScenarioSnapshot }] = await Promise.all([
    loadReportTools(),
    loadCompareCore(),
  ]);
  if ((expectedToken !== null && appState.recomputeToken !== expectedToken) || appState.activeCalcKey !== activeKey) {
    return;
  }
  const resolvedCtx = ctx || (await getActiveCalcContext());
  if ((expectedToken !== null && appState.recomputeToken !== expectedToken) || appState.activeCalcKey !== activeKey) {
    return;
  }
  const tabHash = getCurrentCanonicalTabHash();
  const calendarScopes = new Set(["bolsa-familia", "inss", "abono", "incapacidade"]);
  const showCalendar = calendarScopes.has(tabHash);
  const scopeKey = getCompareScopeKey(resolvedCtx);
  const hasPin = Boolean(appState.pinnedScenario && scopeKey && appState.pinnedScenario.scopeKey === scopeKey);
  const canCompare = Boolean(
    resolvedCtx && extractKpiSnapshot(resolvedCtx, { createScenarioSnapshot })?.metrics?.length,
  );
  const existingBar = hostEl?.querySelector?.("[data-report-toolbar]");
  if (existingBar) {
    const btnCompare = hostEl.querySelector("#btn-report-compare");
    if (btnCompare) {
      btnCompare.classList?.toggle?.("is-active", hasPin);
      btnCompare.textContent = hasPin ? "Atualizar Cenário A" : "Comparar A×B";
      btnCompare.disabled = !canCompare;
      btnCompare.title = !canCompare
        ? "Sem métricas numéricas comparáveis neste resultado"
        : "";
    }
    const btnClear = hostEl.querySelector("#btn-report-clear-compare");
    if (btnClear) btnClear.hidden = !hasPin;
    const btnCal = hostEl.querySelector("#btn-report-calendar-2027");
    if (btnCal) btnCal.hidden = !showCalendar;
    const chkPrintQr = hostEl.querySelector("#chk-print-qr");
    if (chkPrintQr) chkPrintQr.checked = Boolean(appState.includeQrOnPrint);
    return;
  }
  mountReportToolbar(hostEl, {
    includeQrOnPrint: appState.includeQrOnPrint,
    hasPinnedScenario: hasPin,
    canCompare,
    onPrint: () => { void triggerPrintDossier(); },
    onCopySummary: copyCurrentSummary,
    onOpenProtocol: () => { void openProtocolModal(); },
    onOpenShare: () => { void openShareModal(); },
    onDownloadCalendar: () => {
      const curHash = getCurrentCanonicalTabHash();
      const scope = calendarScopes.has(curHash) ? curHash : "all";
      const ics = buildDireitosCalendar2027Ics({ scope });
      triggerIcsDownload("direitos-br-calendario-2027.ics", ics);
    },
    onPinCompare: async () => {
      const curCtx = await getActiveCalcContext();
      const { createScenarioSnapshot: createSnap } = await loadCompareCore();
      const snapshot = extractKpiSnapshot(curCtx, { createScenarioSnapshot: createSnap });
      if (!curCtx || !snapshot || !snapshot.metrics.length) return;
      appState.pinnedScenario = {
        scopeKey: getCompareScopeKey(curCtx),
        label: curCtx.refDateLabel || "A",
        snapshot,
      };
      await refreshActiveReportChrome();
    },
    onClearCompare: () => {
      appState.pinnedScenario = null;
      void refreshActiveReportChrome();
    },
    onTogglePrintQr: (checked) => {
      appState.includeQrOnPrint = checked;
      void refreshPrintDossierOnly();
    },
  });
  const mountedCalBtn = hostEl.querySelector?.("#btn-report-calendar-2027");
  if (mountedCalBtn) mountedCalBtn.hidden = !showCalendar;
}

export async function refreshActiveReportChrome(expectedToken = null) {
  const toolbarHost = getActiveReportToolbarEl();
  const mainHost = el("main-content");
  const activeCalcKey = appState.activeCalcKey;
  const isStale = () =>
    (expectedToken !== null && appState.recomputeToken !== expectedToken) ||
    appState.activeCalcKey !== activeCalcKey;
  if (!activeCalcKey || !CALC_META[activeCalcKey]) {
    if (toolbarHost) {
      toolbarHost.hidden = true;
      if (mainHost && toolbarHost.parentElement !== mainHost) {
        mainHost.prepend(toolbarHost);
      }
    }
    await renderCompareSlot(null, expectedToken);
    await refreshPrintDossierOnly(expectedToken);
    return;
  }
  const meta = CALC_META[activeCalcKey];
  const resultEl = el(meta.resultsId);
  const contentChildren = resultEl
    ? Array.from(resultEl.children).filter((child) => child.id !== "active-report-toolbar")
    : [];
  const hasOnlyError =
    contentChildren.length === 1 && contentChildren[0]?.classList?.contains("error-box");
  const shouldShow = Boolean(resultEl && contentChildren.length > 0 && !hasOnlyError);
  const { collectPanelParameters } = await loadReportTools();
  if (isStale()) return;
  const ctx = shouldShow ? await getActiveCalcContext(collectPanelParameters) : null;
  if (isStale()) return;
  if (toolbarHost) {
    if (shouldShow && resultEl && ctx) {
      await mountActiveReportToolbar(ctx, expectedToken);
      if (isStale()) return;
      if (toolbarHost.parentElement !== resultEl || resultEl.firstElementChild !== toolbarHost) {
        resultEl.prepend(toolbarHost);
      }
      toolbarHost.hidden = false;
    } else {
      toolbarHost.hidden = true;
      if (mainHost && toolbarHost.parentElement !== mainHost) {
        mainHost.prepend(toolbarHost);
      }
    }
  }
  await renderCompareSlot(ctx, expectedToken);
  if (isStale()) return;
  await refreshPrintDossierOnly(expectedToken);
}
