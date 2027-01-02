/**
 * Motor determinístico, 100% offline e zero-PII para Direitos Financeiros & Bancários:
 * - Pix MED 2.0 (Res. BCB nº 1/2020, Res. BCB nº 493/2025, IN BCB nº 766/2026) & Serviços Essenciais (CMN 3.919/2010)
 * - Teto do Rotativo 100% (Lei nº 14.690/2023, Res. CMN nº 5.112/2023) & Consignado INSS/BPC/CLT (Lei nº 10.820/2003, Lei nº 14.601/2023, Lei nº 15.179/2025)
 * - Superendividamento (Lei nº 14.181/2021 & Decreto nº 11.567/2023)
 * - Negativação Indevida & Prescrição SPC/Serasa (CDC art. 43 & Súmulas 323, 359, 385, 548 STJ)
 *
 * Toda aritmética monetária usa BigInt em centavos / escala decimal exata, sem floats.
 */

import {
  assertZeroPii,
  evaluateJecRouting,
  formatBrlFromCents,
  fromCents,
  loadParams,
  parseDecimalParts,
  toCents,
} from "./core.js";

export const AVISO_LEGAL_FINANCEIRO =
  "Resultado informativo baseado exclusivamente no Código de Defesa do Consumidor, nas " +
  "resoluções vigentes do Banco Central (BCB) e do Conselho Monetário Nacional (CMN), na Lei " +
  "do Superendividamento e na jurisprudência vinculante do STJ/STF aplicáveis aos dados " +
  "anônimos declarados. Não substitui análise do banco, do Banco Central (RDR), do Procon, " +
  "da Defensoria Pública ou do Juizado Especial, nem constitui parecer jurídico ou financeiro.";

const URL_BCB_MED = "https://www.bcb.gov.br/meubc/faqs/p/o-que-e-mecanismo-especial-de-devolucao";
const URL_RES_3919 =
  "https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo?tipo=Resolu%C3%A7%C3%A3o&numero=3919";
const URL_BCB_RDR = "https://www.bcb.gov.br/meubc/registrar_reclamacao";
const URL_CDC = "https://www.planalto.gov.br/ccivil_03/leis/l8078compilado.htm";
const URL_CONSUMIDOR_GOV = "https://www.consumidor.gov.br/";
const URL_LEI_14690 = "https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2023/lei/l14690.htm";
const URL_CMN_5112 =
  "https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo?tipo=Resolu%C3%A7%C3%A3o%20CMN&numero=5112";
const URL_LEI_10820 = "https://www.planalto.gov.br/ccivil_03/leis/2003/l10.820.htm";
const URL_LEI_14181 = "https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2021/lei/l14181.htm";
const URL_DEC_11567 = "https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2023/decreto/d11567.htm";
const URL_STJ_SUMULAS =
  "https://scon.stj.jus.br/SCON/pesquisar.jsp?b=SUMU&" +
  "livre=%40num%3D%22323%22+ou+%40num%3D%22359%22+ou+%40num%3D%22385%22+ou+%40num%3D%22548%22";

function divHalfUpBigInt(numerator, denominator) {
  if (denominator <= 0n) {
    throw new Error("Divisor deve ser positivo.");
  }
  if (numerator === 0n) {
    return 0n;
  }
  const negative = numerator < 0n;
  const absNum = negative ? -numerator : numerator;
  const q = absNum / denominator;
  const r = absNum % denominator;
  const rounded = r * 2n >= denominator ? q + 1n : q;
  return negative ? -rounded : rounded;
}

function normalizeDecimalField(raw, defaultStr) {
  let str =
    raw === undefined || raw === null || String(raw).trim() === ""
      ? defaultStr
      : String(raw).trim();
  if (str.includes(",") && !str.includes(".")) {
    str = str.replace(",", ".");
  } else if (str.includes(",") && str.includes(".")) {
    str = str.replace(/\./g, "").replace(",", ".");
  }
  const parts = parseDecimalParts(str);
  return { rawStr: str, parts };
}

function compareDecimal(rawA, rawB) {
  const a = parseDecimalParts(rawA);
  const b = parseDecimalParts(rawB);
  const maxScale = Math.max(a.scale, b.scale);
  const va = a.intVal * 10n ** BigInt(maxScale - a.scale);
  const vb = b.intVal * 10n ** BigInt(maxScale - b.scale);
  if (va < vb) return -1;
  if (va > vb) return 1;
  return 0;
}

function addDaysIso(isoDateStr, days) {
  if (!isoDateStr || typeof isoDateStr !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(isoDateStr)) {
    return null;
  }
  const [y, m, d] = isoDateStr.split("-").map((v) => Number(v));
  const ms = Date.UTC(y, m - 1, d) + Number(days) * 86_400_000;
  return new Date(ms).toISOString().slice(0, 10);
}

function mulPercentToCents(baseCents, pctRaw) {
  const p = parseDecimalParts(pctRaw);
  const denom = 100n * 10n ** BigInt(p.scale);
  return divHalfUpBigInt(baseCents * p.intVal, denom);
}

function boolDefault(val, def) {
  return val === undefined ? def : Boolean(val);
}

function intDefault(val, def) {
  if (val === undefined || val === null || val === "") return def;
  const n = Math.trunc(Number(val));
  if (!Number.isFinite(n) || n < 0) return def;
  return n;
}

function resolveBundles(financeiroBundle, socialBundle, referenceDateIso) {
  const { params: fParams, refDate } = loadParams(financeiroBundle, referenceDateIso);
  let salarioMinimoRaw;
  if (socialBundle && typeof socialBundle === "object" && "versions" in socialBundle) {
    const { params: sParams } = loadParams(socialBundle, refDate);
    salarioMinimoRaw = sParams.salario_minimo.valor;
  } else if (
    socialBundle &&
    typeof socialBundle === "object" &&
    socialBundle.salario_minimo &&
    socialBundle.salario_minimo.valor !== undefined
  ) {
    salarioMinimoRaw = socialBundle.salario_minimo.valor;
  } else if (typeof socialBundle === "string" || typeof socialBundle === "number") {
    salarioMinimoRaw = String(socialBundle);
  } else {
    throw new Error("Pacote de parâmetros sociais (salário mínimo) obrigatório.");
  }
  return { fParams, salarioMinimoRaw, refDate };
}

export function loadFinanceiroParams(financeiroBundle, referenceDateIso = null) {
  return loadParams(financeiroBundle, referenceDateIso);
}

// ---------------------------------------------------------------------------
// 1. Pix MED 2.0, Fraude Bancária & Pacote Essencial Gratuito
// ---------------------------------------------------------------------------

