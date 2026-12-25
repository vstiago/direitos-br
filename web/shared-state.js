// @ts-check
/**
 * Perfil compartilhado de sessão (sem dados pessoais) para reaproveitar dados comuns entre calculadoras.
 * Armazena apenas valores numéricos e flags cadastrais genéricas em memória / sessionStorage.
 */

import { containsPiiValue } from "./vendor/ecobr/pii-guard.js";

/** @typedef {"money" | "int" | "bool"} SharedFieldType */
/** @typedef {keyof typeof SHARED_FIELD_LINKS} SharedFieldKey */
/** @typedef {string | boolean} SharedFieldValue */

/**
 * @typedef {object} SharedFieldDef
 * @property {string} label
 * @property {SharedFieldType} type
 * @property {readonly string[]} controls
 */

/**
 * @typedef {object} SharedStorageLike
 * @property {(key: string) => string | null} getItem
 * @property {(key: string, value: string) => void} setItem
 * @property {(key: string) => void} removeItem
 */

/**
 * @typedef {object} SharedPrefillUpdate
 * @property {string} id
 * @property {SharedFieldKey} canonicalKey
 * @property {SharedFieldType} type
 * @property {SharedFieldValue} value
 */

/**
 * @typedef {object} SharedPrefillResult
 * @property {SharedPrefillUpdate[]} updates
 * @property {string[]} reusedLabels
 */

/**
 * @typedef {object} SharedStateSnapshot
 * @property {boolean} syncEnabled
 * @property {Record<string, SharedFieldValue>} values
 * @property {string[]} editedControls
 */

/**
 * @typedef {object} DireitosSharedStateStore
 * @property {(controlId: string, rawValue: unknown, options?: { isUserEdit?: boolean }) => boolean} capture
 * @property {(totalIncomeRaw: unknown, memberCount: unknown, options?: { isUserEdit?: boolean }) => boolean} captureHousehold
 * @property {(controlId: string) => void} markEdited
 * @property {(controlIds: Iterable<string>) => void} resetEditedForControls
 * @property {(enabled: boolean) => void} setSyncEnabled
 * @property {() => boolean} isSyncEnabled
 * @property {(panelControlIds: Iterable<string>) => SharedPrefillResult} computePanelPrefill
 * @property {() => string[]} getSummaryChips
 * @property {() => SharedStateSnapshot} getStateSnapshot
 * @property {() => void} clear
 */

export const SHARED_STORAGE_KEY = "direitos_br_shared_v1";

export const SHARED_FIELD_LINKS = {
  renda_familiar: {
    label: "Renda familiar",
    type: /** @type {SharedFieldType} */ ("money"),
    controls: [
      "mcmv-renda",
      "rcb-renda",
      "edu-renda",
      "pcd-pl-renda",
      "cnh-renda",
      "antt-renda",
      "prio-renda",
      "saude-fp-renda-total",
      "trib-cb-renda",
      "just-grat-renda",
    ],
  },
  membros_familia: {
    label: "Membros da família",
    type: /** @type {SharedFieldType} */ ("int"),
    controls: [
      "edu-membros",
      "pcd-pl-membros",
      "cnh-membros",
      "saude-fp-membros",
      "trib-cb-membros",
      "just-grat-membros",
    ],
  },
  cadunico: {
    label: "CadÚnico",
    type: /** @type {SharedFieldType} */ ("bool"),
    controls: [
      "fam-cad-inscrito",
      "edu-cadunico",
      "acr-cadunico",
      "pcd-pl-cadunico",
      "cnh-cadunico",
      "defeso-cadunico",
      "antt-cadunico",
      "prio-cadunico",
      "saude-fp-cadunico",
      "trib-cb-cadunico",
    ],
  },
  bolsa_familia: {
    label: "Bolsa Família / BPC",
    type: /** @type {SharedFieldType} */ ("bool"),
    controls: ["fam-recebe-bf", "acr-bolsa-familia", "mcmv-bf-bpc", "just-grat-bf-bpc"],
  },
  pcd: {
    label: "PcD",
    type: /** @type {SharedFieldType} */ ("bool"),
    controls: ["acr-pcd", "pcd-pl-possui", "prio-pcd", "saude-fp-pcd"],
  },
  salario_bruto: {
    label: "Salário bruto",
    type: /** @type {SharedFieldType} */ ("money"),
    controls: [
      "irrf-bruto",
      "clt-r-bruto",
      "clt-f-bruto",
      "clt-13-bruto",
      "clt-dom-bruto",
      "clt-adic-bruto",
      "pj-clt-bruto",
      "sd-media",
      "ab-remuneracao",
      "inss-media",
      "inc-media",
      "mat-remuneracao",
      "pen-base",
    ],
  },
  idade: {
    label: "Idade",
    type: /** @type {SharedFieldType} */ ("int"),
    controls: [
      "inss-idade-anos",
      "rcb-idade",
      "pr-idade",
      "acr-idade",
      "cnh-idade",
      "antt-idade",
      "prio-idade",
      "saude-fp-idade",
    ],
  },
  dependentes: {
    label: "Dependentes",
    type: /** @type {SharedFieldType} */ ("int"),
    controls: [
      "irrf-dependentes",
      "clt-r-deps",
      "clt-f-deps",
      "clt-13-deps",
      "clt-dom-deps",
      "pj-deps",
      "trib-irpf-dep",
    ],
  },
  saldo_fgts: {
    label: "Saldo FGTS",
    type: /** @type {SharedFieldType} */ ("money"),
    controls: ["clt-r-fgts", "fgts-saldo"],
  },
  anos_trabalho: {
    label: "Tempo de trabalho",
    type: /** @type {SharedFieldType} */ ("int"),
    controls: ["clt-r-anos", "inss-tempo"],
  },
  renda_liquida: {
    label: "Renda líquida",
    type: /** @type {SharedFieldType} */ ("money"),
    controls: ["fin-sup-renda", "fin-consig-renda", "just-pen-renda-liq"],
  },
};

