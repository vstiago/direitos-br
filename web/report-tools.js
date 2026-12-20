/**
 * Ferramentas de dossiê imprimível (A4), cópia de resumo, texto de protocolo
 * e inclusão opcional de QR Code offline (sem cadastro).
 */

import { createQrSvgElement } from "./qrcode.js";
import {
  buildIcsCalendar,
  triggerIcsDownload,
} from "./vendor/ecobr/report-core.js";
import {
  CARD_PALETTES,
  buildSafeCardPayload,
  downloadResultCardPng,
} from "./vendor/ecobr/share-card.js";

export { buildIcsCalendar, triggerIcsDownload };

function isElementHidden(el, stopAt) {
  let cur = el;
  while (cur && cur !== stopAt) {
    if (typeof cur.hasAttribute === "function" && cur.hasAttribute("hidden")) {
      return true;
    }
    if (cur.style && cur.style.display === "none") {
      return true;
    }
    cur = cur.parentElement || cur.parentNode || null;
  }
  return false;
}

function cleanText(text) {
  return String(text ?? "")
    .replace(/\s+/g, " ")
    .trim();
}

function resolveControlLabel(control, panelEl) {
  const id = control.id || "";
  if (id && panelEl && typeof panelEl.querySelectorAll === "function") {
    for (const lbl of panelEl.querySelectorAll("label[for]")) {
      if (typeof lbl.getAttribute === "function" && lbl.getAttribute("for") === id) {
        return cleanText(lbl.textContent);
      }
    }
  }

  let cur = control.parentElement || null;
  for (let depth = 0; depth < 3 && cur; depth += 1) {
    const tag = (cur.tagName || "").toUpperCase();
    if (tag === "LABEL") {
      const span =
        typeof cur.querySelector === "function" ? cur.querySelector("span") : null;
      if (span) return cleanText(span.textContent);
      return cleanText(cur.textContent);
    }
    if (cur.classList && typeof cur.classList.contains === "function") {
      if (cur.classList.contains("field")) {
        const lbl =
          typeof cur.querySelector === "function" ? cur.querySelector("label") : null;
        if (lbl) return cleanText(lbl.textContent);
      }
    }
    cur = cur.parentElement || null;
  }

  return cleanText(control.getAttribute?.("aria-label") || id || "Parâmetro");
}

function readControlDisplayValue(control) {
  const tag = (control.tagName || "").toUpperCase();
  const type = String(control.type || "").toLowerCase();

  if (type === "checkbox" || type === "radio") {
    return control.checked ? "Sim" : "Não";
  }

  if (tag === "SELECT") {
    const options = Array.from(control.options || []);
    const selected = options.find((opt) => opt.selected || opt.value === control.value);
    const label = selected ? cleanText(selected.textContent) : "";
    return label || cleanText(control.value);
  }

  return cleanText(control.value);
}

/**
 * Coleta os parâmetros visíveis preenchidos no painel da calculadora ativa.
 */
export function collectPanelParameters(panelEl) {
  if (!panelEl || typeof panelEl.querySelectorAll !== "function") {
    return [];
  }

  const formScope =
    (typeof panelEl.querySelector === "function" && panelEl.querySelector(".split-grid > .sheet")) ||
    panelEl;

  const controls = Array.from(
    formScope.querySelectorAll("input, select, textarea"),
  );
  const seenIds = new Set();
  const items = [];

  for (const control of controls) {
    if (!control) continue;
    const type = String(control.type || "").toLowerCase();
    if (type === "button" || type === "submit" || type === "reset" || type === "hidden") {
      continue;
    }
    if (
      typeof control.closest === "function" &&
      (control.closest("[data-report-ignore]") ||
        control.closest("[data-report-toolbar]") ||
        control.closest("#members-container"))
    ) {
      continue;
    }
    if (isElementHidden(control, panelEl)) {
      continue;
    }

    const id = control.id || "";
    if (id && seenIds.has(id)) continue;
    if (id) seenIds.add(id);

    const value = readControlDisplayValue(control);
    if (value === "") continue;

    const label = resolveControlLabel(control, panelEl);
    if (!label) continue;

    items.push({ id, label, value });
  }

  return items;
}

function normalizeParamsLines(paramsSummary) {
  if (!paramsSummary) return [];
  if (typeof paramsSummary === "string") {
    return paramsSummary
      .split(/\r?\n/)
      .map((l) => cleanText(l))
      .filter(Boolean);
  }
  if (Array.isArray(paramsSummary)) {
    return paramsSummary
      .map((item) => {
        if (typeof item === "string") return cleanText(item);
        if (item && typeof item === "object") {
          const lbl = cleanText(item.label);
          const val = cleanText(item.value);
          return lbl && val ? `${lbl}: ${val}` : lbl || val;
        }
        return "";
      })
      .filter(Boolean);
  }
  return [];
}

/**
 * Extrai linhas legíveis do resultado renderizado ignorando barras de ação.
 */
