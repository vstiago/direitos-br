"""Testes unitários Node.js (Zero-PII) para módulos UX v0.18.0 (WBS 15.1-15.4)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def _run_node_module_script(js_body: str) -> dict[str, object]:
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", js_body],
        cwd=WEB_DIR,
        check=False,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"Node script falhou: {proc.stderr}\n{proc.stdout}"
    parsed: dict[str, object] = json.loads(proc.stdout.strip())
    return parsed


def test_qrcode_pure_js_encoder_and_svg_builder() -> None:
    script = """
import assert from "node:assert/strict";
import {
  __QR_TEST_INTERNALS,
  createQrSvgElement,
  encodeQrMatrix,
  qrMatrixToSvgPath,
} from "./qrcode.js";

const { QR_VERSION_EC_L, rsRemainder, versionBits } = __QR_TEST_INTERNALS;
const EXPECTED_FMT = [0x77c4, 0x72f3, 0x7daa, 0x789d, 0x662f, 0x6318, 0x6c41, 0x6976];
const ALIGNMENT = [
  [], [], [6, 18], [6, 22], [6, 26], [6, 30], [6, 34],
  [6, 22, 38], [6, 24, 42], [6, 26, 46], [6, 28, 50],
  [6, 30, 54], [6, 32, 58], [6, 34, 62],
  [6, 26, 46, 66], [6, 26, 48, 70], [6, 26, 50, 74],
  [6, 30, 54, 78], [6, 30, 56, 82], [6, 30, 58, 86], [6, 34, 62, 90],
];

function evalMask(maskId, r, c) {
  switch (maskId) {
    case 0: return (r + c) % 2 === 0;
    case 1: return r % 2 === 0;
    case 2: return c % 3 === 0;
    case 3: return (r + c) % 3 === 0;
    case 4: return (Math.floor(r / 2) + Math.floor(c / 3)) % 2 === 0;
    case 5: return ((r * c) % 2) + ((r * c) % 3) === 0;
    case 6: return (((r * c) % 2) + ((r * c) % 3)) % 2 === 0;
    case 7: return (((r + c) % 2) + ((r * c) % 3)) % 2 === 0;
    default: throw new Error(`Mask invalida: ${maskId}`);
  }
}