export function evaluatePixMedBanco(
  financeiroBundle,
  socialBundle,
  rawInput,
  referenceDateIso = null,
) {
  const inp = rawInput && typeof rawInput === "object" ? rawInput : {};
  assertZeroPii(inp);
  const { fParams, salarioMinimoRaw } = resolveBundles(
    financeiroBundle,
    socialBundle,
    referenceDateIso,
  );
  const pm = fParams.pix_med;

  const tipo = inp.tipo_ocorrencia || "golpe_pix_vitima";
  const diasDesdeEvento = intDefault(inp.dias_desde_evento, 1);
  const valorNorm = normalizeDecimalField(inp.valor_afetado, "0.00");
  const valorCents = toCents(valorNorm.rawStr);
  const contestouNoBanco = boolDefault(inp.contestou_no_banco, false);
  const registrouBo = boolDefault(inp.registrou_bo, false);
  const falhaSeguranca = boolDefault(inp.coacao_ou_falha_seguranca_banco, false);
  const tarifaPacote = boolDefault(inp.tarifa_cobrada_em_pacote_essencial, false);
  const enganoJustificavel = boolDefault(inp.engano_justificavel, false);
  const dataEvento = inp.data_evento || null;

  const direitos = [];
  const prazos = [];
  const citacoes = [];
  const ressalvas = [];
  let valorRestituicaoCents = 0n;
  let devolucaoDobro = false;
  let medElegivel = false;
  let prazoMed = 0;
  let status = "fora_do_prazo_ou_limite";
  let resumo = "";

  if (tipo === "golpe_pix_vitima") {
    prazoMed = pm.prazo_vitima_dias;
    medElegivel = diasDesdeEvento <= pm.prazo_vitima_dias;
    prazos.push(
      {
        descricao: "Prazo máximo para a vítima pedir abertura do MED no banco",
        prazo_quantidade: pm.prazo_vitima_dias,
        unidade: "dias_corridos",
        data_limite: addDaysIso(dataEvento, pm.prazo_vitima_dias),
        base_legal: "Regulamento do Pix (Res. BCB nº 1/2020) e Manual DICT",
      },
      {
        descricao: "Análise do pedido MED após bloqueio pelos bancos participantes",
        prazo_quantidade: pm.analise_psp_dias,
        unidade: "dias_corridos",
        data_limite: null,
        base_legal: "Regulamento do Pix / Guia do MED BCB",
      },
      {
        descricao: "Devolução dos recursos bloqueados após confirmação da fraude",
        prazo_quantidade: pm.devolucao_apos_analise_horas,
        unidade: "horas",
        data_limite: null,
        base_legal: "Regulamento do Pix / BCB",
      },
      {
        descricao: "Prescrição judicial contra o banco por falha de serviço (CDC)",
        prazo_quantidade: pm.prazo_judicial_cdc_anos,
        unidade: "anos",
        data_limite: null,
        base_legal: "CDC art. 27",
      },
    );
    citacoes.push(
      {
        norma: "Resolução BCB nº 1/2020 e Resolução BCB nº 493/2025 (MED)",
        dispositivo: "Arts. 41-B a 41-D e 78-N",
        url_oficial: URL_BCB_MED,
        resumo: "Bloqueio imediato de saldo suspeito em até 80 dias e análise em até 7 dias.",
      },
      {
        norma: "Súmula 479 do STJ / CDC art. 14",
        dispositivo: "Súmula 479 STJ",
        url_oficial: URL_CDC,
        resumo:
          "Instituições financeiras respondem objetivamente por fortuito interno relativo a fraudes e delitos praticados por terceiros no âmbito bancário.",
      },
    );

    if (medElegivel) {
      status = contestouNoBanco ? "pendente_analise_ou_prazo" : "direito_configurado";
      valorRestituicaoCents = valorCents;
      direitos.push(
        `Abertura imediata do MED no banco pagador (dentro da janela de ${pm.prazo_vitima_dias} dias — ${diasDesdeEvento}d decorridos).`,
      );
      if (pm.rastreamento_multicamadas_ativo) {
        direitos.push(
          "Rastreamento multicamadas (MED 2.0 ativo): o pedido acompanha valores repassados para outras contas além da recebedora inicial.",
        );
      } else {
        ressalvas.push(
          "Na data de referência selecionada (< 26/10/2026), o circuito MED alcança diretamente a conta recebedora de 1º nível (sem rastreio automático total).",
        );
      }
      if (falhaSeguranca) {
        direitos.push(
          "Indício de fortuito interno/falha de segurança do banco (Súmula 479 STJ): cabe ressarcimento pela instituição mesmo sem saldo na conta do golpista.",
        );
      } else {
        ressalvas.push(
          "A recuperação administrativa via MED depende da existência de saldo nas contas envolvidas; se o banco falhou no antifraude, avalie o JEC.",
        );
      }
      const acaoStr = contestouNoBanco
        ? "protocolo já aberto — aguardar análise de até 7 dias e devolução em 96h"
        : "solicite o MED no app do banco imediatamente";
      resumo = `MED elegível (${diasDesdeEvento}/${pm.prazo_vitima_dias} dias): ${acaoStr}; valor afetado de ${formatBrlFromCents(valorCents)}.`;
    } else {
      status = falhaSeguranca ? "elegivel_com_ressalvas" : "fora_do_prazo_ou_limite";
      valorRestituicaoCents = falhaSeguranca ? valorCents : 0n;
      ressalvas.push(
        `O prazo administrativo de ${pm.prazo_vitima_dias} dias do MED expirou (${diasDesdeEvento} dias).`,
      );
      if (falhaSeguranca) {
        direitos.push(
          "Permanece cabível ação judicial em até 5 anos (art. 27 CDC / Súmula 479 STJ) por falha de segurança do banco.",
        );
        resumo = `Prazo administrativo do MED encerrado (${diasDesdeEvento}d > ${pm.prazo_vitima_dias}d), mas subsiste pretensão contra o banco (art. 27 CDC / Súmula 479 STJ) por falha de segurança (${formatBrlFromCents(valorCents)}).`;
      } else {
        resumo = `Fora do prazo administrativo de ${pm.prazo_vitima_dias} dias do MED; ainda é possível registrar B.O. e avaliar responsabilidade civil em até 5 anos.`;
      }
    }
  } else if (tipo === "pix_bloqueado_recebedor") {
    prazoMed = pm.prazo_contestacao_recebedor_dias;
    medElegivel = diasDesdeEvento <= pm.prazo_contestacao_recebedor_dias;
    status = medElegivel ? "direito_configurado" : "fora_do_prazo_ou_limite";
    prazos.push(
      {
        descricao: "Bloqueio cautelar preventivo na conta recebedora",
        prazo_quantidade: pm.bloqueio_cautelar_horas,
        unidade: "horas",
        data_limite: null,
        base_legal: "Regulamento do Pix / BCB",
      },
      {
        descricao: "Prazo máximo para o recebedor contestar devolução feita pelo MED",
        prazo_quantidade: pm.prazo_contestacao_recebedor_dias,
        unidade: "dias_corridos",
        data_limite: addDaysIso(dataEvento, pm.prazo_contestacao_recebedor_dias),
        base_legal: "IN BCB nº 766/2026 / Manual Operacional do DICT",
      },
    );
    citacoes.push({
      norma: "Instrução Normativa BCB nº 766/2026 e Regulamento do Pix",
      dispositivo: "Manual Operacional do DICT — Contestação MED",
      url_oficial: URL_BCB_MED,
      resumo: `Recebedor tem até ${pm.prazo_contestacao_recebedor_dias} dias para contestar devolução indevida via banco com comprovação da venda/serviço.`,
    });
    direitos.push(
      `Bloqueio cautelar preventivo limitado a ${pm.bloqueio_cautelar_horas} horas quando não decorrente de ordem judicial ou MED confirmado.`,
      `Direito de contestar devolução indevida junto ao seu banco em até ${pm.prazo_contestacao_recebedor_dias} dias corridos com notas/comprovantes.`,
      "Solicitar por escrito a remoção de marcação de fraude caso comprovada boa-fé.",
    );
    ressalvas.push(
      "Nunca transfira ou 'devolva por fora' para outra chave Pix: utilize apenas a função oficial de devolução no extrato, ou conteste formalmente pelo banco.",
    );
    resumo = `Contestação de MED/bloqueio pelo recebedor: prazo vigente de ${pm.prazo_contestacao_recebedor_dias} dias (${diasDesdeEvento}d decorridos) e bloqueio cautelar limitado a ${pm.bloqueio_cautelar_horas}h.`;
  } else if (tipo === "fraude_conta_cartao") {
    const dentro5Anos = diasDesdeEvento <= pm.prazo_judicial_cdc_anos * 365;
    status = dentro5Anos ? "direito_configurado" : "fora_do_prazo_ou_limite";
    valorRestituicaoCents = dentro5Anos ? valorCents : 0n;
    prazos.push({
      descricao: "Prazo prescricional por falha na prestação de serviço bancário",
      prazo_quantidade: pm.prazo_judicial_cdc_anos,
      unidade: "anos",
      data_limite: null,
      base_legal: "CDC art. 27",
    });
    citacoes.push(
      {
        norma: "Súmula 479 do STJ",
        dispositivo: "Enunciado Súmula 479",
        url_oficial: URL_CDC,
        resumo:
          "Bancos respondem objetivamente por fraudes e operações não reconhecidas no ambiente bancário (fortuito interno).",
      },
      {
        norma: "Lei nº 8.078/1990 (CDC)",
        dispositivo: "Art. 14 e Art. 27",
        url_oficial: URL_CDC,
        resumo: "Responsabilidade objetiva do fornecedor e prazo de 5 anos.",
      },
    );
    direitos.push(
      "Cancelamento imediato dos lançamentos/cartão clonado ou invasão de conta.",
      "Estorno integral dos valores desviados sem autorização (Súmula 479 STJ).",
      "Suspensão de cobranças e exclusão de eventual negativação decorrente da fraude.",
    );
    if (!registrouBo) {
      ressalvas.push("Registre Boletim de Ocorrência para fortalecer a contestação administrativa.");
    }
    resumo = `Fraude em conta ou cartão (${formatBrlFromCents(valorCents)}): responsabilidade objetiva da instituição financeira por fortuito interno (Súmula 479 STJ / art. 14 CDC).`;
  } else {
    const dentro5Anos = diasDesdeEvento <= pm.prazo_judicial_cdc_anos * 365;
    if (!dentro5Anos) {
      status = "fora_do_prazo_ou_limite";
    } else if (tarifaPacote) {
      status = "direito_configurado";
      devolucaoDobro = valorCents > 0n && !enganoJustificavel;
      valorRestituicaoCents = devolucaoDobro ? valorCents * 2n : valorCents;
    } else {
      status = "elegivel_com_ressalvas";
      valorRestituicaoCents = valorCents;
    }
    citacoes.push(
      {
        norma: "Resolução CMN nº 3.919/2010",
        dispositivo: "Art. 2º e Art. 3º",
        url_oficial: URL_RES_3919,
        resumo:
          "Conta corrente pessoa física tem direito obrigatório a pacote de Serviços Essenciais gratuitos sem cobrança de cesta de tarifas.",
      },
      {
        norma: "Lei nº 8.078/1990 (CDC)",
        dispositivo: "Art. 39, III e Art. 42, parágrafo único",
        url_oficial: URL_CDC,
        resumo: "Cobrança de cesta não contratada enseja devolução em dobro do pago indevidamente.",
      },
    );
    direitos.push(
      `Direito obrigatório à conta gratuita com ${pm.servicos_essenciais_saques_mes} saques, ${pm.servicos_essenciais_extratos_mes} extratos impressos e ${pm.servicos_essenciais_transferencias_mes} transferências entre contas da própria instituição por mês (mais Pix gratuitos ilimitados para PF).`,
      "Conversão sem custo da conta tarifada para o Pacote Essencial a pedido do titular.",
    );
    if (devolucaoDobro) {
      direitos.push(
        `Devolução em dobro de tarifa não contratada: ${formatBrlFromCents(valorRestituicaoCents)} (art. 42, par. único do CDC).`,
      );
    }
    resumo = `Serviços Essenciais gratuitos (Res. CMN 3.919/2010): banco não pode recusar conta sem tarifa; restituição estimada de ${formatBrlFromCents(valorRestituicaoCents)}.`;
  }

  const passosAcao =
    tipo === "tarifa_pacote_essencial"
      ? [
          {
            ordem: 1,
            canal: "SAC / Ouvidoria do Banco",
            acao: "Solicitar migração imediata para Serviços Essenciais gratuitos (Res. CMN nº 3.919/2010) e estorno das tarifas cobradas sem contratação expressa.",
            documentos_sugeridos: ["Extratos das cobranças de tarifa", "Protocolo de contato"],
            url_oficial: URL_RES_3919,
          },
          {
            ordem: 2,
            canal: "Banco Central (RDR) / Consumidor.gov.br",
            acao: "Se o banco negar o estorno ou a conversão gratuita, registrar reclamação no Banco Central e no Consumidor.gov.br.",
            documentos_sugeridos: ["Número do protocolo bancário", "Extratos"],
            url_oficial: URL_BCB_RDR,
          },
          {
            ordem: 3,
            canal: "Procon / Juizado Especial Cível (JEC)",
            acao: "Persistindo a recusa, ingressar no JEC pleiteando devolução em dobro (art. 42 par. único CDC) e cancelamento da cesta tarifada.",
            documentos_sugeridos: ["Comprovantes de cobrança", "Respostas do banco/BCB"],
            url_oficial: null,
          },
        ]
      : [
          {
            ordem: 1,
            canal: "Banco Pagador (App / SAC — MED Pix)",
            acao: "Acionar imediatamente o MED ou contestação no app do banco onde partiu o valor e anotar o número do protocolo.",
            documentos_sugeridos: ["Comprovante da transação Pix/cartão", "Prints e conversas"],
            url_oficial: URL_BCB_MED,
          },
          {
            ordem: 2,
            canal: "Delegacia Civil / Delegacia Virtual (Boletim de Ocorrência)",
            acao: "Registrar Boletim de Ocorrência preservando comprovantes e enviar à ouvidoria do banco.",
            documentos_sugeridos: ["Comprovantes bancários", "Registros do golpe ou fraude"],
            url_oficial: null,
          },
          {
            ordem: 3,
            canal: "Banco Central (RDR) / Consumidor.gov.br / JEC",
            acao: "Caso o banco recuse o MED, ignore falha de segurança (Súmula 479 STJ) ou atrase a análise, abrir reclamação no BCB/RDR, Consumidor.gov.br ou JEC.",
            documentos_sugeridos: ["Protocolo do MED", "Boletim de Ocorrência", "Comprovante"],
            url_oficial: URL_BCB_RDR,
          },
        ];

  const valorJec =
    valorRestituicaoCents > 0n
      ? fromCents(valorRestituicaoCents)
      : valorCents > 0n
        ? fromCents(valorCents)
        : null;
  const jec = evaluateJecRouting(valorJec, salarioMinimoRaw, fParams.jec);

  return {
    versao_parametros: fParams.meta.version,
    status,
    tipo_ocorrencia: tipo,
    med_elegivel: medElegivel,
    rastreamento_multicamadas_ativo: Boolean(pm.rastreamento_multicamadas_ativo),
    prazo_med_dias: prazoMed,
    devolucao_em_dobro: devolucaoDobro,
    valor_restituicao_estimado: fromCents(valorRestituicaoCents),
    direitos_aplicaveis: direitos,
    prazos,
    citacoes,
    passos_acao: passosAcao,
    juizado_especial: jec,
    ressalvas,
    resumo,
    aviso_legal: AVISO_LEGAL_FINANCEIRO,
  };
}

// ---------------------------------------------------------------------------
// 2. Teto do Rotativo (100%) e Margem Consignável INSS/BPC/CLT
// ---------------------------------------------------------------------------