export function extractResultLines(resultEl, opts = {}) {
  if (!resultEl) return [];
  const maxLines = typeof opts === "number" ? opts : Number(opts?.maxLines) || 28;
  const includeHeader = typeof opts === "object" && opts !== null ? opts.includeHeader !== false : true;

  if (typeof resultEl.cloneNode !== "function") {
    return cleanText(resultEl.textContent || "")
      .split(/\n+/)
      .map((l) => cleanText(l))
      .filter(Boolean)
      .slice(0, maxLines);
  }

  const clone = resultEl.cloneNode(true);
  if (typeof clone.querySelectorAll === "function") {
    for (const node of clone.querySelectorAll(
      "[data-report-toolbar], .report-toolbar, .no-print, button",
    )) {
      node.remove();
    }
  }

  const lines = [];
  const seen = new Set();
  const pushLine = (txt) => {
    const cleaned = cleanText(txt);
    if (!cleaned || seen.has(cleaned) || lines.length >= maxLines) return;
    seen.add(cleaned);
    lines.push(cleaned);
  };

  if (typeof clone.querySelectorAll === "function") {
    if (includeHeader) {
      const header = clone.querySelector(".sheet-header");
      if (header) {
        pushLine(header.textContent);
      }
    }

    for (const kpi of clone.querySelectorAll(".kpi-box")) {
      const label = cleanText(kpi.querySelector(".kpi-label")?.textContent);
      const val = cleanText(kpi.querySelector(".kpi-value")?.textContent);
      if (label && val) {
        pushLine(`${label.replace(/:$/, "")}: ${val}`);
      } else {
        pushLine(kpi.textContent);
      }
    }

    if (lines.length < maxLines) {
      for (const summary of clone.querySelectorAll(
        ".program-summary, .alert-banner, .program-card-head, .program-sublist li, .program-legal",
      )) {
        pushLine(summary.textContent);
        if (lines.length >= maxLines) break;
      }
    }
  }

  if (lines.length === 0) {
    for (const chunk of String(clone.textContent || "").split(/\r?\n/)) {
      pushLine(chunk);
    }
  }

  return lines;
}

export function buildPlainTextSummary({
  calcTitle,
  refDateLabel = "",
  paramsSummary = [],
  resultEl = null,
  disclaimer = "",
  generatedAtLabel = "",
}) {
  const sections = [
    "DIREITOS BR — RESUMO DE SIMULAÇÃO (SEM CADASTRO)",
    `Calculadora: ${cleanText(calcTitle) || "Simulação"}`,
  ];

  if (refDateLabel) {
    sections.push(`Data de referência dos parâmetros: ${cleanText(refDateLabel)}`);
  }
  if (generatedAtLabel) {
    sections.push(`Emitido localmente: ${cleanText(generatedAtLabel)}`);
  }

  const paramLines = normalizeParamsLines(paramsSummary);
  if (paramLines.length > 0) {
    sections.push("");
    sections.push("Parâmetros informados:");
    for (const line of paramLines) {
      sections.push(`- ${line}`);
    }
  }

  const resultLines = extractResultLines(resultEl);
  if (resultLines.length > 0) {
    sections.push("");
    sections.push("Resultado estimado:");
    for (const line of resultLines) {
      sections.push(`- ${line}`);
    }
  }

  sections.push("");
  sections.push(
    "Privacidade: simulação anônima gerada 100% no navegador (sem CPF, nome ou envio a servidor).",
  );
  if (disclaimer) {
    sections.push(cleanText(disclaimer));
  }

  return sections.join("\n");
}