function decodeAndVerifyQr(text) {
  const mat = encodeQrMatrix(text);
  const { version, size, mask, modules } = mat;
  assert.equal(size, 17 + version * 4);
  assert.equal(modules[0][0], true);
  assert.equal(modules[size - 8][8], true);

  // Verify Copy 1 & Copy 2 Format Information (MSB 14 down to LSB 0)
  const copy1Coords = [
    [8, 0], [8, 1], [8, 2], [8, 3], [8, 4], [8, 5],
    [8, 7], [8, 8], [7, 8],
    [5, 8], [4, 8], [3, 8], [2, 8], [1, 8], [0, 8],
  ];
  const copy2Coords = [
    [size - 1, 8], [size - 2, 8], [size - 3, 8],
    [size - 4, 8], [size - 5, 8], [size - 6, 8], [size - 7, 8],
    [8, size - 8], [8, size - 7], [8, size - 6], [8, size - 5],
    [8, size - 4], [8, size - 3], [8, size - 2], [8, size - 1],
  ];
  const readFmt = (coords) => {
    let val = 0;
    for (const [r, c] of coords) val = (val << 1) | (modules[r][c] ? 1 : 0);
    return val;
  };
  assert.equal(readFmt(copy1Coords), EXPECTED_FMT[mask]);
  assert.equal(readFmt(copy2Coords), EXPECTED_FMT[mask]);

  // Verify V7+ Version Information blocks
  if (version >= 7) {
    let v1 = 0;
    let v2 = 0;
    for (let i = 0; i < 18; i += 1) {
      const a = Math.floor(i / 3);
      const b = size - 11 + (i % 3);
      if (modules[a][b]) v1 |= 1 << i;
      if (modules[b][a]) v2 |= 1 << i;
    }
    assert.equal(v1, versionBits(version));
    assert.equal(v2, versionBits(version));
  }

  // Reconstruct function-module mask to read raw bitstream
  const isFunc = Array.from({ length: size }, () => new Array(size).fill(false));
  const markBox = (r0, c0, h, w) => {
    for (let r = r0; r < r0 + h; r += 1) {
      for (let c = c0; c < c0 + w; c += 1) isFunc[r][c] = true;
    }
  };
  markBox(0, 0, 9, 9);
  markBox(0, size - 8, 9, 8);
  markBox(size - 8, 0, 8, 9);
  for (let i = 8; i < size - 8; i += 1) {
    isFunc[6][i] = true;
    isFunc[i][6] = true;
  }
  for (const r of ALIGNMENT[version]) {
    for (const c of ALIGNMENT[version]) {
      const overlaps =
        (r <= 8 && c <= 8) || (r <= 8 && c >= size - 9) || (r >= size - 9 && c <= 8);
      if (!overlaps) markBox(r - 2, c - 2, 5, 5);
    }
  }
  if (version >= 7) {
    markBox(0, size - 11, 6, 3);
    markBox(size - 11, 0, 3, 6);
  }

  const bits = [];
  let upward = true;
  for (let col = size - 1; col >= 1; col -= 2) {
    if (col === 6) col -= 1;
    for (let step = 0; step < size; step += 1) {
      const r = upward ? size - 1 - step : step;
      for (let dx = 0; dx < 2; dx += 1) {
        const c = col - dx;
        if (!isFunc[r][c]) {
          const bit = (modules[r][c] ? 1 : 0) ^ (evalMask(mask, r, c) ? 1 : 0);
          bits.push(bit);
        }
      }
    }
    upward = !upward;
  }

  const spec = QR_VERSION_EC_L[version];
  const cw = new Uint8Array(spec.total);
  for (let i = 0; i < spec.total; i += 1) {
    let b = 0;
    for (let k = 0; k < 8; k += 1) b = (b << 1) | bits[i * 8 + k];
    cw[i] = b;
  }

  // De-interleave blocks & verify zero RS errors on every block
  const blocks = [];
  for (const [count, dLen, ecLen] of spec.groups) {
    for (let i = 0; i < count; i += 1) {
      blocks.push({ d: new Uint8Array(dLen), ec: new Uint8Array(ecLen) });
    }
  }
  let pos = 0;
  const maxD = Math.max(...blocks.map((b) => b.d.length));
  const maxEc = Math.max(...blocks.map((b) => b.ec.length));
  for (let i = 0; i < maxD; i += 1) {
    for (const blk of blocks) if (i < blk.d.length) blk.d[i] = cw[pos++];
  }
  for (let i = 0; i < maxEc; i += 1) {
    for (const blk of blocks) if (i < blk.ec.length) blk.ec[i] = cw[pos++];
  }
  assert.equal(pos, spec.total);

  for (const blk of blocks) {
    const computedEc = rsRemainder(blk.d, blk.ec.length);
    assert.deepEqual(Array.from(computedEc), Array.from(blk.ec));
  }

  const dataStream = [];
  for (const blk of blocks) {
    for (const byte of blk.d) {
      for (let b = 7; b >= 0; b -= 1) dataStream.push((byte >>> b) & 1);
    }
  }
  const readBits = (offset, n) => {
    let val = 0;
    for (let i = 0; i < n; i += 1) val = (val << 1) | dataStream[offset + i];
    return val;
  };
  assert.equal(readBits(0, 4), 0b0100);
  const countBits = version <= 9 ? 8 : 16;
  const byteLen = readBits(4, countBits);
  const decodedBytes = new Uint8Array(byteLen);
  let bitOff = 4 + countBits;
  for (let i = 0; i < byteLen; i += 1) {
    decodedBytes[i] = readBits(bitOff, 8);
    bitOff += 8;
  }
  const decoded = new TextDecoder("utf-8", { fatal: true }).decode(decodedBytes);
  assert.equal(decoded, text);
  return mat;
}

