// Motor de domínio modular (Seguro-Desemprego, Abono Salarial, INSS Aposentadoria/Benefícios & FGTS Saque-Aniversário).

import {
  assertZeroPii,
  divHalfUpBigInt,
  formatBrlFromCents,
  formatBrlStr,
  fromCents,
  loadParams,
  mulDecimalHalfUp,
  parseDecimalParts,
  parseNonNegativeCents,
  parsePositiveCentsRequired,
  toCents,
  toIntInRange,
  toScaled,
} from "./core.js";

function cltInstallments(meses, numeroSolicitacao) {
  if (numeroSolicitacao === 1) {
    if (meses < 12) {
      return {
        parcelas: 0,
        err: "1ª solicitação exige pelo menos 12 meses trabalhados nos últimos 18 meses.",
      };
    }
    return { parcelas: meses < 24 ? 4 : 5, err: null };
  }
  if (numeroSolicitacao === 2) {
    if (meses < 9) {
      return {
        parcelas: 0,
        err: "2ª solicitação exige pelo menos 9 meses trabalhados nos últimos 12 meses.",
      };
    }
    if (meses < 12) {
      return { parcelas: 3, err: null };
    }
    return { parcelas: meses < 24 ? 4 : 5, err: null };
  }
  if (meses < 6) {
    return { parcelas: 0, err: "3ª solicitação ou mais exige pelo menos 6 meses trabalhados." };
  }
  if (meses < 12) {
    return { parcelas: 3, err: null };
  }
  return { parcelas: meses < 24 ? 4 : 5, err: null };
}

export function evaluateSeguroDesemprego(bundle, rawInput, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params } = loadParams(bundle, referenceDateIso);
  const sd = params.seguro_desemprego;

  const modalidade = rawInput.modalidade ?? "clt_formal";
  const dispensa = rawInput.dispensa_sem_justa_causa === undefined ? true : Boolean(rawInput.dispensa_sem_justa_causa);
  const mediaCents = toCents(rawInput.media_ultimos_3_salarios ?? "0.00");
  const meses = Number(rawInput.meses_trabalhados_janela ?? 0);
  const numeroSol = Number(rawInput.numero_solicitacao ?? 1);
  const outraRenda = Boolean(rawInput.possui_outra_renda_propria_suficiente ?? false);
  const benInss = Boolean(rawInput.recebe_beneficio_continuado_inss ?? false);

  const motivos = [];
  if (!dispensa) {
    motivos.push("Dispensa deve ser sem justa causa, rescisão indireta ou resgate.");
  }
  if (outraRenda) {
    motivos.push(
      "Possui outra renda própria suficiente à manutenção (Lei 7.998/1990, art. 3º, V).",
    );
  }
  if (benInss) {
    motivos.push(
      "Recebe benefício continuado da Previdência Social (exceto pensão/auxílio-acidente).",
    );
  }

  let parcelas = 0;
  if (modalidade === "clt_formal") {
    const res = cltInstallments(meses, numeroSol);
    parcelas = res.parcelas;
    if (res.err) motivos.push(res.err);
  } else if (modalidade === "domestico") {
    if (meses < sd.meses_min_domestico) {
      motivos.push(
        `Empregado(a) doméstico(a) exige no mínimo ${sd.meses_min_domestico} meses ` +
          "nos últimos 24 meses (LC nº 150/2015).",
      );
    } else {
      parcelas = sd.parcelas_domestico;
    }
  } else {
    parcelas = sd.parcelas_resgatado;
  }

  if (motivos.length > 0 || parcelas === 0) {
    return {
      versao_parametros: params.meta.version,
      provisional: Boolean(params.meta.provisional),
      status: "ineligible",
      elegivel: false,
      modalidade,
      valor_parcela: "0.00",
      quantidade_parcelas: 0,
      valor_total_estimado: "0.00",
      faixa_aplicada: "inelegivel",
      motivos_inelegibilidade: motivos,
      base_legal: sd.legal_basis,
      resumo: `Inelegível ao Seguro-Desemprego: ${motivos.join(" ")}`,
      proximos_passos: [],
    };
  }

  const piso = toCents(sd.piso);
  const teto = toCents(sd.teto);
  const faixa1Lim = toCents(sd.faixa_1_limite);
  const faixa2Lim = toCents(sd.faixa_2_limite);
  const faixa2Base = toCents(sd.faixa_2_base);

  let valorParcela;
  let faixa;
  if (modalidade === "domestico" || modalidade === "resgatado") {
    valorParcela = piso;
    faixa = `${modalidade}_1_salario_minimo`;
  } else if (mediaCents <= faixa1Lim) {
    const calc = mulDecimalHalfUp(mediaCents, sd.faixa_1_fator);
    valorParcela = calc > piso ? calc : piso;
    faixa = "faixa_1_80_porcento_ou_piso";
  } else if (mediaCents <= faixa2Lim) {
    const excedente = mediaCents - faixa1Lim;
    const calc = mulDecimalHalfUp(excedente, sd.faixa_2_fator) + faixa2Base;
    valorParcela = calc < piso ? piso : calc > teto ? teto : calc;
    faixa = "faixa_2_intermediaria";
  } else {
    valorParcela = teto;
    faixa = "faixa_3_teto";
  }

  const valorTotal = valorParcela * BigInt(parcelas);
  return {
    versao_parametros: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    status: "eligible",
    elegivel: true,
    modalidade,
    valor_parcela: fromCents(valorParcela),
    quantidade_parcelas: parcelas,
    valor_total_estimado: fromCents(valorTotal),
    faixa_aplicada: faixa,
    motivos_inelegibilidade: [],
    base_legal: sd.legal_basis,
    resumo:
      `Elegível ao Seguro-Desemprego (${modalidade}): ${parcelas} parcelas de ` +
      `${formatBrlFromCents(valorParcela)} (total estimado de ${formatBrlFromCents(valorTotal)}).`,
    proximos_passos: [
      "Requerer pelo aplicativo Carteira de Trabalho Digital ou portal Gov.br entre o " +
        "7º e o 120º dia após a dispensa (90 dias para trabalhador doméstico).",
    ],
  };
}

// ---------------------------------------------------------------------------
// 7. Fase 2 — Abono Salarial PIS/PASEP
// ---------------------------------------------------------------------------

