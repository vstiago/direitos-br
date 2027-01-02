// @ts-check
/**
 * Estado compartilhado mínimo da aplicação e helpers DOM/monetários usados no boot.
 * Utilitários pesados de renderização e casos de demonstração ficam em render-utils.js (lazy).
 */

export const APP_BASE_URL = new URL("../", import.meta.url);

export const AVISO_LEGAL =
  "Resultado informativo baseado exclusivamente nos parâmetros legais federais vigentes e " +
  "nos dados anônimos declarados. Não substitui a análise oficial do CRAS, INSS, MTE, MEC, " +
  "instituições financeiras, distribuidoras ou Defensoria Pública, nem constitui parecer " +
  "jurídico.";

/** @type {DireitosAppState} */
export const appState = {
  paramsBundle: null,
  consumidorBundle: null,
  saudeBundle: null,
  financeiroBundle: null,
  tributarioBundle: null,
  justicaBundle: null,
  aneelCatalog: null,
  bcbCatalog: null,
  membersState: [],
  householdFallback: null,
  activeCalcKey: null,
  webMcpController: null,
  pinnedScenario: null,
  includeQrOnPrint: true,
  isProgrammaticUpdate: false,
  defaultFormSnapshot: new Map(),
  recomputeToken: 0,
  sharedStore: null,
  activeReportToolbarEl: null,
  _reportModalsBound: false,
  _membersUiReady: false,
  cachedAllowedFieldsByTab: null,
};

/** @param {string} id @returns {HTMLElement | null} */
export function el(id) {
  return document.getElementById(id);
}

/** @type {Record<string, string>} */
const HTML_ESCAPE_MAP = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#39;",
};

/** @param {unknown} value @returns {string} */
export function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => HTML_ESCAPE_MAP[ch]);
}

/** @param {HTMLElement | null | undefined} target @param {unknown} err */
export function renderErrorBox(target, err) {
  if (!target) return;
  const box = document.createElement("div");
  box.className = "error-box";
  box.textContent = err instanceof Error ? err.message : String(err ?? "Erro inesperado.");
  target.replaceChildren(box);
}

/** @returns {string} */
export function getSelectedRefDate() {
  const select = /** @type {HTMLSelectElement | null} */ (el("ref-date-select"));
  return select?.value || "2026-11-01";
}

/** @returns {string} */
export function getPathnameSlug() {
  if (typeof window === "undefined") return "";
  const basePath = APP_BASE_URL.pathname;
  const curPath = window.location.pathname || "/";
  if (!curPath.startsWith(basePath)) return "";
  const rel = curPath.slice(basePath.length).replace(/\/index\.html$/, "").replace(/^\/+|\/+$/g, "");
  if (!rel || rel.includes("/")) return "";
  return rel.toLowerCase();
}

/** @param {HTMLElement | null | undefined} panelEl */
export function resetPanelFieldsToDefaults(panelEl) {
  if (!panelEl) return;
  panelEl.querySelectorAll("input, select, textarea").forEach((node) => {
    if (!node.id) return;
    const spec = appState.defaultFormSnapshot.get(node.id);
    if (!spec) return;
    const field = /** @type {HTMLInputElement} */ (node);
    if (spec.kind === "checked") {
      field.checked = spec.value;
    } else {
      field.value = spec.value;
    }
  });
}

/** @param {string | number | bigint | null | undefined} decimalStr @returns {string} */
export function formatBrlStr(decimalStr) {
  let str = String(decimalStr ?? "0").trim();
  if (!str) str = "0";
  if (str.includes(",") && !str.includes(".")) str = str.replace(",", ".");
  else if (str.includes(",") && str.includes(".")) str = str.replace(/\./g, "").replace(",", ".");
  const match = /^([+-])?(?:(\d+)(?:\.(\d*))?|\.(\d+))$/.exec(str);
  if (!match) return "R$ 0,00";
  const sign = match[1] === "-" ? -1n : 1n;
  const intPart = match[2] ?? "0";
  const fracPart = match[3] ?? match[4] ?? "";
  const intVal = sign * BigInt((intPart + fracPart).replace(/^0+(?=\d)/, "") || "0");
  let cents = intVal;
  if (fracPart.length < 2) cents = intVal * 10n ** BigInt(2 - fracPart.length);
  else if (fracPart.length > 2) {
    const denom = 10n ** BigInt(fracPart.length - 2);
    const neg = intVal < 0n;
    const absV = neg ? -intVal : intVal;
    const q = absV / denom;
    const r = absV % denom;
    const rounded = r * 2n >= denom ? q + 1n : q;
    cents = neg ? -rounded : rounded;
  }
  const neg = cents < 0n;
  const s = (neg ? -cents : cents).toString().padStart(3, "0");
  const rawInt = s.slice(0, s.length - 2) || "0";
  const grp = rawInt.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  return `R$ ${neg ? "-" : ""}${grp},${s.slice(s.length - 2)}`;
}

/** @param {ParamsBundleLike | null | undefined} bundle @param {string | null} [referenceDateIso] @returns {{ params: ParamsVersionLike, refDate: string }} */
export function loadParamsLite(bundle, referenceDateIso = null) {
  if (!bundle || !Array.isArray(bundle.versions) || bundle.versions.length === 0) {
    throw new Error("Pacote de parâmetros normativos inválido ou vazio.");
  }
  const now = new Date();
  const fallbackIso = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
  const refDate =
    referenceDateIso && String(referenceDateIso).trim() ? String(referenceDateIso).trim() : fallbackIso;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(refDate)) {
    throw new Error(`Data de referência inválida: '${refDate}'. Use YYYY-MM-DD.`);
  }
  const sorted = [...bundle.versions].sort((a, b) =>
    a.meta.effective_from.localeCompare(b.meta.effective_from),
  );
  const applicable = sorted.filter((item) => item.meta.effective_from <= refDate);
  if (applicable.length === 0) {
    throw new Error(
      `Data de referência ${refDate} é anterior à primeira tabela vigente disponível (${sorted[0].meta.effective_from}).`,
    );
  }
  return { params: applicable[applicable.length - 1], refDate };
}