/** @type {Map<string, SharedFieldKey>} */
const CONTROL_TO_GROUP = new Map();
for (const [rawKey, def] of Object.entries(SHARED_FIELD_LINKS)) {
  const canonicalKey = /** @type {SharedFieldKey} */ (rawKey);
  for (const controlId of def.controls) {
    CONTROL_TO_GROUP.set(controlId, canonicalKey);
  }
}

/**
 * @param {SharedFieldType} type
 * @param {unknown} rawValue
 * @returns {SharedFieldValue | null}
 */
function normalizeSharedValue(type, rawValue) {
  if (type === "bool") {
    return Boolean(rawValue);
  }
  const str = String(rawValue ?? "").trim();
  if (!str || containsPiiValue(str)) return null;
  if (type === "money") {
    const cleaned = str.replace(",", ".");
    if (!/^\d+(?:\.\d{1,2})?$/.test(cleaned)) return null;
    const num = Number(cleaned);
    if (!Number.isFinite(num) || num <= 0) return null;
    return cleaned.includes(".") ? cleaned : `${cleaned}.00`;
  }
  if (type === "int") {
    if (!/^\d+$/.test(str)) return null;
    const num = Number(str);
    if (!Number.isSafeInteger(num) || num <= 0) return null;
    return String(num);
  }
  return str;
}

/**
 * @param {SharedFieldValue} raw
 * @returns {string}
 */
