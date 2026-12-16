// Motor de domínio modular (ProUni/FIES, Pé-de-Meia Licenciaturas, PcD, CNH Social & Seguro-Defeso).

import {
  assertZeroPii,
  divHalfUpBigInt,
  formatBrlFromCents,
  fromCents,
  loadParams,
  parseBoolDefault,
  parseIntRange,
  perCapitaCents,
  resolveRefDateStr,
  toCents,
  withinPerCapitaLimit,
} from "./core.js";

export function evaluateProuniFies(bundle, rawInput, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, referenceDateIso);
  const ed = params.educacao_superior;

  const membros = Math.max(1, Number(rawInput.numero_membros_familia ?? 1));
  const membrosBig = BigInt(membros);
  const rendaTotalCents = toCents(rawInput.renda_familiar_bruta_mensal ?? "0.00");
  if (rendaTotalCents < 0n) {
    throw new Error("Renda familiar bruta mensal não pode ser negativa.");
  }
  const rendaPcCents = perCapitaCents(rendaTotalCents, membros);

  const mediaEnemCents = toCents(rawInput.media_enem ?? "0.00");
  const notaRedacaoCents = toCents(rawInput.nota_redacao ?? "500.00");
  const anoEnem = Number(rawInput.ano_enem ?? 2025);
  const treineiro = Boolean(rawInput.participou_como_treineiro ?? false);
  const perfilProuni = rawInput.perfil_escolar_prouni ?? "escola_publica_integral";
  const licenciaturaOuPedagogia = Boolean(rawInput.curso_licenciatura_ou_pedagogia ?? false);
  const possuiDiploma = Boolean(rawInput.possui_diploma_superior ?? false);
  const cadunicoAtivo = Boolean(rawInput.cadunico_ativo ?? false);
  const contratoFiesAberto = Boolean(rawInput.possui_contrato_fies_em_aberto ?? false);

  const alerts = [];
  if (params.meta.provisional) {
    alerts.push(
      "Tabela normativa provisória para o exercício: tetos vinculados ao salário mínimo " +
        "e editais MEC/CAPES de 2027 aguardam publicação oficial.",
    );
  }

  // --- ProUni ---
  const prouniMotivos = [];
  const isProf = perfilProuni === "professor_rede_publica";
  const prouniNotaMinCents = toCents(ed.prouni_nota_minima_enem);
  const prouniIntLimCents = toCents(ed.prouni_limite_integral_per_capita);
  const prouniParcLimCents = toCents(ed.prouni_limite_parcial_per_capita);

  if (treineiro) {
    prouniMotivos.push("Notas obtidas como treineiro no ENEM não podem ser utilizadas no ProUni.");
  }
  if (anoEnem < Number(ed.prouni_ano_enem_min) || anoEnem > Number(ed.prouni_ano_enem_max)) {
    prouniMotivos.push(
      `ProUni aceita apenas uma das duas últimas edições do ENEM ` +
        `(${ed.prouni_ano_enem_min} ou ${ed.prouni_ano_enem_max} nesta vigência).`,
    );
  }
  if (mediaEnemCents < prouniNotaMinCents) {
    prouniMotivos.push(
      `Média no ENEM (${fromCents(mediaEnemCents)}) inferior ao mínimo de ${ed.prouni_nota_minima_enem} pontos.`,
    );
  }
  if (notaRedacaoCents <= 0n) {
    prouniMotivos.push("Nota da redação no ENEM precisa ser superior a zero.");
  }

  if (isProf) {
    if (!licenciaturaOuPedagogia) {
      prouniMotivos.push(
        "Professor da rede pública sem comprovação de renda só concorre pelo ProUni " +
          "em cursos de licenciatura ou Pedagogia.",
      );
    }
  } else if (possuiDiploma) {
    prouniMotivos.push(
      "ProUni exige não possuir diploma de curso superior concluído (exceto " +
        "professores da rede pública em licenciatura/Pedagogia).",
    );
  }

  const prouniDispensaRenda = isProf;
  let prouniStatus = "ineligible";
  let prouniBolsaTipo = "nao_elegivel";
  let prouniBolsaPct = 0;

  if (isProf) {
    if (prouniMotivos.length === 0) {
      prouniStatus = "eligible";
      prouniBolsaTipo = "integral_100";
      prouniBolsaPct = 100;
    }
  } else {
    let candidateTipo = "parcial_50";
    let candidatePct = 50;
    if (rendaTotalCents <= prouniIntLimCents * membrosBig) {
      candidateTipo = "integral_100";
      candidatePct = 100;
    } else if (rendaTotalCents <= prouniParcLimCents * membrosBig) {
      candidateTipo = "parcial_50";
      candidatePct = 50;
    } else {
      candidatePct = 0;
      prouniMotivos.push(
        `Renda familiar per capita (${formatBrlFromCents(rendaPcCents)}) superior ao teto de ` +
          `3 salários mínimos (${formatBrlFromCents(prouniParcLimCents)}) para o ProUni.`,
      );
    }

    if (prouniMotivos.length === 0) {
      prouniStatus = "eligible";
      prouniBolsaTipo = candidateTipo;
      prouniBolsaPct = candidatePct;
    }
  }

  if (prouniStatus === "eligible" && perfilProuni === "particular_sem_bolsa") {
    alerts.push(
      "Candidato egresso de escola particular sem bolsa concorre apenas após esgotadas " +
        "as vagas prioritárias de rede pública, bolsistas e PcD (Lei nº 14.350/2022).",
    );
  }

  // --- FIES / FIES Social ---
  const fiesMotivos = [];
  const fiesNotaMinCents = toCents(ed.fies_nota_minima_enem);
  const fiesLimCents = toCents(ed.fies_limite_per_capita);
  const fiesMinRegCents = toCents(ed.fies_renda_familiar_minima_regular);
  const fiesSocialLimCents = toCents(ed.fies_social_limite_per_capita);

  if (treineiro) {
    fiesMotivos.push("Participação apenas como treineiro não é aceita no FIES.");
  }
  if (anoEnem < Number(ed.fies_ano_enem_minimo)) {
    fiesMotivos.push(`FIES exige edição do ENEM a partir de ${ed.fies_ano_enem_minimo}.`);
  }
  if (mediaEnemCents < fiesNotaMinCents) {
    fiesMotivos.push(
      `Média no ENEM (${fromCents(mediaEnemCents)}) inferior ao mínimo de ${ed.fies_nota_minima_enem} pontos.`,
    );
  }
  if (notaRedacaoCents <= 0n) {
    fiesMotivos.push("Nota da redação no ENEM precisa ser superior a zero.");
  }
  if (contratoFiesAberto) {
    fiesMotivos.push(
      "Candidato com contrato FIES ativo/em aberto precisa quitar ou encerrar o financiamento anterior.",
    );
  }
  if (rendaTotalCents > fiesLimCents * membrosBig) {
    fiesMotivos.push(
      `Renda familiar per capita (${formatBrlFromCents(rendaPcCents)}) superior ao teto de ` +
        `3 salários mínimos (${formatBrlFromCents(fiesLimCents)}) do FIES.`,
    );
  }

  let fiesStatus = "ineligible";
  let fiesModalidade = "nao_elegivel";
  let fiesAte100 = false;
  let fiesDispensaCpsa = false;

  if (fiesMotivos.length === 0) {
    const isSocialIncome = rendaTotalCents <= fiesSocialLimCents * membrosBig;
    if (isSocialIncome) {
      if (cadunicoAtivo) {
        fiesStatus = "eligible";
        fiesModalidade = "fies_social";
        fiesAte100 = true;
        fiesDispensaCpsa = true;
      } else if (rendaTotalCents < fiesMinRegCents) {
        fiesStatus = "eligible_pending_cadunico";
        fiesModalidade = "fies_social";
        fiesAte100 = true;
        fiesDispensaCpsa = true;
        alerts.push(
          "Renda familiar bruta total abaixo de 1 salário mínimo requer inscrição ativa " +
            "no CadÚnico para liberar o FIES Social (dispensa de renda mínima e " +
            "comprovação na CPSA).",
        );
      } else {
        fiesStatus = "eligible";
        fiesModalidade = "fies_regular";
        alerts.push(
          "Com inscrição ativa no CadÚnico no CRAS, esta renda per capita (<= 0,5 SM) " +
            "enquadra no FIES Social com reserva de vagas (50%), até 100% de " +
            "financiamento e dispensa de comprovação de renda na CPSA.",
        );
      }
    } else if (rendaTotalCents < fiesMinRegCents) {
      fiesMotivos.push(
        `FIES regular exige renda familiar mensal bruta mínima de 1 salário mínimo ` +
          `(${formatBrlFromCents(fiesMinRegCents)}).`,
      );
      fiesStatus = "ineligible";
    } else {
      fiesStatus = "eligible";
      fiesModalidade = "fies_regular";
    }
  }

  if (
    possuiDiploma &&
    (fiesStatus === "eligible" || fiesStatus === "eligible_pending_cadunico")
  ) {
    alerts.push(
      "Candidato com curso superior concluído só pode obter FIES se não tiver sido " +
        "beneficiado anteriormente pelo financiamento (ou se já quitou integralmente).",
    );
  }

  const podeCombinar = prouniBolsaTipo === "parcial_50" && fiesStatus === "eligible";
  const pdmNotaMinCents = toCents(ed.pe_de_meia_lic_nota_minima_enem);
  const elegivelPdmLic =
    licenciaturaOuPedagogia &&
    !treineiro &&
    mediaEnemCents >= pdmNotaMinCents &&
    notaRedacaoCents > 0n;

  if (podeCombinar) {
    alerts.push(
      "É possível combinar bolsa parcial de 50% do ProUni com financiamento pelo FIES " +
        "para os outros 50% na mesma instituição participante.",
    );
  }
  if (elegivelPdmLic) {
    alerts.push(
      `Nota ENEM >= ${ed.pe_de_meia_lic_nota_minima_enem} em licenciatura: verifique ` +
        "também o Pé-de-Meia Licenciaturas (R$ 1.050,00/mês pela CAPES via " +
        "Sisu/ProUni/FIES presencial).",
    );
  }

  const proximosPassos = [];
  if (prouniStatus === "eligible") {
    proximosPassos.push(
      `Inscrever-se no Portal Acesso Único (ProUni) para bolsa de ${prouniBolsaPct}% ` +
        "dentro do cronograma semestral do MEC.",
    );
  }
  if (fiesStatus === "eligible") {
    if (fiesModalidade === "fies_social") {
      proximosPassos.push(
        "Inscrever-se no Portal Acesso Único na modalidade FIES Social (até 100% " +
          "dos encargos financiados, sem comprovação de renda na CPSA).",
      );
    } else {
      proximosPassos.push(
        "Inscrever-se no FIES pelo Portal Acesso Único e preparar comprovantes de renda " +
          "familiar para validação na CPSA da faculdade.",
      );
    }
  } else if (fiesStatus === "eligible_pending_cadunico") {
    proximosPassos.push(
      "Atualizar ou realizar inscrição no CadÚnico junto ao CRAS antes do edital para " +
        "liberar o FIES Social com até 100% de financiamento.",
    );
  }

  if (proximosPassos.length === 0) {
    proximosPassos.push(
      "Conferir os requisitos pendentes de nota do ENEM ou faixa de renda para o próximo " +
        "edital semestral do MEC.",
    );
  }

  const auditTrail = [
    `Renda familiar bruta: ${formatBrlFromCents(rendaTotalCents)} ÷ ${membros} ` +
      `membro(s) = ${formatBrlFromCents(rendaPcCents)} per capita.`,
    `ProUni: status=${prouniStatus}, bolsa=${prouniBolsaTipo} (${prouniBolsaPct}%), ` +
      `ENEM ${anoEnem} (média ${fromCents(mediaEnemCents)}, redação ${fromCents(notaRedacaoCents)}).`,
    `FIES: status=${fiesStatus}, modalidade=${fiesModalidade}, ` +
      `ate_100=${fiesAte100 ? "True" : "False"}, dispensa_cpsa=${fiesDispensaCpsa ? "True" : "False"}.`,
  ];

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    renda_per_capita: fromCents(rendaPcCents),
    prouni_status: prouniStatus,
    prouni_bolsa_tipo: prouniBolsaTipo,
    prouni_bolsa_percentual: prouniBolsaPct,
    prouni_dispensa_renda_professor: prouniDispensaRenda,
    prouni_motivos: prouniMotivos,
    fies_status: fiesStatus,
    fies_modalidade: fiesModalidade,
    fies_financiamento_ate_100: fiesAte100,
    fies_dispensa_comprovacao_cpsa: fiesDispensaCpsa,
    fies_motivos: fiesMotivos,
    pode_combinar_prouni_parcial_com_fies: podeCombinar,
    elegivel_pe_de_meia_licenciaturas_indicativo: elegivelPdmLic,
    proximos_passos: proximosPassos,
    alerts,
    legal_basis: [ed.legal_basis_prouni, ed.legal_basis_fies],
    audit_trail: auditTrail,
  };
}