function detectChannelDescriptor(calcKey, submode) {
  const mode = cleanText(submode).toLowerCase();
  if (calcKey === "consumidor") {
    if (mode === "anac") {
      return {
        orgao: "Consumidor.gov.br / ANAC / Procon",
        referencia: "Resolução ANAC nº 400/2016 e Código de Defesa do Consumidor",
        alvoPlaceholder: "[INSIRA NOME DA COMPANHIA AÉREA E Nº DA RESERVA]",
      };
    }
    if (mode === "aneel") {
      return {
        orgao: "ANEEL (167) / Ouvidoria da Distribuidora / Consumidor.gov.br / Procon",
        referencia: "Resolução Normativa ANEEL nº 1.000/2021 e CDC",
        alvoPlaceholder: "[INSIRA NOME DA DISTRIBUIDORA DE ENERGIA]",
      };
    }
    if (mode === "anatel") {
      return {
        orgao: "Anatel Consumidor (1331) / Consumidor.gov.br / Procon",
        referencia: "Resoluções Anatel nº 632/2014 e nº 765/2023 e CDC",
        alvoPlaceholder: "[INSIRA NOME DA OPERADORA]",
      };
    }
    if (mode === "ans") {
      return {
        orgao: "ANS (0800 701 9656) / Procon / Defensoria Pública",
        referencia: "Lei nº 9.656/1998, RN ANS nº 623/2024 e CDC",
        alvoPlaceholder: "[INSIRA NOME DA OPERADORA DO PLANO DE SAÚDE]",
      };
    }
    if (mode === "antt") {
      return {
        orgao: "Guichê/SAC da Viação / Ouvidoria ANTT (166) / Consumidor.gov.br / Procon",
        referencia:
          "Resolução ANTT nº 6.033/2023 (Marco Regulatório TRIP), Lei nº 11.975/2009 e CDC",
        alvoPlaceholder:
          "[INSIRA NOME DA VIAÇÃO / LINHA INTERESTADUAL — SEM LOCALIZADOR OU DADOS PESSOAIS]",
      };
    }
    return {
      orgao: "Consumidor.gov.br / Procon / Juizado Especial Cível",
      referencia: "Código de Defesa do Consumidor (Lei nº 8.078/1990)",
      alvoPlaceholder: "[INSIRA NOME DA EMPRESA / FORNECEDOR]",
    };
  }

  if (calcKey === "saude") {
    if (mode === "falta_sus") {
      return {
        orgao: "Ouvidoria SUS (136) / Secretaria de Saúde / Defensoria Pública",
        referencia: "CF/88 art. 196, Lei nº 8.080/1990 e Temas 6, 500 e 1234 do STF",
        alvoPlaceholder: "[INSIRA NOME DA UNIDADE DE SAÚDE E MUNICÍPIO/UF]",
      };
    }
    if (mode === "rename") {
      return {
        orgao: "UBS / Farmácia de Alto Custo / Ouvidoria SUS (136)",
        referencia: "Relação Nacional de Medicamentos Essenciais (RENAME / SUS)",
        alvoPlaceholder: "[INSIRA UNIDADE DE SAÚDE E COMPONENTE DO MEDICAMENTO]",
      };
    }
    return {
      orgao: "Farmácia Popular credenciada / Ouvidoria SUS (136)",
      referencia: "Programa Farmácia Popular do Brasil (Portaria GM/MS)",
      alvoPlaceholder: "[INSIRA NOME DA FARMÁCIA / UNIDADE DE ATENDIMENTO]",
    };
  }

  if (calcKey === "financeiro") {
    if (mode === "rotativo_consignado") {
      return {
        orgao: "SAC/Ouvidoria do Banco / Banco Central (RDR) / Procon",
        referencia:
          "Lei nº 14.690/2023 (teto 100% do rotativo), Res. CMN nº 5.112/2023 e Lei nº 10.820/2003 (consignado)",
        alvoPlaceholder: "[INSIRA NOME DO BANCO OU FINANCEIRA E Nº DO CONTRATO]",
      };
    }
    if (mode === "superendividamento") {
      return {
        orgao: "Procon / CEJUSC (Tribunal de Justiça) / Defensoria Pública",
        referencia: "Lei nº 14.181/2021 (Superendividamento — CDC arts. 54-A, 104-A e 104-B) e Decreto nº 11.567/2023",
        alvoPlaceholder: "[INSIRA NOME DO PROCON / CEJUSC OU DEFENSORIA DO SEU MUNICÍPIO]",
      };
    }
    if (mode === "negativacao") {
      return {
        orgao: "Credor / SPC-Serasa / Consumidor.gov.br / Procon / JEC",
        referencia: "CDC art. 43 e Súmulas 323, 359, 385 e 548 do STJ",
        alvoPlaceholder: "[INSIRA NOME DA EMPRESA CREDORA E DO BIRÔ (SPC/SERASA)]",
      };
    }
    return {
      orgao: "SAC/Ouvidoria do Banco (MED Pix) / Banco Central (RDR) / Consumidor.gov.br",
      referencia:
        "Regulamento do Pix (Res. BCB nº 1/2020 e 493/2025 — MED 2.0), Res. CMN nº 3.919/2010 e Súmula 479 STJ",
      alvoPlaceholder: "[INSIRA NOME DO BANCO / INSTITUIÇÃO FINANCEIRA]",
    };
  }

  if (calcKey === "tributario") {
    if (mode === "irpf_anual") {
      return {
        orgao: "Receita Federal do Brasil (Meu Imposto de Renda / e-CAC)",
        referencia: "Lei nº 9.250/1995, arts. 8º, 10 (X), 11-A e 16-A (Lei nº 15.270/2025)",
        alvoPlaceholder: "[PREENCHER APENAS DENTRO DO PORTAL e-CAC / PGD DIRPF]",
      };
    }
    if (mode === "cashback_reforma") {
      return {
        orgao: "CRAS / CadÚnico / Concessionária / Comitê Gestor do IBS / RFB",
        referencia: "LC nº 214/2025 (arts. 112–124, LC nº 227/2026) e Decreto nº 12.955/2026",
        alvoPlaceholder: "[INSIRA CRAS OU CONCESSIONÁRIA DE ENERGIA / ÁGUA / GÁS]",
      };
    }
    return {
      orgao: "Meu INSS / Órgão Pagador (RPPS) / Receita Federal (e-CAC)",
      referencia: "Lei nº 7.713/1988, art. 6º, XIV e XXI; Súmulas 598 e 627 STJ; CTN art. 168",
      alvoPlaceholder: "[INSIRA FONTE PAGADORA DA APOSENTADORIA / PENSÃO (INSS/RPPS)]",
    };
  }

  if (calcKey === "justica") {
    if (mode === "pensao_alimenticia") {
      return {
        orgao: "Vara de Família / Defensoria Pública Estadual (DPE) / CEJUSC",
        referencia:
          "CPC (arts. 523, 528, 529 § 3º e 833 § 2º), Código Civil e Súmulas 309, 358 e 621 do STJ",
        alvoPlaceholder: "[INSIRA COMARCA / VARA DE FAMÍLIA OU NÚCLEO DA DPE]",
      };
    }
    return {
      orgao: "Defensoria Pública (DPU / DPE) / Juizado Especial (JEC, JEF ou JEFP)",
      referencia:
        "CPC arts. 98–102, Resolução CSDPU nº 240/2025 e Leis nº 9.099/1995, 10.259/2001 e 12.153/2009",
      alvoPlaceholder: "[INSIRA UNIDADE DA DPU / DPE OU JUIZADO ESPECIAL]",
    };
  }

  if (calcKey === "mcmv") {
    if (mode === "inquilinato") {
      return {
        orgao: "Locador / Administradora / Procon / Juizado Especial Cível (JEC)",
        referencia: "Lei do Inquilinato (Lei nº 8.245/1991, arts. 4º, 6º, 22, 23, 37, 38, 43, 46 e 47)",
        alvoPlaceholder: "[INSIRA NOME DA IMOBILIÁRIA / ADMINISTRADORA — SEM DADOS PESSOAIS]",
      };
    }
    if (mode === "distrato") {
      return {
        orgao: "SAC da Incorporadora / Loteadora / Consumidor.gov.br / Procon",
        referencia:
          "Lei do Distrato (Lei nº 13.786/2018 — arts. 43-A e 67-A da Lei nº 4.591/64 e art. 32-A da Lei nº 6.766/79)",
        alvoPlaceholder: "[INSIRA NOME DA INCORPORADORA / CONSTRUTORA OU LOTEADORA]",
      };
    }
  }

  if (calcKey === "inss") {
    return {
      orgao: "Meu INSS (gov.br/meuinss) / Central 135 / Agência da Previdência Social",
      referencia: "Lei nº 8.213/1991, Decreto nº 3.048/1999 e EC nº 103/2019",
      alvoPlaceholder: "[INSIRA TIPO DE REQUERIMENTO OU Nº DO PROTOCOLO ANTERIOR]",
    };
  }

  if (calcKey === "seguro" || calcKey === "abono" || calcKey === "clt" || calcKey === "irrf") {
    if (mode === "empregado_domestico") {
      return {
        orgao: "Portal eSocial Doméstico (gov.br) / Caixa (FGTS) / MTE (158)",
        referencia: "LC nº 150/2015 (Simples Doméstico / DAE) e Lei nº 14.438/2022",
        alvoPlaceholder: "[INSIRA COMPETÊNCIA DA FOLHA / GUIA DAE — SEM DADOS PESSOAIS]",
      };
    }
    if (mode === "adicionais_clt") {
      return {
        orgao: "RH / Folha de Pagamento / Sindicato da Categoria / MTE (158)",
        referencia: "CLT (arts. 59, 73, 165, 192, 193, 391-A e 543), Lei nº 8.213/1991 e TST",
        alvoPlaceholder: "[INSIRA EMPRESA / SINDICATO OU COMPETÊNCIA DO CONTRACHEQUE]",
      };
    }
    return {
      orgao: "Carteira de Trabalho Digital / SINE / Ministério do Trabalho e Emprego (158)",
      referencia: "CLT (Decreto-Lei nº 5.452/1943) e legislação trabalhista vigente",
      alvoPlaceholder: "[INSIRA EMPREGADOR OU POSTO DE ATENDIMENTO]",
    };
  }

  if (calcKey === "regionais" && mode === "transito_ctb") {
    return {
      orgao: "Carteira Digital de Trânsito (CDT) / Órgão Autuador / JARI / Detran",
      referencia:
        "Código de Trânsito Brasileiro (Lei nº 9.503/1997, arts. 257 § 7º, 261, 267, 281 II, 282 § 6º e 284)",
      alvoPlaceholder: "[INSIRA ÓRGÃO AUTUADOR / DETRAN — SEM PLACA, CNH OU Nº DE AIT]",
    };
  }

  if (calcKey === "pcd" && mode === "prioridades_meia_entrada") {
    return {
      orgao: "Atendimento Presencial / Bilheteria / Procon / Secretaria da Vara ou Órgão Público",
      referencia:
        "Lei nº 10.048/2000 (redação Lei nº 14.626/2023), Estatuto da Pessoa Idosa (Lei nº 10.741/2003), Lei nº 12.933/2013, CPC art. 1.048 e Lei nº 9.784/1999 art. 69-A",
      alvoPlaceholder: "[INSIRA ESTABELECIMENTO, BILHETERIA OU ÓRGÃO PÚBLICO]",
    };
  }

  return {
    orgao: "CRAS / CadÚnico / Central de Atendimento do Órgão Competente",
    referencia: "Normativas vigentes do programa consultado",
    alvoPlaceholder: "[INSIRA ÓRGÃO OU UNIDADE DE ATENDIMENTO]",
  };
}

