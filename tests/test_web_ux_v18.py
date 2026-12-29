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
    "chave_pix": "11999998888",
    "cvv": "999",
    "e2e_id": "E1234567890",
    "numero_recibo_irpf": "REC1234",
    "oab": "SP123456",
    "numero_autos": "0001234-55.2026.8.26.0100",
    "processo_judicial": "0001234",
    "nome_alimentando": "Fulano",
    "chave_nfe": "35260100000000000000550010000000011000000019",
    "cnh": "01234567890",
    "ait": "AIT-2026-999",
    "bilhete_onibus": "BIL-887766",
    "numero_cie": "CIE-554433",
    "numero_ciptea": "CIPTEA-1122",
    "campo-nao-permitido": "abc",
  },
  allowedFieldIds: [
    "mcmv-renda",
    "mcmv-cotista",
    "cpf",
    "nis",
    "chave_pix",
    "cvv",
    "e2e_id",
    "numero_recibo_irpf",
    "oab",
    "numero_autos",
    "processo_judicial",
    "nome_alimentando",
    "chave_nfe",
    "cnh",
    "ait",
    "bilhete_onibus",
    "numero_cie",
    "numero_ciptea",
  ],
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


def test_share_state_v2_compact_encoding_and_qr_capacity() -> None:
    script = """
import assert from "node:assert/strict";
import {
  DEFAULT_MEMBER_VALUES,
  encodeCompactMembers,
  encodeShareFragment,
  parseShareFragment,
} from "./share-state.js";
import { encodeQrMatrix } from "./qrcode.js";

function decodePayloadJson(fragment) {
  const b64 = fragment.split("&s=")[1].replaceAll("-", "+").replaceAll("_", "/");
  const pad = "=".repeat((4 - (b64.length % 4)) % 4);
  return JSON.parse(Buffer.from(b64 + pad, "base64").toString("utf8"));
}

// 1. Backwards compatibility with legacy v: 1 payloads
const legacyPayload = {
  v: 1,
  d: "2026-10-15",
  f: { "fam-cad-inscrito": true, "fam-kwh": "120", cpf: "12345678900" },
  m: [{ idade: 42, renda_mensal: "700.00", pcd: true, nome: "Jose", cpf: "999" }],
};
const legacyB64 = Buffer.from(JSON.stringify(legacyPayload), "utf8").toString("base64url");
const legacyParsed = parseShareFragment(`#familia&s=${legacyB64}`, {
  allowedFieldIdsByTab: { familia: ["fam-cad-inscrito", "fam-kwh"] },
});
assert.equal(legacyParsed.ok, true);
assert.equal(legacyParsed.version, 1);
assert.deepEqual(legacyParsed.fields, { "fam-cad-inscrito": true, "fam-kwh": "120" });
assert.equal(legacyParsed.members.length, 1);
assert.equal(legacyParsed.members[0].idade, 42);
assert.equal(legacyParsed.members[0].pcd, true);
assert.equal(legacyParsed.members[0].cpf, undefined);
assert.equal(legacyParsed.members[0].nome, undefined);

// 2. v: 2 delta encoding with defaultFields (omits unchanged fields and omits "f" if none differ)
const famDefaults = {
  "fam-cad-inscrito": true,
  "fam-meses-cad": "6",
  "fam-cad-averiguacao": false,
  "fam-cpf-resp": true,
  "fam-indigena-quilombola": false,
  "fam-recebe-bf": false,
  "fam-bf-atual": "0.00",
  "fam-coorte-bf": "post_2025_07",
  "fam-meses-prot": "0",
  "fam-saiu-bf": "",
  "fam-despesas-medicas": "0.00",
  "fam-kwh": "75",
  "fam-m3": "12",
  "fam-situacao-rua": false,
};
const unchangedFrag = encodeShareFragment({
  tabHash: "familia",
  refDate: "2026-11-01",
  fields: { ...famDefaults },
  defaultFields: famDefaults,
});
const unchangedRaw = decodePayloadJson(unchangedFrag);
assert.equal(unchangedRaw.v, 2);
assert.equal(unchangedRaw.f, undefined);

const editedFrag = encodeShareFragment({
  tabHash: "familia",
  refDate: "2026-11-01",
  fields: { ...famDefaults, "fam-recebe-bf": true, "fam-bf-atual": "691.00", "fam-kwh": "" },
  defaultFields: famDefaults,
});
const editedRaw = decodePayloadJson(editedFrag);
assert.deepEqual(editedRaw.f, {
  "fam-recebe-bf": true,
  "fam-bf-atual": "691.00",
  "fam-kwh": "",
});
const editedParsed = parseShareFragment(editedFrag, {
  allowedFieldIdsByTab: { familia: Object.keys(famDefaults) },
});
assert.equal(editedParsed.ok, true);
assert.equal(editedParsed.version, 2);
assert.deepEqual(editedParsed.fields, editedRaw.f);

// 3. Full fidelity across all 19 member fields + edge zeros + PII rejection on encode & decode
const edgeMembers = [
  {
    idade: 0,
    idade_meses: 0,
    renda_mensal: "0",
    renda_aprendiz_ou_estagio: "400.00",
    recebe_bpc: true,
    proposta_emprego_formal_salario: "1900.00",
    usa_aparelho_medico_eletrico: true,
    cpf_regular: false,
    frequencia_escolar_adequada: false,
    cpf: "12345678900",
    nome: "Bebe",
  },
  {
    idade: "31",
    idade_meses: 4,
    renda_mensal: "400.00",
    doador_medula_ossea: true,
    recebe_aposentadoria_ate_1sm: true,
    recebe_auxilio_inclusao: true,
    gestante: true,
    nutriz: true,
    estudante_ensino_medio_publico: true,
    modalidade_ensino_medio: "eja",
    ano_ensino_medio: 3,
    pessoa_que_menstrua: true,
    nis: "998877",
  },
  {},
];
const edgeFrag = encodeShareFragment({
  tabHash: "familia",
  refDate: "2026-11-01",
  fields: { ...famDefaults },
  members: edgeMembers,
  defaultFields: famDefaults,
});
const edgeRaw = decodePayloadJson(edgeFrag);
assert.equal(edgeRaw.m.length, 3);
assert.deepEqual(edgeRaw.m[2], {}); // empty all-default member preserved
assert.equal(JSON.stringify(edgeRaw).includes("12345678900"), false);
assert.equal(JSON.stringify(edgeRaw).includes("998877"), false);

// Simulate crafted v2 fragment attempting to inject unknown/PII short or long keys on decode
const injectedV2 = Buffer.from(
  JSON.stringify({ v: 2, d: "2026-11-01", m: [{ i: 25, cpf: "111", unknownKey: "x" }] }),
  "utf8",
).toString("base64url");
const decodedInjected = parseShareFragment(`#familia&s=${injectedV2}`);
assert.equal(decodedInjected.members[0].idade, 25);
assert.equal(decodedInjected.members[0].cpf, undefined);
assert.equal(decodedInjected.members[0].unknownKey, undefined);

const v22Share = encodeShareFragment({
  tabHash: "inquilinato",
  refDate: "2026-11-01",
  fields: {
    "moradia-mode": "inquilinato",
    "inq-aluguel": "2500.00",
    matricula_imovel: "998877",
    numero_dae: "123456",
    nome_locador: "Pessoa Secreta",
    esocial_codigo: "XYZ123",
  },
  defaultFields: { "moradia-mode": "mcmv", "inq-aluguel": "2000.00" },
});
const v22Parsed = parseShareFragment(v22Share);
assert.equal(v22Parsed.ok, true);
assert.equal(v22Parsed.tabHash, "inquilinato");
assert.equal(v22Parsed.fields.matricula_imovel, undefined);
assert.equal(v22Parsed.fields.numero_dae, undefined);
assert.equal(v22Parsed.fields.nome_locador, undefined);
assert.equal(v22Parsed.fields.esocial_codigo, undefined);

const edgeParsed = parseShareFragment(edgeFrag);
assert.equal(edgeParsed.members.length, 3);
assert.equal(edgeParsed.members[0].idade, 0);
assert.equal(edgeParsed.members[0].idade_meses, 0);
assert.equal(edgeParsed.members[0].renda_mensal, "0.00");
assert.equal(edgeParsed.members[0].renda_aprendiz_ou_estagio, "400.00");
assert.equal(edgeParsed.members[0].recebe_bpc, true);
assert.equal(edgeParsed.members[0].proposta_emprego_formal_salario, "1900.00");
assert.equal(edgeParsed.members[0].usa_aparelho_medico_eletrico, true);
assert.equal(edgeParsed.members[0].cpf_regular, false);
assert.equal(edgeParsed.members[0].frequencia_escolar_adequada, false);
assert.equal(edgeParsed.members[0].cpf, undefined);
assert.equal(edgeParsed.members[0].nome, undefined);
assert.equal(edgeParsed.members[1].idade, 31);
assert.equal(edgeParsed.members[1].idade_meses, 4);
assert.equal(edgeParsed.members[1].renda_mensal, "400.00");
assert.equal(edgeParsed.members[1].modalidade_ensino_medio, "eja");
assert.equal(edgeParsed.members[1].ano_ensino_medio, 3);
assert.equal(edgeParsed.members[1].doador_medula_ossea, true);
assert.equal(edgeParsed.members[1].recebe_aposentadoria_ate_1sm, true);
assert.equal(edgeParsed.members[1].recebe_auxilio_inclusao, true);
assert.equal(edgeParsed.members[1].nis, undefined);
assert.deepEqual(edgeParsed.members[2], DEFAULT_MEMBER_VALUES);

// Verify empty compact member array encoding keeps defaults intact
assert.deepEqual(encodeCompactMembers([DEFAULT_MEMBER_VALUES]), [{}]);

// 4. QR capacity guarantee across caso1 (4m), caso2 (3m), caso3 (3m+BPC), and 8-member family
const baseUrl = "https://vstiago.github.io/direitos-br/";
const householdCases = {
  caso1: {
    fields: famDefaults,
    members: [
      { ...DEFAULT_MEMBER_VALUES, idade: 31, renda_mensal: "400.00", pessoa_que_menstrua: true },
      {
        ...DEFAULT_MEMBER_VALUES,
        idade: 17,
        estudante_ensino_medio_publico: true,
        modalidade_ensino_medio: "regular",
        ano_ensino_medio: 3,
      },
      { ...DEFAULT_MEMBER_VALUES, idade: 4 },
      { ...DEFAULT_MEMBER_VALUES, idade: 0, idade_meses: 4 },
    ],
  },
  caso2: {
    fields: {
      ...famDefaults,
      "fam-meses-cad": "10",
      "fam-recebe-bf": true,
      "fam-bf-atual": "749.00",
      "fam-despesas-medicas": "250.00",
      "fam-kwh": "",
      "fam-m3": "",
    },
    members: [
      { ...DEFAULT_MEMBER_VALUES, idade: 67 },
      { ...DEFAULT_MEMBER_VALUES, idade: 35, renda_mensal: "650.00" },
      { ...DEFAULT_MEMBER_VALUES, idade: 10 },
    ],
  },
  caso3: {
    fields: {
      ...famDefaults,
      "fam-meses-cad": "3",
      "fam-recebe-bf": true,
      "fam-bf-atual": "691.00",
      "fam-kwh": "",
      "fam-m3": "",
    },
    members: [
      {
        ...DEFAULT_MEMBER_VALUES,
        idade: 28,
        pcd: true,
        recebe_bpc: true,
        proposta_emprego_formal_salario: "1900.00",
      },
      { ...DEFAULT_MEMBER_VALUES, idade: 26 },
      { ...DEFAULT_MEMBER_VALUES, idade: 5 },
    ],
  },
  family8: {
    fields: {
      ...famDefaults,
      "fam-meses-cad": "2",
      "fam-recebe-bf": true,
      "fam-bf-atual": "950.00",
    },
    members: [
      { ...DEFAULT_MEMBER_VALUES, idade: 38, renda_mensal: "1200.00", pessoa_que_menstrua: true },
      { ...DEFAULT_MEMBER_VALUES, idade: 40 },
      {
        ...DEFAULT_MEMBER_VALUES,
        idade: 17,
        estudante_ensino_medio_publico: true,
        modalidade_ensino_medio: "regular",
        ano_ensino_medio: 3,
      },
      {
        ...DEFAULT_MEMBER_VALUES,
        idade: 15,
        estudante_ensino_medio_publico: true,
        modalidade_ensino_medio: "regular",
        ano_ensino_medio: 1,
      },
      { ...DEFAULT_MEMBER_VALUES, idade: 12 },
      { ...DEFAULT_MEMBER_VALUES, idade: 8 },
      { ...DEFAULT_MEMBER_VALUES, idade: 5 },
      { ...DEFAULT_MEMBER_VALUES, idade: 1, idade_meses: 14 },
    ],
  },
};

const qrResults = {};
for (const [label, cfg] of Object.entries(householdCases)) {
  const f = encodeShareFragment({
    tabHash: "familia",
    refDate: "2026-12-07",
    fields: cfg.fields,
    members: cfg.members,
    defaultFields: famDefaults,
  });
  const fullUrl = `${baseUrl}${f}`;
  const matrix = encodeQrMatrix(fullUrl);
  qrResults[label] = { urlLen: fullUrl.length, qrVersion: matrix.version };
}
assert.ok(qrResults.caso1.urlLen < 300, `Expected caso1 URL < 300B, got ${qrResults.caso1.urlLen}`);
assert.ok(
  qrResults.caso1.qrVersion <= 11,
  `Expected caso1 QR <= v11, got v${qrResults.caso1.qrVersion}`,
);

// 5. Saude & Consumidor typical edited delta URLs stay < 450B and fit QR cleanly
const saudeDefaults = {
  "saude-mode": "farmacia_popular",
  "saude-fp-tipo": "diabetes",
  "saude-fp-indicacao": "",
  "saude-fp-idade": "45",
  "saude-fp-origem": "privada",
  "saude-fp-dias-receita": "30",
  "saude-fp-renda-total": "0.00",
  "saude-fp-membros": "1",
  "saude-fp-dias-aut": "0",
  "saude-fp-cpf": true,
  "saude-fp-receita": true,
  "saude-fp-pcd": false,
  "saude-fp-bpc": false,
  "saude-fp-bolsa": false,
  "saude-fp-cad": false,
  "saude-fp-dignidade": false,
  "saude-fp-retirada": false,
};
const saudeFrag = encodeShareFragment({
  tabHash: "farmacia-popular",
  refDate: "2026-12-07",
  fields: {
    ...saudeDefaults,
    "saude-fp-tipo": "hipertensao",
    "saude-fp-idade": "62",
    "saude-fp-dias-receita": "90",
    "saude-fp-retirada": true,
  },
  defaultFields: saudeDefaults,
});
const saudeUrl = `${baseUrl}${saudeFrag}`;
const saudeMatrix = encodeQrMatrix(saudeUrl);
assert.ok(saudeUrl.length < 450, `Expected saude URL < 450B, got ${saudeUrl.length}`);

const consDefaults = {
  "cons-mode": "cdc",
  "cons-cdc-tipo": "produto_vicio",
  "cons-cdc-fora-loja": false,
  "cons-cdc-dias-compra": "10",
  "cons-cdc-duravel": true,
  "cons-cdc-oculto": false,
  "cons-cdc-dias-constatacao": "15",
  "cons-cdc-garantia-contratual": "0",
  "cons-cdc-essencial": false,
  "cons-cdc-dias-reparo": "0",
  "cons-cdc-valor-pago": "0.00",
  "cons-cdc-valor-frete": "0.00",
  "cons-cdc-valor-indevido": "0.00",
  "cons-cdc-pago-indevido": false,
  "cons-cdc-engano": false,
};
const consFrag = encodeShareFragment({
  tabHash: "cdc",
  refDate: "2026-12-07",
  fields: {
    ...consDefaults,
    "cons-cdc-tipo": "arrependimento",
    "cons-cdc-fora-loja": true,
    "cons-cdc-dias-compra": "5",
    "cons-cdc-valor-pago": "350.00",
    "cons-cdc-valor-frete": "35.00",
  },
  defaultFields: consDefaults,
});
const consUrl = `${baseUrl}${consFrag}`;
const consMatrix = encodeQrMatrix(consUrl);
assert.ok(consUrl.length < 450, `Expected consumidor URL < 450B, got ${consUrl.length}`);

const finDefaults = {
  "fin-mode": "pix_med",
  "fin-pix-tipo": "golpe_pix_vitima",
  "fin-pix-dias": "1",
  "fin-pix-valor": "1500.00",
  "fin-pix-data": "",
  "fin-pix-contestou": false,
  "fin-pix-bo": false,
  "fin-pix-falha": false,
  "fin-pix-tarifa": false,
  "fin-pix-engano": false,
};
const finFrag = encodeShareFragment({
  tabHash: "pix-med",
  refDate: "2026-11-01",
  fields: {
    ...finDefaults,
    "fin-pix-dias": "4",
    "fin-pix-valor": "2400.00",
    "fin-pix-bo": true,
    "fin-pix-falha": true,
  },
  defaultFields: finDefaults,
});
const finUrl = `${baseUrl}${finFrag}`;
const finMatrix = encodeQrMatrix(finUrl);
assert.ok(finUrl.length < 450, `Expected financeiro URL < 450B, got ${finUrl.length}`);

console.log(
  JSON.stringify({
    qrResults,
    saudeUrlLen: saudeUrl.length,
    saudeQr: saudeMatrix.version,
    consUrlLen: consUrl.length,
    consQr: consMatrix.version,
    finUrlLen: finUrl.length,
    finQr: finMatrix.version,
  }),
);
"""
    data = _run_node_module_script(script)
    qr_results = data["qrResults"]
    assert isinstance(qr_results, dict)
    assert int(str(qr_results["caso1"]["urlLen"])) < 300
    assert int(str(qr_results["caso1"]["qrVersion"])) <= 11
    assert int(str(qr_results["family8"]["qrVersion"])) <= 20
    assert int(str(data["saudeUrlLen"])) < 450
    assert int(str(data["consUrlLen"])) < 450
    assert int(str(data["finUrlLen"])) < 450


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
assert.ok(summary.includes("DIREITOS BR — RESUMO DE SIMULAÇÃO (SEM CADASTRO)"));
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