export function evaluatePeDeMeiaLicenciaturas(bundle, rawInput, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, referenceDateIso);
  const ed = params.educacao_superior;

  const mediaEnemCents = toCents(rawInput.media_enem ?? "0.00");
  const notaRedacaoCents = toCents(rawInput.nota_redacao ?? "600.00");
  const treineiro = Boolean(rawInput.participou_como_treineiro ?? false);
  const formaIngresso = rawInput.forma_ingresso ?? "sisu";
  const presencial = rawInput.curso_licenciatura_presencial ?? true;
  const duracaoMeses = Math.max(12, Math.min(72, Number(rawInput.duracao_curso_meses ?? 48)));
  const iesHabilitada = rawInput.instituicao_habilitada_mec ?? true;

  const motivos = [];
  const alerts = [];
  if (params.meta.provisional) {
    alerts.push(
      "Tabela normativa provisória para o exercício: aguarda publicação do Edital CAPES 2027.",
    );
  }

  const notaMinCents = toCents(ed.pe_de_meia_lic_nota_minima_enem);
  if (treineiro) {
    motivos.push("Notas obtidas como treineiro no ENEM não são aceitas no Pé-de-Meia Licenciaturas.");
  }
  if (!["sisu", "prouni", "fies"].includes(formaIngresso)) {
    motivos.push("Ingresso precisa ocorrer via Sisu, ProUni ou FIES em edital aderente.");
  }
  if (!presencial) {
    motivos.push("Benefício restrito a cursos presenciais de licenciatura (EAD não elegível).");
  }
  if (mediaEnemCents < notaMinCents) {
    motivos.push(
      `Média no ENEM (${fromCents(mediaEnemCents)}) inferior à nota de corte mínima de ` +
        `${ed.pe_de_meia_lic_nota_minima_enem} pontos.`,
    );
  }
  if (notaRedacaoCents <= 0n) {
    motivos.push("Nota da redação no ENEM precisa ser superior a zero.");
  }
  if (!iesHabilitada) {
    motivos.push(
      "Instituição de Ensino Superior precisa estar habilitada/aderente ao edital CAPES/MEC.",
    );
  }

  const elegivel = motivos.length === 0;
  let meses = 0;
  let bolsaCents = 0n;
  let poupancaCents = 0n;
  let totalMensalCents = 0n;
  let totalLivreCents = 0n;
  let totalPoupancaCents = 0n;
  let totalAcumCents = 0n;
  let status = "ineligible";
  let proximosPassos;

  if (elegivel) {
    meses = Math.min(duracaoMeses, Number(ed.pe_de_meia_lic_max_meses));
    const mesesBig = BigInt(meses);
    bolsaCents = toCents(ed.pe_de_meia_lic_bolsa_mensal);
    poupancaCents = toCents(ed.pe_de_meia_lic_poupanca_mensal);
    totalMensalCents = toCents(ed.pe_de_meia_lic_total_mensal);
    totalLivreCents = bolsaCents * mesesBig;
    totalPoupancaCents = poupancaCents * mesesBig;
    totalAcumCents = totalMensalCents * mesesBig;
    status = "eligible";

    alerts.push("O Pé-de-Meia Licenciaturas não possui limite de renda familiar per capita.");
    alerts.push(
      `A poupança acumulada de ${formatBrlFromCents(poupancaCents)}/mês só é liberada após ` +
        "conclusão do curso e ingresso como docente na rede pública de educação básica em " +
        `até ${ed.pe_de_meia_lic_prazo_ingresso_docencia_anos} anos (sob pena de não saque/ressarcimento em descumprimento).`,
    );
    alerts.push(
      "Seleção e pagamento dependem da adesão no cadastro na Plataforma Freire (CAPES) " +
        "e da disponibilidade orçamentária do edital.",
    );
    if (duracaoMeses > Number(ed.pe_de_meia_lic_max_meses)) {
      alerts.push(
        `O incentivo poupança é limitado ao máximo de ${ed.pe_de_meia_lic_max_meses} ` +
          `mensalidades regulares (duração informada: ${duracaoMeses} meses).`,
      );
    }
    proximosPassos = [
      `Cadastrar currículo na Plataforma Freire da CAPES após matrícula via ${formaIngresso.toUpperCase()} ` +
        "dentro do prazo do edital vigente.",
      "Manter desempenho acadêmico e integralização no prazo regular do curso.",
    ];
  } else {
    proximosPassos = [
      "Verificar os critérios de ingresso federal presencial e nota mínima (>= 650) na próxima edição.",
    ];
  }

  const auditTrail = [
    `Ingresso: ${formaIngresso.toUpperCase()} presencial=${presencial ? "True" : "False"} | ` +
      `ENEM média ${fromCents(mediaEnemCents)} (mínimo ${ed.pe_de_meia_lic_nota_minima_enem}).`,
    `Mensalidade considerada: ${meses} mês(es) x (${formatBrlFromCents(bolsaCents)} bolsa + ` +
      `${formatBrlFromCents(poupancaCents)} poupança = ${formatBrlFromCents(totalMensalCents)}/mês) ` +
      `-> Total ${formatBrlFromCents(totalAcumCents)}.`,
  ];

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    status,
    elegivel,
    meses_beneficio_considerados: meses,
    bolsa_mensal_saque_livre: fromCents(bolsaCents),
    poupanca_mensal_retida: fromCents(poupancaCents),
    total_mensal: fromCents(totalMensalCents),
    total_saque_livre_curso: fromCents(totalLivreCents),
    total_poupanca_acumulada_curso: fromCents(totalPoupancaCents),
    total_acumulado_curso: fromCents(totalAcumCents),
    prazo_ingresso_rede_publica_anos: Number(ed.pe_de_meia_lic_prazo_ingresso_docencia_anos),
    motivos_inelegibilidade: motivos,
    alerts,
    proximos_passos: proximosPassos,
    legal_basis: [ed.legal_basis_pe_de_meia_lic],
    audit_trail: auditTrail,
  };
}