/**
 * Gera rascunho formal pronto para protocolar sem nenhum dado pessoal (Zero-PII).
 */
export function buildProtocolDraft({
  calcKey = "familia",
  submode = "",
  calcTitle = "",
  refDateLabel = "",
  paramsSummary = [],
  resultEl = null,
}) {
  const mode = String(submode || "").toLowerCase();
  const channel = detectChannelDescriptor(calcKey, mode);
  const paramLines = normalizeParamsLines(paramsSummary);
  const resultLines = extractResultLines(resultEl).slice(0, 12);

  const lines = [
    `RASCUNHO DE SOLICITAÇÃO / PROTOCOLO — ${channel.orgao}`,
    `Assunto: ${cleanText(calcTitle) || "Atendimento sobre direitos do cidadão"}`,
    `Protocolo anterior / Data do ocorrido: [INSIRA Nº DO PROTOCOLO OU DATA]`,
    `Órgão / Empresa / Unidade: ${channel.alvoPlaceholder}`,
    `Identificação do requerente: [PREENCHA SEUS DADOS SOMENTE NO PORTAL OFICIAL — ESTE TEXTO NÃO CONTÉM CPF OU NOME]`,
    "",
    "1. DADOS DA SITUAÇÃO ANALISADA:",
  ];

  if (refDateLabel) {
    lines.push(`- Vigência dos parâmetros consultados: ${cleanText(refDateLabel)}`);
  }
  if (paramLines.length > 0) {
    for (const p of paramLines) {
      lines.push(`- ${p}`);
    }
  } else {
    lines.push("- [DESCREVA BREVEMENTE OS FATOS E ANEXE COMPROVANTES]");
  }

  lines.push("");
  lines.push("2. FUNDAMENTAÇÃO E VERIFICAÇÃO ESTIMADA:");
  lines.push(`- Base normativa geral: ${channel.referencia}`);
  if (resultLines.length > 0) {
    for (const line of resultLines) {
      lines.push(`- ${line}`);
    }
  }

  lines.push("");
  lines.push("3. PEDIDO OBJETIVO:");
  if (mode === "inquilinato") {
    lines.push(
      "Diante dos dispositivos da Lei do Inquilinato (Lei nº 8.245/1991), solicito revisão formal da cobrança/garantia, aplicação da multa proporcional ou isenção legal e resposta escrita com recibo de entrega de chaves/protocolo.",
    );
  } else if (mode === "distrato") {
    lines.push(
      "Nos termos da Lei nº 13.786/2018 e da jurisprudência do STJ, solicito formalização do distrato ou apuração de atraso com respeito ao teto legal de retenção e restituição dentro do prazo legal.",
    );
  } else if (mode === "empregado_domestico" || mode === "adicionais_clt") {
    lines.push(
      "Diante da legislação trabalhista aplicável (LC nº 150/2015 / CLT / CCT da categoria), solicito conferência da folha, recolhimento regular em DAE/FGTS ou pagamento dos adicionais e reflexos devidos.",
    );
  } else if (mode === "antt") {
    lines.push(
      "Diante da Resolução ANTT nº 6.033/2023 e da Lei nº 11.975/2009, solicito o cumprimento imediato do direito de gratuidade/desconto, cancelamento/reembolso no prazo legal ou assistência e reparação de bagagem, sob pena de registro na Ouvidoria ANTT (166), Procon e JEC.",
    );
  } else if (mode === "transito_ctb") {
    lines.push(
      "Diante do Código de Trânsito Brasileiro (Lei nº 9.503/1997, arts. 267, 281 II, 282 § 6º e 284), solicito análise formal da defesa prévia/recurso, arquivamento por decadência ou conversão obrigatória em advertência por escrito, ou guia com desconto SNE aplicável.",
    );
  } else if (mode === "prioridades_meia_entrada") {
    lines.push(
      "Diante da Lei nº 10.048/2000 (redação Lei nº 14.626/2023), do Estatuto da Pessoa Idosa (Lei nº 10.741/2003), da Lei nº 12.933/2013, do CPC art. 1.048 e da Lei nº 9.784/1999 art. 69-A, solicito cumprimento imediato do atendimento prioritário, meia-entrada ou tramitação prioritária.",
    );
  } else if (calcKey === "consumidor") {
    lines.push(
      "Diante do exposto, solicito o cumprimento imediato das obrigações legais aplicáveis, com solução definitiva e resposta formal dentro do prazo legal ou regulatório.",
    );
  } else if (calcKey === "saude") {
    lines.push(
      "Diante da necessidade assistencial, solicito o fornecimento regular do item/tratamento pleiteado ou resposta formal com justificativa técnica e alternativa terapêutica no menor prazo possível.",
    );
  } else if (calcKey === "financeiro") {
    lines.push(
      "Diante dos fatos e das normas do Banco Central, do CMN e do Código de Defesa do Consumidor, solicito análise urgente, bloqueio/estorno ou adequação contratual imediata, preservação do mínimo existencial (quando aplicável) e resposta formal por escrito com número de protocolo.",
    );
  } else if (calcKey === "tributario") {
    lines.push(
      "Diante da legislação tributária vigente e da jurisprudência sumulada aplicável, solicito reconhecimento administrativo, suspensão da retenção indevida e/ou restituição/devolução dos valores apurados com comprovante formal de protocolo.",
    );
  } else if (calcKey === "justica") {
    lines.push(
      "Diante dos fatos e documentos anexados, solicito triagem/assistência jurídica gratuita com apreciação do pedido de Gratuidade de Justiça (CPC arts. 98–99) e encaminhamento ao rito competente.",
    );
  } else {
    lines.push(
      "Diante do exposto, solicito análise cadastral/documental e orientação formal sobre o acesso ou regularização do benefício indicado, anexando os comprovantes exigidos no atendimento oficial.",
    );
  }

  return lines.join("\n");
}

