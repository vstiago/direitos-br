/**
 * Motor deterministico, 100% offline e zero-PII para Contratos Imobiliarios
 * (Lei do Inquilinato 8.245/91 & Lei do Distrato 13.786/18) e Trabalho Complementar
 * (Empregado Domestico LC 150/15 Guia DAE & Adicionais / Estabilidades CLT).
 *
 * Toda aritmetica monetaria usa BigInt em centavos / escala decimal exata, sem floats.
 */

import {
  assertZeroPii,
  formatBrlFromCents,
  fromCents,
  loadParams,
  parseDecimalParts,
  toCents,
} from "./core.js";
import { computeInssProgressivo, computeIrrf2026 } from "./clt_renda.js";

export const AVISO_LEGAL_IMOBILIARIO =
  "Resultado informativo baseado exclusivamente na Lei do Inquilinato (Lei nº 8.245/1991), na " +
  "Lei do Distrato (Lei nº 13.786/2018; Lei nº 4.591/1964 e Lei nº 6.766/1979), no CDC e na " +
  "jurisprudência consolidada do STJ (Súmula 543 / Tema 938) aplicáveis aos dados anônimos " +
  "declarados. Não substitui leitura integral de cláusulas contratuais, cálculo de atualização " +
  "monetária específica nem parecer jurídico.";

export const AVISO_LEGAL_TRABALHO_COMPLEMENTAR =
  "Resultado informativo baseado exclusivamente na LC nº 150/2015 (Simples Doméstico / eSocial), " +
  "na Lei nº 14.438/2022, na CLT, na Lei nº 5.889/1973, na Lei nº 8.213/1991 e na " +
  "jurisprudência consolidada do TST aplicáveis aos dados anônimos declarados. Convenções ou " +
  "acordos coletivos (CCT/ACT) podem prever adicionais mais benéficos ou estabilidades próprias; " +
  "não substitui fechamento oficial no eSocial, análise contábil ou parecer jurídico.";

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

function mulScaledHalfUp(cents, rawDecimal) {
  const factor = parseDecimalParts(rawDecimal);
  const denom = 10n ** BigInt(factor.scale);
  return divHalfUpBigInt(cents * factor.intVal, denom);
}

function normalizeNonNegativeMoneyCents(raw, fallback) {
  const s =
    raw === undefined || raw === null || raw === "" ? fallback : String(raw).trim();
  const c = toCents(s);
  return c < 0n ? 0n : c;
}

function normalizeInt(raw, fallback, min = 0, max = 1000000) {
  if (raw === undefined || raw === null || raw === "") {
    return fallback;
  }
  const n = Number(raw);
  if (!Number.isInteger(n) || n < min || n > max) {
    throw new Error(`Valor inteiro inválido: '${raw}'.`);
  }
  return n;
}

// ---------------------------------------------------------------------------
// 1. Lei do Inquilinato (Lei nº 8.245/1991)
// ---------------------------------------------------------------------------