// ---------------------------------------------------------------------------
// 14. Crédito Produtivo, Campo e Mobilidade (PAA, Programa Acredita, Move Brasil)
// ---------------------------------------------------------------------------

export function evaluatePasseLivrePcd(bundle, rawInput = {}, referenceDate = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, resolveRefDateStr(rawInput, referenceDate));
  const pl = params.passe_livre_pcd;

  const possuiDeficienciaPcd = parseBoolDefault(rawInput, "possui_deficiencia_pcd", true);
  const registroReferenciaPcd = parseBoolDefault(rawInput, "registro_referencia_pcd", true);
  const cadunicoAtivo = parseBoolDefault(rawInput, "cadunico_ativo", true);
  const constaApiInss1Sm = parseBoolDefault(rawInput, "consta_api_renda_inss_ate_1sm", false);
  const rendaCents = toCents(rawInput?.renda_familiar_bruta_mensal ?? "0.00");
  if (rendaCents < 0n) {
    throw new Error("Renda familiar bruta mensal não pode ser negativa.");
  }
  const membros = parseIntRange(rawInput?.membros_familia, 1, 1, 30, "membros_familia");
  const modalViagem = rawInput?.modal_viagem || "rodoviario";
  if (!["rodoviario", "ferroviario", "aquaviario"].includes(modalViagem)) {
    throw new Error(`Modal inválido: '${modalViagem}'.`);
  }
  const precisaAcompanhante = parseBoolDefault(rawInput, "precisa_acompanhante", false);
  const atestadoCfm = parseBoolDefault(rawInput, "atestado_acompanhante_medico_cfm", false);
  const acompanhantesCadastrados = parseIntRange(
    rawInput?.acompanhantes_cadastrados,
    0,
    0,
    10,
    "acompanhantes_cadastrados",
  );
  const jaPossuiPasse = parseBoolDefault(rawInput, "ja_possui_passe_livre_ativo", false);

  const smCents = toCents(params.salario_minimo.valor);
  const maxSmFactorCents = toCents(pl.renda_per_capita_max_sm);
  const limitePerCapitaCents = divHalfUpBigInt(smCents * maxSmFactorCents, 100n);
  const rendaPerCapitaCents = divHalfUpBigInt(rendaCents, BigInt(membros));
  const atendeRenda = withinPerCapitaLimit(rendaCents, membros, limitePerCapitaCents);
  const comprovacaoRendaOk = cadunicoAtivo || constaApiInss1Sm;

  const motivos = [];
  const pendencias = [];
  const alerts = [];
  const proximosPassos = [];
  const auditTrail = [
    `Versão ${params.meta.version}: SM = ${formatBrlFromCents(smCents)}; teto per capita = ${formatBrlFromCents(limitePerCapitaCents)}.`,
    `Renda familiar ${formatBrlFromCents(rendaCents)} para ${membros} integrante(s) -> ${formatBrlFromCents(rendaPerCapitaCents)} per capita.`,
  ];

  if (!possuiDeficienciaPcd) {
    motivos.push("Benefício exclusivo para pessoas com deficiência (Lei nº 8.899/1994).");
  }
  if (!atendeRenda) {
    motivos.push(
      `Renda familiar per capita estimada (${formatBrlFromCents(rendaPerCapitaCents)}) supera o limite de 1 SM (${formatBrlFromCents(limitePerCapitaCents)}).`,
    );
  }
  if (precisaAcompanhante && acompanhantesCadastrados > Number(pl.max_acompanhantes_cadastrados)) {
    alerts.push(
      `O cadastro digital permite até ${pl.max_acompanhantes_cadastrados} acompanhantes pré-cadastrados, viajando no máximo ${pl.max_acompanhantes_por_viagem} por trecho.`,
    );
  }

  const acompanhanteOk = precisaAcompanhante && atestadoCfm;
  let status;
  let elegivel;

  if (motivos.length > 0) {
    status = "ineligible";
    elegivel = false;
    proximosPassos.push(
      "Verificar outros benefícios assistenciais ou previdenciários se houver queda futura na renda familiar per capita.",
    );
  } else if (jaPossuiPasse) {
    status = "already_receiving";
    elegivel = true;
    alerts.push(
      `Reservar bilhete gratuito no modal ${modalViagem} com antecedência mínima de ${pl.antecedencia_minima_reserva_horas} horas (mínimo de ${pl.vagas_gratuitas_min_por_veiculo} vagas por veículo/embarcação).`,
    );
    if (precisaAcompanhante && !atestadoCfm) {
      pendencias.push(
        "Necessidade de acompanhante requer atestado emitido por médico no CFM com autenticação gov.br.",
      );
    }
    proximosPassos.push(
      `Acessar o portal digital ${pl.portal_url} com login gov.br para emissão de voucher interestadual.`,
    );
  } else {
    if (!comprovacaoRendaOk) {
      pendencias.push(
        "Ativar/atualizar o CadÚnico no CRAS ou confirmar os dados de renda via API do INSS no pedido digital.",
      );
    }
    if (!registroReferenciaPcd) {
      pendencias.push(
        "Obter o Registro de Referência PcD ou inserir avaliação biopsicossocial/laudo médico no gov.br.",
      );
    }
    if (precisaAcompanhante && !atestadoCfm) {
      pendencias.push(
        "Providenciar atestado médico no CFM (login gov.br) comprovando necessidade de acompanhante em viagem.",
      );
    }

    if (!comprovacaoRendaOk) {
      status = "eligible_pending_cadunico";
    } else if (pendencias.length > 0) {
      status = "eligible_pending_documentation";
    } else {
      status = "eligible";
    }

    elegivel = true;
    alerts.push(
      `Prazo estimado de análise digital pelas Portarias Interministeriais nº 2 e nº 3/2026: até ${pl.prazo_analise_dias} dias.`,
    );
    alerts.push(
      `Direito mínimo de ${pl.vagas_gratuitas_min_por_veiculo} assentos gratuitos por veículo/viagem (${modalViagem}), com reserva até ${pl.antecedencia_minima_reserva_horas}h antes da partida.`,
    );
    proximosPassos.push(
      `Protocolar solicitação em ${pl.portal_url} com conta gov.br (nível prata ou ouro recomendado para integração automática).`,
    );
  }

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    status,
    elegivel_beneficio: elegivel,
    renda_familiar_bruta_mensal: fromCents(rendaCents),
    membros_familia: membros,
    renda_per_capita_estimada: fromCents(rendaPerCapitaCents),
    limite_renda_per_capita: fromCents(limitePerCapitaCents),
    comprovacao_renda_via_cadunico_ou_inss: comprovacaoRendaOk,
    modal_viagem: modalViagem,
    vagas_gratuitas_min_por_veiculo: Number(pl.vagas_gratuitas_min_por_veiculo),
    antecedencia_minima_reserva_horas: Number(pl.antecedencia_minima_reserva_horas),
    acompanhante_direito_habilitado: acompanhanteOk,
    max_acompanhantes_cadastrados: Number(pl.max_acompanhantes_cadastrados),
    max_acompanhantes_por_viagem: Number(pl.max_acompanhantes_por_viagem),
    prazo_analise_dias: Number(pl.prazo_analise_dias),
    portal_solicitacao: pl.portal_url,
    motivos_inelegibilidade: motivos,
    pendencias,
    alerts,
    proximos_passos: proximosPassos,
    audit_trail: auditTrail,
    legal_basis: pl.legal_basis,
  };
}