const finPixDraft = buildProtocolDraft({
  calcKey: "financeiro",
  submode: "pix_med",
  calcTitle: "Bancos & Dívidas — Pix MED 2.0",
  refDateLabel: "2026-11-01",
  paramsSummary: [{ label: "Valor contestado", value: "R$ 1.800,00" }],
  resultEl: mockResultEl,
});
assert.ok(finPixDraft.includes("Banco Central (RDR)"));

const finSupDraft = buildProtocolDraft({
  calcKey: "financeiro",
  submode: "superendividamento",
  calcTitle: "Superendividamento",
  refDateLabel: "2026-11-01",
  paramsSummary: [],
  resultEl: mockResultEl,
});
assert.ok(finSupDraft.includes("CEJUSC"));
assert.ok(finSupDraft.includes("mínimo existencial"));

const tribDgDraft = buildProtocolDraft({
  calcKey: "tributario",
  submode: "ir_doenca_grave",
  calcTitle: "Isenção IRPF por Doença Grave",
  refDateLabel: "2026-11-01",
  paramsSummary: [{ label: "Condição", value: "Neoplasia maligna" }],
  resultEl: mockResultEl,
});
assert.ok(tribDgDraft.includes("Receita Federal"));
assert.ok(tribDgDraft.includes("7.713/1988"));