const shortText = "https://vstiago.github.io/direitos-br/#mcmv&s=eyJ2IjoxfQ";
const m1 = decodeAndVerifyQr(shortText);
assert.ok(m1.version >= 2 && m1.version <= 5);

const mMed = decodeAndVerifyQr("https://vstiago.github.io/direitos-br/#saude&s=" + "B".repeat(75));
assert.ok(mMed.version >= 5 && mMed.version <= 7);

const mV8 = decodeAndVerifyQr("https://vstiago.github.io/direitos-br/#inss&s=" + "C".repeat(140));
assert.ok(mV8.version >= 7);

const m2 = decodeAndVerifyQr(
  "https://vstiago.github.io/direitos-br/#consumidor&s=" + "A".repeat(420),
);
assert.ok(m2.version >= 14 && m2.version <= 20);

const svgPath = qrMatrixToSvgPath(m1, 4);
assert.equal(svgPath.viewBoxSize, m1.size + 8);
assert.ok(svgPath.pathData.startsWith("M"));

function makeNode(tag) {
  const attrs = {};
  const children = [];
  return {
    tagName: tag,
    children,
    setAttribute(k, v) { attrs[k] = String(v); },
    getAttribute(k) { return attrs[k]; },
    appendChild(child) { children.push(child); return child; },
  };
}
const mockDoc = { createElementNS(_ns, tag) { return makeNode(tag); } };
const svgEl = createQrSvgElement(mockDoc, shortText, { size: 120, label: "QR Teste" });
assert.equal(svgEl.tagName, "svg");
assert.equal(svgEl.children.length, 2);
assert.equal(svgEl.getAttribute("width"), "120");
assert.equal(svgEl.getAttribute("aria-label"), "QR Teste");

let tooLargeErr = false;
try {
  encodeQrMatrix("X".repeat(3200));
} catch {
  tooLargeErr = true;
}
assert.equal(tooLargeErr, true);

console.log(JSON.stringify({ v1: m1.version, size1: m1.size, v2: m2.version }));
"""
    data = _run_node_module_script(script)
    assert int(str(data["v1"])) >= 2
    assert int(str(data["v2"])) >= 14


def test_share_state_roundtrip_and_strict_zero_pii_filtering() -> None:
    script = """
import assert from "node:assert/strict";
import { encodeShareFragment, parseShareFragment } from "./share-state.js";

const frag = encodeShareFragment({
  tabHash: "mcmv",
  refDate: "2026-10-15",
  fields: {
    "mcmv-renda": "2500.00",
    "mcmv-cotista": true,
    "cpf": "12345678900",
    "nis": "12345",
    "nome": "Joao",
    "cartao_sus": "999",
    "numero_lme": "LME1",
    "cid10": "A00",
    "campo-nao-permitido": "abc",
  },
  allowedFieldIds: ["mcmv-renda", "mcmv-cotista", "cpf", "nis"],
});

assert.ok(frag.startsWith("#mcmv&s="));
assert.equal(frag.includes("?"), false);

const parsed = parseShareFragment(frag, {
  allowedFieldIdsByTab: { mcmv: ["mcmv-renda", "mcmv-cotista"] },
});
assert.equal(parsed.ok, true);
assert.equal(parsed.tabHash, "mcmv");
assert.equal(parsed.refDate, "2026-10-15");
assert.deepEqual(parsed.fields, { "mcmv-renda": "2500.00", "mcmv-cotista": true });

const famFrag = encodeShareFragment({
  tabHash: "familia",
  refDate: "2026-10-15",
  fields: { "fam-cad-inscrito": true },
  members: [
    {
      idade: 34,
      renda_mensal: "450.00",
      pcd: false,
      cpf: "00011122233",
      nome: "Maria",
    },
  ],
  allowedFieldIds: ["fam-cad-inscrito"],
});
const famParsed = parseShareFragment(famFrag, {
  allowedFieldIdsByTab: { familia: ["fam-cad-inscrito"] },
});
assert.equal(famParsed.ok, true);
assert.equal(famParsed.members.length, 1);
assert.equal(famParsed.members[0].idade, 34);
assert.equal(famParsed.members[0].cpf, undefined);
assert.equal(famParsed.members[0].nome, undefined);