/**
 * Monta a barra de ações de dossiê no contêiner persistente indicado.
 */
export function mountReportToolbar(
  hostEl,
  {
    includeQrOnPrint = true,
    hasPinnedScenario = false,
    canCompare = true,
    onPrint = () => {},
    onCopySummary = async () => false,
    onOpenProtocol = () => {},
    onOpenShare = () => {},
    onPinCompare = null,
    onClearCompare = null,
    onTogglePrintQr = () => {},
  } = {},
) {
  if (!hostEl || typeof hostEl.replaceChildren !== "function") return null;

  const doc = hostEl.ownerDocument;
  const bar = doc.createElement("div");
  bar.className = "report-toolbar no-print";
  bar.setAttribute("data-report-toolbar", "true");

  const actions = doc.createElement("div");
  actions.className = "report-toolbar-actions";

  const btnPrint = doc.createElement("button");
  btnPrint.type = "button";
  btnPrint.id = "btn-report-print";
  btnPrint.className = "btn btn-sm btn-primary";
  btnPrint.textContent = "Imprimir / Dossiê";
  btnPrint.addEventListener("click", () => onPrint());

  const btnCopy = doc.createElement("button");
  btnCopy.type = "button";
  btnCopy.id = "btn-report-copy";
  btnCopy.className = "btn btn-sm";
  btnCopy.textContent = "Copiar resumo";
  btnCopy.addEventListener("click", async () => {
    const ok = await onCopySummary();
    if (ok) {
      btnCopy.textContent = "Resumo copiado ✓";
      setTimeout(() => {
        btnCopy.textContent = "Copiar resumo";
      }, 2200);
    }
  });

  const btnProtocol = doc.createElement("button");
  btnProtocol.type = "button";
  btnProtocol.id = "btn-report-protocol";
  btnProtocol.className = "btn btn-sm";
  btnProtocol.textContent = "Texto para protocolo";
  btnProtocol.addEventListener("click", () => onOpenProtocol());

  const btnShare = doc.createElement("button");
  btnShare.type = "button";
  btnShare.id = "btn-report-share";
  btnShare.className = "btn btn-sm";
  btnShare.textContent = "Compartilhar Link / QR";
  btnShare.addEventListener("click", () => onOpenShare());

  actions.append(btnPrint, btnCopy, btnProtocol, btnShare);

  if (typeof onPinCompare === "function") {
    const btnCompare = doc.createElement("button");
    btnCompare.type = "button";
    btnCompare.id = "btn-report-compare";
    btnCompare.className = hasPinnedScenario ? "btn btn-sm is-active" : "btn btn-sm";
    btnCompare.textContent = hasPinnedScenario ? "Atualizar Cenário A" : "Comparar A×B";
    btnCompare.disabled = !canCompare;
    if (btnCompare.disabled) {
      btnCompare.title = "Sem métricas numéricas comparáveis neste resultado";
    }
    btnCompare.addEventListener("click", () => onPinCompare());
    actions.append(btnCompare);
  }

  if (typeof onClearCompare === "function") {
    const btnClearCompare = doc.createElement("button");
    btnClearCompare.type = "button";
    btnClearCompare.id = "btn-report-clear-compare";
    btnClearCompare.className = "btn btn-sm";
    btnClearCompare.textContent = "Limpar A×B";
    btnClearCompare.hidden = !hasPinnedScenario;
    btnClearCompare.addEventListener("click", () => onClearCompare());
    actions.append(btnClearCompare);
  }

  const opts = doc.createElement("div");
  opts.className = "report-toolbar-opts";

  const qrLabel = doc.createElement("label");
  qrLabel.className = "report-qr-toggle";
  const chkQr = doc.createElement("input");
  chkQr.type = "checkbox";
  chkQr.id = "chk-print-qr";
  chkQr.checked = Boolean(includeQrOnPrint);
  chkQr.addEventListener("change", () => {
    onTogglePrintQr(Boolean(chkQr.checked));
  });
  const qrText = doc.createElement("span");
  qrText.textContent = "Incluir QR Code ao imprimir";
  qrLabel.append(chkQr, qrText);
  opts.appendChild(qrLabel);

  bar.append(actions, opts);
  hostEl.replaceChildren(bar);

  return bar;
}