export function evaluateAbonoSalarial(bundle, rawInput, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params } = loadParams(bundle, referenceDateIso);
  const ab = params.abono_salarial;

  const anosCadastro = Number(rawInput.anos_cadastro_pis_pasep ?? 0);
  const mesesTrab = Number(rawInput.meses_trabalhados_ano_base ?? 0);
  const diasTrab = rawInput.dias_trabalhados_ano_base === undefined ? 30 : Number(rawInput.dias_trabalhados_ano_base);
  const remMediaCents = toCents(rawInput.remuneracao_media_mensal_ano_base ?? "0.00");
  const empPj =
    rawInput.empregador_pessoa_juridica_contribuinte === undefined
      ? true
      : Boolean(rawInput.empregador_pessoa_juridica_contribuinte);
  const infRais = rawInput.informado_rais_esocial === undefined ? true : Boolean(rawInput.informado_rais_esocial);

  const limiteRem = toCents(ab.limite_remuneracao_mensal);
  const valorMax = toCents(ab.valor_maximo);
  const motivos = [];
  const pendencias = [];

  if (anosCadastro < ab.min_anos_cadastro) {
    motivos.push(
      `Cadastro no PIS/PASEP inferior a ${ab.min_anos_cadastro} anos ` +
        `(informado: ${anosCadastro} anos).`,
    );
  }
  if (diasTrab < ab.min_dias_trabalhados || mesesTrab === 0) {
    motivos.push(
      `Exige mínimo de ${ab.min_dias_trabalhados} dias e 1 mês trabalhado no ano-base ` +
        `${ab.ano_base_referencia}.`,
    );
  }
  if (remMediaCents > limiteRem) {
    motivos.push(
      `Remuneração média mensal (${formatBrlFromCents(remMediaCents)}) ` +
        `supera o limite de ${formatBrlFromCents(limiteRem)}.`,
    );
  }
  if (!empPj) {
    motivos.push("Empregador pessoa física (ex.: doméstico) não contribui para PIS/PASEP.");
  }

  if (motivos.length > 0) {
    return {
      versao_parametros: params.meta.version,
      provisional: Boolean(params.meta.provisional),
      ano_base_referencia: ab.ano_base_referencia,
      status: "ineligible",
      elegivel: false,
      valor_abono: "0.00",
      limite_remuneracao_mensal: fromCents(limiteRem),
      motivos_inelegibilidade: motivos,
      pendencias: [],
      base_legal: ab.legal_basis,
      resumo: `Inelegível ao Abono Salarial PIS/PASEP: ${motivos.join(" ")}`,
      proximos_passos: [],
    };
  }

  // ROUND_CEILING ao real inteiro seguinte: (meses * valorMax) / (12 * 100) reais
  const rawTotalCents = BigInt(mesesTrab) * valorMax;
  const reaisCeil = rawTotalCents === 0n ? 0n : (rawTotalCents + 1199n) / 1200n;
  const valorAbonoCents = reaisCeil * 100n;

  let status;
  let resumo;
  if (!infRais) {
    status = "eligible_pending_documentation";
    pendencias.push(
      "Dados não constam na RAIS/eSocial: solicitar retificação ao empregador e abrir " +
        "recurso no MTE (Alô Trabalho 158 / Carteira de Trabalho Digital).",
    );
    resumo =
      `Cumpre critérios materiais para Abono Salarial de ${formatBrlFromCents(valorAbonoCents)} ` +
      `(${mesesTrab}/12 avos, ano-base ${ab.ano_base_referencia}), pendente de envio/correção na RAIS/eSocial.`;
  } else {
    status = "eligible";
    resumo =
      `Elegível ao Abono Salarial PIS/PASEP de ${formatBrlFromCents(valorAbonoCents)} ` +
      `(${mesesTrab}/12 meses no ano-base ${ab.ano_base_referencia}).`;
  }

  const proximosPassos = [
    "Consultar lote de pagamento e conta destino na Carteira de Trabalho Digital " +
      "(PIS via Caixa / Caixa Tem; PASEP via Banco do Brasil).",
  ];
  if (String(params.meta.version || "").startsWith("2027")) {
    proximosPassos.push(
      "Calendário oficial MTE 2027 (09/12/2026): consulta em 05/02/2027; pagamentos " +
        "por mês de nascimento em 15/02 (jan), 15/03 (fev), 15/04 (mar/abr), 17/05 " +
        "(mai/jun), 15/06 (jul/ago), 15/07 (set/out) e 16/08 (nov/dez); saque até " +
        "30/12/2027.",
    );
  }

  return {
    versao_parametros: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    ano_base_referencia: ab.ano_base_referencia,
    status,
    elegivel: true,
    valor_abono: fromCents(valorAbonoCents),
    limite_remuneracao_mensal: fromCents(limiteRem),
    motivos_inelegibilidade: [],
    pendencias,
    base_legal: ab.legal_basis,
    resumo,
    proximos_passos: proximosPassos,
  };
}

// ---------------------------------------------------------------------------
// 8. Fase 2 — Regras de Transição e Gerais do INSS
// ---------------------------------------------------------------------------

function clampRmi(mediaCents, coefScaled2, pisoCents, tetoCents) {
  if (mediaCents === null) return null;
  const bruto = divHalfUpBigInt(mediaCents * coefScaled2, 100n);
  if (bruto < pisoCents) return pisoCents;
  if (bruto > tetoCents) return tetoCents;
  return bruto;
}

function formatMesesInss(totalMeses) {
  const anos = Math.floor(totalMeses / 12);
  const meses = totalMeses % 12;
  return meses ? `${anos} anos e ${meses} meses` : `${anos} anos`;
}