export function evaluateRotativoConsignado(
  financeiroBundle,
  socialBundle,
  rawInput,
  referenceDateIso = null,
) {
  const inp = rawInput && typeof rawInput === "object" ? rawInput : {};
  assertZeroPii(inp);
  const { fParams, salarioMinimoRaw } = resolveBundles(
    financeiroBundle,
    socialBundle,
    referenceDateIso,
  );
  const rc = fParams.rotativo_consignado;

  const modalidade = inp.modalidade || "rotativo_cartao";
  const origCents = toCents(normalizeDecimalField(inp.valor_divida_original, "0.00").rawStr);
  const cobradoCents = toCents(normalizeDecimalField(inp.total_cobrado_com_juros, "0.00").rawStr);
  const jaPagouExcesso = boolDefault(inp.ja_pagou_excesso, false);
  const perfil = inp.perfil_consignado || "inss_aposentado_pensionista";
  const rendaBaseCents = toCents(normalizeDecimalField(inp.renda_liquida_base, "0.00").rawStr);
  const descEmpCents = toCents(normalizeDecimalField(inp.desconto_emprestimo_atual, "0.00").rawStr);
  const descCartCents = toCents(normalizeDecimalField(inp.desconto_cartao_atual, "0.00").rawStr);
  const taxaNorm =
    inp.taxa_juros_mensal_cobrada_pct !== undefined &&
    inp.taxa_juros_mensal_cobrada_pct !== null &&
    String(inp.taxa_juros_mensal_cobrada_pct).trim() !== ""
      ? normalizeDecimalField(inp.taxa_juros_mensal_cobrada_pct, "0.00").rawStr
      : null;
  const descontoNaoAutorizado = boolDefault(inp.desconto_nao_autorizado, false);
  const diasConcessao = intDefault(inp.dias_desde_concessao_inss, 90);
  const enganoJustificavel = boolDefault(inp.engano_justificavel, false);

  const direitos = [];
  const prazos = [];
  const citacoes = [];
  const ressalvas = [];

  let status = "fora_do_prazo_ou_limite";
  let violacao = false;
  let tetoLegalCents = 0n;
  let excessoCents = 0n;
  let valorRestituicaoCents = 0n;
  let devolucaoDobro = false;
  let limEmpCents = 0n;
  let limCartCents = 0n;
  let limTotCents = 0n;
  let dispEmpCents = 0n;
  let dispTotCents = 0n;
  let excessoMensalCents = 0n;
  let excedeJuros = false;
  let resumo = "";
  let jec;

  if (modalidade === "rotativo_cartao") {
    const tetoParts = parseDecimalParts(rc.rotativo_teto_encargos_pct);
    const denom = 100n * 10n ** BigInt(tetoParts.scale);
    tetoLegalCents = divHalfUpBigInt(origCents * (denom + tetoParts.intVal), denom);
    excessoCents = cobradoCents > tetoLegalCents ? cobradoCents - tetoLegalCents : 0n;
    violacao = excessoCents > 0n;

    citacoes.push(
      {
        norma: "Lei nº 14.690/2023",
        dispositivo: "Art. 28, caput e § 1º",
        url_oficial: URL_LEI_14690,
        resumo:
          "Juros e encargos financeiros no rotativo e parcelamento de fatura não podem exceder o valor original da dívida (teto de 100% — máximo 2x).",
      },
      {
        norma: "Resolução CMN nº 5.112/2023",
        dispositivo: "Art. 1º e alterações",
        url_oficial: URL_CMN_5112,
        resumo:
          "Regulamenta o limite acumulado de 100% do principal no saldo levado ao rotativo ou parcelamento de fatura.",
      },
    );

    if (violacao) {
      status = "direito_configurado";
      devolucaoDobro = jaPagouExcesso && !enganoJustificavel;
      valorRestituicaoCents = devolucaoDobro ? excessoCents * 2n : excessoCents;
      direitos.push(
        `Revisão imediata da fatura: limite máximo legal de ${formatBrlFromCents(tetoLegalCents)} (principal ${formatBrlFromCents(origCents)} + até ${rc.rotativo_teto_encargos_pct}%).`,
        `Abatimento ou restituição do excesso de ${formatBrlFromCents(excessoCents)}` +
          (devolucaoDobro
            ? ` — em dobro (${formatBrlFromCents(valorRestituicaoCents)}) por pagamento indevido (art. 42 par. único CDC).`
            : "."),
      );
      resumo = `Violação do teto de 100% do rotativo detectada: cobrado ${formatBrlFromCents(cobradoCents)} contra teto máximo de ${formatBrlFromCents(tetoLegalCents)} (excesso de ${formatBrlFromCents(excessoCents)}).`;
    } else if (origCents > 0n) {
      status = "elegivel_com_ressalvas";
      direitos.push(
        `Cobrança (${formatBrlFromCents(cobradoCents)}) dentro do teto legal máximo de ${formatBrlFromCents(tetoLegalCents)} (2x o principal).`,
      );
      ressalvas.push(
        "Mesmo dentro do teto de 100%, juros de rotativo são muito altos; compare parcelamento com CET menor ou portabilidade de dívida.",
      );
      resumo = `Rotativo dentro do teto de 100%: total de ${formatBrlFromCents(cobradoCents)} abaixo ou igual ao máximo legal de ${formatBrlFromCents(tetoLegalCents)}.`;
    } else {
      resumo = "Informe o valor original da dívida do rotativo maior que zero para apurar.";
    }

    const valorCausa = valorRestituicaoCents > 0n ? valorRestituicaoCents : cobradoCents;
    jec = evaluateJecRouting(
      valorCausa > 0n ? fromCents(valorCausa) : null,
      salarioMinimoRaw,
      fParams.jec,
    );
  } else {
    const descTotalCents = descEmpCents + descCartCents;
    let pctEmpStr;
    let pctCartStr;
    let pctTotStr;
    let perfilLabel;
    if (perfil === "inss_aposentado_pensionista") {
      pctEmpStr = rc.inss_margem_emprestimo_pct;
      pctCartStr = fromCents(
        toCents(rc.inss_margem_cartao_credito_pct) + toCents(rc.inss_margem_cartao_beneficio_pct),
      );
      pctTotStr = rc.inss_margem_total_pct;
      perfilLabel = "INSS (Aposentado/Pensionista)";
    } else if (perfil === "bpc_loas") {
      pctEmpStr = rc.bpc_margem_emprestimo_pct;
      pctCartStr = rc.bpc_margem_cartao_pct;
      pctTotStr = rc.bpc_margem_total_pct;
      perfilLabel = "BPC/LOAS (Lei 14.601/2023)";
    } else {
      pctEmpStr = rc.clt_margem_emprestimo_pct;
      pctCartStr = rc.clt_margem_cartao_pct;
      pctTotStr = rc.clt_margem_total_pct;
      perfilLabel = "CLT Privado (Crédito do Trabalhador)";
    }

    limEmpCents = mulPercentToCents(rendaBaseCents, pctEmpStr);
    limCartCents = mulPercentToCents(rendaBaseCents, pctCartStr);
    limTotCents = mulPercentToCents(rendaBaseCents, pctTotStr);
    dispEmpCents = limEmpCents > descEmpCents ? limEmpCents - descEmpCents : 0n;
    dispTotCents = limTotCents > descTotalCents ? limTotCents - descTotalCents : 0n;
    const excEmp = descEmpCents > limEmpCents ? descEmpCents - limEmpCents : 0n;
    const excTot = descTotalCents > limTotCents ? descTotalCents - limTotCents : 0n;
    excessoMensalCents = excEmp > excTot ? excEmp : excTot;

    if (
      (perfil === "inss_aposentado_pensionista" || perfil === "bpc_loas") &&
      taxaNorm !== null
    ) {
      const tetoJurosRef =
        descCartCents > 0n && descEmpCents === 0n
          ? rc.inss_teto_juros_cartao_am
          : rc.inss_teto_juros_emprestimo_am;
      if (compareDecimal(taxaNorm, tetoJurosRef) > 0) {
        excedeJuros = true;
      }
    }

    const bloqueio90d =
      (perfil === "inss_aposentado_pensionista" || perfil === "bpc_loas") &&
      diasConcessao < rc.inss_bloqueio_inicial_dias;

    citacoes.push({
      norma: "Lei nº 10.820/2003 (Leis 14.431/2022, 14.601/2023 e 15.179/2025)",
      dispositivo: "Arts. 1º e 6º, §§ 5º e 5º-A",
      url_oficial: URL_LEI_10820,
      resumo: `${perfilLabel}: margem de ${pctEmpStr}% empréstimo + ${pctCartStr}% cartão (teto total ${pctTotStr}%).`,
    });
    if (perfil === "inss_aposentado_pensionista" || perfil === "bpc_loas") {
      prazos.push({
        descricao: "Bloqueio inicial para novos consignados após concessão do benefício",
        prazo_quantidade: rc.inss_bloqueio_inicial_dias,
        unidade: "dias_corridos",
        data_limite: null,
        base_legal: "IN PRES/INSS nº 138/2022",
      });
    }

    violacao = descontoNaoAutorizado || excessoMensalCents > 0n || excedeJuros;
    if (descontoNaoAutorizado) {
      devolucaoDobro = !enganoJustificavel && descTotalCents > 0n;
      valorRestituicaoCents = devolucaoDobro ? descTotalCents * 2n : descTotalCents;
    } else if (excessoMensalCents > 0n) {
      valorRestituicaoCents = excessoMensalCents;
    }

    if (violacao) {
      status = "direito_configurado";
    } else if (bloqueio90d) {
      status = "pendente_analise_ou_prazo";
    } else if (rendaBaseCents > 0n) {
      status = "elegivel_com_ressalvas";
    } else {
      status = "fora_do_prazo_ou_limite";
    }

    direitos.push(
      `Teto legal (${perfilLabel}): ${formatBrlFromCents(limEmpCents)} empréstimo (${pctEmpStr}%) + ${formatBrlFromCents(limCartCents)} cartão (${pctCartStr}%) = ${formatBrlFromCents(limTotCents)} total (${pctTotStr}%).`,
    );
    if (perfil === "clt_privado") {
      direitos.push(
        `Crédito do Trabalhador (Lei nº 15.179/2025): desconto via eSocial sem exigir convênio da empresa; garantia rescisória opcional até ${rc.clt_garantia_fgts_max_pct}% do saldo FGTS + ${rc.clt_garantia_multa_fgts_pct}% da multa.`,
      );
    }
    if (descontoNaoAutorizado) {
      direitos.push(
        `Desconto consignado não autorizado: cancelamento imediato e restituição estimada por mês em dobro de ${formatBrlFromCents(valorRestituicaoCents)} (art. 42 par. único CDC).`,
      );
    }
    if (excessoMensalCents > 0n) {
      direitos.push(
        `Margem consignável excedida em ${formatBrlFromCents(excessoMensalCents)}/mês: exigir adequação ao limite legal sem custo.`,
      );
    }
    if (excedeJuros) {
      direitos.push(
        `Taxa informada (${taxaNorm}% a.m.) supera o teto regulatório vigente do INSS (${rc.inss_teto_juros_emprestimo_am}% empréstimo / ${rc.inss_teto_juros_cartao_am}% cartão).`,
      );
    }
    if (bloqueio90d) {
      ressalvas.push(
        `Benefício concedido há ${diasConcessao} dias (< ${rc.inss_bloqueio_inicial_dias} dias): averbação de novos consignados fica bloqueada até completar 90 dias (desbloqueio no Meu INSS).`,
      );
    }
    if (perfil === "inss_aposentado_pensionista") {
      ressalvas.push(
        "O adicional de 25% da aposentadoria por incapacidade permanente (grande invalidez) não entra na base da margem consignável.",
      );
    }

    resumo =
      `Consignado ${perfilLabel} sobre ${formatBrlFromCents(rendaBaseCents)}: teto total ${formatBrlFromCents(limTotCents)} (${pctTotStr}%) | disponível hoje ${formatBrlFromCents(dispTotCents)}/mês` +
      (violacao
        ? ` | ALERTA: violação detectada (excesso ${formatBrlFromCents(excessoMensalCents)}/mês).`
        : ".");

    const valorJec =
      valorRestituicaoCents > 0n
        ? fromCents(valorRestituicaoCents)
        : limTotCents > 0n
          ? fromCents(limTotCents)
          : null;
    jec = evaluateJecRouting(valorJec, salarioMinimoRaw, fParams.jec);
  }

  const passosAcao =
    modalidade === "rotativo_cartao"
      ? [
          {
            ordem: 1,
            canal: "SAC / Ouvidoria do Emissor do Cartão",
            acao: "Contestar cobrança de juros/encargos superiores a 100% do saldo original (Lei nº 14.690/2023 e Res. CMN nº 5.112/2023) exigindo recálculo da fatura.",
            documentos_sugeridos: ["Faturas do cartão desde a entrada no rotativo", "Protocolo"],
            url_oficial: URL_CMN_5112,
          },
          {
            ordem: 2,
            canal: "Banco Central (RDR) & Consumidor.gov.br",
            acao: "Protocolar reclamação se o emissor não aplicar o teto legal de 100%.",
            documentos_sugeridos: ["Demonstrativo da fatura original vs. cobrada"],
            url_oficial: URL_BCB_RDR,
          },
          {
            ordem: 3,
            canal: "Procon / Juizado Especial Cível (JEC)",
            acao: "Exigir revisão judicial do saldo e devolução em dobro de eventual excesso já pago (art. 42 par. único CDC).",
            documentos_sugeridos: ["Faturas", "Comprovantes de pagamento"],
            url_oficial: null,
          },
        ]
      : [
          {
            ordem: 1,
            canal: "Meu INSS / CTPS Digital / Banco Consignatário",
            acao: "Emitir histórico de empréstimos consignados e identificar contratos acima da margem legal, juros acima do teto ou sem autorização.",
            documentos_sugeridos: ["Extrato de consignações (HISCON / eSocial)"],
            url_oficial: null,
          },
          {
            ordem: 2,
            canal: "Banco Central (RDR) & Consumidor.gov.br",
            acao: "Contestar desconto indevido ou bloqueado exigindo suspensão da averbação e restituição dos descontos.",
            documentos_sugeridos: ["Contracheque / HISCON", "Protocolo do banco"],
            url_oficial: URL_CONSUMIDOR_GOV,
          },
          {
            ordem: 3,
            canal: "Defensoria Pública / Procon / Juizado Especial",
            acao: "Em caso de empréstimo não autorizado ou superação da margem, ingressar com pedido de cancelamento e devolução em dobro (art. 42 par. único CDC).",
            documentos_sugeridos: ["Extrato de pagamento", "Declaração de não contratação"],
            url_oficial: null,
          },
        ];

  return {
    versao_parametros: fParams.meta.version,
    status,
    modalidade,
    violacao_teto_detectada: violacao,
    teto_legal_total: fromCents(tetoLegalCents),
    excesso_acima_teto: fromCents(excessoCents),
    valor_restituicao_estimado: fromCents(valorRestituicaoCents),
    devolucao_em_dobro: devolucaoDobro,
    limite_emprestimo_mensal: fromCents(limEmpCents),
    limite_cartao_mensal: fromCents(limCartCents),
    limite_total_mensal: fromCents(limTotCents),
    margem_disponivel_emprestimo: fromCents(dispEmpCents),
    margem_disponivel_total: fromCents(dispTotCents),
    excesso_mensal_desconto: fromCents(excessoMensalCents),
    excede_teto_juros_inss: excedeJuros,
    direitos_aplicaveis: direitos,
    prazos,
    citacoes,
    passos_acao: passosAcao,
    juizado_especial: jec,
    ressalvas,
    resumo,
    aviso_legal: AVISO_LEGAL_FINANCEIRO,
  };
}

// ---------------------------------------------------------------------------
// 3. Superendividamento (Lei nº 14.181/2021 & Decreto nº 11.567/2023)
// ---------------------------------------------------------------------------