export function evaluateIsencaoVeiculoPcd(bundle, rawInput = {}, referenceDate = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, resolveRefDateStr(rawInput, referenceDate));
  const iv = params.isencao_veiculo_pcd;

  const tipoDeficiencia = rawInput?.tipo_deficiencia || "fisica";
  if (
    ![
      "fisica",
      "visual_total",
      "visual_monocular",
      "auditiva",
      "intelectual_mental",
      "tea",
    ].includes(tipoDeficiencia)
  ) {
    throw new Error(`Tipo de deficiência inválido: '${tipoDeficiencia}'.`);
  }
  const grauLeveOuTea1 = parseBoolDefault(rawInput, "grau_leve_ou_tea_nivel_1", false);
  const tipoCondutor = rawInput?.tipo_condutor || "condutor";
  if (!["condutor", "nao_condutor"].includes(tipoCondutor)) {
    throw new Error(`Tipo de condutor inválido: '${tipoCondutor}'.`);
  }
  const possuiLaudo = parseBoolDefault(rawInput, "possui_laudo_medico_pcd", true);
  if (
    rawInput?.preco_publico_veiculo === undefined ||
    rawInput?.preco_publico_veiculo === null ||
    rawInput?.preco_publico_veiculo === ""
  ) {
    throw new Error("preco_publico_veiculo é obrigatório.");
  }
  const precoPublicoCents = toCents(rawInput.preco_publico_veiculo);
  if (precoPublicoCents <= 0n) {
    throw new Error("preco_publico_veiculo deve ser maior que zero.");
  }
  const custoAdaptacaoCents = toCents(rawInput?.custo_adaptacao_veicular ?? "0.00");
  if (custoAdaptacaoCents < 0n) {
    throw new Error("custo_adaptacao_veicular não pode ser negativo.");
  }
  const fabricacaoNacional = parseBoolDefault(rawInput, "fabricacao_nacional", true);
  const numeroPortas = parseIntRange(rawInput?.numero_portas, 4, 2, 6, "numero_portas");
  const financiamentoBancario = parseBoolDefault(rawInput, "financiamento_bancario", false);
  const potenciaCv = parseIntRange(rawInput?.potencia_cv, 110, 1, 1000, "potencia_cv");
  const jaUsouIof = parseBoolDefault(rawInput, "ja_utilizou_isencao_iof", false);
  const rawMesesUltima = rawInput?.meses_desde_ultima_aquisicao_com_isencao;
  const mesesUltima =
    rawMesesUltima === undefined || rawMesesUltima === null || rawMesesUltima === ""
      ? null
      : parseIntRange(rawMesesUltima, 0, 0, 600, "meses_desde_ultima_aquisicao_com_isencao");
  const perdaTotalOuFurto = parseBoolDefault(
    rawInput,
    "teve_perda_total_ou_furto_veiculo_anterior",
    false,
  );

  const precoConsideradoCents =
    precoPublicoCents > custoAdaptacaoCents ? precoPublicoCents - custoAdaptacaoCents : 0n;
  const tetoPrecoCents = toCents(iv.teto_preco_veiculo);
  const limiteParcelaFedCents = toCents(iv.limite_parcela_beneficio_federal);
  const tetoIsCents = toCents(iv.teto_imposto_seletivo);
  const intervaloAnos = Number(iv.intervalo_aquisicao_anos);
  const intervaloMeses = intervaloAnos * 12;

  const motivos = [];
  const pendencias = [];
  const alerts = [];
  const proximosPassos = [];
  const auditTrail = [
    `Regime federal vigente (${params.meta.version}): ${iv.regime_federal}.`,
    `Preço público ${formatBrlFromCents(precoPublicoCents)} - adaptação ${formatBrlFromCents(custoAdaptacaoCents)} = ${formatBrlFromCents(precoConsideradoCents)} (teto ${formatBrlFromCents(tetoPrecoCents)}).`,
  ];

  if (!fabricacaoNacional && Boolean(iv.exige_fabricacao_nacional)) {
    motivos.push(
      "A isenção federal de veículo PcD exige fabricação nacional (ou origem equiparada por acordo internacional reconhecido pela Receita Federal).",
    );
  }
  if (numeroPortas < Number(iv.min_portas_veiculo)) {
    motivos.push(
      `O automóvel precisa ter no mínimo ${iv.min_portas_veiculo} portas, incluindo o acesso ao porta-malas.`,
    );
  }
  if (precoConsideradoCents > tetoPrecoCents) {
    motivos.push(
      `Valor considerado do veículo (${formatBrlFromCents(precoConsideradoCents)}) supera o teto legal federal de ${formatBrlFromCents(tetoPrecoCents)}.`,
    );
  }
  if (mesesUltima !== null && mesesUltima < intervaloMeses && !perdaTotalOuFurto) {
    motivos.push(
      `Carência de ${intervaloAnos} anos (${intervaloMeses} meses) desde a última aquisição com isenção não cumprida, salvo perda total/furto/roubo.`,
    );
  }

  const reforma = iv.regime_federal === "reforma_tributaria_lc214";
  const tributoPrincipal = reforma
    ? "CBS e IBS (alíquota zero até R$ 100 mil) + Imposto Seletivo (zero até R$ 200 mil)"
    : "IPI (isenção integral até R$ 200 mil - Lei nº 8.989/1995)";

  let status;
  let elegivelFederal;
  let parcelaIsentaCents = 0n;
  let parcelaExcedenteCents = 0n;
  let elegivelIs = false;
  let elegivelIof = false;

  if (motivos.length > 0) {
    status = "ineligible";
    elegivelFederal = false;
    proximosPassos.push(
      `Ajustar modelo para veículo nacional >= 4 portas dentro do teto de ${formatBrlFromCents(tetoPrecoCents)} ou aguardar o prazo de ${intervaloAnos} anos.`,
    );
  } else {
    elegivelFederal = true;
    if (!possuiLaudo) {
      status = "eligible_pending_documentation";
      pendencias.push(
        "Providenciar laudo médico PcD conforme padrão da Receita Federal (SISEN) para protocolo do pedido.",
      );
    } else {
      status = "eligible";
    }

    parcelaIsentaCents =
      precoConsideradoCents <= limiteParcelaFedCents ? precoConsideradoCents : limiteParcelaFedCents;
    if (reforma && precoConsideradoCents > limiteParcelaFedCents) {
      parcelaExcedenteCents = precoConsideradoCents - limiteParcelaFedCents;
      alerts.push(
        `Na LC nº 214/2025 (redação LC nº 227/2026), a alíquota zero de CBS/IBS incide até ${formatBrlFromCents(limiteParcelaFedCents)}; a parcela excedente de ${formatBrlFromCents(parcelaExcedenteCents)} é tributada normalmente, mantendo Imposto Seletivo zerado até ${formatBrlFromCents(tetoIsCents)}.`,
      );
    }

    elegivelIs = reforma && precoConsideradoCents <= tetoIsCents;
    const iofMaxCv = Number(iv.iof_potencia_max_cv);
    elegivelIof =
      financiamentoBancario &&
      tipoDeficiencia === "fisica" &&
      potenciaCv <= iofMaxCv &&
      !jaUsouIof;

    if (financiamentoBancario && !elegivelIof) {
      if (tipoDeficiencia !== "fisica") {
        alerts.push(
          "Isenção de IOF (Lei nº 8.383/1991, art. 72, IV) aplica-se apenas a deficiência física; não abrange esta categoria.",
        );
      } else if (potenciaCv > iofMaxCv) {
        alerts.push(
          `Isenção de IOF não aplicada: potência de ${potenciaCv} cv excede o teto legal de ${iofMaxCv} cv.`,
        );
      } else if (jaUsouIof) {
        alerts.push(
          "Isenção de IOF não aplicada: benefício federal concedido apenas 1 vez na vida.",
        );
      }
    }

    if (grauLeveOuTea1 && Boolean(iv.inclui_deficiencia_leve_e_tea_nivel_1)) {
      alerts.push(
        "Deficiência de grau leve e TEA nível 1 contemplados na isenção federal conforme julgamento do STF nas ADIs nº 7.779 e nº 7.790.",
      );
    }
    if (!iv.exige_adaptacao_veicular) {
      alerts.push(
        "Não se exige adaptação veicular ou restrição na CNH para fruição da isenção federal (LC nº 227/2026 e jurisprudência do STJ).",
      );
    }
    alerts.push(
      `Carta de autorização federal tem validade de ${iv.validade_carta_autorizacao_dias} dias após emissão no SISEN.`,
    );
    proximosPassos.push(
      "Protocolar requerimento no sistema SISEN da Receita Federal com conta gov.br antes do faturamento do veículo na concessionária.",
    );
  }

  const icmsTotalCents = toCents(iv.icms_ref_teto_isencao_total);
  const icmsParcialCents = toCents(iv.icms_ref_teto_isencao_parcial);
  let icmsRef;
  if (precoConsideradoCents <= icmsTotalCents) {
    icmsRef = "isencao_total_ate_70k";
  } else if (precoConsideradoCents <= icmsParcialCents) {
    icmsRef = "isencao_parcial_ate_70k";
  } else {
    icmsRef = "fora_do_teto_nacional";
  }

  let avisoUf =
    `ICMS (Convênio ICMS nº 38/2012 prorrogado pelo nº 133/2026 até ${iv.icms_convenio_vigente_ate}: ` +
    `referência nacional até ${formatBrlFromCents(icmsTotalCents)} integral e ${formatBrlFromCents(icmsParcialCents)} parcial) ` +
    "e IPVA dependem da legislação de cada estado (UF). Verifique as regras da SEFAZ e DETRAN locais.";
  if (tipoDeficiencia === "auditiva" || tipoDeficiencia === "visual_monocular") {
    avisoUf += ` Atenção: a inclusão de '${tipoDeficiencia}' no ICMS e IPVA varia significativamente entre UFs.`;
  }

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    regime_federal: iv.regime_federal,
    status,
    elegivel_tributo_federal: elegivelFederal,
    tributo_federal_principal: tributoPrincipal,
    preco_publico_veiculo: fromCents(precoPublicoCents),
    custo_adaptacao_veicular: fromCents(custoAdaptacaoCents),
    preco_veiculo_considerado: fromCents(precoConsideradoCents),
    teto_preco_veiculo: fromCents(tetoPrecoCents),
    limite_parcela_beneficio_federal: fromCents(limiteParcelaFedCents),
    parcela_base_beneficio_federal_isenta: fromCents(parcelaIsentaCents),
    parcela_excedente_tributada_cbs_ibs: fromCents(parcelaExcedenteCents),
    elegivel_isencao_imposto_seletivo: elegivelIs,
    elegivel_isencao_iof: elegivelIof,
    validade_carta_autorizacao_dias: Number(iv.validade_carta_autorizacao_dias),
    intervalo_aquisicao_anos: intervaloAnos,
    icms_referencia_enquadramento: icmsRef,
    icms_ref_teto_isencao_total: fromCents(icmsTotalCents),
    icms_ref_teto_isencao_parcial: fromCents(icmsParcialCents),
    icms_convenio_vigente_ate: iv.icms_convenio_vigente_ate,
    aviso_estadual_icms_ipva: avisoUf,
    motivos_inelegibilidade: motivos,
    pendencias,
    alerts,
    proximos_passos: proximosPassos,
    audit_trail: auditTrail,
    legal_basis: iv.legal_basis,
  };
}