export function evaluateInquilinato(paramsBundle, input, referenceDate = null) {
  assertZeroPii(input);
  const { params, refDate } = loadParams(paramsBundle, referenceDate);
  const cfg = params.inquilinato;
  const smCents = toCents(params.salario_minimo.valor);

  const cenario = String(input.cenario || "rescisao_multa_proporcional").trim();
  const aluguelCents = normalizeNonNegativeMoneyCents(input.valor_aluguel, "2000.00");
  const prazoMeses = normalizeInt(input.prazo_contrato_meses, 30, 1, 240);
  const mesesCumpridos = normalizeInt(input.meses_cumpridos, 10, 0, 240);
  const multaAlugueisCents = normalizeNonNegativeMoneyCents(
    input.multa_contratual_alugueis,
    "3.00",
  );
  const contratoIndeterminado = Boolean(input.contrato_prazo_indeterminado);
  const transferenciaEmpregador = Boolean(input.transferencia_empregador_com_aviso_30d);
  const numGarantias = normalizeInt(input.numero_garantias_exigidas, 1, 0, 5);
  const caucaoMesesCents = normalizeNonNegativeMoneyCents(input.caucao_dinheiro_meses, "3.00");
  const tipoDespesa = String(
    input.tipo_despesa || "extraordinaria_obra_estrutura_fundo_reserva",
  ).trim();
  const valorDespesaCents = normalizeNonNegativeMoneyCents(
    input.valor_despesa_questionada,
    "0.00",
  );

  const multaIntegralCents = divHalfUpBigInt(aluguelCents * multaAlugueisCents, 100n);
  const mesesCumpridosEfetivos = Math.min(mesesCumpridos, prazoMeses);
  const mesesRestantes = contratoIndeterminado
    ? 0
    : Math.max(0, prazoMeses - mesesCumpridosEfetivos);

  const isentoMulta = contratoIndeterminado || transferenciaEmpregador || mesesRestantes === 0;
  const multaProporcionalCents = isentoMulta
    ? 0n
    : divHalfUpBigInt(multaIntegralCents * BigInt(mesesRestantes), BigInt(prazoMeses));

  const tetoCaucaoCents = aluguelCents * BigInt(cfg.caucao_dinheiro_max_meses);
  const caucaoCobradaCents = divHalfUpBigInt(aluguelCents * caucaoMesesCents, 100n);
  const excessoCaucaoCents =
    caucaoCobradaCents > tetoCaucaoCents ? caucaoCobradaCents - tetoCaucaoCents : 0n;
  const garantiaIrregular =
    numGarantias > Number(cfg.max_modalidades_garantia) || excessoCaucaoCents > 0n;

  const responsavelDespesa =
    tipoDespesa === "extraordinaria_obra_estrutura_fundo_reserva" ||
    tipoDespesa === "iptu_sem_previsao_contratual"
      ? "locador"
      : "locatario";

  const denunciaVaziaPermitida =
    (prazoMeses >= Number(cfg.prazo_minimo_denuncia_vazia_meses) &&
      (contratoIndeterminado || mesesCumpridos >= prazoMeses)) ||
    mesesCumpridos >= Number(cfg.prazo_retomada_contrato_curto_anos) * 12;

  const tetoJecSemAdvCents = smCents * BigInt(cfg.jec_sem_advogado_sm);
  const tetoJecComAdvCents = smCents * BigInt(cfg.jec_com_advogado_sm);

  let valorDisputaCents;
  if (cenario === "garantia_caucao") {
    valorDisputaCents = excessoCaucaoCents > 0n ? excessoCaucaoCents : caucaoCobradaCents;
  } else if (cenario === "despesas_condominio") {
    valorDisputaCents = valorDespesaCents;
  } else if (cenario === "prazo_retomada_despejo") {
    valorDisputaCents = aluguelCents * 12n;
  } else {
    valorDisputaCents =
      multaProporcionalCents > 0n ? multaProporcionalCents : multaIntegralCents;
  }

  const cabeJecSemAdv = valorDisputaCents <= tetoJecSemAdvCents;
  const cabeJecComAdv = valorDisputaCents <= tetoJecComAdvCents;

  let status;
  if (
    garantiaIrregular ||
    (cenario === "despesas_condominio" &&
      responsavelDespesa === "locador" &&
      valorDespesaCents > 0n)
  ) {
    status = "alerta_irregularidade";
  } else if (
    isentoMulta ||
    (cenario === "rescisao_multa_proporcional" && multaProporcionalCents < multaIntegralCents) ||
    (cenario === "prazo_retomada_despejo" && !denunciaVaziaPermitida) ||
    (cenario === "despesas_condominio" && responsavelDespesa === "locador")
  ) {
    status = "direito_configurado";
  } else {
    status = "informativo";
  }

  const alertas = [];
  if (transferenciaEmpregador) {
    alertas.push(
      "Art. 4º, parágrafo único, Lei 8.245/1991: isenção integral da multa por transferência " +
        "de local de trabalho mediante notificação escrita ao locador com >= 30 dias.",
    );
  } else if (contratoIndeterminado) {
    alertas.push(
      "Art. 6º da Lei 8.245/1991: contrato por prazo indeterminado permite entrega sem multa " +
        "mediante aviso prévio por escrito de 30 dias.",
    );
  } else if (multaProporcionalCents < multaIntegralCents) {
    alertas.push(
      `Art. 4º da Lei 8.245/1991: multa reduzida proporcionalmente de ` +
        `${formatBrlFromCents(multaIntegralCents)} para ${formatBrlFromCents(multaProporcionalCents)} ` +
        `(${mesesRestantes}/${prazoMeses} meses restantes).`,
    );
  }
  if (numGarantias > Number(cfg.max_modalidades_garantia)) {
    alertas.push(
      "Art. 37, parágrafo único, e art. 43, II, da Lei 8.245/1991: exigir mais de uma " +
        "garantia (ex.: fiador + caução) é nulo e configura contravenção penal.",
    );
  }
  if (excessoCaucaoCents > 0n) {
    alertas.push(
      `Art. 38, § 2º, da Lei 8.245/1991: caução em dinheiro excede o teto de 3 meses ` +
        `(${formatBrlFromCents(tetoCaucaoCents)}) em ${formatBrlFromCents(excessoCaucaoCents)}.`,
    );
  }
  if (responsavelDespesa === "locador") {
    alertas.push(
      "Art. 22, X / VIII, da Lei 8.245/1991: despesas extraordinárias, obras estruturais, " +
        "fundo de reserva e IPTU sem cláusula expressa incumbem ao locador.",
    );
  }
  if (cenario === "prazo_retomada_despejo" && !denunciaVaziaPermitida) {
    alertas.push(
      "Art. 47 da Lei 8.245/1991: contratos escritos com prazo inferior a 30 meses não " +
        "admitem denúncia vazia automática antes de 5 anos contínuos.",
    );
  }

  let resumo;
  if (cenario === "garantia_caucao") {
    resumo =
      `Teto legal da caução em dinheiro: ${formatBrlFromCents(tetoCaucaoCents)} (3 aluguéis); ` +
      `exigência informada de ${numGarantias} garantia(s) e ${formatBrlFromCents(caucaoCobradaCents)} ` +
      `(${garantiaIrregular ? "IRREGULAR" : "dentro do limite legal"}).`;
  } else if (cenario === "despesas_condominio") {
    resumo =
      `Responsabilidade legal pela despesa (${tipoDespesa}): ${responsavelDespesa.toUpperCase()}.` +
      (valorDespesaCents > 0n ? ` Valor questionado: ${formatBrlFromCents(valorDespesaCents)}.` : "");
  } else if (cenario === "prazo_retomada_despejo") {
    resumo =
      `Denúncia vazia (retomada imotivada) ` +
      `${denunciaVaziaPermitida ? "PERMITIDA" : "RESTRITA pelo art. 47 da Lei 8.245/91"} ` +
      `para contrato de ${prazoMeses} meses (${mesesCumpridos} cumpridos).`;
  } else {
    resumo =
      `Multa proporcional estimada: ${formatBrlFromCents(multaProporcionalCents)} ` +
      `(integral ${formatBrlFromCents(multaIntegralCents)}, ${mesesRestantes} de ` +
      `${prazoMeses} meses restantes).`;
  }

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    cenario,
    status,
    meses_restantes: mesesRestantes,
    multa_integral_contrato: fromCents(multaIntegralCents),
    multa_proporcional_devida: fromCents(multaProporcionalCents),
    isento_multa_lei_8245: isentoMulta,
    teto_caucao_dinheiro: fromCents(tetoCaucaoCents),
    caucao_cobrada: fromCents(caucaoCobradaCents),
    excesso_caucao_dinheiro: fromCents(excessoCaucaoCents),
    garantia_irregular: garantiaIrregular,
    responsavel_despesa: responsavelDespesa,
    denuncia_vazia_permitida: denunciaVaziaPermitida,
    cabe_jec_sem_advogado: cabeJecSemAdv,
    cabe_jec_com_advogado: cabeJecComAdv,
    teto_jec_sem_advogado: fromCents(tetoJecSemAdvCents),
    teto_jec_com_advogado: fromCents(tetoJecComAdvCents),
    resumo,
    alertas,
    aviso_legal: AVISO_LEGAL_IMOBILIARIO,
  };
}