/**
 * Preenche o cabeçalho e o rodapé do dossiê A4 visível no modo de impressão.
 */
export function populatePrintDossier({
  headerEl,
  footerEl,
  calcTitle = "",
  calcCategory = "",
  refDateLabel = "",
  paramsSummary = [],
  shareUrl = "",
  includeQr = true,
  legalNotice = "",
  generatedAtLabel = "",
}) {
  if (headerEl) {
    const doc = headerEl.ownerDocument;
    const brandRow = doc.createElement("div");
    brandRow.className = "print-brand-row";

    const brandTitle = doc.createElement("strong");
    brandTitle.textContent = "Direitos BR · Dossiê de Simulação";
    const brandCategory = doc.createElement("span");
    brandCategory.textContent = calcCategory || "Simulador Público";
    brandRow.append(brandTitle, brandCategory);

    const h2 = doc.createElement("h2");
    h2.className = "print-dossier-title";
    h2.textContent = cleanText(calcTitle) || "Simulação de Direitos";

    const meta = doc.createElement("p");
    meta.className = "print-dossier-meta";
    const metaParts = [];
    if (refDateLabel) metaParts.push(`Vigência: ${cleanText(refDateLabel)}`);
    if (generatedAtLabel) metaParts.push(`Emitido localmente em ${cleanText(generatedAtLabel)}`);
    metaParts.push("Sem CPF, sem nome e sem envio a servidores");
    meta.textContent = metaParts.join(" · ");

    const nodes = [brandRow, h2, meta];

    const items = Array.isArray(paramsSummary) ? paramsSummary.slice(0, 24) : [];
    if (items.length > 0) {
      const grid = doc.createElement("div");
      grid.className = "print-params-grid";
      for (const item of items) {
        if (!item || !item.label) continue;
        const cell = doc.createElement("div");
        cell.className = "print-param-item";
        const lbl = doc.createElement("span");
        lbl.className = "print-param-label";
        lbl.textContent = cleanText(item.label);
        const val = doc.createElement("strong");
        val.className = "print-param-value";
        val.textContent = cleanText(item.value);
        cell.append(lbl, val);
        grid.appendChild(cell);
      }
      if (grid.children.length > 0) {
        nodes.push(grid);
      }
    }

    headerEl.replaceChildren(...nodes);
  }

  if (footerEl) {
    const doc = footerEl.ownerDocument;
    const nodes = [];

    const noteWrap = doc.createElement("div");
    noteWrap.className = "print-footer-notes";

    const legalP = doc.createElement("p");
    legalP.textContent =
      cleanText(legalNotice) ||
      "Simulador informativo de caráter educacional. Não substitui protocolo oficial, análise documental em órgão competente nem orientação jurídica individualizada.";
    const privacyP = doc.createElement("p");
    privacyP.textContent =
      "Sem coleta de dados: nenhum dado pessoal identificável é incluído neste documento ou no QR Code.";

    noteWrap.append(legalP, privacyP);
    nodes.push(noteWrap);

    if (includeQr && shareUrl) {
      const qrBox = doc.createElement("div");
      qrBox.className = "print-qr-block";
      try {
        const svg = createQrSvgElement(doc, shareUrl, {
          size: 112,
          label: "QR Code offline com os parâmetros da simulação",
        });
        const caption = doc.createElement("div");
        caption.className = "print-qr-caption";
        const capTitle = doc.createElement("strong");
        capTitle.textContent = "Reabrir esta simulação";
        const capDesc = doc.createElement("span");
        capDesc.textContent =
          "Escaneie para carregar estes parâmetros sem redigitar (salvos direto no endereço da página).";
        caption.append(capTitle, capDesc);
        qrBox.append(svg, caption);
      } catch {
        const fallback = doc.createElement("p");
        fallback.className = "print-qr-fallback";
        fallback.textContent =
          "Configuração longa demais para caber em QR Code único; utilize a cópia do link na tela.";
        qrBox.appendChild(fallback);
      }
      nodes.push(qrBox);
    }

    footerEl.replaceChildren(...nodes);
  }
}