export function evaluateCnhSocial(bundle, rawInput = {}, referenceDate = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, resolveRefDateStr(rawInput, referenceDate));
  const cs = params.cnh_social;

  if (rawInput?.idade === undefined || rawInput?.idade === null || rawInput?.idade === "") {
    throw new Error("idade é obrigatória.");
  }
  const idade = parseIntRange(rawInput.idade, 0, 0, 120, "idade");
  const sabeLerEscrever = parseBoolDefault(rawInput, "sabe_ler_e_escrever", true);
  const cadunicoAtivo = parseBoolDefault(rawInput, "cadunico_ativo", true);
  const rendaCents = toCents(rawInput?.renda_familiar_bruta_mensal ?? "0.00");
  if (rendaCents < 0n) {
    throw new Error("Renda familiar bruta mensal não pode ser negativa.");
  }
  const membros = parseIntRange(rawInput?.membros_familia, 1, 1, 30, "membros_familia");
  const modalidade = rawInput?.modalidade_pretendida || "primeira_habilitacao_a_b";
  if (!["primeira_habilitacao_a_b", "adicao_ou_mudanca_categoria"].includes(modalidade)) {
    throw new Error(`Modalidade CNH Social inválida: '${modalidade}'.`);
  }
  const possuiCpfRegular = parseBoolDefault(rawInput, "possui_cpf_regular", true);
  const aptoToxicologico = parseBoolDefault(rawInput, "apto_exame_toxicologico", true);
  const editalDetranAberto = parseBoolDefault(rawInput, "edital_detran_uf_aberto", false);

  const smCents = toCents(params.salario_minimo.valor);
  const limitePerCapitaCents = divHalfUpBigInt(
    smCents * toCents(cs.renda_per_capita_max_sm),
    100n,
  );
  const limiteFamiliarTotalCents = divHalfUpBigInt(
    smCents * toCents(cs.renda_familiar_total_max_sm),
    100n,
  );
  const rendaPerCapitaCents = divHalfUpBigInt(rendaCents, BigInt(membros));

  const atendePerCapita = withinPerCapitaLimit(rendaCents, membros, limitePerCapitaCents);
  const atendeFamiliarTotal = rendaCents <= limiteFamiliarTotalCents;
  const atendeRenda = atendePerCapita || atendeFamiliarTotal;

  const toxicologicoObrigatorio =
    Boolean(cs.exige_toxicologico_primeira_cnh_ab) && modalidade === "primeira_habilitacao_a_b";

  const avisoEstadual =
    "Critério federal atendido como piso nacional; contudo, a seleção de vagas, prazos e " +
    "critérios complementares de prioridade dependem de edital aberto pelo Detran de " +
    "cada UF (custeio com receitas de multas de trânsito - CTB art. 320).";

  const motivos = [];
  const pendencias = [];
  const alerts = [];
  const proximosPassos = [];
  const auditTrail = [
    `Versão ${params.meta.version}: piso CadÚnico até ${formatBrlFromCents(limitePerCapitaCents)} per capita ou ${formatBrlFromCents(limiteFamiliarTotalCents)} totais.`,
    `Renda informada: ${formatBrlFromCents(rendaCents)} para ${membros} integrante(s) -> ${formatBrlFromCents(rendaPerCapitaCents)} per capita.`,
  ];

  const idadeMin = Number(cs.idade_minima_anos);
  if (idade < idadeMin) {
    motivos.push(
      `Idade (${idade} anos) inferior à mínima legal de ${idadeMin} anos (CTB art. 140).`,
    );
  }
  if (Boolean(cs.exige_alfabetizacao) && !sabeLerEscrever) {
    motivos.push("CTB art. 140 exige saber ler e escrever para obter habilitação.");
  }
  if (!atendeRenda) {
    motivos.push(
      `Renda familiar (${formatBrlFromCents(rendaCents)}; per capita ${formatBrlFromCents(rendaPerCapitaCents)}) supera os limites federais do CadÚnico (${formatBrlFromCents(limitePerCapitaCents)} per capita ou ${formatBrlFromCents(limiteFamiliarTotalCents)} totais).`,
    );
  }
  if (toxicologicoObrigatorio && !aptoToxicologico) {
    motivos.push(
      "Exame toxicológico com resultado negativo é obrigatório para 1ª habilitação nas categorias A ou B (CTB art. 148-A, § 10, incluído pela Lei nº 15.153/2025).",
    );
  }

  let status;
  let elegivelFederal;

  if (motivos.length > 0) {
    status = "ineligible";
    elegivelFederal = false;
    proximosPassos.push(
      "Regularizar os requisitos do CTB ou verificar outras modalidades após atingir o enquadramento legal.",
    );
  } else {
    elegivelFederal = true;
    if (Boolean(cs.exige_cadunico_ativo) && !cadunicoAtivo) {
      pendencias.push("Manter ou ativar inscrição no CadÚnico junto ao CRAS.");
    }
    if (!possuiCpfRegular) {
      pendencias.push("Regularizar a situação cadastral do CPF na Receita Federal.");
    }
    if (Boolean(cs.execucao_estadual_depende_edital_detran) && !editalDetranAberto) {
      pendencias.push(
        "Aguardar publicação/abertura do edital estadual da CNH Social no Detran da sua UF para inscrição oficial.",
      );
    }

    if (Boolean(cs.exige_cadunico_ativo) && !cadunicoAtivo) {
      status = "eligible_pending_cadunico";
    } else if (pendencias.length > 0) {
      status = "eligible_pending_documentation";
    } else {
      status = "eligible";
    }

    if (toxicologicoObrigatorio) {
      alerts.push(
        "Para 1ª CNH categorias A ou B, a Lei nº 15.153/2025 passou a exigir exame toxicológico (CTB art. 148-A, § 10).",
      );
    }
    alerts.push(`Fonte legal de financiamento: ${cs.fonte_custeio}.`);
    proximosPassos.push(
      "Acompanhar o portal oficial do Detran do seu estado e verificar se o edital local prevê critérios extras de desempate.",
    );
  }

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    status,
    elegivel_criterio_federal_base: elegivelFederal,
    depende_edital_detran_uf: Boolean(cs.execucao_estadual_depende_edital_detran),
    edital_detran_uf_aberto: editalDetranAberto,
    renda_familiar_bruta_mensal: fromCents(rendaCents),
    membros_familia: membros,
    renda_per_capita_estimada: fromCents(rendaPerCapitaCents),
    limite_per_capita_cadunico: fromCents(limitePerCapitaCents),
    limite_familiar_total_cadunico: fromCents(limiteFamiliarTotalCents),
    exame_toxicologico_obrigatorio: toxicologicoObrigatorio,
    fonte_custeio_federal: cs.fonte_custeio,
    aviso_execucao_estadual: avisoEstadual,
    motivos_inelegibilidade: motivos,
    pendencias,
    alerts,
    proximos_passos: proximosPassos,
    audit_trail: auditTrail,
    legal_basis: cs.legal_basis,
  };
}