// ---------------------------------------------------------------------------
// 2. Distrato de Imóvel na Planta / Loteamento (Lei nº 13.786/2018)
// ---------------------------------------------------------------------------

export function evaluateDistratoImovel(paramsBundle, input, referenceDate = null) {
  assertZeroPii(input);
  const { params, refDate } = loadParams(paramsBundle, referenceDate);
  const cfg = params.distrato_imovel;

  const tipoEmpreendimento = String(
    input.tipo_empreendimento || "incorporacao_sem_afetacao",
  ).trim();
  const motivo = String(input.motivo_rescisao || "desistencia_comprador").trim();
  const totalContratoCents = normalizeNonNegativeMoneyCents(
    input.valor_total_contrato,
    "400000.00",
  );
  const pagoCents = normalizeNonNegativeMoneyCents(input.valor_efetivamente_pago, "100000.00");
  const corretagemCents = normalizeNonNegativeMoneyCents(
    input.comissao_corretagem_destacada,
    "0.00",
  );
  const pctMultaContratualCents = normalizeNonNegativeMoneyCents(
    input.percentual_multa_contratual,
    "25.00",
  );
  const diasAtraso = normalizeInt(input.dias_atraso_obra, 0, 0, 3650);
  const opcaoAtraso = String(input.opcao_comprador_atraso || "desfazer_contrato").trim();
  const houveFruicao = Boolean(input.houve_entrega_chaves_fruicao);
  const mesesFruicao = normalizeInt(input.meses_fruicao, 0, 0, 120);
  const unidadeRevendida = Boolean(input.unidade_revendida);

  const alertas = [];
  let status = "direito_configurado";
  let tetoPctStr = "0.00";
  let multaExcedeTeto = false;
  let multaRetidaCents = 0n;
  let corretagemDescCents = 0n;
  let fruicaoCents = 0n;
  let totalRetidoCents = 0n;
  let valorRestituirCents = 0n;
  let diasAlemTol = 0;
  let indenizacaoAtrasoCents = 0n;
  let prazoDias = null;
  let prazoDesc = "";

  if (motivo === "arrependimento_estande_7d") {
    status = "direito_configurado";
    valorRestituirCents = pagoCents;
    prazoDias = Number(cfg.arrependimento_estande_dias);
    prazoDesc =
      "Devolução integral imediata de todos os valores antecipados e corretagem " +
      "(art. 67-A, § 10, Lei nº 4.591/1964)";
    alertas.push(
      "Direito de arrependimento em estande de vendas em até 7 dias: devolução de 100% " +
        "das quantias pagas, inclusive sinal e comissão de corretagem.",
    );
  } else if (motivo === "atraso_obra_construtora") {
    const tolDias = Number(cfg.tolerancia_atraso_obra_dias);
    diasAlemTol = Math.max(0, diasAtraso - tolDias);
    if (diasAlemTol === 0) {
      status = "tolerancia_em_curso";
      prazoDesc =
        `Dentro do prazo legal de tolerância de ${tolDias} dias corridos ` +
        "(art. 43-A da Lei nº 4.591/1964), se previsto com destaque no contrato.";
      alertas.push(
        "Atraso informado ainda está dentro dos 180 dias de tolerância; verifique se a " +
          "cláusula está destacada no contrato.",
      );
    } else {
      status = "direito_configurado";
      const indenizPctCents = toCents(cfg.indenizacao_atraso_mensal_pct);
      indenizacaoAtrasoCents = divHalfUpBigInt(
        pagoCents * indenizPctCents * BigInt(diasAlemTol),
        300000n,
      );
      if (opcaoAtraso === "desfazer_contrato") {
        valorRestituirCents = pagoCents;
        prazoDias = Number(cfg.prazo_devolucao_culpa_incorporadora_dias);
        prazoDesc =
          `Restituição de 100% do pago + multa contratual em até ${prazoDias} dias corridos ` +
          "da resolução (art. 43-A, § 1º / Súmula 543 STJ)";
        alertas.push(
          `Atraso de ${diasAlemTol} dia(s) além dos 180 dias autoriza resolução por culpa da ` +
            "incorporadora com devolução integral do valor pago + corretagem.",
        );
      } else {
        valorRestituirCents = 0n;
        prazoDesc =
          "Manutenção do contrato com indenização de 1% ao mês sobre o valor pago " +
          "devida na entrega das chaves (art. 43-A, § 2º, Lei nº 4.591/1964)";
        alertas.push(
          `Indenização estimada pelo atraso (${diasAlemTol} dia(s) após tolerância): ` +
            `${formatBrlFromCents(indenizacaoAtrasoCents)} (1% a.m. pro rata die).`,
        );
      }
    }
  } else {
    if (tipoEmpreendimento === "loteamento") {
      tetoPctStr = String(cfg.loteamento_retencao_max_contrato_pct);
      const tetoCents = toCents(tetoPctStr);
      const pctEfetivoCents =
        pctMultaContratualCents < tetoCents ? pctMultaContratualCents : tetoCents;
      multaExcedeTeto = pctMultaContratualCents > tetoCents;
      corretagemDescCents = corretagemCents < pagoCents ? corretagemCents : pagoCents;
      const multaBrutaCents = divHalfUpBigInt(totalContratoCents * pctEfetivoCents, 10000n);
      const restantePosCorrCents =
        pagoCents > corretagemDescCents ? pagoCents - corretagemDescCents : 0n;
      multaRetidaCents =
        multaBrutaCents < restantePosCorrCents ? multaBrutaCents : restantePosCorrCents;
      if (houveFruicao && mesesFruicao > 0) {
        const fruicaoPctCents = toCents(cfg.loteamento_fruicao_mensal_pct);
        fruicaoCents = divHalfUpBigInt(
          totalContratoCents * fruicaoPctCents * BigInt(mesesFruicao),
          10000n,
        );
      }
      prazoDias = Number(cfg.loteamento_inicio_devolucao_dias);
      prazoDesc =
        `Devolução em até ${cfg.loteamento_max_parcelas_devolucao} parcelas mensais, ` +
        `iniciando após ${prazoDias} dias (art. 32-A, § 1º, Lei nº 6.766/1979)`;
      alertas.push(
        "Loteamento (art. 32-A, Lei 6.766/1979): multa e despesas limitadas a 10% do valor " +
          "atualizado do contrato; fruição de até 0,75%/mês se houve posse.",
      );
    } else {
      tetoPctStr = String(
        tipoEmpreendimento === "incorporacao_com_afetacao"
          ? cfg.retencao_max_com_afetacao_pct
          : cfg.retencao_max_sem_afetacao_pct,
      );
      const tetoCents = toCents(tetoPctStr);
      const pctEfetivoCents =
        pctMultaContratualCents < tetoCents ? pctMultaContratualCents : tetoCents;
      multaExcedeTeto = pctMultaContratualCents > tetoCents;
      corretagemDescCents = corretagemCents < pagoCents ? corretagemCents : pagoCents;
      const multaBrutaCents = divHalfUpBigInt(pagoCents * pctEfetivoCents, 10000n);
      const restantePosCorrCents =
        pagoCents > corretagemDescCents ? pagoCents - corretagemDescCents : 0n;
      multaRetidaCents =
        multaBrutaCents < restantePosCorrCents ? multaBrutaCents : restantePosCorrCents;
      if (houveFruicao && mesesFruicao > 0) {
        const fruicaoPctCents = toCents(cfg.fruicao_incorporacao_mensal_pct);
        fruicaoCents = divHalfUpBigInt(
          totalContratoCents * fruicaoPctCents * BigInt(mesesFruicao),
          10000n,
        );
      }
      if (unidadeRevendida) {
        prazoDias = Number(cfg.prazo_devolucao_revenda_dias);
        prazoDesc = `Em até ${prazoDias} dias da revenda da unidade (art. 67-A, § 7º)`;
      } else if (tipoEmpreendimento === "incorporacao_com_afetacao") {
        prazoDias = Number(cfg.prazo_devolucao_com_afetacao_pos_habitese_dias);
        prazoDesc = `Em até ${prazoDias} dias após emissão do habite-se (art. 67-A, § 5º)`;
      } else {
        prazoDias = Number(cfg.prazo_devolucao_sem_afetacao_dias);
        prazoDesc = `Parcela única após ${prazoDias} dias do distrato (art. 67-A, § 6º)`;
      }
    }

    if (multaExcedeTeto) {
      alertas.push(
        `Cláusula contratual (${fromCents(pctMultaContratualCents)}%) supera o teto legal ` +
          `de ${tetoPctStr}% (nula quanto ao excesso conforme Lei 13.786/2018 e CDC art. 53).`,
      );
    }
    if (corretagemDescCents > 0n) {
      alertas.push(
        "Tema 938 STJ / art. 67-A: a comissão de corretagem somente pode ser descontada " +
          "se destacada expressamente em contrato antes da assinatura.",
      );
    }
    status = multaExcedeTeto ? "alerta_abusividade" : "direito_configurado";
    totalRetidoCents = corretagemDescCents + multaRetidaCents + fruicaoCents;
    valorRestituirCents = pagoCents > totalRetidoCents ? pagoCents - totalRetidoCents : 0n;
  }

  let resumo;
  if (motivo === "atraso_obra_construtora") {
    if (diasAlemTol === 0) {
      resumo =
        `Atraso de ${diasAtraso} dia(s) está dentro da tolerância legal de 180 dias; ` +
        "sem rescisão por culpa nem indenização até superar esse marco.";
    } else if (opcaoAtraso === "desfazer_contrato") {
      resumo =
        `Atraso de ${diasAlemTol} dia(s) além dos 180 dias: restituição integral estimada em ` +
        `${formatBrlFromCents(valorRestituirCents)} (+ multa contratual) em até 60 dias.`;
    } else {
      resumo =
        `Contrato mantido: indenização estimada de ${formatBrlFromCents(indenizacaoAtrasoCents)} ` +
        `(1% a.m. sobre o valor pago pelos ${diasAlemTol} dia(s) excedentes).`;
    }
  } else {
    resumo =
      `Valor estimado a restituir: ${formatBrlFromCents(valorRestituirCents)} ` +
      `(retenção total ${formatBrlFromCents(totalRetidoCents)}; teto legal multa ${tetoPctStr}%). ${prazoDesc}.`;
  }

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    tipo_empreendimento: tipoEmpreendimento,
    motivo_rescisao: motivo,
    status,
    teto_retencao_legal_pct: tetoPctStr,
    multa_contratual_excede_teto: multaExcedeTeto,
    multa_retida_teto_legal: fromCents(multaRetidaCents),
    corretagem_descontada: fromCents(corretagemDescCents),
    taxa_fruicao_estimada: fromCents(fruicaoCents),
    total_retido_estimado: fromCents(totalRetidoCents),
    valor_a_restituir_estimado: fromCents(valorRestituirCents),
    dias_atraso_alem_tolerancia: diasAlemTol,
    indenizacao_atraso_estimada: fromCents(indenizacaoAtrasoCents),
    prazo_devolucao_dias: prazoDias,
    prazo_devolucao_descricao: prazoDesc,
    resumo,
    alertas,
    aviso_legal: AVISO_LEGAL_IMOBILIARIO,
  };
}