function wrapCanvasText(ctx, text, maxWidth, maxLines) {
  const words = cleanText(text).split(" ").filter(Boolean);
  if (words.length === 0) return [];
  const lines = [];
  let idx = 0;
  while (idx < words.length && lines.length < maxLines) {
    let cur = words[idx];
    idx += 1;
    while (idx < words.length) {
      const cand = `${cur} ${words[idx]}`;
      if (ctx.measureText(cand).width <= maxWidth) {
        cur = cand;
        idx += 1;
      } else {
        break;
      }
    }
    lines.push(cur);
  }
  if (idx < words.length && lines.length > 0) {
    let last = `${lines[lines.length - 1]}...`;
    while (ctx.measureText(last).width > maxWidth && last.includes(" ")) {
      last = `${last.slice(0, last.lastIndexOf(" ")).replace(/[.,;:]+$/, "")}...`;
    }
    lines[lines.length - 1] = last;
  }
  return lines;
}

export function renderSummaryCardPngDataUrl(
  doc,
  { calcTitle, refDateLabel = "", resultEl = null, slug = "" } = {},
) {
  if (!doc || typeof doc.createElement !== "function") {
    return "";
  }
  const canvas = doc.createElement("canvas");
  canvas.width = 1080;
  canvas.height = 600;
  const ctx = canvas.getContext ? canvas.getContext("2d") : null;
  if (!ctx) return "";

  ctx.fillStyle = "#FAF8F3";
  ctx.fillRect(0, 0, 1080, 600);

  ctx.fillStyle = "#FFFFFF";
  ctx.strokeStyle = "#E2DACB";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.roundRect(28, 24, 1024, 552, 18);
  ctx.fill();
  ctx.stroke();

  ctx.fillStyle = "#146341";
  ctx.fillRect(52, 48, 8, 504);

  ctx.font = 'bold 26px Georgia, "Times New Roman", serif';
  ctx.fillStyle = "#146341";
  ctx.fillText("direitos-br · Resumo Offline", 78, 82);

  ctx.font = "bold 15px system-ui, sans-serif";
  ctx.fillStyle = "#556474";
  const rightMeta = refDateLabel ? `Tabela ${cleanText(refDateLabel)} · Sem cadastro` : "100% Offline · Sem cadastro";
  const rmW = ctx.measureText(rightMeta).width;
  ctx.fillText(rightMeta, 1024 - rmW, 80);

  ctx.strokeStyle = "#E2DACB";
  ctx.beginPath();
  ctx.moveTo(78, 104);
  ctx.lineTo(1024, 104);
  ctx.stroke();

  ctx.font = "bold 30px system-ui, sans-serif";
  ctx.fillStyle = "#182430";
  const titleLines = wrapCanvasText(ctx, calcTitle || "Simulação de Direitos", 940, 2);
  let y = 148;
  for (const tl of titleLines) {
    ctx.fillText(tl, 78, y);
    y += 38;
  }

  const extracted = resultEl ? extractResultLines(resultEl, 7) : [];
  const bodyLines =
    extracted.length > 0
      ? extracted
      : ["Simulação calculada localmente no navegador sem coleta de CPF ou dados pessoais."];

  y = Math.max(y + 10, 212);
  ctx.font = "500 20px system-ui, sans-serif";
  ctx.fillStyle = "#3D4C5C";
  for (const rawLine of bodyLines) {
    if (y > 480) break;
    const wrapped = wrapCanvasText(ctx, `• ${rawLine}`, 936, 2);
    for (const wl of wrapped) {
      if (y > 488) break;
      ctx.fillText(wl, 78, y);
      y += 30;
    }
    y += 6;
  }

  ctx.strokeStyle = "#E2DACB";
  ctx.beginPath();
  ctx.moveTo(78, 514);
  ctx.lineTo(1024, 514);
  ctx.stroke();

  const urlFoot = slug
    ? `vstiago.github.io/direitos-br/${cleanText(slug)}/`
    : "vstiago.github.io/direitos-br/";
  ctx.font = "bold 18px system-ui, sans-serif";
  ctx.fillStyle = "#146341";
  ctx.fillText(urlFoot, 78, 550);

  ctx.font = "16px system-ui, sans-serif";
  ctx.fillStyle = "#556474";
  const privFoot = "Informativo · Sem CPF/NIS · Código aberto MIT";
  const pfW = ctx.measureText(privFoot).width;
  ctx.fillText(privFoot, 1024 - pfW, 550);

  return canvas.toDataURL("image/png");
}