export function evaluateInssRetirement(bundle, rawInput, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params } = loadParams(bundle, referenceDateIso);
  const inss = params.inss_aposentadoria;

  const sexo = rawInput.sexo;
  const idadeAnos = Number(rawInput.idade_anos);
  const idadeMesesAdic = Number(rawInput.idade_meses_adicionais ?? 0);
  const idadeMeses = idadeAnos * 12 + idadeMesesAdic;
  const idadeDecScaled = divHalfUpBigInt(BigInt(idadeMeses) * 100n, 12n);

  const tempoRaw = String(rawInput.tempo_contribuicao_anos ?? "0.0").trim();
  const tempoParts = parseDecimalParts(tempoRaw);
  const tempoScaleFactor = 10n ** BigInt(tempoParts.scale);
  const tempoScaled2 = toScaled(tempoRaw, 2);
  const pontosScaled = idadeDecScaled + tempoScaled2;

  const carencia = rawInput.carencia_meses === undefined ? 180 : Number(rawInput.carencia_meses);
  const filiadoPre =
    rawInput.filiado_antes_reforma_2019 === undefined
      ? true
      : Boolean(rawInput.filiado_antes_reforma_2019);
  const tempo2019Raw =
    rawInput.tempo_contribuicao_ate_2019_11_anos !== undefined &&
    rawInput.tempo_contribuicao_ate_2019_11_anos !== null
      ? String(rawInput.tempo_contribuicao_ate_2019_11_anos).trim()
      : null;
  const prof = Boolean(rawInput.professor_educacao_basica ?? false);
  const rural = Boolean(rawInput.trabalhador_rural_segurado_especial ?? false);
  const mediaCents =
    rawInput.media_salarial_desde_1994 !== undefined && rawInput.media_salarial_desde_1994 !== null
      ? toCents(rawInput.media_salarial_desde_1994)
      : null;

  const pisoCents = toCents(inss.piso);
  const tetoCents = toCents(inss.teto);

  // Coeficiente padrão: 60% + 2% por ano completo excedente a 15 (F) ou 20 (M)
  const baseTempoCoefInt = sexo === "F" ? 15n : 20n;
  const diffTempoScaled = tempoParts.intVal - baseTempoCoefInt * tempoScaleFactor;
  const anosExcedentes = diffTempoScaled > 0n ? Number(diffTempoScaled / tempoScaleFactor) : 0;
  const coefPadraoScaled2 = 60n + BigInt(anosExcedentes) * 2n; // 0.60 -> 60 (escala 2)
  const percCalculoPadrao = fromCents(coefPadraoScaled2 * 100n); // * 100 em percentual
  const redutorProf = prof ? inss.redutor_professor_anos : 0;

  const regras = [];

  // 1. Urbana
  const idadeMinUrbana = sexo === "F" ? inss.idade_urbana_mulher : inss.idade_urbana_homem;
  const tempoMinUrbana =
    sexo === "F"
      ? inss.tempo_urbana_mulher_anos
      : filiadoPre
        ? inss.tempo_urbana_homem_pre_reforma_anos
        : inss.tempo_urbana_homem_pos_reforma_anos;
  const faltUrb = [];
  if (idadeMeses < idadeMinUrbana * 12) {
    faltUrb.push(`Idade mínima de ${idadeMinUrbana} anos.`);
  }
  if (tempoParts.intVal < BigInt(tempoMinUrbana) * tempoScaleFactor) {
    faltUrb.push(`Tempo mínimo de contribuição de ${tempoMinUrbana} anos.`);
  }
  if (carencia < inss.carencia_meses) {
    faltUrb.push(`Carência mínima de ${inss.carencia_meses} contribuições.`);
  }
  const urbOk = faltUrb.length === 0;
  const urbRmi = clampRmi(mediaCents, coefPadraoScaled2, pisoCents, tetoCents);
  regras.push({
    regra_id: "aposentadoria_idade_urbana",
    nome: "Aposentadoria Programada / Idade Urbana",
    aplicavel: true,
    elegivel: urbOk,
    requisitos_faltantes: faltUrb,
    percentual_calculo: percCalculoPadrao,
    rmi_estimada: urbOk && urbRmi !== null ? fromCents(urbRmi) : null,
    observacao:
      `Exige ${idadeMinUrbana} anos de idade, ${tempoMinUrbana} anos de contribuição ` +
      `e ${inss.carencia_meses} meses de carência.`,
  });

  // 2. Pontos
  const minPontos = (sexo === "F" ? inss.pontos_mulher : inss.pontos_homem) - redutorProf;
  const minTempoTrans =
    (sexo === "F" ? inss.tempo_min_mulher_anos : inss.tempo_min_homem_anos) - redutorProf;
  const faltPts = [];
  if (!filiadoPre) {
    faltPts.push("Exclusiva para filiados ao RGPS até 13/11/2019.");
  } else {
    if (tempoParts.intVal < BigInt(minTempoTrans) * tempoScaleFactor) {
      faltPts.push(`Tempo mínimo de ${minTempoTrans} anos.`);
    }
    if (BigInt(idadeMeses) * tempoScaleFactor + tempoParts.intVal * 12n < BigInt(minPontos * 12) * tempoScaleFactor) {
      faltPts.push(`Mínimo de ${minPontos} pontos (idade + contribuição).`);
    }
    if (carencia < inss.carencia_meses) {
      faltPts.push(`Carência mínima de ${inss.carencia_meses} meses.`);
    }
  }
  const ptsOk = filiadoPre && faltPts.length === 0;
  const ptsRmi = clampRmi(mediaCents, coefPadraoScaled2, pisoCents, tetoCents);
  regras.push({
    regra_id: "transicao_pontos",
    nome: "Regra de Transição por Pontos (EC 103/2019, art. 15)",
    aplicavel: filiadoPre,
    elegivel: ptsOk,
    requisitos_faltantes: faltPts,
    percentual_calculo: percCalculoPadrao,
    rmi_estimada: ptsOk && ptsRmi !== null ? fromCents(ptsRmi) : null,
    observacao:
      `Em ${params.meta.effective_from.slice(0, 4)}: exige ${minPontos} pontos e ` +
      `${minTempoTrans} anos de contribuição` +
      (redutorProf ? " (redutor de professor aplicado)." : "."),
  });

  // 3. Idade progressiva
  const minIdadeProgMeses =
    (sexo === "F"
      ? inss.idade_progressiva_mulher_meses
      : inss.idade_progressiva_homem_meses) -
    redutorProf * 12;
  const faltProg = [];
  if (!filiadoPre) {
    faltProg.push("Exclusiva para filiados ao RGPS até 13/11/2019.");
  } else {
    if (idadeMeses < minIdadeProgMeses) {
      faltProg.push(`Idade mínima progressiva de ${formatMesesInss(minIdadeProgMeses)}.`);
    }
    if (tempoParts.intVal < BigInt(minTempoTrans) * tempoScaleFactor) {
      faltProg.push(`Tempo mínimo de ${minTempoTrans} anos.`);
    }
    if (carencia < inss.carencia_meses) {
      faltProg.push(`Carência mínima de ${inss.carencia_meses} meses.`);
    }
  }
  const progOk = filiadoPre && faltProg.length === 0;
  const progRmi = clampRmi(mediaCents, coefPadraoScaled2, pisoCents, tetoCents);
  regras.push({
    regra_id: "transicao_idade_progressiva",
    nome: "Regra de Transição da Idade Mínima Progressiva (art. 16)",
    aplicavel: filiadoPre,
    elegivel: progOk,
    requisitos_faltantes: faltProg,
    percentual_calculo: percCalculoPadrao,
    rmi_estimada: progOk && progRmi !== null ? fromCents(progRmi) : null,
    observacao:
      `Em ${params.meta.effective_from.slice(0, 4)}: exige ${formatMesesInss(minIdadeProgMeses)} ` +
      `e ${minTempoTrans} anos de contribuição.`,
  });

  // 4. Pedágio 50%
  const baseTempo50Int = BigInt(sexo === "F" ? inss.tempo_min_mulher_anos : inss.tempo_min_homem_anos);
  const faltP50 = [];
  let aplicavelP50 = filiadoPre;
  if (!filiadoPre) {
    faltP50.push("Exclusiva para filiados ao RGPS até 13/11/2019.");
  } else if (tempo2019Raw === null) {
    aplicavelP50 = false;
    faltP50.push("Informe `tempo_contribuicao_ate_2019_11_anos` para auditar o Pedágio 50%.");
  } else {
    const t19 = parseDecimalParts(tempo2019Raw);
    const t19Scale = 10n ** BigInt(t19.scale);
    const diff = baseTempo50Int * t19Scale - t19.intVal;
    const faltava2019 = diff > 0n ? diff : 0n;
    if (faltava2019 === 0n) {
      aplicavelP50 = false;
      faltP50.push("Tempo completo antes de 13/11/2019 (verificar direito adquirido).");
    } else if (faltava2019 > 2n * t19Scale) {
      aplicavelP50 = false;
      const fQuant = fromCents(divHalfUpBigInt(faltava2019 * 100n, t19Scale));
      faltP50.push(`Em 13/11/2019 faltavam ${fQuant} anos (limite máximo: 2 anos).`);
    } else {
      // exigido_p50 = quantize_brl(base_tempo_50 + faltava_2019 * 0.5)
      const exigidoScaled2 = divHalfUpBigInt(
        (baseTempo50Int * t19Scale * 10n + faltava2019 * 5n) * 100n,
        t19Scale * 10n,
      );
      if (tempoScaled2 < exigidoScaled2) {
        faltP50.push(`Tempo exigido com pedágio de 50%: ${fromCents(exigidoScaled2)} anos.`);
      }
      if (carencia < inss.carencia_meses) {
        faltP50.push(`Carência mínima de ${inss.carencia_meses} meses.`);
      }
    }
  }
  const p50Ok = aplicavelP50 && faltP50.length === 0;
  regras.push({
    regra_id: "transicao_pedagio_50",
    nome: "Regra de Transição do Pedágio de 50% (art. 17)",
    aplicavel: aplicavelP50,
    elegivel: p50Ok,
    requisitos_faltantes: faltP50,
    percentual_calculo: null,
    rmi_estimada: null,
    observacao:
      "Não exige idade mínima, mas aplica o fator previdenciário sobre a média salarial desde 07/1994.",
  });

  // 5. Pedágio 100%
  const idadeMinP100 =
    (sexo === "F" ? inss.pedagio_100_idade_mulher : inss.pedagio_100_idade_homem) - redutorProf;
  const baseTempo100Int = BigInt(minTempoTrans);
  const faltP100 = [];
  let aplicavelP100 = filiadoPre;
  if (!filiadoPre) {
    faltP100.push("Exclusiva para filiados ao RGPS até 13/11/2019.");
  } else if (tempo2019Raw === null) {
    aplicavelP100 = false;
    faltP100.push("Informe `tempo_contribuicao_ate_2019_11_anos` para auditar o Pedágio 100%.");
  } else {
    const t19 = parseDecimalParts(tempo2019Raw);
    const t19Scale = 10n ** BigInt(t19.scale);
    const diff = baseTempo100Int * t19Scale - t19.intVal;
    const faltava100 = diff > 0n ? diff : 0n;
    const exigido100Scaled2 = divHalfUpBigInt(
      (baseTempo100Int * t19Scale + faltava100) * 100n,
      t19Scale,
    );
    if (idadeMeses < idadeMinP100 * 12) {
      faltP100.push(`Idade mínima de ${idadeMinP100} anos.`);
    }
    if (tempoScaled2 < exigido100Scaled2) {
      faltP100.push(`Tempo exigido com pedágio de 100%: ${fromCents(exigido100Scaled2)} anos.`);
    }
    if (carencia < inss.carencia_meses) {
      faltP100.push(`Carência mínima de ${inss.carencia_meses} meses.`);
    }
  }
  const p100Ok = aplicavelP100 && faltP100.length === 0;
  const p100Rmi = clampRmi(mediaCents, 100n, pisoCents, tetoCents);
  regras.push({
    regra_id: "transicao_pedagio_100",
    nome: "Regra de Transição do Pedágio de 100% (art. 20)",
    aplicavel: aplicavelP100,
    elegivel: p100Ok,
    requisitos_faltantes: faltP100,
    percentual_calculo: "100.00",
    rmi_estimada: p100Ok && p100Rmi !== null ? fromCents(p100Rmi) : null,
    observacao:
      `Exige ${idadeMinP100} anos de idade e o dobro do tempo que faltava em ` +
      "13/11/2019; garante 100% da média salarial.",
  });

  // 6. Rural
  const idadeMinRural = sexo === "F" ? inss.idade_rural_mulher : inss.idade_rural_homem;
  const faltRural = [];
  if (!rural) {
    faltRural.push("Aplicável apenas com comprovação de atividade rural.");
  } else {
    if (idadeMeses < idadeMinRural * 12) {
      faltRural.push(`Idade mínima rural de ${idadeMinRural} anos.`);
    }
    if (tempoParts.intVal < BigInt(inss.tempo_rural_anos) * tempoScaleFactor && carencia < inss.carencia_meses) {
      faltRural.push(`Mínimo de ${inss.tempo_rural_anos} anos (${inss.carencia_meses} meses) rurais.`);
    }
  }
  const ruralOk = rural && faltRural.length === 0;
  const ruralRmi =
    mediaCents === null ? pisoCents : clampRmi(mediaCents, coefPadraoScaled2, pisoCents, tetoCents);
  regras.push({
    regra_id: "aposentadoria_idade_rural",
    nome: "Aposentadoria por Idade Rural / Segurado Especial",
    aplicavel: rural,
    elegivel: ruralOk,
    requisitos_faltantes: faltRural,
    percentual_calculo: percCalculoPadrao,
    rmi_estimada: ruralOk && ruralRmi !== null ? fromCents(ruralRmi) : null,
    observacao:
      `Exige ${idadeMinRural} anos e ${inss.tempo_rural_anos} anos de atividade rural ` +
      `(piso de ${formatBrlFromCents(pisoCents)} para segurado especial).`,
  });

  const elegiveis = regras.filter((r) => r.elegivel);
  let melhorNome = null;
  let melhorRmi = null;
  if (elegiveis.length > 0) {
    const comRmi = elegiveis.filter((r) => r.rmi_estimada !== null);
    if (comRmi.length > 0) {
      let best = comRmi[0];
      for (const item of comRmi) {
        if (toCents(item.rmi_estimada) > toCents(best.rmi_estimada)) {
          best = item;
        }
      }
      melhorNome = best.nome;
      melhorRmi = best.rmi_estimada;
    } else {
      melhorNome = elegiveis[0].nome;
    }
  }

  let resumo;
  let passos;
  if (elegiveis.length > 0) {
    const rmiTxt =
      melhorRmi !== null ? ` Melhor RMI estimada: ${formatBrlStr(melhorRmi)}.` : "";
    resumo =
      `Elegível em ${elegiveis.length} regra(s) na tabela ${params.meta.version}: ` +
      `${elegiveis.map((r) => r.nome).join(", ")}.${rmiTxt}`;
    passos = [
      "Conferir vínculos e contribuições no CNIS pelo Meu INSS antes de protocolar o pedido " +
        "da regra mais vantajosa.",
    ];
  } else {
    resumo =
      `Ainda não atende aos requisitos completos nas regras avaliadas ` +
      `(pontos atuais: ${fromCents(pontosScaled)}, contribuição: ${tempoRaw} anos).`;
    passos = [
      "Verificar no Meu INSS eventuais períodos não averbados no CNIS (rural, especial, " +
        "militar ou tempo concomitante) e acompanhar a regra mais próxima.",
    ];
  }

  return {
    versao_parametros: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    sexo,
    idade_anos_decimal: fromCents(idadeDecScaled),
    tempo_contribuicao_anos: tempoRaw,
    pontos_atuais: fromCents(pontosScaled),
    regras,
    melhor_regra_elegivel: melhorNome,
    melhor_rmi_estimada: melhorRmi,
    base_legal: inss.legal_basis,
    resumo,
    proximos_passos: passos,
  };
}