const justPenDraft = buildProtocolDraft({
  calcKey: "justica",
  submode: "pensao_alimenticia",
  calcTitle: "Pensão Alimentícia",
  refDateLabel: "2026-11-01",
  paramsSummary: [],
  resultEl: mockResultEl,
});
assert.ok(justPenDraft.includes("Vara de Família"));
assert.ok(justPenDraft.includes("Súmulas 309"));

const genDraft = buildProtocolDraft({
  calcKey: "familia",
  calcTitle: "Bolsa Família",
  refDateLabel: "2026-10-15",
  paramsSummary: [],
  resultEl: mockResultEl,
});
assert.ok(genDraft.includes("CRAS / CadÚnico"));

const inqDraft = buildProtocolDraft({
  calcKey: "mcmv",
  submode: "inquilinato",
  calcTitle: "Lei do Inquilinato",
  refDateLabel: "2026-11-01",
  paramsSummary: [],
  resultEl: mockResultEl,
});
assert.ok(inqDraft.includes("Lei nº 8.245/1991"));

const distDraft = buildProtocolDraft({
  calcKey: "mcmv",
  submode: "distrato",
  calcTitle: "Distrato de Imóvel",
  refDateLabel: "2026-11-01",
  paramsSummary: [],
  resultEl: mockResultEl,
});
assert.ok(distDraft.includes("13.786/2018"));