const plainHash = parseShareFragment("#irrf");
assert.equal(plainHash, null);

const invalidHash = parseShareFragment("#mcmv&s=!!!invalido!!!");
assert.equal(invalidHash.ok, false);

console.log(JSON.stringify({ ok: true }));
"""
    data = _run_node_module_script(script)
    assert data["ok"] is True


def test_shared_state_store_session_reuse_and_no_clobber() -> None:
    script = """
import assert from "node:assert/strict";
import { createSharedStateStore } from "./shared-state.js";

const mem = new Map();
const storage = {
  getItem: (k) => (mem.has(k) ? mem.get(k) : null),
  setItem: (k, v) => { mem.set(k, String(v)); },
  removeItem: (k) => { mem.delete(k); },
};

const store = createSharedStateStore({ storage });
assert.equal(store.capture("mcmv-renda", "2500", { isUserEdit: true }), true);
assert.equal(store.capture("irrf-bruto", "5000", { isUserEdit: true }), true);
assert.equal(store.capture("fam-cad-inscrito", true, { isUserEdit: true }), true);

// Presets or programmatic updates must not pollute shared store
assert.equal(store.capture("edu-renda", "9999.00", { isUserEdit: false }), false);

// Prefill applies to untouched fields across calculators
const eduPrefill = store.computePanelPrefill(["edu-renda", "edu-membros", "edu-cadunico"]);
assert.deepEqual(
  eduPrefill.updates.map((u) => [u.id, u.value]),
  [["edu-renda", "2500.00"], ["edu-cadunico", true]],
);

// Manually edited field in another tab is NOT overwritten by prefill
store.capture("clt-r-bruto", "8000", { isUserEdit: true });
const reloaded = createSharedStateStore({ storage });
const cltPrefill = reloaded.computePanelPrefill(["clt-r-bruto", "clt-r-deps"]);
assert.equal(cltPrefill.updates.length, 0);

// Toggle sync off blocks prefill
reloaded.setSyncEnabled(false);
assert.equal(reloaded.computePanelPrefill(["sd-media"]).updates.length, 0);
reloaded.setSyncEnabled(true);

const chips = reloaded.getSummaryChips();
assert.ok(chips.some((c) => c.includes("Renda:")));
assert.ok(chips.some((c) => c.includes("CadÚnico: Sim")));

reloaded.clear();
assert.deepEqual(reloaded.getSummaryChips(), []);
assert.equal(mem.size, 0);

console.log(JSON.stringify({ chipsCount: chips.length }));
"""
    data = _run_node_module_script(script)
    assert int(str(data["chipsCount"])) >= 3


def test_report_tools_protocol_draft_and_print_dossier() -> None:
    script = """
import assert from "node:assert/strict";
import {
  buildPlainTextSummary,
  buildProtocolDraft,
  populatePrintDossier,
} from "./report-tools.js";

const mockResultEl = { textContent: "Elegível\\nValor estimado: R$ 691,00/mês" };

const summary = buildPlainTextSummary({
  calcTitle: "Família (11 Programas Sociais)",
  refDateLabel: "2026-10-15",
  paramsSummary: [{ label: "CadÚnico", value: "Sim" }],
  resultEl: mockResultEl,
  disclaimer: "Simulador educacional.",
});
assert.ok(summary.includes("DIREITOS BR — RESUMO DE SIMULAÇÃO (ZERO-PII)"));
assert.ok(summary.includes("CadÚnico: Sim"));

const consDraft = buildProtocolDraft({
  calcKey: "consumidor",
  submode: "anac",
  calcTitle: "Direitos do Consumidor",
  refDateLabel: "2026-10-15",
  paramsSummary: [{ label: "Atraso (h)", value: "5" }],
  resultEl: mockResultEl,
});
assert.ok(consDraft.includes("ANAC"));
assert.ok(consDraft.includes("[INSIRA Nº DO PROTOCOLO OU DATA]"));