// ---------------------------------------------------------------------------
// 9. Fase 2 — PRONAF (Plano Safra da Agricultura Familiar)
// ---------------------------------------------------------------------------

const VALID_INCAPACIDADE_CATEGORIAS = new Set([
  "empregado_clt",
  "domestico",
  "avulso",
  "contribuinte_individual_mei",
  "facultativo",
  "segurado_especial",
]);

const VALID_MATERNIDADE_CATEGORIAS = new Set([
  "empregada_clt",
  "domestica",
  "avulsa",
  "contribuinte_individual",
  "mei",
  "facultativa",
  "segurada_especial",
  "desempregada_periodo_graca",
]);

const VALID_MATERNIDADE_EVENTOS = new Set([
  "parto",
  "adocao_guarda",
  "natimorto",
  "aborto_nao_criminoso",
]);

export function evaluateIncapacidadeTemporaria(bundle, rawInput = {}, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, referenceDateIso);
  const inssCfg = params.inss_aposentadoria;
  const benCfg = params.inss_beneficios;
  const pisoCents = toCents(inssCfg.piso);
  const tetoCents = toCents(inssCfg.teto);
  const alerts = [];
  const motivos = [];

  if (params.meta.provisional) {
    alerts.push(
      "Tabela normativa provisória para o exercício: piso e teto do RGPS aguardam " +
        "decreto e portaria oficiais de 2027.",
    );
  }

  const categoria = rawInput.categoria_segurado ?? "empregado_clt";
  if (!VALID_INCAPACIDADE_CATEGORIAS.has(categoria)) {
    throw new Error(`Categoria de segurado inválida: '${categoria}'.`);
  }
  const mediaRawCents = parsePositiveCentsRequired(
    rawInput.media_salarios_contribuicao,
    "Média dos salários de contribuição",
  );
  const hasMedia12 =
    rawInput.media_ultimos_12_salarios !== undefined &&
    rawInput.media_ultimos_12_salarios !== null &&
    String(rawInput.media_ultimos_12_salarios).trim() !== "";
  const media12Cents = hasMedia12
    ? parsePositiveCentsRequired(rawInput.media_ultimos_12_salarios, "Média dos últimos 12 salários")
    : null;
  const contribMeses = toIntInRange(
    rawInput.contribuicoes_carencia_meses,
    12,
    0,
    1000,
    "Contribuições de carência",
  );
  const mantemQualidade =
    rawInput.mantem_qualidade_segurado === undefined
      ? true
      : Boolean(rawInput.mantem_qualidade_segurado);
  const isentoCarencia = Boolean(rawInput.acidente_ou_doenca_grave_isenta_carencia ?? false);
  const diasAfastamento = toIntInRange(
    rawInput.dias_afastamento,
    30,
    1,
    730,
    "Dias de afastamento",
  );

  const carenciaExigida = isentoCarencia ? 0 : Number(benCfg.incapacidade_carencia_meses);
  if (!mantemQualidade) {
    motivos.push(
      "Ausência de qualidade de segurado na Data de Início da Incapacidade (DII).",
    );
  }
  if (contribMeses < carenciaExigida) {
    motivos.push(
      `Carência insuficiente: ${contribMeses} de ${carenciaExigida} contribuições mensais exigidas.`,
    );
  }
  const elegivel = motivos.length === 0;

  const sbBaseCents = mediaRawCents < tetoCents ? mediaRawCents : tetoCents;
  if (mediaRawCents > tetoCents) {
    alerts.push(
      `Média salarial (${formatBrlFromCents(mediaRawCents)}) limitada ao teto do RGPS ` +
        `(${formatBrlFromCents(tetoCents)}).`,
    );
  }

  const rmi91Cents = mulDecimalHalfUp(sbBaseCents, benCfg.incapacidade_percentual);
  let rmiPosTeto12Cents = rmi91Cents;
  let limitado12 = false;
  if (media12Cents !== null) {
    const lim12Cents = media12Cents < tetoCents ? media12Cents : tetoCents;
    if (lim12Cents < rmi91Cents) {
      rmiPosTeto12Cents = lim12Cents;
      limitado12 = true;
      alerts.push(
        `Trava do art. 29 par. 10 da Lei nº 8.213/1991: benefício limitado à média dos ` +
          `12 últimos salários (${formatBrlFromCents(lim12Cents)}).`,
      );
    }
  }

  const rmiMinPisoCents = rmiPosTeto12Cents > pisoCents ? rmiPosTeto12Cents : pisoCents;
  const rmiCalculadaCents = rmiMinPisoCents < tetoCents ? rmiMinPisoCents : tetoCents;

  let rmiMensalCents = 0n;
  let diasEmp = 0;
  let diasInss = 0;
  let valorInssCents = 0n;
  if (elegivel) {
    rmiMensalCents = rmiCalculadaCents;
    if (categoria === "empregado_clt") {
      const diasMaxEmp = Number(benCfg.incapacidade_dias_empregador_clt);
      diasEmp = diasAfastamento < diasMaxEmp ? diasAfastamento : diasMaxEmp;
      diasInss = diasAfastamento > diasMaxEmp ? diasAfastamento - diasMaxEmp : 0;
      if (diasInss === 0) {
        alerts.push(
          `Afastamento de ${diasAfastamento} dia(s) integralmente coberto pela ` +
            `empresa (primeiros ${diasMaxEmp} dias CLT).`,
        );
      }
    } else {
      diasEmp = 0;
      diasInss = diasAfastamento;
    }
    valorInssCents = divHalfUpBigInt(rmiMensalCents * BigInt(diasInss), 30n);
  }

  const auditTrail = [
    `Categoria ${categoria} | Carência: ${contribMeses}m ` +
      `(exigida: ${carenciaExigida}m; isento=${isentoCarencia ? "True" : "False"}).`,
    `Salário de benefício base (limitado ao teto ${formatBrlFromCents(tetoCents)}): ${formatBrlFromCents(sbBaseCents)} ` +
      `-> 91%: ${formatBrlFromCents(rmi91Cents)} | RMI apurada (piso/teto): ${formatBrlFromCents(rmiMensalCents)}.`,
    `Afastamento (${diasAfastamento}d): ${diasEmp}d empresa / ${diasInss}d INSS -> ` +
      `Estimativa INSS no período: ${formatBrlFromCents(valorInssCents)}.`,
  ];

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    elegivel,
    isento_carencia: isentoCarencia,
    carencia_exigida_meses: carenciaExigida,
    salario_beneficio_base: fromCents(sbBaseCents),
    rmi_91_porcento: fromCents(rmi91Cents),
    limitado_media_ultimos_12: limitado12,
    rmi_mensal: fromCents(rmiMensalCents),
    dias_afastamento: diasAfastamento,
    dias_pagos_empregador: diasEmp,
    dias_pagos_inss: diasInss,
    valor_estimado_inss_periodo: fromCents(valorInssCents),
    motivos_inelegibilidade: motivos,
    alerts,
    legal_basis: [benCfg.legal_basis],
    audit_trail: auditTrail,
  };
}