export function buildDireitosShareCardPayload({
  slug = "",
  calcTitle = "",
  calcCategory = "Simulador Cívico Offline",
  category = "",
  refDateLabel = "",
  resultEl = null,
  highlights = null,
  legalNotice = "",
  legalBasis = "",
  shareUrl = "",
} = {}) {
  const extracted =
    Array.isArray(highlights) && highlights.length > 0
      ? highlights
      : resultEl
        ? extractResultLines(resultEl, { includeHeader: false, maxLines: 4 })
        : [];
  return buildSafeCardPayload({
    siteId: "direitos",
    appName: "direitos-br",
    slug: slug || "resumo",
    title: calcTitle || "Simulação de Direitos",
    category: calcCategory || category || "Simulador Cívico Offline",
    competencia: refDateLabel,
    highlights: extracted,
    legalBasis:
      legalNotice ||
      legalBasis ||
      "Regras federais vigentes · Cálculo informativo feito no seu aparelho, sem cadastro.",
    shareUrl,
  });
}

export function downloadDireitosShareCardPng({
  doc = null,
  format = "square",
  filename = "",
  ...cardOpts
} = {}) {
  const d = doc || (typeof document !== "undefined" ? document : null);
  const res = buildDireitosShareCardPayload(cardOpts);
  if (!res.ok) {
    throw new Error(res.error || "Não foi possível gerar o cartão PNG.");
  }
  const cleanSlug = cleanText(cardOpts.slug || "resumo").replace(/[^a-z0-9-]+/gi, "-");
  return downloadResultCardPng(res.payload, {
    format,
    filename: filename || `direitos-br-${cleanSlug || "resumo"}.png`,
    palette: CARD_PALETTES.direitos,
    doc: d,
  });
}

export function downloadSummaryCardPng(doc, options = {}) {
  if (options.shareUrl) {
    const res = downloadDireitosShareCardPng({ ...options, doc });
    return Boolean(res?.ok);
  }
  const dataUrl = renderSummaryCardPngDataUrl(doc, options);
  if (!dataUrl || !doc.body) return false;
  const slug = cleanText(options.slug || "resumo").replace(/[^a-z0-9-]+/gi, "-");
  const link = doc.createElement("a");
  link.href = dataUrl;
  link.download = `direitos-br-${slug || "resumo"}.png`;
  link.rel = "noopener";
  doc.body.appendChild(link);
  link.click();
  doc.body.removeChild(link);
  return true;
}