export function evaluateSuperendividamento(
  financeiroBundle,
  socialBundle,
  rawInput,
  referenceDateIso = null,
) {
  const inp = rawInput && typeof rawInput === "object" ? rawInput : {};
  assertZeroPii(inp);
  const { fParams, salarioMinimoRaw } = resolveBundles(
    financeiroBundle,
    socialBundle,
    referenceDateIso,
  );
  const sup = fParams.superendividamento;

  const rendaCents = toCents(normalizeDecimalField(inp.renda_mensal_liquida, "0.00").rawStr);
  const parcelasCents = toCents(
    normalizeDecimalField(inp.parcelas_dividas_consumo_mensais, "0.00").rawStr,
  );
  const excluidasCents = toCents(
    normalizeDecimalField(inp.dividas_excluidas_garantia_ou_fiscais, "0.00").rawStr,
  );
  const totalAcumCents = toCents(
    normalizeDecimalField(inp.total_dividas_consumo_acumulado, "0.00").rawStr,
  );
  const incluiConsignado = boolDefault(inp.inclui_emprestimo_consignado, false);
  const jaRepactuou2Anos = boolDefault(inp.ja_repactuou_nos_ultimos_2_anos, false);

  const minimoCents = toCents(sup.minimo_existencial_decreto);
  const rendaDispCents = rendaCents > minimoCents ? rendaCents - minimoCents : 0n;
  const sobraCents = rendaCents - parcelasCents;
  const compromete = sobraCents < minimoCents;
  const deficitCents = minimoCents > sobraCents ? minimoCents - sobraCents : 0n;
  const compromPctStr =
    rendaCents === 0n ? "0.00" : fromCents(divHalfUpBigInt(parcelasCents * 10000n, rendaCents));
  const mesesMax = sup.prazo_max_plano_anos * 12;
  const parcela60xCents =
    totalAcumCents > 0n ? divHalfUpBigInt(totalAcumCents, BigInt(mesesMax)) : 0n;

  const enquadra =
    !jaRepactuou2Anos &&
    parcelasCents > 0n &&
    (compromete || compareDecimal(compromPctStr, sup.comprometimento_alerta_pct) >= 0);

  const direitos = [];
  const ressalvas = [];
  const prazos = [
    {
      descricao: "Prazo máximo legal do plano de pagamento de superendividamento",
      prazo_quantidade: sup.prazo_max_plano_anos,
      unidade: "anos",
      data_limite: null,
      base_legal: "CDC art. 104-A, caput (Lei nº 14.181/2021)",
    },
    {
      descricao: "Carência máxima até o pagamento da 1ª parcela do plano judicial",
      prazo_quantidade: sup.carencia_primeira_parcela_max_dias,
      unidade: "dias_corridos",
      data_limite: null,
      base_legal: "CDC art. 104-B, § 4º",
    },
    {
      descricao: "Intervalo mínimo para requerer nova repactuação judicial",
      prazo_quantidade: sup.intervalo_nova_repactuacao_anos,
      unidade: "anos",
      data_limite: null,
      base_legal: "CDC art. 104-A, § 5º",
    },
  ];
  const citacoes = [
    {
      norma: "Lei nº 14.181/2021 (CDC)",
      dispositivo: "Arts. 54-A, 104-A, 104-B e 104-C",
      url_oficial: URL_LEI_14181,
      resumo:
        "Garante audiência global e plano compulsório de até 5 anos para consumidor de boa-fé, preservado o mínimo existencial.",
    },
    {
      norma: "Decreto nº 11.567/2023",
      dispositivo: "Art. 3º",
      url_oficial: URL_DEC_11567,
      resumo: `Fixa o mínimo existencial em ${formatBrlFromCents(minimoCents)} mensais (sob debate no STF — ADPFs 1005, 1006 e 1097).`,
    },
  ];

  let status = "fora_do_prazo_ou_limite";
  let resumo = "";

  if (jaRepactuou2Anos) {
    ressalvas.push(
      `O pedido de repactuação judicial exige intervalo de ${sup.intervalo_nova_repactuacao_anos} anos desde acordo homologado anteriormente (art. 104-A, § 5º do CDC).`,
    );
    resumo =
      "Repactuação judicial recente (< 2 anos): bloqueio temporal do art. 104-A § 5º do CDC; priorize renegociação extrajudicial ou Procon.";
  } else if (enquadra) {
    status = compromete ? "direito_configurado" : "elegivel_com_ressalvas";
    direitos.push(
      `Direito à audiência conciliatória global no Procon/CEJUSC com todos os credores (comprometimento de ${compromPctStr}% da renda líquida).`,
      `Preservação obrigatória do mínimo existencial (piso normativo do Decreto nº 11.567/2023: ${formatBrlFromCents(minimoCents)}/mês — parcela teto sugerida ao plano: ${formatBrlFromCents(rendaDispCents)}/mês).`,
      `Plano de até ${mesesMax} meses (${sup.prazo_max_plano_anos} anos) com carência inicial de até ${sup.carencia_primeira_parcela_max_dias} dias.`,
    );
    if (incluiConsignado) {
      direitos.push(
        "Empréstimo consignado integra a repactuação global de consumo (Recomendação CNJ 125/2021 e STF 2026: descontos não podem violar o mínimo existencial).",
      );
    }
    if (compromete) {
      resumo = `Superendividamento caracterizado: após ${formatBrlFromCents(parcelasCents)} de parcelas, sobram ${formatBrlFromCents(sobraCents)} — déficit de ${formatBrlFromCents(deficitCents)} frente ao mínimo existencial de ${formatBrlFromCents(minimoCents)}.`;
    } else {
      resumo = `Alto comprometimento de renda (${compromPctStr}%): elegível à repactuação em bloco (capacidade máxima estimada de ${formatBrlFromCents(rendaDispCents)}/mês em até ${mesesMax} meses).`;
    }
  } else {
    resumo = `Comprometimento de ${compromPctStr}% preserva o mínimo existencial de ${formatBrlFromCents(minimoCents)} (sobra de ${formatBrlFromCents(sobraCents)}/mês).`;
  }

  if (excluidasCents > 0n) {
    ressalvas.push(
      `Parcelas de ${formatBrlFromCents(excluidasCents)}/mês em dívidas com garantia real (imóvel/veículo alienado), tributos, pensão ou crédito rural ficam excluídas da repactuação forçada (art. 104-A, § 1º CDC).`,
    );
  }
  if (fParams.meta.provisional) {
    ressalvas.push(
      "Valor de mínimo existencial em R$ 600,00 é provisório para 2027 e depende de julgamento definitivo das ADPFs 1005/1006/1097 no STF.",
    );
  } else {
    ressalvas.push(
      "Observação: o STF analisa nas ADPFs 1005/1006/1097 a constitucionalidade do piso de R$ 600,00 fixado pelo Decreto nº 11.567/2023; tribunais frequentemente adotam critério ampliado conforme o caso.",
    );
  }

  const valorJecCents = totalAcumCents > 0n ? totalAcumCents : parcelasCents * 12n;
  const jec = evaluateJecRouting(
    valorJecCents > 0n ? fromCents(valorJecCents) : null,
    salarioMinimoRaw,
    fParams.jec,
  );

  return {
    versao_parametros: fParams.meta.version,
    status,
    enquadra_superendividamento: enquadra,
    compromete_minimo_existencial: compromete,
    minimo_existencial_decreto: fromCents(minimoCents),
    renda_disponivel_para_dividas: fromCents(rendaDispCents),
    sobra_apos_parcelas: fromCents(sobraCents),
    deficit_mensal_minimo_existencial: fromCents(deficitCents),
    comprometimento_dividas_pct: compromPctStr,
    parcela_mensal_maxima_plano_5_anos: fromCents(rendaDispCents),
    parcela_referencia_60x: fromCents(parcela60xCents),
    direitos_aplicaveis: direitos,
    prazos,
    citacoes,
    passos_acao: [
      {
        ordem: 1,
        canal: "Planilha de Gastos e Dívidas de Consumo",
        acao: "Listar todas as dívidas de consumo (bancos, cartões, financeiras, carnês e contas atrasadas), separando gastos essenciais de sobrevivência.",
        documentos_sugeridos: ["Contratos/faturas atuais", "Comprovantes de renda e despesas"],
        url_oficial: null,
      },
      {
        ordem: 2,
        canal: "Procon / CEJUSC (Tribunal de Justiça) — Conciliação em Bloco",
        acao: "Solicitar audiência global de repactuação de dívidas (art. 104-A do CDC) chamando todos os credores ao mesmo tempo.",
        documentos_sugeridos: ["Proposta de plano em até 5 anos", "Rol completo de credores"],
        url_oficial: URL_CONSUMIDOR_GOV,
      },
      {
        ordem: 3,
        canal: "Defensoria Pública / Vara Cível ou JEC (Processo de Repactuação)",
        acao: "Se credores recusarem acordo justo, pedir plano judicial compulsório (art. 104-B do CDC) preservando o mínimo existencial.",
        documentos_sugeridos: ["Ata de conciliação frustrada", "Comprovação de boa-fé"],
        url_oficial: null,
      },
    ],
    juizado_especial: jec,
    ressalvas,
    resumo,
    aviso_legal: AVISO_LEGAL_FINANCEIRO,
  };
}

// ---------------------------------------------------------------------------
// 4. Negativação Indevida & Prescrição SPC/Serasa (Súmulas STJ)
// ---------------------------------------------------------------------------

export function evaluateNegativacaoSpcSerasa(
  financeiroBundle,
  socialBundle,
  rawInput,
  referenceDateIso = null,
) {
  const inp = rawInput && typeof rawInput === "object" ? rawInput : {};
  assertZeroPii(inp);
  const { fParams, salarioMinimoRaw } = resolveBundles(
    financeiroBundle,
    socialBundle,
    referenceDateIso,
  );
  const neg = fParams.negativacao;

  const tipo = inp.tipo_ocorrencia || "divida_paga_nao_baixada";
  const diasUteis = intDefault(inp.dias_uteis_apos_quitacao, 0);
  const recebeuNotificacao = boolDefault(inp.recebeu_notificacao_previa, false);
  const anosNorm = normalizeDecimalField(inp.anos_desde_vencimento_divida, "0.0").rawStr;
  const outraNegPreexistente = boolDefault(inp.outra_negativacao_legitima_preexistente, false);
  const valorInCents = toCents(
    normalizeDecimalField(inp.valor_cobrado_ou_pago_indevido, "0.00").rawStr,
  );
  const jaPagou = boolDefault(inp.ja_pagou_valor_indevido, false);
  const enganoJustificavel = boolDefault(inp.engano_justificavel, false);

  const direitos = [];
  const prazos = [
    {
      descricao: "Prazo máximo para o credor excluir anotação após quitação integral",
      prazo_quantidade: neg.prazo_baixa_pos_pagamento_dias_uteis,
      unidade: "dias_uteis",
      data_limite: null,
      base_legal: "Súmula 548 do STJ",
    },
    {
      descricao: "Prazo máximo de permanência de restrição em cadastro de inadimplentes",
      prazo_quantidade: neg.prazo_max_cadastro_anos,
      unidade: "anos",
      data_limite: null,
      base_legal: "CDC art. 43 § 1º e Súmula 323 do STJ",
    },
  ];
  const citacoes = [
    {
      norma: "Lei nº 8.078/1990 (CDC)",
      dispositivo: "Art. 43, §§ 1º e 2º e Art. 42, parágrafo único",
      url_oficial: URL_CDC,
      resumo: "Limita negativação a 5 anos e exige notificação prévia por escrito ao consumidor.",
    },
    {
      norma: "Súmulas 323, 359, 385 e 548 do STJ",
      dispositivo: "Enunciados STJ",
      url_oficial: URL_STJ_SUMULAS,
      resumo:
        "Baixa em 5 dias úteis pós-pagamento (548), notificação pelo birô (359), limite de 5 anos (323) e ausência de dano moral se houver anotação anterior legítima (385).",
    },
  ];
  const ressalvas = [];
  let valorRestituicaoCents = 0n;
  let devolucaoDobro = false;
  let direitoExclusao = false;
  let status = "fora_do_prazo_ou_limite";
  let resumo = "";

  if (tipo === "divida_paga_nao_baixada") {
    if (diasUteis > neg.prazo_baixa_pos_pagamento_dias_uteis) {
      direitoExclusao = true;
      status = "direito_configurado";
      direitos.push(
        `Exclusão imediata obrigatória: decorridos ${diasUteis} dias úteis após a quitação (prazo máximo de ${neg.prazo_baixa_pos_pagamento_dias_uteis} dias úteis pela Súmula 548 do STJ).`,
      );
      resumo = `Manutenção indevida pós-quitação (${diasUteis} > ${neg.prazo_baixa_pos_pagamento_dias_uteis} dias úteis): exigível exclusão imediata (Súmula 548 STJ).`;
    } else {
      status = "pendente_analise_ou_prazo";
      direitos.push(
        `Credor ainda está dentro do prazo de ${neg.prazo_baixa_pos_pagamento_dias_uteis} dias úteis após pagamento integral (${diasUteis} dias úteis informados).`,
      );
      resumo = `Ainda dentro do prazo legal de ${neg.prazo_baixa_pos_pagamento_dias_uteis} dias úteis pós-quitação (Súmula 548 STJ).`;
    }
  } else if (tipo === "sem_notificacao_previa") {
    if (!recebeuNotificacao) {
      direitoExclusao = true;
      status = "direito_configurado";
      direitos.push(
        "Cancelamento imediato da inscrição por ausência de notificação prévia por escrito pelo órgão mantenedor do cadastro (art. 43 § 2º CDC e Súmula 359 STJ).",
      );
      resumo =
        "Negativação irregular sem comunicação prévia (CDC art. 43 § 2º / Súmula 359 STJ): cabe cancelamento imediato.";
    } else {
      resumo =
        "Com notificação prévia recebida, a regularidade depende da existência/validade e não pagamento do débito.";
    }
  } else if (tipo === "divida_mais_5_anos") {
    if (compareDecimal(anosNorm, String(neg.prazo_max_cadastro_anos)) >= 0) {
      direitoExclusao = true;
      status = "direito_configurado";
      direitos.push(
        `Exclusão definitiva do cadastro restritivo (dívida vencida há ${anosNorm} anos >= teto de ${neg.prazo_max_cadastro_anos} anos — CDC art. 43 § 1º e Súmula 323 STJ).`,
      );
      resumo = `Prazo quinquenal expirado (${anosNorm} anos): obrigatória exclusão do apontamento restritivo (Súmula 323 STJ).`;
    } else {
      direitos.push(
        `Cadastro dentro do limite temporal de ${neg.prazo_max_cadastro_anos} anos (${anosNorm} anos desde o vencimento).`,
      );
      resumo = `Restrição ainda dentro do prazo quinquenal (${anosNorm} < ${neg.prazo_max_cadastro_anos} anos).`;
    }
  } else {
    direitoExclusao = true;
    status = "direito_configurado";
    if (jaPagou && valorInCents > 0n) {
      devolucaoDobro = !enganoJustificavel;
      valorRestituicaoCents = devolucaoDobro ? valorInCents * 2n : valorInCents;
    }
    const dobraTxt = devolucaoDobro
      ? " em dobro (art. 42 par. único CDC)."
      : " (quando houver pagamento indevido comprovado).";
    direitos.push(
      "Cancelamento imediato da negativação e declaração de inexigibilidade da dívida.",
      `Restituição estimada de ${formatBrlFromCents(valorRestituicaoCents)}${dobraTxt}`,
    );
    resumo =
      "Negativação por dívida inexistente ou fraude: exclusão imediata e inexigibilidade " +
      (valorRestituicaoCents > 0n
        ? `com restituição de ${formatBrlFromCents(valorRestituicaoCents)}.`
        : "no JEC/Procon.");
  }

  const cabimentoDanoMoral = direitoExclusao && !outraNegPreexistente;
  if (outraNegPreexistente && direitoExclusao) {
    ressalvas.push(
      "Súmula 385 do STJ: havendo outra negativação legítima preexistente, mantém-se o direito ao cancelamento da inscrição irregular, mas não cabe indenização por dano moral.",
    );
    status = "elegivel_com_ressalvas";
  }

  const valorJec =
    valorRestituicaoCents > 0n
      ? fromCents(valorRestituicaoCents)
      : valorInCents > 0n
        ? fromCents(valorInCents)
        : null;
  const jec = evaluateJecRouting(valorJec, salarioMinimoRaw, fParams.jec);

  return {
    versao_parametros: fParams.meta.version,
    status,
    tipo_ocorrencia: tipo,
    direito_exclusao_imediata: direitoExclusao,
    cabimento_dano_moral: cabimentoDanoMoral,
    prazo_baixa_dias_uteis: neg.prazo_baixa_pos_pagamento_dias_uteis,
    prazo_max_cadastro_anos: neg.prazo_max_cadastro_anos,
    devolucao_em_dobro: devolucaoDobro,
    valor_restituicao_estimado: fromCents(valorRestituicaoCents),
    direitos_aplicaveis: direitos,
    prazos,
    citacoes,
    passos_acao: [
      {
        ordem: 1,
        canal: "Credor & Birô de Crédito (Serasa / SPC / SCPC Boa Vista)",
        acao: "Capturar tela da anotação com data de disponibilização/origem e protocolar pedido de exclusão junto ao credor e ao birô.",
        documentos_sugeridos: ["Print completo do apontamento", "Comprovante de quitação/B.O."],
        url_oficial: null,
      },
      {
        ordem: 2,
        canal: "Consumidor.gov.br / Procon",
        acao: "Se a baixa não ocorrer imediatamente, abrir reclamação com o comprovante de pagamento ou ausência de notificação prévia.",
        documentos_sugeridos: ["Comprovante de quitação", "Protocolo prévio"],
        url_oficial: URL_CONSUMIDOR_GOV,
      },
      {
        ordem: 3,
        canal: "Juizado Especial Cível (JEC) / Defensoria Pública",
        acao: "Requerer tutela de urgência para retirada do nome, declaração de inexistência do débito e eventual indenização (observada Súmula 385 STJ).",
        documentos_sugeridos: ["Certidão negativa anterior", "Recibos/prints datados"],
        url_oficial: null,
      },
    ],
    juizado_especial: jec,
    ressalvas,
    resumo,
    aviso_legal: AVISO_LEGAL_FINANCEIRO,
  };
}