const susDraft = buildProtocolDraft({
  calcKey: "saude",
  submode: "falta_sus",
  calcTitle: "Falta de Medicamento no SUS",
  refDateLabel: "2026-10-15",
  paramsSummary: [{ label: "Dias em falta", value: "30" }],
  resultEl: mockResultEl,
});
assert.ok(susDraft.includes("Ouvidoria SUS (136)"));

const genDraft = buildProtocolDraft({
  calcKey: "familia",
  calcTitle: "Bolsa Família",
  refDateLabel: "2026-10-15",
  paramsSummary: [],
  resultEl: mockResultEl,
});
assert.ok(genDraft.includes("CRAS / CadÚnico"));

function makeDomNode(tag) {
  const attrs = {};
  const node = {
    tagName: tag.toUpperCase(),
    className: "",
    textContent: "",
    children: [],
    setAttribute(k, v) { attrs[k] = String(v); },
    getAttribute(k) { return attrs[k]; },
    append(...items) { node.children.push(...items); },
    appendChild(item) { node.children.push(item); return item; },
    replaceChildren(...items) { node.children = [...items]; },
  };
  return node;
}
const mockDoc = {
  createElement(tag) { return makeDomNode(tag); },
  createElementNS(_ns, tag) { return makeDomNode(tag); },
};

const headerEl = {
  ownerDocument: mockDoc,
  children: [],
  replaceChildren(...n) { this.children = [...n]; },
};
const footerEl = {
  ownerDocument: mockDoc,
  children: [],
  replaceChildren(...n) { this.children = [...n]; },
};

populatePrintDossier({
  headerEl,
  footerEl,
  calcTitle: "MCMV",
  calcCategory: "Família, Casa e Contas",
  refDateLabel: "2026-10-15",
  paramsSummary: [{ label: "Renda familiar", value: "R$ 2.500,00" }],
  shareUrl: "https://vstiago.github.io/direitos-br/#mcmv&s=eyJ2IjoxfQ",
  includeQr: true,
});
assert.ok(headerEl.children.length >= 3);
assert.equal(footerEl.children.length, 2);
assert.equal(footerEl.children[1].children[0].tagName, "SVG");

// Disable QR
populatePrintDossier({
  headerEl,
  footerEl,
  calcTitle: "MCMV",
  includeQr: false,
  shareUrl: "https://vstiago.github.io/direitos-br/#mcmv&s=eyJ2IjoxfQ",
});
assert.equal(footerEl.children.length, 1);

// Oversized QR degrades cleanly without throwing
populatePrintDossier({
  headerEl,
  footerEl,
  calcTitle: "MCMV",
  includeQr: true,
  shareUrl: "https://vstiago.github.io/direitos-br/#mcmv&s=" + "Z".repeat(3200),
});
assert.equal(footerEl.children.length, 2);
assert.equal(footerEl.children[1].children[0].className, "print-qr-fallback");

console.log(JSON.stringify({ ok: true }));
"""
    data = _run_node_module_script(script)
    assert data["ok"] is True


def test_shared_field_links_exist_in_index_html() -> None:
    script = """
import fs from "node:fs";
import assert from "node:assert/strict";
import { SHARED_FIELD_LINKS } from "./shared-state.js";

const html = fs.readFileSync("./index.html", "utf8");
const missing = [];
for (const [groupKey, def] of Object.entries(SHARED_FIELD_LINKS)) {
  for (const controlId of def.controls) {
    if (!html.includes(`id="${controlId}"`)) {
      missing.push(`${groupKey}:${controlId}`);
    }
  }
}
assert.deepEqual(missing, []);
console.log(JSON.stringify({ checkedGroups: Object.keys(SHARED_FIELD_LINKS).length }));
"""
    data = _run_node_module_script(script)
    assert int(str(data["checkedGroups"])) >= 10