const domDraft = buildProtocolDraft({
  calcKey: "clt",
  submode: "empregado_domestico",
  calcTitle: "Empregado Doméstico & Guia DAE",
  refDateLabel: "2026-11-01",
  paramsSummary: [],
  resultEl: mockResultEl,
});
assert.ok(domDraft.includes("eSocial"));

const adicDraft = buildProtocolDraft({
  calcKey: "clt",
  submode: "adicionais_clt",
  calcTitle: "Adicionais & Estabilidades CLT",
  refDateLabel: "2026-11-01",
  paramsSummary: [],
  resultEl: mockResultEl,
});
assert.ok(adicDraft.includes("MTE (158)"));

const anttDraft = buildProtocolDraft({
  calcKey: "consumidor",
  submode: "antt",
  calcTitle: "ANTT Ônibus Interestadual",
  refDateLabel: "2026-11-01",
  paramsSummary: [],
  resultEl: mockResultEl,
});
assert.ok(anttDraft.includes("Ouvidoria ANTT (166)"));

const ctbDraft = buildProtocolDraft({
  calcKey: "regionais",
  submode: "transito_ctb",
  calcTitle: "Trânsito (CTB)",
  refDateLabel: "2026-11-01",
  paramsSummary: [],
  resultEl: mockResultEl,
});
assert.ok(ctbDraft.includes("JARI"));