export const AVISO_NAO_COMERCIAL_BCB_RDR =
  "Aviso não comercial e metodológico: este resultado NÃO faz recomendação comercial, " +
  "análise de crédito nem juízo difamatório sobre instituições financeiras. Exibe " +
  "exclusivamente indicadores públicos oficiais do Banco Central (BCB RDR — reclamações " +
  "reguladas procedentes por milhão de clientes CCS/SCR, NÃO sendo taxa de solução ou " +
  "resolutividade), com suas respectivas competências trimestrais. Instituições de menor " +
  "porte apresentam maior variância estatística; no Consumidor.gov.br (plataforma opcional " +
  "de mediação), a adesão é voluntária e a ausência não indica irregularidade.";

export const AVISO_METODOLOGICO_CONSUMIDOR_GOV =
  "Nota metodológica Consumidor.gov.br (Senacon/MJSP): (1) a adesão das empresas é " +
  "voluntária — a ausência na lista não indica irregularidade; (2) diferentemente do BCB RDR, " +
  "os indicadores não são ponderados pelo número de clientes ativos e reclamações não " +
  "avaliadas pelo consumidor após 20 dias são contabilizadas como 'Resolvidas' pela " +
  "metodologia oficial da Senacon; (3) trata-se de canal de mediação para conflitos " +
  "comerciais e taxa livre (violações de norma BCB devem ser reportadas no BCB RDR).";

export const ORIENTACAO_CANAIS_BCB_RDR =
  "Violação de norma do BCB (teto 8% cheque especial, teto 100% rotativo, consignado não " +
  "autorizado, Pix MED, tarifas indevidas ou transparência de CET) -> Ouvidoria + BCB RDR " +
  "(prioritário). Divergência de preço/taxa livre (Tema 27 STJ, onde o BCB não arbitra juros) " +
  "-> Portabilidade de crédito + Ouvidoria + Consumidor.gov.br antes de Procon/JEC.";

const URL_TEMA_27 =
  "https://processo.stj.jus.br/repetitivos/temas_repetitivos/pesquisa.jsp" +
  "?novaConsulta=true&tipo_pesquisa=T&cod_tema_inicial=27&cod_tema_final=27";
const URL_CMN_4765 =
  "https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo?tipo=Resolu%C3%A7%C3%A3o&numero=4765";
const URL_CMN_4292 =
  "https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo?tipo=Resolu%C3%A7%C3%A3o&numero=4292";
const URL_CMN_4881 =
  "https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo?tipo=Resolu%C3%A7%C3%A3o%20CMN&numero=4881";
const URL_BCB_RANKING = "https://www.bcb.gov.br/ranking/index.asp";

export const BCB_SGS_MODALIDADES = {
  veiculos_pf: {
    label: "Aquisição de veículos (PF)",
    sgs_am: 25471,
    sgs_aa: 20749,
    tipo_amortizacao: "price_prefixado",
  },
  outros_bens_pf: {
    label: "Aquisição de outros bens / crediário (PF)",
    sgs_am: 25472,
    sgs_aa: 20750,
    tipo_amortizacao: "price_prefixado",
  },
  pessoal_nao_consignado: {
    label: "Crédito pessoal não consignado (PF)",
    sgs_am: 25464,
    sgs_aa: 20742,
    tipo_amortizacao: "price_prefixado",
  },
  composicao_dividas: {
    label: "Crédito pessoal — composição de dívidas (PF)",
    sgs_am: 25465,
    sgs_aa: 20743,
    tipo_amortizacao: "price_prefixado",
  },
  consignado_inss: {
    label: "Crédito consignado — INSS (aposentados e pensionistas)",
    sgs_am: 25468,
    sgs_aa: 20746,
    tipo_amortizacao: "price_prefixado",
  },
  consignado_publico: {
    label: "Crédito consignado — setor público",
    sgs_am: 25467,
    sgs_aa: 20745,
    tipo_amortizacao: "price_prefixado",
  },
  consignado_privado: {
    label: "Crédito consignado — setor privado (CLT)",
    sgs_am: 25466,
    sgs_aa: 20744,
    tipo_amortizacao: "price_prefixado",
  },
  cheque_especial: {
    label: "Cheque especial (PF)",
    sgs_am: 25463,
    sgs_aa: 20741,
    tipo_amortizacao: "rotativo",
  },
  cartao_rotativo: {
    label: "Cartão de crédito rotativo (PF)",
    sgs_am: 25477,
    sgs_aa: 22022,
    tipo_amortizacao: "rotativo",
  },
  cartao_parcelado: {
    label: "Cartão de crédito parcelado (PF)",
    sgs_am: 25478,
    sgs_aa: 22023,
    tipo_amortizacao: "price_prefixado",
  },
};

function roundHalfUp2Str(num) {
  if (num === null || num === undefined || !Number.isFinite(num)) return null;
  const sign = num < 0 ? -1 : 1;
  const scaled = Math.floor(Math.abs(num) * 100 + 0.5 + 1e-12);
  const absStr = (scaled / 100).toFixed(2);
  return sign < 0 && scaled !== 0 ? `-${absStr}` : absStr;
}

function roundHalfUpCentsNum(num) {
  if (!Number.isFinite(num) || num === 0) return 0n;
  const sign = num < 0 ? -1n : 1n;
  const cents = BigInt(Math.floor(Math.abs(num) * 100 + 0.5 + 1e-9));
  return sign * cents;
}

function parseOptionalNumber(raw) {
  if (raw === undefined || raw === null || String(raw).trim() === "") return null;
  let s = String(raw).trim();
  if (s.includes(",") && !s.includes(".")) s = s.replace(",", ".");
  else if (s.includes(",") && s.includes(".")) s = s.replace(/\./g, "").replace(",", ".");
  const n = Number(s);
  if (!Number.isFinite(n)) {
    throw new Error(`Valor numérico inválido: '${raw}'.`);
  }
  return n;
}