// ---------------------------------------------------------------------------
// 3. Empregado Doméstico & Guia DAE eSocial (LC nº 150/2015)
// ---------------------------------------------------------------------------

export function evaluateEmpregadoDomestico(paramsBundle, input, referenceDate = null) {
  assertZeroPii(input);
  const { params, refDate } = loadParams(paramsBundle, referenceDate);
  const cfg = params.empregado_domestico;
  const benCfg = params.inss_beneficios;
  const smCents = toCents(params.salario_minimo.valor);

  const brutoCents = normalizeNonNegativeMoneyCents(input.salario_bruto, "1621.00");
  const diasSemana = normalizeInt(input.dias_trabalhados_semana, 5, 1, 6);
  const depsIrrf = normalizeInt(input.dependentes_irrf, 0, 0, 20);
  const depsSf = normalizeInt(input.dependentes_salario_familia, 0, 0, 20);
  const pensaoCents = normalizeNonNegativeMoneyCents(input.pensao_alimenticia, "0.00");
  const outrasDedCents = normalizeNonNegativeMoneyCents(input.outras_deducoes_irrf, "0.00");
  const recebeVt = Boolean(input.recebe_vale_transporte);
  const valorVtCents = normalizeNonNegativeMoneyCents(input.valor_vale_transporte_mensal, "0.00");
  const incluirProvisao =
    input.incluir_provisao_mensal_ferias_13 !== undefined
      ? Boolean(input.incluir_provisao_mensal_ferias_13)
      : true;

  const caracterizaVinculo = diasSemana >= Number(cfg.dias_semana_vinculo_min);
  const { inssCents } = computeInssProgressivo(brutoCents, params.inss_contribuicao);
  const irrfInfo = computeIrrf2026(
    brutoCents,
    inssCents,
    depsIrrf,
    pensaoCents,
    outrasDedCents,
    params.irrf,
  );
  const irrfCents = irrfInfo.irrfDevidoCents;

  const sfLimiteCents = toCents(benCfg.salario_familia_limite_renda);
  const sfCotaCents = toCents(benCfg.salario_familia_cota);
  const sfElegivel = depsSf > 0 && brutoCents > 0n && brutoCents <= sfLimiteCents;
  const sfValorCents = sfElegivel ? sfCotaCents * BigInt(depsSf) : 0n;

  let descontoVtCents = 0n;
  let custoVtEmpCents = 0n;
  if (recebeVt && valorVtCents > 0n) {
    const tetoDescVtCents = mulScaledHalfUp(brutoCents, cfg.vale_transporte_desconto_max_pct);
    descontoVtCents = tetoDescVtCents < valorVtCents ? tetoDescVtCents : valorVtCents;
    custoVtEmpCents = valorVtCents > descontoVtCents ? valorVtCents - descontoVtCents : 0n;
  }

  const totalDescontosLiq = inssCents + irrfCents + descontoVtCents + pensaoCents;
  const brutoMaisSf = brutoCents + sfValorCents;
  const salarioLiquidoCents = brutoMaisSf > totalDescontosLiq ? brutoMaisSf - totalDescontosLiq : 0n;

  const inssPatronalCents = mulScaledHalfUp(brutoCents, cfg.inss_patronal_aliquota);
  const gilratCents = mulScaledHalfUp(brutoCents, cfg.gilrat_aliquota);
  const fgtsMensalCents = mulScaledHalfUp(brutoCents, cfg.fgts_mensal_aliquota);
  const fgtsReservaCents = mulScaledHalfUp(brutoCents, cfg.fgts_reserva_indenizatoria_aliquota);
  const totalEncargosCents = inssPatronalCents + gilratCents + fgtsMensalCents + fgtsReservaCents;

  const daeBrutoCents = totalEncargosCents + inssCents + irrfCents;
  const totalDaeCents = daeBrutoCents > sfValorCents ? daeBrutoCents - sfValorCents : 0n;
  const custoDesembolsoCents = brutoCents + totalEncargosCents + custoVtEmpCents;

  let provisaoCents = 0n;
  if (incluirProvisao) {
    const dec13Prov = divHalfUpBigInt(brutoCents, 12n);
    const feriasTercoProv = divHalfUpBigInt(brutoCents, 9n);
    const encProv = divHalfUpBigInt((dec13Prov + feriasTercoProv) * 20n, 100n);
    provisaoCents = dec13Prov + feriasTercoProv + encProv;
  }
  const custoRealCents = custoDesembolsoCents + provisaoCents;

  let status;
  if (brutoCents < smCents) {
    status = "abaixo_salario_minimo";
  } else if (!caracterizaVinculo) {
    status = "alerta_diarista";
  } else {
    status = "enquadramento_domestico";
  }

  const alertas = [];
  if (!caracterizaVinculo) {
    alertas.push(
      `Art. 1º da LC 150/2015: trabalho até 2 dias/semana (${diasSemana} dia(s)) em regra ` +
        "caracteriza diarista autônoma, sem vínculo nem DAE obrigatório.",
    );
  }
  if (brutoCents < smCents) {
    alertas.push(
      `Salário bruto informado (${formatBrlFromCents(brutoCents)}) é inferior ao salário mínimo ` +
        `federal vigente (${formatBrlFromCents(smCents)}).`,
    );
  }
  if (sfElegivel) {
    alertas.push(
      `Salário-Família (${formatBrlFromCents(sfValorCents)}) pago no contracheque e abatido da guia DAE.`,
    );
  }
  alertas.push(
    "Vencimentos legais: salário até o dia 7 (LC 150 art. 35) e guia DAE até o dia 20 do mês seguinte.",
  );

  const resumo =
    `Guia DAE estimada: ${formatBrlFromCents(totalDaeCents)} ` +
    `(encargos patronais 20% = ${formatBrlFromCents(totalEncargosCents)} + ` +
    `INSS ${formatBrlFromCents(inssCents)} + IRRF ${formatBrlFromCents(irrfCents)}` +
    `${sfElegivel ? ` - Salário-Família ${formatBrlFromCents(sfValorCents)}` : ""}); ` +
    `líquido do empregado: ${formatBrlFromCents(salarioLiquidoCents)}.`;

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    status,
    caracteriza_vinculo_domestico: caracterizaVinculo,
    salario_bruto: fromCents(brutoCents),
    inss_empregado: fromCents(inssCents),
    irrf_empregado: fromCents(irrfCents),
    metodo_deducao_irrf: irrfInfo.metodoDeducao,
    salario_familia_elegivel: sfElegivel,
    salario_familia_valor: fromCents(sfValorCents),
    desconto_vale_transporte: fromCents(descontoVtCents),
    custo_vale_transporte_empregador: fromCents(custoVtEmpCents),
    salario_liquido_empregado: fromCents(salarioLiquidoCents),
    inss_patronal: fromCents(inssPatronalCents),
    gilrat: fromCents(gilratCents),
    fgts_mensal: fromCents(fgtsMensalCents),
    fgts_reserva_indenizatoria: fromCents(fgtsReservaCents),
    total_encargos_patronais: fromCents(totalEncargosCents),
    total_guia_dae: fromCents(totalDaeCents),
    custo_mensal_desembolso_empregador: fromCents(custoDesembolsoCents),
    provisao_mensal_ferias_13_encargos: fromCents(provisaoCents),
    custo_mensal_real_com_provisoes: fromCents(custoRealCents),
    resumo,
    alertas,
    aviso_legal: AVISO_LEGAL_TRABALHO_COMPLEMENTAR,
  };
}