export function evaluateSalarioMaternidade(bundle, rawInput = {}, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, referenceDateIso);
  const inssCfg = params.inss_aposentadoria;
  const benCfg = params.inss_beneficios;
  const pisoCents = toCents(inssCfg.piso);
  const tetoCents = toCents(inssCfg.teto);
  const alerts = [];
  const motivos = [];

  if (params.meta.provisional) {
    alerts.push(
      "Tabela normativa provisória para o exercício: piso e teto do RGPS aguardam " +
        "decreto e portaria oficiais de 2027.",
    );
  }

  const categoria = rawInput.categoria_segurada ?? "empregada_clt";
  if (!VALID_MATERNIDADE_CATEGORIAS.has(categoria)) {
    throw new Error(`Categoria de segurada inválida: '${categoria}'.`);
  }
  const evento = rawInput.evento ?? "parto";
  if (!VALID_MATERNIDADE_EVENTOS.has(evento)) {
    throw new Error(`Evento de salário-maternidade inválido: '${evento}'.`);
  }
  const remCents = parseNonNegativeCents(
    rawInput.remuneracao_ou_media_mensal,
    "1621.00",
    "Remuneração ou média mensal",
  );
  const contribMeses = toIntInRange(
    rawInput.contribuicoes_meses,
    12,
    0,
    1000,
    "Contribuições mensais",
  );
  const mantemQualidade =
    rawInput.mantem_qualidade_segurada === undefined
      ? true
      : Boolean(rawInput.mantem_qualidade_segurada);
  const empresaCidada = Boolean(rawInput.empresa_cidada ?? false);

  let carenciaExigida;
  if (categoria === "empregada_clt" || categoria === "domestica" || categoria === "avulsa") {
    carenciaExigida = 0;
  } else if (categoria === "segurada_especial") {
    carenciaExigida = 10;
  } else {
    carenciaExigida = Number(benCfg.maternidade_carencia_pos_adi2110_meses);
    alerts.push(
      "Após a ADI nº 2.110/STF e a IN PRES/INSS nº 188/2025, basta 1 contribuição válida " +
        "(com qualidade de segurada) para contribuinte individual, MEI e facultativa.",
    );
  }

  if (!mantemQualidade) {
    motivos.push("Segurada sem manutenção da qualidade de segurada na data do fato gerador.");
  }
  if (contribMeses < carenciaExigida) {
    motivos.push(
      `Carência insuficiente: ${contribMeses} de ${carenciaExigida} contribuições/meses exigidos.`,
    );
  }
  const elegivel = motivos.length === 0;

  let duracaoDias;
  if (evento === "aborto_nao_criminoso") {
    duracaoDias = Number(benCfg.maternidade_dias_aborto_nao_criminoso);
  } else if (
    empresaCidada &&
    categoria === "empregada_clt" &&
    (evento === "parto" || evento === "adocao_guarda")
  ) {
    duracaoDias = Number(benCfg.maternidade_dias_empresa_cidada);
    alerts.push(
      "Programa Empresa Cidadã (Lei nº 11.770/2008): prorrogação de 60 dias pagos " +
        "pela empresa sobre a licença de 120 dias.",
    );
  } else {
    duracaoDias = Number(benCfg.maternidade_dias_padrao);
  }

  const responsavel =
    categoria === "empregada_clt" && evento !== "adocao_guarda"
      ? "empregador_com_compensacao_inss"
      : "inss_direto";

  let rmiCents = 0n;
  let valorTotalCents = 0n;
  if (elegivel) {
    if (categoria === "segurada_especial") {
      rmiCents = pisoCents;
    } else if (categoria === "empregada_clt" || categoria === "avulsa") {
      rmiCents = remCents > pisoCents ? remCents : pisoCents;
      if (remCents > tetoCents) {
        alerts.push(
          "Para segurada empregada/avulsa, o Salário-Maternidade acompanha a " +
            `remuneração integral sem trava do teto RGPS (${formatBrlFromCents(tetoCents)}), ` +
            "observado apenas o teto constitucional do art. 248 da CF.",
        );
      }
    } else {
      const comPiso = remCents > pisoCents ? remCents : pisoCents;
      rmiCents = comPiso < tetoCents ? comPiso : tetoCents;
    }
    valorTotalCents = divHalfUpBigInt(rmiCents * BigInt(duracaoDias), 30n);
  }

  const auditTrail = [
    `Categoria ${categoria} | Evento ${evento} | Carência: ` +
      `${contribMeses}m (exigida: ${carenciaExigida}m) -> Elegível: ${elegivel ? "True" : "False"}.`,
    `Duração: ${duracaoDias} dias | Responsável pelo pagamento: ${responsavel}.`,
    `RMI mensal: ${formatBrlFromCents(rmiCents)} -> Total estimado no período: ${formatBrlFromCents(valorTotalCents)}.`,
  ];

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    elegivel,
    categoria_segurada: categoria,
    evento,
    carencia_exigida_meses: carenciaExigida,
    duracao_dias: duracaoDias,
    rmi_mensal: fromCents(rmiCents),
    valor_total_estimado: fromCents(valorTotalCents),
    responsavel_pagamento: responsavel,
    motivos_inelegibilidade: motivos,
    alerts,
    legal_basis: [benCfg.legal_basis],
    audit_trail: auditTrail,
  };
}