export function evaluateSeguroDefeso(bundle, rawInput = {}, referenceDate = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, resolveRefDateStr(rawInput, referenceDate));
  const sd = params.seguro_defeso;

  const pescadorExclusivo = parseBoolDefault(rawInput, "pescador_artesanal_exclusivo", true);
  const rgpMeses = parseIntRange(
    rawInput?.rgp_ativo_homologado_meses,
    12,
    0,
    600,
    "rgp_ativo_homologado_meses",
  );
  const mesesVendaOuGps = parseIntRange(
    rawInput?.meses_comprovacao_venda_ou_gps_12m,
    6,
    0,
    12,
    "meses_comprovacao_venda_ou_gps_12m",
  );
  const cadunicoAtivo = parseBoolDefault(rawInput, "cadunico_ativo", true);
  const biometriaRegular = parseBoolDefault(rawInput, "biometria_regular", true);
  const reapRegular = parseBoolDefault(rawInput, "reap_regular", true);
  const municipioCoberto = parseBoolDefault(rawInput, "municipio_coberto_pelo_defeso", true);
  const calendarioUfConfirmado = parseBoolDefault(
    rawInput,
    "calendario_defeso_uf_confirmado",
    false,
  );
  const recebeOutroBeneficio = parseBoolDefault(rawInput, "recebe_outro_beneficio_continuado", false);
  const beneficioCumulavel = parseBoolDefault(
    rawInput,
    "beneficio_cumulavel_pensao_ou_acidente",
    false,
  );
  const possuiOutraRenda = parseBoolDefault(rawInput, "possui_outra_fonte_renda", false);
  const duracaoEstimada = parseIntRange(
    rawInput?.meses_duracao_defeso_estimada,
    4,
    1,
    12,
    "meses_duracao_defeso_estimada",
  );
  const rawDiasRel = rawInput?.dias_relativos_ao_inicio_defeso;
  const diasRelativos =
    rawDiasRel === undefined
      ? 0
      : rawDiasRel === null || rawDiasRel === ""
        ? null
        : parseIntRange(rawDiasRel, 0, -180, 365, "dias_relativos_ao_inicio_defeso");

  const smCents = toCents(params.salario_minimo.valor);
  const valorParcelaCents = divHalfUpBigInt(smCents * toCents(sd.valor_parcela_sm), 100n);
  const maxParcelas = Number(sd.max_parcelas_anuais);
  let parcelasEstimadas = Math.min(duracaoEstimada, maxParcelas);
  let valorTotalCents = valorParcelaCents * BigInt(parcelasEstimadas);

  const diasAntes = Number(sd.prazo_pedido_dias_antes_inicio);
  const diasApos = Number(sd.prazo_pedido_dias_apos_inicio);
  const dentroJanela =
    diasRelativos === null ? true : -diasAntes <= diasRelativos && diasRelativos <= diasApos;

  const avisoCalendario =
    "Os períodos exatos de defeso ou piracema dependem de portaria específica para a " +
    "espécie, estado (UF) e bacia hidrográfica. Confirme a vigência local antes de " +
    "protocolar o requerimento.";

  const motivos = [];
  const pendencias = [];
  const alerts = [];
  const proximosPassos = [];
  const auditTrail = [
    `Versão ${params.meta.version}: parcela = ${formatBrlFromCents(valorParcelaCents)} (1 SM), máximo anual de ${maxParcelas} parcelas (Lei nº 15.399/2026).`,
    `Gestão operacional federal atribuída ao ${sd.orgao_gestor} (Lei nº 15.265/2025).`,
  ];

  const rgpMin = Number(sd.meses_minimos_rgp_homologado);
  const vendasMin = Number(sd.meses_comprovacao_venda_ou_gps_min);
  const janelaApuracao = Number(sd.janela_apuracao_meses);

  if (!pescadorExclusivo) {
    motivos.push(
      "O Seguro-Defeso exige dedicação exclusiva à pesca artesanal, sem vínculo empregatício contínuo.",
    );
  }
  if (possuiOutraRenda) {
    motivos.push("Benefício vedado a quem possui outra fonte de renda diversa da pesca artesanal.");
  }
  if (recebeOutroBeneficio && !beneficioCumulavel) {
    motivos.push(
      "Não cumulável com outro benefício previdenciário ou assistencial continuado, exceto pensão por morte ou auxílio-acidente.",
    );
  }
  if (rgpMeses < rgpMin) {
    motivos.push(
      `RGP ativo e homologado há ${rgpMeses} mês(es), abaixo do mínimo legal de ${rgpMin} meses.`,
    );
  }
  if (mesesVendaOuGps < vendasMin) {
    motivos.push(
      `Comprovação de venda de pescado ou GPS em ${mesesVendaOuGps} mês(es), abaixo do mínimo de ${vendasMin} meses nos últimos ${janelaApuracao} meses.`,
    );
  }
  if (!municipioCoberto) {
    motivos.push(
      "O município de residência/atuação precisa constar da portaria de defeso da respectiva área pesqueira.",
    );
  }
  if (!dentroJanela) {
    motivos.push(
      `Requerimento fora da janela legal: de ${diasAntes} dias antes até ${diasApos} dias após o início do defeso.`,
    );
  }

  let status;
  let elegivelFederal;

  if (motivos.length > 0) {
    status = "ineligible";
    elegivelFederal = false;
    parcelasEstimadas = 0;
    valorTotalCents = 0n;
    proximosPassos.push(
      "Regularizar o RGP, os recolhimentos previdenciários (GPS/venda de pescado) ou verificar a janela oficial do defeso.",
    );
  } else {
    elegivelFederal = true;
    if (Boolean(sd.exige_cadunico_ativo_sem_teto_renda) && !cadunicoAtivo) {
      pendencias.push(
        "Ativar inscrição no CadÚnico no CRAS (exigida pela Lei nº 15.399/2026, sem teto de renda para pescador artesanal).",
      );
    }
    if (Boolean(sd.exige_biometria) && !biometriaRegular) {
      pendencias.push("Regularizar validação biométrica para desbloqueio do benefício.");
    }
    if (Boolean(sd.exige_reap) && !reapRegular) {
      pendencias.push(
        "Entregar ou regularizar o Relatório de Exercício da Atividade Pesqueira (REAP).",
      );
    }
    if (!calendarioUfConfirmado) {
      pendencias.push(
        "Confirmar a portaria vigente de defeso/piracema na sua UF, espécie e bacia hidrográfica.",
      );
    }

    if (Boolean(sd.exige_cadunico_ativo_sem_teto_renda) && !cadunicoAtivo) {
      status = "eligible_pending_cadunico";
    } else if (pendencias.length > 0) {
      status = "eligible_pending_documentation";
    } else {
      status = "eligible";
    }

    if (duracaoEstimada > maxParcelas) {
      alerts.push(
        `Duração informada de ${duracaoEstimada} meses supera o teto anual de ${maxParcelas} parcelas instituído pela Lei nº 15.399/2026.`,
      );
    }
    alerts.push(
      `Conforme Lei nº 15.265/2025 (art. 37), a operacionalização do Seguro-Defeso compete ao ${sd.orgao_gestor}.`,
    );
    alerts.push(
      "A exigência de CadÚnico pela Lei nº 15.399/2026 é cadastral e não impõe limite máximo de renda familiar.",
    );
    proximosPassos.push(
      `Solicitar via ${sd.orgao_gestor} entre ${diasAntes} dias antes e ${diasApos} dias após o início do defeso local.`,
    );
  }

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    status,
    elegivel_criterio_federal_base: elegivelFederal,
    calendario_defeso_uf_confirmado: calendarioUfConfirmado,
    valor_parcela_mensal: fromCents(valorParcelaCents),
    parcelas_estimadas: parcelasEstimadas,
    max_parcelas_anuais: maxParcelas,
    valor_total_estimado: fromCents(valorTotalCents),
    dentro_janela_requerimento: dentroJanela,
    orgao_gestor: sd.orgao_gestor,
    aviso_calendario_regional: avisoCalendario,
    motivos_inelegibilidade: motivos,
    pendencias,
    alerts,
    proximos_passos: proximosPassos,
    audit_trail: auditTrail,
    legal_basis: sd.legal_basis,
  };
}

// ---------------------------------------------------------------------------
// Juizados Especiais Cíveis (Lei nº 9.099/1995)
// ---------------------------------------------------------------------------