function formatMoneyChip(raw) {
  const num = Number(String(raw).replace(",", "."));
  if (!Number.isFinite(num)) return String(raw);
  return num.toLocaleString("pt-BR", {
    style: "currency",
    currency: "BRL",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

/**
 * @param {{ storage?: SharedStorageLike | null }} [options]
 * @returns {DireitosSharedStateStore}
 */
export function createSharedStateStore({ storage = null } = {}) {
  let syncEnabled = true;
  /** @type {Record<string, SharedFieldValue>} */
  let values = {};
  /** @type {Set<string>} */
  let editedControls = new Set();

  /** @returns {void} */
  function load() {
    if (!storage || typeof storage.getItem !== "function") return;
    try {
      const raw = storage.getItem(SHARED_STORAGE_KEY);
      if (!raw) return;
      const parsed = JSON.parse(raw);
      if (!parsed || typeof parsed !== "object") return;
      if (typeof parsed.syncEnabled === "boolean") {
        syncEnabled = parsed.syncEnabled;
      }
      if (parsed.values && typeof parsed.values === "object") {
        /** @type {Record<string, SharedFieldValue>} */
        const nextValues = {};
        for (const [key, def] of Object.entries(SHARED_FIELD_LINKS)) {
          if (Object.prototype.hasOwnProperty.call(parsed.values, key)) {
            const norm = normalizeSharedValue(def.type, parsed.values[key]);
            if (norm !== null && norm !== false) {
              nextValues[key] = norm;
            }
          }
        }
        values = nextValues;
      }
      if (Array.isArray(parsed.editedControls)) {
        editedControls = new Set(
          parsed.editedControls.filter((/** @type {unknown} */ id) => CONTROL_TO_GROUP.has(String(id))),
        );
      }
    } catch {
      values = {};
      editedControls = new Set();
    }
  }

  /** @returns {void} */
  function save() {
    if (!storage || typeof storage.setItem !== "function") return;
    try {
      storage.setItem(
        SHARED_STORAGE_KEY,
        JSON.stringify({
          syncEnabled,
          values,
          editedControls: [...editedControls],
        }),
      );
    } catch {
      // Ignora erro de quota/privacidade do navegador
    }
  }

  load();

  /**
   * @param {string} controlId
   * @param {unknown} rawValue
   * @param {{ isUserEdit?: boolean }} [options]
   * @returns {boolean}
   */
  function capture(controlId, rawValue, { isUserEdit = true } = {}) {
    const canonicalKey = CONTROL_TO_GROUP.get(controlId);
    if (!canonicalKey || !isUserEdit) return false;
    editedControls.add(controlId);
    if (!syncEnabled) {
      save();
      return false;
    }
    const def = SHARED_FIELD_LINKS[canonicalKey];
    const normalized = normalizeSharedValue(def.type, rawValue);
    if (normalized === null) {
      delete values[canonicalKey];
    } else if (def.type === "bool" && normalized === false) {
      delete values[canonicalKey];
    } else {
      values[canonicalKey] = normalized;
    }
    save();
    return true;
  }

  /**
   * @param {unknown} totalIncomeRaw
   * @param {unknown} memberCount
   * @param {{ isUserEdit?: boolean }} [options]
   * @returns {boolean}
   */
  function captureHousehold(totalIncomeRaw, memberCount, { isUserEdit = true } = {}) {
    if (!isUserEdit || !syncEnabled) return false;
    let changed = false;
    const normIncome = normalizeSharedValue("money", totalIncomeRaw);
    if (normIncome !== null) {
      values.renda_familiar = normIncome;
      changed = true;
    }
    const normMembers = normalizeSharedValue("int", memberCount);
    if (normMembers !== null) {
      values.membros_familia = normMembers;
      changed = true;
    }
    if (changed) save();
    return changed;
  }

  /**
   * @param {string} controlId
   * @returns {void}
   */
  function markEdited(controlId) {
    if (CONTROL_TO_GROUP.has(controlId)) {
      editedControls.add(controlId);
      save();
    }
  }

  /**
   * @param {Iterable<string>} controlIds
   * @returns {void}
   */
  function resetEditedForControls(controlIds) {
    for (const id of controlIds) {
      editedControls.delete(id);
    }
    save();
  }

  /**
   * @param {boolean} enabled
   * @returns {void}
   */
  function setSyncEnabled(enabled) {
    syncEnabled = Boolean(enabled);
    save();
  }

  /** @returns {boolean} */
  function isSyncEnabled() {
    return syncEnabled;
  }

  /**
   * @param {Iterable<string>} panelControlIds
   * @returns {SharedPrefillResult}
   */
  function computePanelPrefill(panelControlIds) {
    if (!syncEnabled) {
      return { updates: [], reusedLabels: [] };
    }
    /** @type {SharedPrefillUpdate[]} */
    const updates = [];
    /** @type {Set<string>} */
    const seenLabels = new Set();
    for (const controlId of panelControlIds) {
      const canonicalKey = CONTROL_TO_GROUP.get(controlId);
      if (!canonicalKey) continue;
      if (editedControls.has(controlId)) continue;
      if (!Object.prototype.hasOwnProperty.call(values, canonicalKey)) continue;
      const def = SHARED_FIELD_LINKS[canonicalKey];
      updates.push({
        id: controlId,
        canonicalKey,
        type: def.type,
        value: values[canonicalKey],
      });
      seenLabels.add(def.label);
    }
    return { updates, reusedLabels: [...seenLabels] };
  }

  /** @returns {string[]} */
  function getSummaryChips() {
    /** @type {string[]} */
    const chips = [];
    if (values.renda_familiar) {
      chips.push(`Renda: ${formatMoneyChip(values.renda_familiar)}`);
    }
    if (values.membros_familia) {
      chips.push(`Membros: ${values.membros_familia}`);
    }
    if (values.salario_bruto) {
      chips.push(`Salário: ${formatMoneyChip(values.salario_bruto)}`);
    }
    if (values.idade) {
      chips.push(`Idade: ${values.idade}a`);
    }
    if (values.dependentes) {
      chips.push(`Deps.: ${values.dependentes}`);
    }
    if (values.saldo_fgts) {
      chips.push(`FGTS: ${formatMoneyChip(values.saldo_fgts)}`);
    }
    if (values.anos_trabalho) {
      chips.push(`Tempo: ${values.anos_trabalho}a`);
    }
    if (values.cadunico) {
      chips.push("CadÚnico: Sim");
    }
    if (values.bolsa_familia) {
      chips.push("BF/BPC: Sim");
    }
    if (values.pcd) {
      chips.push("PcD: Sim");
    }
    return chips;
  }

  /** @returns {void} */
  function clear() {
    values = {};
    editedControls = new Set();
    if (storage && typeof storage.removeItem === "function") {
      try {
        storage.removeItem(SHARED_STORAGE_KEY);
      } catch {
        // Ignora erro de storage
      }
    }
  }

  /** @returns {SharedStateSnapshot} */
  function getStateSnapshot() {
    return {
      syncEnabled,
      values: { ...values },
      editedControls: [...editedControls],
    };
  }

  return {
    capture,
    captureHousehold,
    markEdited,
    resetEditedForControls,
    setSyncEnabled,
    isSyncEnabled,
    computePanelPrefill,
    getSummaryChips,
    getStateSnapshot,
    clear,
  };
}