export function evaluatePensaoMorte(bundle, rawInput = {}, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, referenceDateIso);
  const inssCfg = params.inss_aposentadoria;
  const benCfg = params.inss_beneficios;
  const pisoCents = toCents(inssCfg.piso);
  const tetoCents = toCents(inssCfg.teto);
  const alerts = [];
  const motivos = [];

  if (params.meta.provisional) {
    alerts.push(
      "Tabela normativa provisória para o exercício: piso e teto do RGPS aguardam " +
        "decreto e portaria oficiais de 2027.",
    );
  }

  const baseRawCents = parsePositiveCentsRequired(
    rawInput.valor_aposentadoria_ou_base_instituidor,
    "Valor da aposentadoria ou base do instituidor",
  );
  const numDeps = toIntInRange(rawInput.numero_dependentes, 1, 1, 20, "Número de dependentes");
  const existePcd = Boolean(rawInput.existe_dependente_invalido_ou_pcd_grave ?? false);
  const unicaFonte =
    rawInput.unica_fonte_renda_formal === undefined
      ? true
      : Boolean(rawInput.unica_fonte_renda_formal);
  const incluiConjuge =
    rawInput.inclui_conjuge_ou_companheiro === undefined
      ? true
      : Boolean(rawInput.inclui_conjuge_ou_companheiro);
  const hasIdadeConjuge =
    rawInput.idade_conjuge_no_obito !== undefined &&
    rawInput.idade_conjuge_no_obito !== null &&
    String(rawInput.idade_conjuge_no_obito).trim() !== "";
  const idadeConjuge = hasIdadeConjuge
    ? toIntInRange(rawInput.idade_conjuge_no_obito, 40, 14, 120, "Idade do cônjuge")
    : null;
  const mesesUniao = toIntInRange(rawInput.meses_casamento_ou_uniao, 24, 0, 1000, "Meses de união");
  const contribMeses = toIntInRange(
    rawInput.contribuicoes_instituidor_meses,
    18,
    0,
    1000,
    "Contribuições do instituidor",
  );
  const acidente = Boolean(rawInput.obito_acidente_ou_doenca_trabalho ?? false);
  const mantemQualidade =
    rawInput.mantem_qualidade_segurado_no_obito === undefined
      ? true
      : Boolean(rawInput.mantem_qualidade_segurado_no_obito);

  if (!mantemQualidade) {
    motivos.push("Instituidor sem qualidade de segurado na data do óbito.");
  }
  const elegivel = motivos.length === 0;

  const baseComPisoCents = baseRawCents > pisoCents ? baseRawCents : pisoCents;
  const baseCalculoCents = baseComPisoCents < tetoCents ? baseComPisoCents : tetoCents;
  if (baseRawCents > tetoCents) {
    alerts.push(
      `Base do instituidor (${formatBrlFromCents(baseRawCents)}) limitada ao teto do RGPS ` +
        `(${formatBrlFromCents(tetoCents)}).`,
    );
  }

  let cotaRatioScale2;
  if (existePcd) {
    cotaRatioScale2 = 100n;
  } else {
    const rawScale2 =
      toScaled(benCfg.pensao_cota_familiar, 2) +
      toScaled(benCfg.pensao_cota_por_dependente, 2) * BigInt(numDeps);
    cotaRatioScale2 = rawScale2 < 100n ? rawScale2 : 100n;
  }
  const cotaPct = fromCents(cotaRatioScale2 * 100n);
  const valorBrutoCotasCents = divHalfUpBigInt(baseCalculoCents * cotaRatioScale2, 100n);

  let valorTotalCents = 0n;
  let valorDepCents = 0n;
  if (elegivel) {
    if (unicaFonte) {
      valorTotalCents = valorBrutoCotasCents > pisoCents ? valorBrutoCotasCents : pisoCents;
    } else {
      valorTotalCents = valorBrutoCotasCents;
      if (valorBrutoCotasCents < pisoCents) {
        alerts.push(
          `Benefício calculado abaixo de 1 SM (${formatBrlFromCents(pisoCents)}) por haver outra ` +
            "fonte formal de renda/benefício (EC nº 103/2019, art. 23 par. 2º).",
        );
      }
    }
    valorDepCents = divHalfUpBigInt(valorTotalCents, BigInt(numDeps));
    if (!existePcd) {
      alerts.push(
        "Cotas individuais de 10% cessam quando o dependente perde essa condição e não " +
          "revertem aos demais (EC nº 103/2019, art. 23 par. 1º).",
      );
    }
  }

  const minContrib = Number(benCfg.pensao_min_contribuicoes_duracao_longa);
  const minUniao = Number(benCfg.pensao_min_meses_uniao_duracao_longa);
  let duracaoTipo;
  let duracaoMeses = null;
  let duracaoDesc;

  if (!incluiConjuge) {
    duracaoTipo = "nao_aplicavel";
    duracaoDesc =
      "Cônjuge/companheiro não incluído; filhos/equiparados recebem até 21 anos " +
      "(ou sem limite etário se inválido/PcD grave).";
  } else if (!elegivel) {
    duracaoTipo = "nao_aplicavel";
    duracaoDesc = "Benefício inelegível por perda da qualidade de segurado.";
  } else if (!acidente && (contribMeses < minContrib || mesesUniao < minUniao)) {
    duracaoTipo = "temporaria_4_meses";
    duracaoMeses = Number(benCfg.pensao_duracao_curta_meses);
    duracaoDesc =
      `${duracaoMeses} meses (exige >= ${minContrib} contribuições e >= ${minUniao} meses de união ` +
      "para tabela etária; exceto acidente).";
  } else if (idadeConjuge === null) {
    duracaoTipo = "idade_nao_informada";
    duracaoDesc =
      "Informe idade_conjuge_no_obito para aplicar a tabela da Portaria ME nº 424/2020.";
  } else if (idadeConjuge >= Number(benCfg.pensao_idade_vitalicia_min)) {
    duracaoTipo = "vitalicia";
    duracaoDesc =
      `Vitalícia (cônjuge com ${idadeConjuge} anos na data do óbito, ` +
      `>= ${Number(benCfg.pensao_idade_vitalicia_min)} anos).`;
  } else {
    duracaoTipo = "temporaria";
    let anosLabel;
    if (idadeConjuge <= Number(benCfg.pensao_idade_3_anos_max)) {
      duracaoMeses = 36;
      anosLabel = 3;
    } else if (idadeConjuge <= Number(benCfg.pensao_idade_6_anos_max)) {
      duracaoMeses = 72;
      anosLabel = 6;
    } else if (idadeConjuge <= Number(benCfg.pensao_idade_10_anos_max)) {
      duracaoMeses = 120;
      anosLabel = 10;
    } else if (idadeConjuge <= Number(benCfg.pensao_idade_15_anos_max)) {
      duracaoMeses = 180;
      anosLabel = 15;
    } else {
      duracaoMeses = 240;
      anosLabel = 20;
    }
    duracaoDesc =
      `${anosLabel} anos (${duracaoMeses} meses) pela tabela etária da ` +
      `Portaria ME nº 424/2020 (${idadeConjuge} anos no óbito).`;
  }

  const auditTrail = [
    `Base do instituidor (piso ${formatBrlFromCents(pisoCents)} / teto ${formatBrlFromCents(tetoCents)}): ` +
      `${formatBrlFromCents(baseCalculoCents)} | Dependentes: ${numDeps} ` +
      `(inválido/PcD: ${existePcd ? "True" : "False"}).`,
    `Cota aplicada: ${cotaPct}% -> Valor bruto das cotas: ${formatBrlFromCents(valorBrutoCotasCents)} | ` +
      `Total mensal: ${formatBrlFromCents(valorTotalCents)} (${formatBrlFromCents(valorDepCents)}/dependente).`,
    `Duração cônjuge (${duracaoTipo}): ${duracaoDesc}`,
  ];

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    elegivel,
    base_calculo: fromCents(baseCalculoCents),
    numero_dependentes: numDeps,
    cota_percentual: cotaPct,
    valor_bruto_cotas: fromCents(valorBrutoCotasCents),
    valor_mensal_total: fromCents(valorTotalCents),
    valor_por_dependente: fromCents(valorDepCents),
    duracao_conjuge_tipo: duracaoTipo,
    duracao_conjuge_meses: duracaoMeses,
    duracao_conjuge_descricao: duracaoDesc,
    motivos_inelegibilidade: motivos,
    alerts,
    legal_basis: [benCfg.legal_basis],
    audit_trail: auditTrail,
  };
}