function normalizeSearchText(raw) {
  return String(raw ?? "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toUpperCase()
    .replace(/\s+/g, " ")
    .trim();
}

function ymToOffsetJs(ym, startYm) {
  const [y1, m1] = ym.split("-").map(Number);
  const [y2, m2] = startYm.split("-").map(Number);
  return (y1 - y2) * 12 + (m1 - m2);
}

function lookupSgsRateJs(bcbCatalog, modalidade, anoMes) {
  if (!bcbCatalog || !bcbCatalog.sgs || !bcbCatalog.sgs.series) {
    return { status: "missing_catalog" };
  }
  const sgs = bcbCatalog.sgs;
  const rec = sgs.series[modalidade];
  if (!rec) return { status: "out_of_range" };
  let offset = ymToOffsetJs(anoMes, sgs.start_ym);
  if (offset < 0) return { status: "out_of_range" };
  const maxIdx = sgs.months_count - 1;
  let fallback = false;
  let refYm = anoMes;
  if (offset > maxIdx) {
    offset = maxIdx;
    refYm = sgs.end_ym;
    fallback = true;
  }
  let amBps = rec.am_bps[offset];
  let aaBps = rec.aa_bps[offset];
  if (amBps === null && aaBps === null) {
    while (offset > 0 && rec.am_bps[offset] === null && rec.aa_bps[offset] === null) {
      offset -= 1;
      fallback = true;
    }
    amBps = rec.am_bps[offset];
    aaBps = rec.aa_bps[offset];
    const [sy, sm] = sgs.start_ym.split("-").map(Number);
    const totalM = sy * 12 + (sm - 1) + offset;
    const ry = Math.floor(totalM / 12);
    const rm = (totalM % 12) + 1;
    refYm = `${String(ry).padStart(4, "0")}-${String(rm).padStart(2, "0")}`;
  }
  return {
    status: "ok",
    mes_referencia_usado: refYm,
    fallback_ultimo_mes: fallback,
    taxa_am_pct: amBps !== null ? amBps / 100 : null,
    taxa_aa_pct: aaBps !== null ? aaBps / 100 : null,
  };
}

function amPctToAaPctJs(amPct) {
  return (Math.pow(1 + amPct / 100, 12) - 1) * 100;
}

function aaPctToAmPctJs(aaPct) {
  return (Math.pow(1 + aaPct / 100, 1 / 12) - 1) * 100;
}

function pricePaymentJs(pv, rateAmPct, n, dias1a = 30) {
  if (pv <= 0 || n <= 0) return 0;
  const i = rateAmPct / 100;
  const pvEff = dias1a !== 30 && i > 0 ? pv * Math.pow(1 + i, (dias1a - 30) / 30) : pv;
  if (i === 0) return pvEff / n;
  const factor = Math.pow(1 + i, n);
  return (pvEff * (i * factor)) / (factor - 1);
}

function solveImpliedRateAmPctJs(pv, pmt, n, dias1a = 30) {
  if (pv <= 0 || pmt <= 0 || n <= 0) return null;
  if (pmt * n < pv) return 0;
  let lo = 0;
  let hi = 100;
  if (pricePaymentJs(pv, hi, n, dias1a) < pmt) return null;
  for (let iter = 0; iter < 80; iter += 1) {
    const mid = (lo + hi) / 2;
    if (pricePaymentJs(pv, mid, n, dias1a) < pmt) lo = mid;
    else hi = mid;
  }
  return (lo + hi) / 2;
}

export function evaluateJurosBancarios(
  financeiroBundle,
  socialBundle,
  bcbCatalog,
  input,
  referenceDateIso,
) {
  assertZeroPii(input);
  const { fParams, salarioMinimoRaw } = resolveBundles(
    financeiroBundle,
    socialBundle,
    referenceDateIso,
  );
  const jb = fParams.juros_bancarios;
  const rc = fParams.rotativo_consignado;
  const modalidade = input.modalidade || "veiculos_pf";
  const meta = BCB_SGS_MODALIDADES[modalidade];
  if (!meta) {
    throw new Error(`Modalidade desconhecida: '${modalidade}'.`);
  }
  const dataContratacao = String(input.data_contratacao || "2026-06-15").trim();
  if (!/^\d{4}-\d{2}-\d{2}$/.test(dataContratacao)) {
    throw new Error("data_contratacao inválida (esperado YYYY-MM-DD).");
  }
  const mesContratacao = dataContratacao.slice(0, 7);
  const tipoTaxa = input.tipo_taxa_informada || "juros_remuneratorios";
  const periodicidade = input.periodicidade_taxa || "mensal";
  const taxaInformadaNum = parseOptionalNumber(input.taxa_informada_pct);
  const taxaAnualContratoNum = parseOptionalNumber(input.taxa_anual_contrato_pct);
  const valorFinanciadoNum = parseOptionalNumber(input.valor_financiado) ?? 0;
  const numeroParcelas = intDefault(input.numero_parcelas, 0);
  const parcelasPagas = intDefault(input.parcelas_pagas, 0);
  const parcelaRealNum = parseOptionalNumber(input.parcela_real_contrato);
  const dias1a =
    input.dias_ate_primeira_parcela === undefined ||
    input.dias_ate_primeira_parcela === null ||
    input.dias_ate_primeira_parcela === ""
      ? 30
      : Math.trunc(Number(input.dias_ate_primeira_parcela));
  const semTaxaExpressa = boolDefault(input.contrato_sem_taxa_expressa, false);
  const taxaManualBcb = parseOptionalNumber(input.taxa_media_bcb_manual_am_pct);

  if (!Number.isFinite(valorFinanciadoNum) || valorFinanciadoNum < 0) {
    throw new Error("valor_financiado deve ser numérico e >= 0.");
  }
  if (!Number.isFinite(numeroParcelas) || numeroParcelas < 0 || numeroParcelas > 420) {
    throw new Error("numero_parcelas deve estar entre 0 e 420.");
  }
  if (!Number.isFinite(parcelasPagas) || parcelasPagas < 0 || parcelasPagas > 420) {
    throw new Error("parcelas_pagas deve estar entre 0 e 420.");
  }
  if (parcelasPagas > numeroParcelas) {
    throw new Error("parcelas_pagas não pode ser maior que numero_parcelas.");
  }
  if (!Number.isFinite(dias1a) || dias1a < 1 || dias1a > 180) {
    throw new Error("dias_ate_primeira_parcela deve estar entre 1 e 180.");
  }
  if (
    taxaInformadaNum !== null &&
    (!Number.isFinite(taxaInformadaNum) || taxaInformadaNum < 0 || taxaInformadaNum > 2000)
  ) {
    throw new Error("taxa_informada_pct deve estar entre 0 e 2000.");
  }
  if (
    taxaAnualContratoNum !== null &&
    (!Number.isFinite(taxaAnualContratoNum) ||
      taxaAnualContratoNum < 0 ||
      taxaAnualContratoNum > 10000)
  ) {
    throw new Error("taxa_anual_contrato_pct deve estar entre 0 e 10000.");
  }
  if (parcelaRealNum !== null && (!Number.isFinite(parcelaRealNum) || parcelaRealNum < 0)) {
    throw new Error("parcela_real_contrato deve ser numérica e >= 0.");
  }
  if (
    taxaManualBcb !== null &&
    (!Number.isFinite(taxaManualBcb) || taxaManualBcb <= 0 || taxaManualBcb > 100)
  ) {
    throw new Error("taxa_media_bcb_manual_am_pct deve ser > 0 e <= 100.");
  }
  if (tipoTaxa === "estimada_pela_parcela") {
    if (modalidade === "cheque_especial" || modalidade === "cartao_rotativo") {
      throw new Error("Não é possível estimar taxa pela parcela em modalidades rotativas.");
    }
    if (valorFinanciadoNum <= 0 || numeroParcelas < 1 || !parcelaRealNum || parcelaRealNum <= 0) {
      throw new Error(
        "Para estimada_pela_parcela, informe valor_financiado, numero_parcelas >= 1 e parcela_real_contrato > 0.",
      );
    }
  } else if (!semTaxaExpressa && taxaInformadaNum === null) {
    throw new Error("Informe taxa_informada_pct ou marque contrato_sem_taxa_expressa.");
  }

  const citacoes = [
    {
      norma: "STJ Tema 27 (REsp 1.061.530/RS)",
      dispositivo: "Tese repetitiva — juros remuneratórios",
      url_oficial: URL_TEMA_27,
      resumo:
        "A revisão de juros remuneratórios exige relação de consumo e comprovação cabal de abusividade frente à média de mercado BCB na época do contrato, avaliada no caso concreto (a mera superação da média não basta).",
    },
    {
      norma: "Resolução CMN nº 3.517/2007 e nº 4.881/2020",
      dispositivo: "Custo Efetivo Total (CET) e transparência",
      url_oficial: URL_CMN_4881,
      resumo:
        "Diferencia a taxa de juros remuneratórios (benchmark SGS) do CET, que inclui IOF, tarifas e seguros financiados.",
    },
    {
      norma: "Súmulas 382, 530, 539 e 541 do STJ",
      dispositivo: "Juros acima de 12% a.a., taxa ausente e capitalização",
      url_oficial: URL_TEMA_27,
      resumo:
        "Juros > 12% a.a. não são abusivos por si (Súmula 382); sem taxa expressa vale a média BCB (Súmula 530); capitalização mensal é lícita se pactuada com taxa anual > 12× a mensal (Súmulas 539 e 541).",
    },
  ];
  const prazos = [
    {
      descricao: "Prazo prescricional de referência para pretensão revisional/CDC",
      prazo_quantidade: 5,
      unidade: "anos",
      data_limite: null,
      base_legal: "CDC art. 27 (prazo geral de contratos: até 10 anos, CC art. 205)",
    },
  ];
  const direitos = [];
  const ressalvas = [];

  let fonteDados = "catalogo_nao_baixado";
  let mesRefBcb = null;
  let usouFallback = false;
  let bcbAmNum = null;
  let bcbAaNum = null;

  if (taxaManualBcb !== null && taxaManualBcb > 0) {
    fonteDados = "manual";
    mesRefBcb = mesContratacao;
    bcbAmNum = Number(roundHalfUp2Str(taxaManualBcb));
    bcbAaNum = Number(roundHalfUp2Str(amPctToAaPctJs(taxaManualBcb)));
  } else {
    const lk = lookupSgsRateJs(bcbCatalog, modalidade, mesContratacao);
    if (lk.status === "missing_catalog") {
      fonteDados = "catalogo_nao_baixado";
      ressalvas.push(
        "Catálogo offline BCB não encontrado. Execute `direitos-br data sync bcb` ou informe taxa média BCB manual.",
      );
    } else if (lk.status === "out_of_range") {
      fonteDados = "fora_da_janela_bcb";
      ressalvas.push(
        `Data de contratação (${mesContratacao}) anterior à janela histórica padronizada do BCB SGS (2011-03).`,
      );
    } else {
      fonteDados = "catalogo_local";
      mesRefBcb = lk.mes_referencia_usado;
      usouFallback = lk.fallback_ultimo_mes;
      bcbAmNum = lk.taxa_am_pct;
      bcbAaNum = lk.taxa_aa_pct;
      if (bcbAaNum === null && bcbAmNum !== null) {
        bcbAaNum = Number(roundHalfUp2Str(amPctToAaPctJs(bcbAmNum)));
      }
      if (bcbAmNum === null && bcbAaNum !== null) {
        bcbAmNum = Number(roundHalfUp2Str(aaPctToAmPctJs(bcbAaNum)));
      }
      if (usouFallback) {
        ressalvas.push(
          `A competência ${mesContratacao} ainda não foi publicada pelo BCB; foi usada a última referência disponível (${mesRefBcb}).`,
        );
      }
    }
  }

  let taxaCAmRaw = null;
  let taxaCAaRaw = null;
  if (semTaxaExpressa) {
    ressalvas.push(
      "Contrato sem taxa expressa pactuada: conforme a Súmula 530 do STJ, aplica-se a taxa média de mercado divulgada pelo BCB na época (salvo se a cobrada for mais favorável).",
    );
  } else if (tipoTaxa === "estimada_pela_parcela") {
    const solved = solveImpliedRateAmPctJs(
      valorFinanciadoNum,
      parcelaRealNum,
      numeroParcelas,
      dias1a,
    );
    if (solved !== null) {
      taxaCAmRaw = solved;
      taxaCAaRaw = amPctToAaPctJs(solved);
      if (parcelaRealNum * numeroParcelas < valorFinanciadoNum) {
        ressalvas.push(
          "A soma das parcelas informadas é inferior ao valor financiado (juros totais negativos/nulos); a taxa implícita foi limitada a 0,00% a.m. — confira entrada, desconto ou subsídio na CCB.",
        );
      }
    } else {
      ressalvas.push(
        "Não foi possível estimar a taxa implícita pela parcela (exige taxa > 100,00% a.m. ou dados inconsistentes); confira valor financiado, prazo e juros puros diretamente na CCB.",
      );
    }
    ressalvas.push(
      "Taxa estimada a partir do valor da parcela (TIR): inclui IOF, seguros e tarifas eventualmente financiados. A média do BCB SGS mede apenas juros remuneratórios puros.",
    );
  } else if (taxaInformadaNum !== null) {
    if (periodicidade === "mensal") {
      taxaCAmRaw = taxaInformadaNum;
      taxaCAaRaw = amPctToAaPctJs(taxaInformadaNum);
    } else {
      taxaCAaRaw = taxaInformadaNum;
      taxaCAmRaw = aaPctToAmPctJs(taxaInformadaNum);
    }
    if (tipoTaxa === "cet") {
      ressalvas.push(
        `Atenção CET vs. BCB: você informou o CET (Custo Efetivo Total), que soma IOF (alíquota PF ref.: ${jb.iof_aliquota_fixa_pct}% fixo + ${jb.iof_aliquota_diaria_pct}%/dia até ${jb.iof_max_dias}d), seguros e tarifas. A média do BCB SGS exclui esses encargos — compare sempre com a 'Taxa de Juros Efetiva (% a.m.)' da CCB para evitar falso positivo.`,
      );
    }
  }

  // Restrito a juros remuneratórios puros para não misturar CET com taxa anual contratada.
  let capMensalS541 = null;
  if (
    tipoTaxa === "juros_remuneratorios" &&
    taxaAnualContratoNum !== null &&
    taxaCAmRaw !== null &&
    !semTaxaExpressa
  ) {
    capMensalS541 = taxaAnualContratoNum > taxaCAmRaw * 12;
    if (capMensalS541) {
      ressalvas.push(
        "Súmula 541 STJ: a taxa anual contratada supera 12× a taxa mensal, o que basta para comprovar a pactuação expressa da capitalização mensal.",
      );
    }
  }

  let tetoRegAmStr = null;
  let violacaoTeto = false;
  if (modalidade === "cheque_especial" && dataContratacao >= jb.cheque_especial_teto_vigencia) {
    const tetoNum = Number(jb.cheque_especial_teto_am);
    tetoRegAmStr = roundHalfUp2Str(tetoNum);
    citacoes.push({
      norma: "Resolução CMN nº 4.765/2019",
      dispositivo: "Art. 3º (vigência em 06/01/2020 conforme art. 7º)",
      url_oficial: URL_CMN_4765,
      resumo: "Limita os juros remuneratórios do cheque especial PF a 8,00% ao mês.",
    });
    let excedeTetoCheque = false;
    if (taxaCAmRaw !== null) {
      if (
        periodicidade === "anual" &&
        tipoTaxa !== "estimada_pela_parcela" &&
        taxaInformadaNum !== null
      ) {
        excedeTetoCheque = taxaInformadaNum > Number(jb.cheque_especial_teto_aa);
      } else {
        excedeTetoCheque = taxaCAmRaw > tetoNum;
      }
    }
    if (excedeTetoCheque && tipoTaxa === "juros_remuneratorios") {
      violacaoTeto = true;
    } else if (excedeTetoCheque) {
      ressalvas.push(
        "O valor informado supera 8,00% a.m., mas como se trata de CET/estimativa confirme a taxa de juros remuneratórios pura (o limite da Res. CMN 4.765 aplica-se aos juros).",
      );
    }
  } else if (modalidade === "consignado_inss") {
    const tetoNum = Number(rc.inss_teto_juros_emprestimo_am);
    const tetoRefStr = roundHalfUp2Str(tetoNum);
    if (dataContratacao >= fParams.meta.effective_from) {
      tetoRegAmStr = tetoRefStr;
      if (taxaCAmRaw !== null && tipoTaxa === "juros_remuneratorios" && taxaCAmRaw > tetoNum) {
        violacaoTeto = true;
      } else if (taxaCAmRaw !== null && taxaCAmRaw <= tetoNum) {
        ressalvas.push(
          `No consignado INSS, taxas dentro do teto regulamentar (${tetoRegAmStr}% a.m.) dificilmente são consideradas abusivas pelo Judiciário.`,
        );
      }
    } else {
      ressalvas.push(
        `Contrato anterior à vigência da tabela CNPS/INSS carregada (${fParams.meta.effective_from}); não foi aplicado retroativamente o teto vigente (${tetoRefStr}% a.m.). Verifique o teto CNPS/INSS em vigor na data da contratação.`,
      );
    }
  } else if (modalidade === "cartao_rotativo" || modalidade === "cartao_parcelado") {
    ressalvas.push(
      "Para faturas de cartão de crédito a partir de 01/2024, verifique também o teto legal acumulado de 100% sobre o principal (Lei nº 14.690/2023) na ferramenta `avaliar_rotativo_consignado`.",
    );
  }

  let confianca = "sem_referencia_bcb";
  if (semTaxaExpressa) confianca = "sem_taxa_expressa_sumula_530";
  else if (bcbAmNum === null || bcbAmNum <= 0) confianca = "sem_referencia_bcb";
  else if (tipoTaxa === "juros_remuneratorios") confianca = "alta_juros_remuneratorios";
  else confianca = "preliminar_cet_ou_estimada";

  let razaoStr = null;
  let razaoNum = null;
  let excessoPpStr = null;
  if (taxaCAmRaw !== null && bcbAmNum !== null && bcbAmNum > 0) {
    razaoStr = roundHalfUp2Str(taxaCAmRaw / bcbAmNum);
    razaoNum = Number(razaoStr);
    excessoPpStr = roundHalfUp2Str(taxaCAmRaw - bcbAmNum);
  }

  const multRel = Number(jb.faixa_discrepancia_relevante_mult);
  const multSub = Number(jb.faixa_discrepancia_substancial_mult);
  let enquadramento = "indeterminado_sem_referencia";
  if (violacaoTeto) enquadramento = "teto_regulatorio_excedido";
  else if (razaoNum === null) enquadramento = "indeterminado_sem_referencia";
  else if (razaoNum <= 1.0) enquadramento = "dentro_ou_abaixo_media";
  else if (razaoNum < multRel) enquadramento = "acima_media_faixa_comum";
  else if (razaoNum < multSub) enquadramento = "discrepancia_relevante";
  else enquadramento = "discrepancia_substancial";

  const isPreliminar = confianca === "preliminar_cet_ou_estimada";
  let status = "pendente_analise_ou_prazo";
  if (enquadramento === "teto_regulatorio_excedido") {
    status = "direito_configurado";
    direitos.push(
      `Possível violação objetiva de teto regulatório (${tetoRegAmStr}% a.m.): direito a revisão e estorno do excesso diretamente no banco e via BCB RDR.`,
    );
  } else if (semTaxaExpressa && bcbAmNum !== null) {
    status = "elegivel_com_ressalvas";
    direitos.push(
      `Súmula 530 STJ: na ausência de taxa expressa pactuada, aplica-se a média BCB de ${roundHalfUp2Str(bcbAmNum)}% a.m. em ${mesRefBcb}.`,
    );
  } else if (enquadramento === "discrepancia_substancial" && !isPreliminar) {
    status = "elegivel_com_ressalvas";
    direitos.push(
      "Forte indício empírico de discrepância substancial frente à média BCB (≥ 2,0×). A abusividade jurídica ainda depende das circunstâncias concretas (Tema 27 STJ).",
    );
  } else if (enquadramento === "discrepancia_relevante") {
    status = "elegivel_com_ressalvas";
    direitos.push(
      "Discrepância relevante (entre 1,5× e 2,0× a média BCB). Priorize portabilidade e negociação administrativa; análise jurídica do caso concreto é indispensável.",
    );
  } else if (enquadramento === "acima_media_faixa_comum") {
    status = "elegivel_com_ressalvas";
    direitos.push(
      "Taxa acima da média BCB, mas dentro de variação usual de mercado (< 1,5×). Pelo Tema 27 STJ, raramente justifica ação judicial; prefira portabilidade.",
    );
  } else if (enquadramento === "dentro_ou_abaixo_media") {
    status = "fora_do_prazo_ou_limite";
    direitos.push("Taxa igual ou abaixo da média de mercado do BCB na competência informada.");
  } else {
    status = "pendente_analise_ou_prazo";
    if (isPreliminar) {
      direitos.push("Auditoria preliminar: obtenha a taxa de juros remuneratórios pura na CCB.");
    }
  }
  if (isPreliminar && enquadramento === "discrepancia_substancial") {
    status = "pendente_analise_ou_prazo";
    direitos.push(
      "Sinal preliminar elevado, mas bloqueado para conclusão forte porque o valor informado é CET ou estimativa pela parcela (inclui IOF/seguros/tarifas).",
    );
  }

  let parcelaTeoricaCents = null;
  let parcelaBcbCents = null;
  let econMensalCents = 0n;
  let diffPagasCents = 0n;
  let econVincendasCents = 0n;
  let econTotalCents = 0n;
  let divergenciaParcela = false;
  let diffRealVsTeoricaCents = null;

  if (meta.tipo_amortizacao === "price_prefixado") {
    if (valorFinanciadoNum > 0 && numeroParcelas >= 1) {
      if (taxaCAmRaw !== null) {
        parcelaTeoricaCents = roundHalfUpCentsNum(
          pricePaymentJs(valorFinanciadoNum, taxaCAmRaw, numeroParcelas, dias1a),
        );
      }
      if (bcbAmNum !== null) {
        parcelaBcbCents = roundHalfUpCentsNum(
          pricePaymentJs(valorFinanciadoNum, bcbAmNum, numeroParcelas, dias1a),
        );
      }
      if (parcelaTeoricaCents !== null && parcelaBcbCents !== null) {
        econMensalCents =
          parcelaTeoricaCents > parcelaBcbCents ? parcelaTeoricaCents - parcelaBcbCents : 0n;
        const restantes = numeroParcelas - parcelasPagas;
        diffPagasCents = econMensalCents * BigInt(parcelasPagas);
        econVincendasCents = econMensalCents * BigInt(restantes);
        econTotalCents = diffPagasCents + econVincendasCents;
        if (econTotalCents > 0n) {
          ressalvas.push(
            "Impacto estimado em valores NOMINAIS pela Tabela Price (mantendo capitalização composta). Não inclui correção monetária nem presume devolução em dobro (exige prova de má-fé — art. 42 par. único CDC).",
          );
        }
      }
      if (
        parcelaRealNum !== null &&
        parcelaTeoricaCents !== null &&
        parcelaTeoricaCents > 0n &&
        tipoTaxa !== "estimada_pela_parcela"
      ) {
        const realCents = roundHalfUpCentsNum(parcelaRealNum);
        const diff = realCents - parcelaTeoricaCents;
        diffRealVsTeoricaCents = diff;
        const absDiff = diff < 0n ? -diff : diff;
        const pctDiff = (Number(absDiff) / Number(parcelaTeoricaCents)) * 100;
        if (pctDiff > Number(jb.tolerancia_parcela_divergencia_pct)) {
          divergenciaParcela = true;
          ressalvas.push(
            `A parcela real (${formatBrlFromCents(realCents)}) diverge em ${formatBrlFromCents(diff)} da teórica (${formatBrlFromCents(parcelaTeoricaCents)}): verifique possível financiamento de IOF, tarifas ou seguro prestamista (venda casada vedada — Tema 972 STJ).`,
          );
        }
      }
    }
  } else {
    if (valorFinanciadoNum > 0 && taxaCAmRaw !== null && bcbAmNum !== null) {
      const excFrac = Math.max(0, taxaCAmRaw - bcbAmNum) / 100;
      econMensalCents = roundHalfUpCentsNum(valorFinanciadoNum * excFrac);
      econTotalCents = econMensalCents;
    }
    ressalvas.push(
      "Modalidade rotativa sem prazo fixo: a Tabela Price não é aplicável. O valor exibido reflete apenas a diferença mensal de carregamento sobre o saldo informado.",
    );
  }

  const valorCausaCents = econTotalCents > 0n ? econTotalCents : roundHalfUpCentsNum(valorFinanciadoNum);
  const jec = evaluateJecRouting(
    valorCausaCents > 0n ? fromCents(valorCausaCents) : null,
    salarioMinimoRaw,
    fParams.jec,
  );

  const passos = [];
  let ordem = 1;
  if (isPreliminar) {
    passos.push({
      ordem: ordem++,
      canal: "App do Banco / Cópia da CCB (CDC art. 52)",
      acao: "Solicitar a Cédula de Crédito Bancário (CCB) ou demonstrativo completo para obter a 'Taxa de Juros Efetiva (% a.m.)' separada do CET, IOF e seguros.",
      documentos_sugeridos: ["CCB / Contrato assinado", "Planilha de evolução do saldo"],
      url_oficial: URL_CMN_4881,
    });
  }
  if (violacaoTeto) {
    passos.push({
      ordem: ordem++,
      canal: "SAC / Ouvidoria do Banco",
      acao: "Exigir adequação imediata ao teto regulatório legal e restituição/estorno dos encargos cobrados acima do limite.",
      documentos_sugeridos: ["Extratos ou CCB", "Protocolo de atendimento"],
      url_oficial: modalidade === "cheque_especial" ? URL_CMN_4765 : URL_BCB_RDR,
    });
    passos.push({
      ordem: ordem++,
      canal: "Banco Central (RDR) — Prioritário",
      acao: "Protocolar reclamação regulatória no BCB caso o banco não corrija a cobrança acima do teto legal em prazo razoável.",
      documentos_sugeridos: ["Contrato/fatura", "Resposta da Ouvidoria"],
      url_oficial: URL_BCB_RDR,
    });
  } else if (enquadramento === "acima_media_faixa_comum" || enquadramento === "discrepancia_relevante") {
    passos.push({
      ordem: ordem++,
      canal: "Portabilidade de Crédito / Ouvidoria",
      acao: "Comparar propostas de portabilidade de dívida em outras instituições (Res. CMN nº 4.292/2013) e negociar redução da taxa diretamente na Ouvidoria.",
      documentos_sugeridos: ["Saldo devedor atualizado", "CET de proposta concorrente"],
      url_oficial: URL_CMN_4292,
    });
    passos.push({
      ordem: ordem++,
      canal: "Consumidor.gov.br (mediação)",
      acao: "Em divergências de taxa livre (Tema 27 STJ), o BCB não fixa preços: use o Consumidor.gov.br para tentar acordo ou revisão administrativa.",
      documentos_sugeridos: ["CCB", "Comparativo da média BCB na data do contrato"],
      url_oficial: URL_CONSUMIDOR_GOV,
    });
  } else if (enquadramento === "discrepancia_substancial") {
    passos.push({
      ordem: ordem++,
      canal: "Ouvidoria + Consumidor.gov.br",
      acao: "Registrar pedido formal de revisão contratual e cópia integral do contrato apontando a diferença em relação à série oficial BCB SGS na data da assinatura.",
      documentos_sugeridos: ["CCB completa", "Demonstrativo das parcelas pagas"],
      url_oficial: URL_CONSUMIDOR_GOV,
    });
    if (!isPreliminar) {
      passos.push({
        ordem: ordem++,
        canal: "Defensoria Pública / Procon / Perícia Contábil",
        acao: "Avaliar viabilidade de ação revisional com análise do caso concreto (garantias, risco, seguros e tarifas — Tema 27 e Tema 972 STJ).",
        documentos_sugeridos: ["CCB", "Comprovantes de pagamento", "Parecer técnico"],
        url_oficial: null,
      });
    }
  } else {
    passos.push({
      ordem: ordem++,
      canal: "Conferência de Contrato / Portabilidade",
      acao: "Manter acompanhamento do contrato e verificar apenas eventual cobrança de seguros ou tarifas não solicitadas.",
      documentos_sugeridos: ["CCB / demonstrativo de encargos"],
      url_oficial: URL_CMN_4292,
    });
  }

  const taxaCAmOut = roundHalfUp2Str(taxaCAmRaw);
  const taxaCAaOut = roundHalfUp2Str(taxaCAaRaw);
  const bcbAmOut = roundHalfUp2Str(bcbAmNum);
  const bcbAaOut = roundHalfUp2Str(bcbAaNum);

  let resumo = "";
  if (violacaoTeto) {
    resumo = `${meta.label}: taxa informada (${taxaCAmOut}% a.m.) excede o teto regulatório legal de ${tetoRegAmStr}% a.m.`;
  } else if (razaoStr !== null && mesRefBcb !== null) {
    const pref = isPreliminar ? "[PRELIMINAR — CET/Estimativa] " : "";
    resumo = `${pref}${meta.label} em ${mesRefBcb}: ${taxaCAmOut}% a.m. vs. média BCB ${bcbAmOut}% a.m. (${razaoStr}× a média) — classificação: ${enquadramento}.`;
  } else {
    resumo = `${meta.label} (${mesContratacao}): comparação sem referência completa do BCB SGS.`;
  }

  return {
    versao_parametros: fParams.meta.version,
    status,
    modalidade,
    modalidade_label: meta.label,
    tipo_amortizacao: meta.tipo_amortizacao,
    data_contratacao: dataContratacao,
    mes_referencia_bcb: mesRefBcb,
    usou_fallback_ultimo_mes_bcb: usouFallback,
    fonte_dados_bcb: fonteDados,
    sgs_codigo_am: meta.sgs_am,
    sgs_codigo_aa: meta.sgs_aa,
    tipo_taxa_informada: tipoTaxa,
    confianca_comparacao: confianca,
    taxa_contrato_am_pct: taxaCAmOut,
    taxa_contrato_aa_pct: taxaCAaOut,
    taxa_media_bcb_am_pct: bcbAmOut,
    taxa_media_bcb_aa_pct: bcbAaOut,
    razao_sobre_media_bcb: razaoStr,
    excesso_pontos_percentuais_am: excessoPpStr,
    enquadramento_tema_27: enquadramento,
    violacao_teto_regulatorio: violacaoTeto,
    teto_regulatorio_am_pct: tetoRegAmStr,
    capitalizacao_mensal_sumula_541: capMensalS541,
    parcela_teorica_contrato: parcelaTeoricaCents !== null ? fromCents(parcelaTeoricaCents) : null,
    parcela_referencia_bcb: parcelaBcbCents !== null ? fromCents(parcelaBcbCents) : null,
    economia_mensal_estimada: fromCents(econMensalCents),
    diferenca_nominal_pagas: fromCents(diffPagasCents),
    economia_estimada_vincendas: fromCents(econVincendasCents),
    economia_total_nominal_estimada: fromCents(econTotalCents),
    divergencia_parcela_detectada: divergenciaParcela,
    diferenca_parcela_real_vs_teorica:
      diffRealVsTeoricaCents !== null ? fromCents(diffRealVsTeoricaCents) : null,
    direitos_aplicaveis: direitos,
    prazos,
    citacoes,
    passos_acao: passos,
    juizado_especial: jec,
    ressalvas,
    resumo,
    aviso_legal: AVISO_LEGAL_FINANCEIRO,
  };
}

function normalizeInstitutionKey(nome) {
  return normalizeSearchText(String(nome || ""))
    .replace(/\s*\(CONGLOMERADO\)\s*$/i, "")
    .replace(/\s+/g, " ")
    .trim();
}

function matchConsumidorGovQuery(empresas, qNorm) {
  if (!qNorm) return [];
  const matches = [];
  for (const emp of empresas) {
    const nfNorm = normalizeSearchText(emp.nome_fantasia);
    const razaoNorm = normalizeSearchText(emp.razao_social);
    const aliasNorms = (emp.aliases || []).map(normalizeSearchText);
    let rank = null;
    if (nfNorm === qNorm || razaoNorm === qNorm || aliasNorms.includes(qNorm)) {
      rank = 1;
    } else if (
      nfNorm.startsWith(qNorm) ||
      razaoNorm.startsWith(qNorm) ||
      aliasNorms.some((a) => a.startsWith(qNorm))
    ) {
      rank = 2;
    } else if (
      nfNorm.includes(qNorm) ||
      razaoNorm.includes(qNorm) ||
      aliasNorms.some((a) => a.includes(qNorm))
    ) {
      rank = 3;
    }
    if (rank !== null) {
      matches.push({ rank, nfNorm, emp });
    }
  }
  matches.sort((a, b) => {
    if (a.rank !== b.rank) return a.rank - b.rank;
    const sa = a.emp.segmento === "bancos_financeiras_cartoes" ? 0 : 1;
    const sb = b.emp.segmento === "bancos_financeiras_cartoes" ? 0 : 1;
    if (sa !== sb) return sa - sb;
    if (a.nfNorm !== b.nfNorm) return a.nfNorm < b.nfNorm ? -1 : 1;
    return String(a.emp.id) < String(b.emp.id)
      ? -1
      : String(a.emp.id) > String(b.emp.id)
        ? 1
        : 0;
  });
  return matches;
}

function scaledTo2Str(val) {
  return val !== null && val !== undefined ? roundHalfUp2Str(val / 100) : null;
}

export function consultarInstituicaoBcbRdr(bcbCatalog, input) {
  assertZeroPii(input);
  const consulta = String(input.consulta ?? "").trim();
  if (/[\x00-\x1f\x7f]/.test(consulta)) {
    throw new Error("'consulta' não pode conter caracteres de controle ASCII.");
  }
  if (consulta.length < 2 || consulta.length > 120) {
    throw new Error("'consulta' deve ter entre 2 e 120 caracteres.");
  }
  const porte = input.porte || "todos";
  const limite = Math.max(1, Math.min(50, intDefault(input.limite, 10)));
  const citacoes = [
    {
      norma: "Banco Central do Brasil — Ranking de Instituições por Índice de Reclamações",
      dispositivo: "Base pública trimestral (licença ODbL)",
      url_oficial: URL_BCB_RANKING,
      resumo:
        "Consolida reclamações reguladas procedentes por milhão de clientes ativos (CCS/SCR) encerradas pelo BCB em cada trimestre.",
    },
    {
      norma: "BCB RDR — Registro de Demandas do Cidadão",
      dispositivo: "Canal regulatório oficial",
      url_oficial: URL_BCB_RDR,
      resumo: "Canal para reportar indício de descumprimento de normas supervisionadas pelo BCB.",
    },
    {
      norma: "Consumidor.gov.br (Senacon/MJSP)",
      dispositivo: "Plataforma pública de mediação (adesão voluntária)",
      url_oficial: URL_CONSUMIDOR_GOV,
      resumo:
        "Publica indicadores agregados de solução, satisfação, prazo e resposta (últimos 365 dias) para empresas participantes.",
    },
  ];

  if (!bcbCatalog || !bcbCatalog.rdr || !Array.isArray(bcbCatalog.rdr.instituicoes)) {
    return {
      consulta,
      porte_filtrado: porte,
      limite,
      fonte_dados: "catalogo_nao_baixado",
      trimestre_referencia: null,
      trimestres_historico: [],
      total_encontrado: 0,
      resultados: [],
      consumidor_gov_disponivel: false,
      consumidor_gov_periodo_dias: null,
      consumidor_gov_coleta_em: null,
      total_consumidor_gov_encontrado: 0,
      resultados_consumidor_gov: [],
      aviso_metodologico_consumidor_gov: AVISO_METODOLOGICO_CONSUMIDOR_GOV,
      resumo:
        "Catálogo offline BCB RDR não está disponível localmente. Recarregue ou execute `direitos-br data sync bcb`.",
      orientacao_canais: ORIENTACAO_CANAIS_BCB_RDR,
      aviso_nao_comercial: AVISO_NAO_COMERCIAL_BCB_RDR,
      citacoes,
      aviso_legal: AVISO_LEGAL_FINANCEIRO,
    };
  }

  const trimestres = Array.isArray(bcbCatalog.rdr.trimestres) ? bcbCatalog.rdr.trimestres : [];
  const trimestreRef = trimestres.length ? trimestres[trimestres.length - 1] : null;
  const qNorm = normalizeSearchText(consulta);
  const hasAlpha = /[A-Z]/.test(qNorm);
  const digits = consulta.replace(/\D+/g, "");
  const cnpjPrefix =
    !hasAlpha && (digits.length === 8 || digits.length === 14) ? digits.slice(0, 8) : null;
  const matches = [];

  if (qNorm) {
    for (const inst of bcbCatalog.rdr.instituicoes) {
      if (porte !== "todos" && inst.porte !== porte) continue;
      const nomeNorm = normalizeSearchText(inst.nome);
      const aliasNorms = (inst.aliases || []).map(normalizeSearchText);
      let rank = null;
      if (cnpjPrefix !== null && inst.cnpj8 === cnpjPrefix) rank = 0;
      else if (nomeNorm === qNorm || aliasNorms.includes(qNorm)) rank = 1;
      else if (nomeNorm.startsWith(qNorm) || aliasNorms.some((a) => a.startsWith(qNorm))) rank = 2;
      else if (nomeNorm.includes(qNorm) || aliasNorms.some((a) => a.includes(qNorm))) rank = 3;
      if (rank !== null) matches.push({ rank, inst });
    }
  }

  matches.sort((a, b) => {
    if (a.rank !== b.rank) return a.rank - b.rank;
    const pa = a.inst.porte === "top15" ? 0 : 1;
    const pb = b.inst.porte === "top15" ? 0 : 1;
    if (pa !== pb) return pa - pb;
    if (a.inst.clientes_ccs_scr !== b.inst.clientes_ccs_scr) {
      return b.inst.clientes_ccs_scr - a.inst.clientes_ccs_scr;
    }
    const na = String(a.inst.nome);
    const nb = String(b.inst.nome);
    return na < nb ? -1 : na > nb ? 1 : 0;
  });

  const total = matches.length;
  const rawLimite = input.limite !== undefined && input.limite !== null ? Number(input.limite) : limite;
  const effectiveSlice = Number.isFinite(rawLimite) && rawLimite <= 0 ? 0 : limite;
  const resultados = matches.slice(0, effectiveSlice).map(({ inst }) => ({
    cnpj8: inst.cnpj8 ?? null,
    nome: inst.nome,
    tipo: inst.tipo,
    porte: inst.porte,
    ultimo_trimestre: inst.ultimo_trimestre,
    clientes_ccs_scr: inst.clientes_ccs_scr,
    indice_reclamacoes: scaledTo2Str(inst.indice_x100),
    reg_procedentes: inst.reg_procedentes,
    reg_outras: inst.reg_outras,
    nao_reguladas: inst.nao_reguladas,
    total_reclamacoes: inst.total_reclamacoes,
    hist_indice_reclamacoes: (inst.hist_indice_x100 || []).map(scaledTo2Str),
  }));

  const cgBlock = bcbCatalog.consumidor_gov_opcional;
  const cgDisp = Boolean(cgBlock && Array.isArray(cgBlock.empresas));
  let cgMatches = [];
  if (cgDisp && qNorm) {
    cgMatches = matchConsumidorGovQuery(cgBlock.empresas, qNorm);
    if (!cgMatches.length && cnpjPrefix !== null && resultados.length > 0) {
      const fallbackNorm = normalizeInstitutionKey(resultados[0].nome);
      cgMatches = matchConsumidorGovQuery(cgBlock.empresas, fallbackNorm);
    }
  }
  const cgTotal = cgMatches.length;
  const resultadosCg = cgMatches.slice(0, effectiveSlice).map(({ emp }) => ({
    id_consumidor_gov: emp.id,
    nome_fantasia: emp.nome_fantasia,
    razao_social: emp.razao_social,
    segmento: emp.segmento,
    indice_solucao_pct: scaledTo2Str(emp.solucao_bps),
    indice_satisfacao: scaledTo2Str(emp.satisfacao_x100),
    prazo_medio_resposta_dias: scaledTo2Str(emp.prazo_dias_x100),
    reclamacoes_respondidas_pct: scaledTo2Str(emp.respondidas_bps),
  }));

  let resumo =
    total === 0
      ? `Nenhuma instituição encontrada no BCB RDR para '${consulta}' (porte=${porte}, referência=${trimestreRef || "N/D"}).`
      : `${total} instituição(ões) encontrada(s) no BCB RDR para '${consulta}' (exibindo ${resultados.length}, referência ${trimestreRef || "N/D"}).`;
  if (cgDisp) {
    resumo += ` Consumidor.gov.br: ${cgTotal} perfil(is) encontrado(s).`;
  }

  return {
    consulta,
    porte_filtrado: porte,
    limite,
    fonte_dados: "catalogo_local",
    trimestre_referencia: trimestreRef,
    trimestres_historico: trimestres,
    total_encontrado: total,
    resultados,
    consumidor_gov_disponivel: cgDisp,
    consumidor_gov_periodo_dias: cgDisp ? cgBlock.periodo_dias : null,
    consumidor_gov_coleta_em: cgDisp ? cgBlock.coleta_em : null,
    total_consumidor_gov_encontrado: cgTotal,
    resultados_consumidor_gov: resultadosCg,
    aviso_metodologico_consumidor_gov: AVISO_METODOLOGICO_CONSUMIDOR_GOV,
    resumo,
    orientacao_canais: ORIENTACAO_CANAIS_BCB_RDR,
    aviso_nao_comercial: AVISO_NAO_COMERCIAL_BCB_RDR,
    citacoes,
    aviso_legal: AVISO_LEGAL_FINANCEIRO,
  };
}