const prioDraft = buildProtocolDraft({
  calcKey: "pcd",
  submode: "prioridades_meia_entrada",
  calcTitle: "Atendimento Prioritário & Meia-Entrada",
  refDateLabel: "2026-11-01",
  paramsSummary: [],
  resultEl: mockResultEl,
});
assert.ok(prioDraft.includes("14.626/2023"));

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


def test_report_tools_extract_and_summary_v0210_parity() -> None:
    script = r"""
import assert from "node:assert/strict";
import { buildPlainTextSummary, extractResultLines } from "./report-tools.js";

// 1. extractResultLines preserves .sheet-header h2 and <div class="program-legal">
const mockClone = {
  textContent: "fallback",
  querySelector(sel) {
    if (sel === ".sheet-header") return { textContent: "Resumo Bolsa Família 2027" };
    return null;
  },
  querySelectorAll(sel) {
    if (sel.includes(".program-legal")) {
      return [
        { textContent: "Elegível ao programa." },
        { textContent: "Lei nº 14.601/2023; Decreto nº 13.120/2026" },
      ];
    }
    return [];
  },
};
const domLines = extractResultLines({ cloneNode: () => mockClone });
assert.deepEqual(domLines, [
  "Resumo Bolsa Família 2027",
  "Elegível ao programa.",
  "Lei nº 14.601/2023; Decreto nº 13.120/2026",
]);

// Multiline text-only elements split on newlines and honor maxLines
const textLines = extractResultLines({ textContent: "L1\nL2\nL3\nL4" }, 2);
assert.deepEqual(textLines, ["L1", "L2"]);

// 2. buildPlainTextSummary keeps >20 params (P21-P24) and omits dangling ': ' on valueless params
const manyParams = Array.from({ length: 24 }, (_, idx) => ({
  label: `P${idx + 1}`,
  value: idx === 2 ? "" : `V${idx + 1}`,
}));
const summary = buildPlainTextSummary({
  calcTitle: "Teste Completo",
  paramsSummary: manyParams,
  resultEl: { textContent: "Linha A\nLinha B" },
});
for (const token of ["- P21: V21", "- P22: V22", "- P23: V23", "- P24: V24"]) {
  assert.ok(summary.includes(token), `Esperado ${token} no resumo`);
}
assert.ok(summary.includes("- P3\n"));
assert.ok(!summary.includes("- P3:"));
assert.ok(summary.includes("- Linha A\n- Linha B"));

// 3. More than 22 result lines preserved (up to extractResultLines default cap)
const manyResultLines = Array.from({ length: 25 }, (_, i) => `R${i + 1}`).join("\n");
const longSummary = buildPlainTextSummary({
  calcTitle: "Teste Longo",
  resultEl: { textContent: manyResultLines },
});
assert.ok(longSummary.includes("- R1\n"));
assert.ok(longSummary.includes("- R23\n"));
assert.ok(longSummary.includes("- R25\n") || longSummary.includes("- R24\n"));

console.log(JSON.stringify({ ok: true }));
"""
    data = _run_node_module_script(script)
    assert data["ok"] is True