// ---------------------------------------------------------------------------
// 4. Adicionais, DSR e Estabilidades CLT
// ---------------------------------------------------------------------------

export function evaluateAdicionaisClt(paramsBundle, input, referenceDate = null) {
  assertZeroPii(input);
  const { params, refDate } = loadParams(paramsBundle, referenceDate);
  const cfg = params.adicionais_clt;
  const smCents = toCents(params.salario_minimo.valor);

  const salBaseCents = normalizeNonNegativeMoneyCents(input.salario_base, "2500.00");
  const divisor = normalizeInt(input.divisor_mensal, 220, 100, 240);
  const h50Cents = normalizeNonNegativeMoneyCents(input.horas_extras_50, "0.00");
  const h100Cents = normalizeNonNegativeMoneyCents(input.horas_extras_100, "0.00");
  const hNotRelCents = normalizeNonNegativeMoneyCents(input.horas_noturnas_relogio, "0.00");
  const regimeNoturno = String(input.regime_noturno || "urbano_22h_5h").trim();
  const grauInsal = String(input.grau_insalubridade || "nenhum").trim();
  const expostoPeric = Boolean(input.exposto_periculosidade);
  const diasUteis = normalizeInt(input.dias_uteis_mes, 25, 1, 31);
  const domFer = normalizeInt(input.domingos_feriados_mes, 5, 0, 15);
  const estabilidade = String(input.situacao_estabilidade || "nenhuma").trim();
  const mesesEstab = normalizeInt(input.meses_restantes_estabilidade, 0, 0, 60);

  const vhNormalCents = divHalfUpBigInt(salBaseCents, BigInt(divisor));

  const insalPctMap = {
    nenhum: "0.00",
    minimo_10: cfg.insalubridade_minimo_pct,
    medio_20: cfg.insalubridade_medio_pct,
    maximo_40: cfg.insalubridade_maximo_pct,
  };
  const insalPctStr = insalPctMap[grauInsal] || "0.00";
  const insalPctCents = toCents(insalPctStr);
  const insalCandCents =
    insalPctCents > 0n ? divHalfUpBigInt(smCents * insalPctCents, 10000n) : 0n;
  const pericPctCents = toCents(cfg.periculosidade_pct);
  const pericCandCents = expostoPeric
    ? divHalfUpBigInt(salBaseCents * pericPctCents, 10000n)
    : 0n;

  const naoCumulacao = insalCandCents > 0n && pericCandCents > 0n;
  let riscoAplicado;
  let riscoValorCents;
  if (insalCandCents === 0n && pericCandCents === 0n) {
    riscoAplicado = "nenhum";
    riscoValorCents = 0n;
  } else if (pericCandCents >= insalCandCents) {
    riscoAplicado = "periculosidade";
    riscoValorCents = pericCandCents;
  } else {
    riscoAplicado = "insalubridade";
    riscoValorCents = insalCandCents;
  }

  const baseHeVhCents = divHalfUpBigInt(salBaseCents + riscoValorCents, BigInt(divisor));
  const valorHe50Cents = divHalfUpBigInt(baseHeVhCents * 150n * h50Cents, 10000n);
  const valorHe100Cents = divHalfUpBigInt(baseHeVhCents * 200n * h100Cents, 10000n);

  let horasNotCompCents;
  let adicNotPctStr;
  if (regimeNoturno === "urbano_22h_5h") {
    horasNotCompCents = divHalfUpBigInt(hNotRelCents * 8n, 7n);
    adicNotPctStr = String(cfg.adicional_noturno_urbano_pct);
  } else {
    horasNotCompCents = hNotRelCents;
    adicNotPctStr = String(cfg.adicional_noturno_rural_pct);
  }
  const adicNotPctCents = toCents(adicNotPctStr);
  const valorNotCents = divHalfUpBigInt(
    baseHeVhCents * adicNotPctCents * horasNotCompCents,
    1000000n,
  );

  const somaVarCents = valorHe50Cents + valorHe100Cents + valorNotCents;
  const dsrCents =
    domFer > 0 && somaVarCents > 0n
      ? divHalfUpBigInt(somaVarCents * BigInt(domFer), BigInt(diasUteis))
      : 0n;

  const totalAdicionaisCents = riscoValorCents + somaVarCents + dsrCents;
  const remunBrutaCents = salBaseCents + totalAdicionaisCents;
  const fgtsSobreAdicionaisCents = divHalfUpBigInt(totalAdicionaisCents * 8n, 100n);

  const estabilidadesLegais = new Set([
    "gestante",
    "acidente_trabalho_b91",
    "cipa_eleito",
    "dirigente_sindical",
  ]);
  const possuiEstabilidadeLegal = estabilidadesLegais.has(estabilidade);
  const indenizacaoEstabCents =
    estabilidade !== "nenhuma" && mesesEstab > 0
      ? remunBrutaCents * BigInt(mesesEstab)
      : 0n;

  let status;
  if (possuiEstabilidadeLegal) {
    status = "estabilidade_legal";
  } else if (estabilidade === "pre_aposentadoria_cct") {
    status = "verificar_cct";
  } else {
    status = "calculado";
  }

  const alertas = [];
  if (naoCumulacao) {
    alertas.push(
      "Art. 193, § 2º, da CLT / Tema 17 IRR TST: é vedada a cumulação de insalubridade " +
        `e periculosidade; selecionado o mais vantajoso (${riscoAplicado}: ` +
        `${formatBrlFromCents(riscoValorCents)}).`,
    );
  }
  if (regimeNoturno === "urbano_22h_5h" && hNotRelCents > 0n) {
    alertas.push(
      `Art. 73, § 1º, CLT: hora noturna reduzida (52m30s) converte ${fromCents(hNotRelCents)}h ` +
        `em ${fromCents(horasNotCompCents)}h computadas (+20%).`,
    );
  }
  if (dsrCents > 0n) {
    alertas.push(
      `Súmula 172 TST: reflexo no DSR estimado em ${formatBrlFromCents(dsrCents)}.`,
    );
  }

  const heTotalCents = valorHe50Cents + valorHe100Cents;
  const resumo =
    `Adicionais mensais estimados: ${formatBrlFromCents(totalAdicionaisCents)} ` +
    `(risco ${formatBrlFromCents(riscoValorCents)} + HE ${formatBrlFromCents(heTotalCents)} + ` +
    `noturno ${formatBrlFromCents(valorNotCents)} + DSR ${formatBrlFromCents(dsrCents)}); ` +
    `remuneração bruta estimada: ${formatBrlFromCents(remunBrutaCents)}.`;

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    status,
    valor_hora_normal: fromCents(vhNormalCents),
    base_hora_extra_valor_hora: fromCents(baseHeVhCents),
    adicional_insalubridade_candidato: fromCents(insalCandCents),
    adicional_periculosidade_candidato: fromCents(pericCandCents),
    adicional_risco_aplicado: riscoAplicado,
    adicional_risco_valor: fromCents(riscoValorCents),
    regra_nao_cumulacao_aplicada: naoCumulacao,
    valor_horas_extras_50: fromCents(valorHe50Cents),
    valor_horas_extras_100: fromCents(valorHe100Cents),
    horas_noturnas_computadas: fromCents(horasNotCompCents),
    adicional_noturno_percentual: adicNotPctStr,
    valor_adicional_noturno: fromCents(valorNotCents),
    dsr_sobre_variaveis: fromCents(dsrCents),
    total_adicionais_mensal: fromCents(totalAdicionaisCents),
    remuneracao_bruta_estimada: fromCents(remunBrutaCents),
    fgts_sobre_adicionais: fromCents(fgtsSobreAdicionaisCents),
    possui_estabilidade_legal: possuiEstabilidadeLegal,
    indenizacao_estabilidade_estimada: fromCents(indenizacaoEstabCents),
    resumo,
    alertas,
    aviso_legal: AVISO_LEGAL_TRABALHO_COMPLEMENTAR,
  };
}