// ---------------------------------------------------------------------------
// 13. Educação Superior: ProUni, FIES / FIES Social e Pé-de-Meia Licenciaturas
// ---------------------------------------------------------------------------

const FGTS_MESES_PT = [
  "",
  "Janeiro",
  "Fevereiro",
  "Março",
  "Abril",
  "Maio",
  "Junho",
  "Julho",
  "Agosto",
  "Setembro",
  "Outubro",
  "Novembro",
  "Dezembro",
];

function addMonthsFirstDayIso(baseDateIso, monthsAhead) {
  const year = Number(baseDateIso.slice(0, 4));
  const month = Number(baseDateIso.slice(5, 7));
  const totalMonths = year * 12 + (month - 1) + monthsAhead;
  const outYear = Math.floor(totalMonths / 12);
  const outMonth = (totalMonths % 12) + 1;
  return `${String(outYear).padStart(4, "0")}-${String(outMonth).padStart(2, "0")}-01`;
}

export function evaluateFgtsSaqueAniversario(bundle, rawInput = {}, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const effectiveRef =
    referenceDateIso && String(referenceDateIso).trim()
      ? String(referenceDateIso).trim()
      : rawInput.reference_date || null;
  const { params, refDate } = loadParams(bundle, effectiveRef);
  const fg = params.fgts_saque_aniversario;

  const saldoCents = toCents(rawInput.saldo_fgts_total ?? "10000.00");
  const bloqueioCents = toCents(rawInput.valor_bloqueado_antecipacao ?? "0.00");
  if (saldoCents < 0n || bloqueioCents < 0n) {
    throw new Error("Saldo do FGTS e valor bloqueado não podem ser negativos.");
  }
  const saldoLivreCents = saldoCents > bloqueioCents ? saldoCents - bloqueioCents : 0n;

  const mesAniversario = Math.trunc(Number(rawInput.mes_aniversario ?? 6));
  if (mesAniversario < 1 || mesAniversario > 12) {
    throw new Error("Mês de aniversário deve ficar entre 1 e 12.");
  }

  const modalidade = rawInput.modalidade_atual === "saque_rescisao" ? "saque_rescisao" : "saque_aniversario";
  const validCenarios = new Set(["sem_justa_causa", "acordo_mutuo", "pedido_demissao", "justa_causa"]);
  const cenarioRaw = String(rawInput.cenario_demissao ?? "sem_justa_causa");
  const cenario = validCenarios.has(cenarioRaw) ? cenarioRaw : "sem_justa_causa";
  const antecipacaoAtiva = Boolean(rawInput.possui_antecipacao_ativa ?? false);
  const diasAdesao = Math.trunc(Number(rawInput.dias_desde_adesao_saque_aniversario ?? 120));
  if (diasAdesao < 0 || diasAdesao > 3650) {
    throw new Error("Dias desde a adesão devem ficar entre 0 e 3650.");
  }
  const simularRetorno = Boolean(rawInput.simular_retorno_saque_rescisao ?? false);

  const faixas = fg.faixas;
  let faixaIdx = faixas.length;
  let faixaSel = faixas[faixas.length - 1];
  let prevLimitCents = 0n;
  for (let i = 0; i < faixas.length; i += 1) {
    const f = faixas[i];
    const ateCents = f.ate !== null && f.ate !== undefined ? toCents(f.ate) : null;
    if (ateCents === null || saldoCents <= ateCents) {
      faixaIdx = i + 1;
      faixaSel = f;
      break;
    }
    prevLimitCents = ateCents;
  }

  let faixaDesc;
  if (faixaSel.ate === null || faixaSel.ate === undefined) {
    faixaDesc = `Faixa ${faixaIdx} (acima de ${formatBrlFromCents(prevLimitCents)})`;
  } else if (faixaIdx === 1) {
    faixaDesc = `Faixa 1 (até ${formatBrlFromCents(toCents(faixaSel.ate))})`;
  } else {
    faixaDesc = `Faixa ${faixaIdx} (de ${formatBrlFromCents(prevLimitCents + 1n)} até ${formatBrlFromCents(toCents(faixaSel.ate))})`;
  }

  const aliqCents = toCents(faixaSel.aliquota_pct);
  const adicionalCents = toCents(faixaSel.parcela_adicional);
  const valorSaqueAnualCents = divHalfUpBigInt(saldoCents * aliqCents, 10_000n) + adicionalCents;

  const janelaMesesApos = Number(fg.janela_saque_meses_apos_aniversario);
  const mesFim = ((mesAniversario - 1 + janelaMesesApos) % 12) + 1;
  const mesInicioNome = FGTS_MESES_PT[mesAniversario];
  const mesFimNome = FGTS_MESES_PT[mesFim];
  const refMonth = Number(refDate.slice(5, 7));
  const mesesJanela = new Set();
  for (let offset = 0; offset <= janelaMesesApos; offset += 1) {
    mesesJanela.add(((mesAniversario - 1 + offset) % 12) + 1);
  }
  const emJanelaRef = mesesJanela.has(refMonth);

  const sufixoAno = mesFim < mesAniversario ? " do ano seguinte" : "";
  const janelaDesc = `1º dia útil de ${mesInicioNome} até o último dia útil de ${mesFimNome}${sufixoAno} (3 meses)`;

  let multaPctStr;
  let valorMultaCents;
  let totalRescisaoCents;
  let totalAniversarioCents;
  if (cenario === "sem_justa_causa") {
    multaPctStr = fg.multa_sem_justa_causa_pct;
    valorMultaCents = divHalfUpBigInt(saldoCents * toCents(multaPctStr), 10_000n);
    totalRescisaoCents = saldoCents + valorMultaCents;
    totalAniversarioCents = valorMultaCents;
  } else if (cenario === "acordo_mutuo") {
    multaPctStr = fg.multa_acordo_mutuo_pct;
    valorMultaCents = divHalfUpBigInt(saldoCents * toCents(multaPctStr), 10_000n);
    totalRescisaoCents = divHalfUpBigInt((saldoCents + valorMultaCents) * 80n, 100n);
    totalAniversarioCents = valorMultaCents;
  } else {
    multaPctStr = "0.00";
    valorMultaCents = 0n;
    totalRescisaoCents = 0n;
    totalAniversarioCents = 0n;
  }

  const saldoRetidoCents = saldoCents;
  const diferencaImediataCents = totalRescisaoCents - totalAniversarioCents;

  const carenciaRetornoMes = Number(fg.carencia_retorno_mes_efetivacao);
  const dataEfetivacaoRetorno = addMonthsFirstDayIso(refDate, carenciaRetornoMes);
  const retornoBloqueado = antecipacaoAtiva || bloqueioCents > 0n;

  const antCarenciaDias = Number(fg.antecipacao_carencia_dias);
  const elegivelAntecipacao = modalidade === "saque_aniversario" && diasAdesao >= antCarenciaDias;
  const maxParcelasVigente =
    refDate < "2027-04-01"
      ? Number(fg.antecipacao_max_parcelas)
      : Number(fg.antecipacao_max_parcelas_pos_transicao);

  const notaMp1331 =
    "Atenção sobre a MP nº 1.331/2025: a liberação extraordinária de saldos retidos valeu apenas para demissões sem justa causa ocorridas até 23/12/2025. Para demissões posteriores sem nova norma vigente, quem está no Saque-Aniversário recebe na rescisão apenas a multa rescisória (40% ou 20%), permanecendo o saldo retido na conta vinculada (mantidas as demais hipóteses legais, como moradia).";

  const alerts = [];
  if ((cenario === "sem_justa_causa" || cenario === "acordo_mutuo") && saldoCents > 0n) {
    alerts.push(
      `Impacto na demissão (${cenario}): no Saque-Aniversário você saca de imediato apenas ${formatBrlFromCents(totalAniversarioCents)} (multa de ${multaPctStr}%), contra ${formatBrlFromCents(totalRescisaoCents)} no Saque-Rescisão; ficam retidos ${formatBrlFromCents(saldoRetidoCents)} do saldo (diferença imediata de ${formatBrlFromCents(diferencaImediataCents)}).`,
    );
  } else {
    alerts.push(
      `Em ${cenario}, nenhuma das duas modalidades libera o saldo na demissão; porém, quem opta pelo Saque-Aniversário mantém o saque anual de ${formatBrlFromCents(valorSaqueAnualCents)} na janela de aniversário.`,
    );
  }

  if (retornoBloqueado) {
    alerts.push(
      "Retorno ao Saque-Rescisão bloqueado: enquanto houver contrato ativo ou saldo bloqueado por empréstimo de antecipação do Saque-Aniversário, a alteração para Saque-Rescisão não é concluída (Lei nº 8.036/1990, art. 20-C, § 3º).",
    );
  } else if (simularRetorno || modalidade === "saque_aniversario") {
    alerts.push(
      `Carência de retorno ao Saque-Rescisão: solicitando em ${refDate}, a volta só passa a produzir efeitos em ${dataEfetivacaoRetorno} (1º dia do ${carenciaRetornoMes}º mês subsequente).`,
    );
  }

  if (modalidade === "saque_aniversario") {
    if (!elegivelAntecipacao) {
      const faltam = Math.max(0, antCarenciaDias - diasAdesao);
      alerts.push(
        `Carência CCFGTS nº 1.130/2025: faltam ${faltam} dias para completar os ${antCarenciaDias} dias mínimos desde a adesão para contratar antecipação bancária.`,
      );
    } else {
      alerts.push(
        `Regras da antecipação bancária na data (${refDate}): até ${maxParcelasVigente} parcelas anuais, limitadas de ${formatBrlFromCents(toCents(fg.antecipacao_valor_min_parcela))} a ${formatBrlFromCents(toCents(fg.antecipacao_valor_max_parcela))} por parcela (cai para ${fg.antecipacao_max_parcelas_pos_transicao} parcelas a partir de 01/04/2027).`,
      );
    }
  }

  if (bloqueioCents > 0n) {
    alerts.push(
      `Saldo bloqueado por antecipação: ${formatBrlFromCents(bloqueioCents)} (saldo livre restante: ${formatBrlFromCents(saldoLivreCents)}). O valor anual calculado pela tabela incide sobre o saldo total, mas a parcela cedida fica vinculada à instituição financeira.`,
    );
  }

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    saldo_fgts_total: fromCents(saldoCents),
    saldo_livre_sem_bloqueio_antecipacao: fromCents(saldoLivreCents),
    valor_bloqueado_antecipacao: fromCents(bloqueioCents),
    faixa_indice: faixaIdx,
    faixa_descricao: faixaDesc,
    aliquota_faixa_pct: faixaSel.aliquota_pct,
    parcela_adicional_faixa: faixaSel.parcela_adicional,
    valor_saque_aniversario_anual: fromCents(valorSaqueAnualCents),
    mes_aniversario: mesAniversario,
    mes_aniversario_nome: mesInicioNome,
    mes_fim_janela: mesFim,
    mes_fim_janela_nome: mesFimNome,
    janela_saque_descricao: janelaDesc,
    em_janela_saque_na_data_referencia: emJanelaRef,
    modalidade_atual: modalidade,
    cenario_demissao: cenario,
    multa_rescisoria_pct: multaPctStr,
    valor_multa_rescisoria: fromCents(valorMultaCents),
    total_no_saque_rescisao: fromCents(totalRescisaoCents),
    total_no_saque_aniversario: fromCents(totalAniversarioCents),
    saldo_retido_na_demissao: fromCents(saldoRetidoCents),
    diferenca_imediata_demissao: fromCents(diferencaImediataCents),
    data_efetivacao_retorno_rescisao: dataEfetivacaoRetorno,
    carencia_retorno_mes_efetivacao: carenciaRetornoMes,
    retorno_bloqueado_por_antecipacao: retornoBloqueado,
    elegivel_antecipacao_na_data: elegivelAntecipacao,
    antecipacao_carencia_dias: antCarenciaDias,
    antecipacao_valor_min_parcela: fg.antecipacao_valor_min_parcela,
    antecipacao_valor_max_parcela: fg.antecipacao_valor_max_parcela,
    antecipacao_max_parcelas_vigente: maxParcelasVigente,
    antecipacao_max_parcelas_pos_transicao: Number(fg.antecipacao_max_parcelas_pos_transicao),
    nota_mp_1331_2025: notaMp1331,
    alerts,
    proximos_passos: [
      "Conferir no app FGTS (Caixa) sua modalidade atual, extrato de contas vinculadas e eventuais bloqueios de antecipação.",
      `Se desejar voltar ao Saque-Rescisão sem operação ativa, registrar o pedido no app FGTS — a contagem de ${carenciaRetornoMes} meses inicia no mês do pedido.`,
      "Acompanhar a janela anual de saque no app FGTS e manter conta bancária cadastrada para crédito automático.",
    ],
    audit_trail: [
      `Versão normativa: ${params.meta.version} (data ref. ${refDate}); saldo total=${formatBrlFromCents(saldoCents)}, bloqueado=${formatBrlFromCents(bloqueioCents)}.`,
      `Tabela Lei 8.036/1990 Anexo: ${faixaDesc} -> ${faixaSel.aliquota_pct}% + ${formatBrlFromCents(adicionalCents)} = ${formatBrlFromCents(valorSaqueAnualCents)}.`,
      `Janela aniversário mês ${mesAniversario} (${mesInicioNome}): até mês ${mesFim} (${mesFimNome}); na data de ref.: ${emJanelaRef ? "aberta" : "fechada"}.`,
      `Comparativo ${cenario}: Rescisão=${formatBrlFromCents(totalRescisaoCents)} vs. Aniversário=${formatBrlFromCents(totalAniversarioCents)}; diferença imediata=${formatBrlFromCents(diferencaImediataCents)}; retorno em ${dataEfetivacaoRetorno}.`,
    ],
    legal_basis: fg.legal_basis,
  };
}
