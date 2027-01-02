import {
  evaluateAbonoSalarial,
  evaluateAcredita,
  evaluateCnhSocial,
  evaluateComparadorCltPj,
  evaluateDecimoTerceiro,
  evaluateFerias,
  evaluateFgtsSaqueAniversario,
  evaluateIncapacidadeTemporaria,
  evaluateInssRetirement,
  evaluateIsencaoVeiculoPcd,
  evaluateMcmv,
  evaluateMei,
  evaluateMoveBrasil,
  evaluatePaa,
  evaluatePasseLivrePcd,
  evaluatePeDeMeiaLicenciaturas,
  evaluatePensaoMorte,
  evaluatePronaf,
  evaluateProuniFies,
  evaluateReformaCasaBrasil,
  evaluateRescisaoClt,
  evaluateSalarioLiquido,
  evaluateSalarioMaternidade,
  evaluateSeguroDefeso,
  evaluateSeguroDesemprego,
  loadParams,
  runCheckup,
  simulateBolsaFamiliaJobTransition,
} from "./engine.js";
import {
  evaluateAnacVoo,
  evaluateAnatelTelecom,
  evaluateAneelEnergia,
  evaluateAnsPlanoSaude,
  evaluateCdc,
  loadConsumidorParams,
} from "./engines/consumidor.js";
import {
  evaluateFarmaciaPopularSaude,
  evaluateFaltaSus,
  evaluateRenameComponente,
  loadSaudeParams,
} from "./engines/saude.js";
import {
  consultarInstituicaoBcbRdr,
  evaluateJurosBancarios,
  evaluateNegativacaoSpcSerasa,
  evaluatePixMedBanco,
  evaluateRotativoConsignado,
  evaluateSuperendividamento,
  loadFinanceiroParams,
} from "./engines/financeiro.js";
import {
  evaluateCashbackReforma,
  evaluateIrDoencaGrave,
  evaluateIrpfAnual,
} from "./engines/tributario.js";
import {
  evaluateGratuidadeAcesso,
  evaluatePensaoAlimenticia,
} from "./engines/justica.js";
import {
  evaluateAdicionaisClt,
  evaluateDistratoImovel,
  evaluateEmpregadoDomestico,
  evaluateInquilinato,
} from "./engines/contratos_trabalho.js";
import {
  evaluateOnibusAntt,
  evaluatePrioridadesMeiaEntrada,
  evaluateTransitoCtb,
} from "./engines/mobilidade_cidadania.js";
import { containsPiiInInput as coreContainsPiiInInput } from "./vendor/ecobr/pii-guard.js";

export function containsPiiInInput(value, seen = new Set(), opts = {}) {
  return coreContainsPiiInInput(value, seen, opts);
}

function sanitizeJsonValue(val) {
  if (typeof val === "bigint") return String(val);
  if (val === null || val === undefined || typeof val !== "object") return val;
  if (Array.isArray(val)) return val.map(sanitizeJsonValue);
  const out = {};
  for (const [k, v] of Object.entries(val)) {
    out[k] = sanitizeJsonValue(v);
  }
  return out;
}

function normalizeRefDate(raw) {
  if (typeof raw !== "string") return null;
  const trimmed = raw.trim();
  return /^\d{4}-\d{2}-\d{2}$/.test(trimmed) ? trimmed : null;
}

function synthesizeHouseholdProfile(inp = {}) {
  if (Array.isArray(inp.membros) && inp.membros.length > 0) {
    return inp;
  }
  const n = Math.min(Math.max(Number(inp.numero_membros ?? inp.num_pessoas ?? 3) || 3, 1), 15);
  const rendaTotal = Number(inp.renda_familiar_mensal ?? inp.renda_atual ?? 600) || 0;
  const membros = [{ idade: 30, renda_mensal: rendaTotal.toFixed(2) }];
  for (let i = 1; i < n; i += 1) {
    membros.push({ idade: i === 1 && n >= 3 ? 6 : 28, renda_mensal: "0.00" });
  }
  return {
    cadunico_inscrito: inp.cadunico_inscrito === undefined ? true : Boolean(inp.cadunico_inscrito),
    cadunico_meses_desde_atualizacao: Number(inp.cadunico_meses_desde_atualizacao ?? 3),
    recebe_bolsa_familia_atualmente: Boolean(inp.recebe_bolsa_familia_atualmente ?? true),
    bolsa_familia_coorte_protecao: inp.coorte_protecao || inp.bolsa_familia_coorte_protecao || "post_2025_07",
    consumo_energia_kwh_mes: inp.consumo_energia_kwh_mes ?? 75,
    consumo_agua_m3_mes: inp.consumo_agua_m3_mes ?? 8,
    membros,
  };
}

export const WEBMCP_SLUG_TOOLS = {
  "bolsa-familia": [
    {
      name: "simular_checkup_familiar",
      title: "Check-up Familiar (11 Programas)",
      categoria: "Assistência & Família",
      description:
        "Avalia elegibilidade e valores em 11 programas sociais federais (Bolsa Família, BPC/LOAS, Tarifa Social de Energia e Água, Gás do Povo, Pé-de-Meia, ID Jovem, Farmácia Popular etc.) sem PII.",
      inputSchema: {
        type: "object",
        properties: {
          numero_membros: { type: "integer", minimum: 1, maximum: 15, description: "Quantidade de moradores da casa (ou envie `membros`)." },
          renda_familiar_mensal: { type: "number", minimum: 0, description: "Renda bruta familiar mensal total em R$." },
          cadunico_inscrito: { type: "boolean", description: "Família inscrita no CadÚnico atualizado (padrão true)." },
          membros: { type: "array", description: "Opcional: lista detalhada {idade, renda_mensal, pcd, gestante, estudante}." },
          data_referencia: { type: "string", description: "Opcional YYYY-MM-DD." },
        },
      },
      run: (inp, bundles, refDate) => runCheckup(bundles.social, synthesizeHouseholdProfile(inp), refDate),
    },
  ],
  emprego: [
    {
      name: "simular_emprego_bolsa_familia",
      title: "Emprego x Bolsa Família",
      categoria: "Assistência & Família",
      description:
        "Simula impacto de assinar carteira CLT sobre o Bolsa Família (Regra de Proteção e ganho líquido total).",
      inputSchema: {
        type: "object",
        properties: {
          numero_membros: { type: "integer", minimum: 1, maximum: 15 },
          renda_familiar_mensal: { type: "number", minimum: 0, description: "Renda mensal atual antes do emprego." },
          salario_bruto_proposto: { type: "number", minimum: 0, description: "Salário bruto CLT proposto." },
          coorte_protecao: { type: "string", enum: ["post_2025_07", "pre_2025_07"] },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        simulateBolsaFamiliaJobTransition(
          bundles.social,
          synthesizeHouseholdProfile(inp),
          inp.salario_bruto_proposto ?? inp.salario_clt ?? "2200.00",
          refDate,
          inp.coorte_protecao ?? null,
        ),
    },
  ],
  mcmv: [
    {
      name: "simular_mcmv",
      title: "Minha Casa, Minha Vida",
      categoria: "Moradia & Imóveis",
      description: "Enquadra renda nas Faixas 1–4 do MCMV e estima subsídio, teto de imóvel, juros e parcela.",
      inputSchema: {
        type: "object",
        properties: {
          area: { type: "string", enum: ["urbana", "rural"] },
          regiao: { type: "string", enum: ["norte", "nordeste", "centro_oeste", "sudeste", "sul"] },
          renda_familiar_bruta_mensal: { type: "number", minimum: 0 },
          renda_familiar_bruta_anual: { type: "number", minimum: 0 },
          valor_imovel: { type: "number", minimum: 1 },
          valor_entrada_e_fgts: { type: "number", minimum: 0 },
          prazo_meses: { type: "integer", minimum: 12, maximum: 420 },
          cotista_fgts_36_meses: { type: "boolean" },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateMcmv(
          bundles.social,
          {
            area: "urbana",
            regiao: "sudeste",
            renda_familiar_bruta_mensal: "4500.00",
            valor_imovel: "250000.00",
            valor_entrada_e_fgts: "25000.00",
            prazo_meses: 360,
            ...inp,
          },
          refDate,
        ),
    },
  ],
  "reforma-casa-brasil": [
    {
      name: "simular_reforma_casa_brasil",
      title: "Reforma Casa Brasil",
      categoria: "Moradia & Imóveis",
      description: "Verifica enquadramento, juros e prestação no programa Reforma Casa Brasil (Faixas 1 e 2 / Classe Média).",
      inputSchema: {
        type: "object",
        properties: {
          renda_familiar_bruta_mensal: { type: "number", minimum: 0 },
          valor_credito_solicitado: { type: "number", minimum: 0 },
          prazo_meses: { type: "integer", minimum: 1, maximum: 120 },
          idade_anos: { type: "integer", minimum: 18, maximum: 100 },
          quantidade_servicos_selecionados: { type: "integer", minimum: 1, maximum: 12 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateReformaCasaBrasil(
          bundles.social,
          {
            renda_familiar_bruta_mensal: "3200.00",
            valor_credito_solicitado: "15000.00",
            prazo_meses: 36,
            idade_anos: 38,
            quantidade_servicos_selecionados: 2,
            ...inp,
          },
          refDate,
        ),
    },
  ],
  inquilinato: [
    {
      name: "simular_inquilinato",
      title: "Lei do Inquilinato",
      categoria: "Moradia & Imóveis",
      description: "Calcula multa proporcional de saída, teto de caução em dinheiro, garantias permitidas e rateio de despesas condominiais.",
      inputSchema: {
        type: "object",
        properties: {
          cenario: {
            type: "string",
            enum: ["multa_rescisao", "garantia_e_caucao", "despesas_e_benfeitorias", "retomada_e_reajuste"],
          },
          valor_aluguel: { type: "number", minimum: 0 },
          prazo_contrato_meses: { type: "integer", minimum: 1 },
          meses_cumpridos: { type: "integer", minimum: 0 },
          caucao_dinheiro_meses: { type: "number", minimum: 0 },
          numero_garantias_exigidas: { type: "integer", minimum: 1 },
          tipo_despesa: {
            type: "string",
            enum: ["extraordinaria_obra_estrutura_fundo_reserva", "ordinaria_consumo_limpeza_portaria"],
          },
          valor_despesa_questionada: { type: "number", minimum: 0 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateInquilinato(
          bundles.social,
          {
            cenario: "multa_rescisao",
            valor_aluguel: "2000.00",
            prazo_contrato_meses: 30,
            meses_cumpridos: 12,
            caucao_dinheiro_meses: "3.00",
            numero_garantias_exigidas: 1,
            tipo_despesa: "extraordinaria_obra_estrutura_fundo_reserva",
            valor_despesa_questionada: "0.00",
            ...inp,
          },
          refDate,
        ),
    },
  ],
  "distrato-imovel": [
    {
      name: "simular_distrato_imovel",
      title: "Distrato de Imóvel na Planta",
      categoria: "Moradia & Imóveis",
      description: "Calcula valor a restituir, teto legal de retenção (25%/50%), arrependimento em 7 dias e multa por atraso de obra.",
      inputSchema: {
        type: "object",
        properties: {
          motivo_rescisao: {
            type: "string",
            enum: ["desistencia_comprador", "atraso_obra_construtora", "arrependimento_estande_7dias"],
          },
          tipo_empreendimento: {
            type: "string",
            enum: ["incorporacao_sem_afetacao", "incorporacao_com_afetacao", "loteamento"],
          },
          valor_efetivamente_pago: { type: "number", minimum: 0 },
          valor_total_contrato: { type: "number", minimum: 0 },
          dias_atraso_obra: { type: "integer", minimum: 0 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateDistratoImovel(
          bundles.social,
          {
            motivo_rescisao: "desistencia_comprador",
            tipo_empreendimento: "incorporacao_com_afetacao",
            valor_efetivamente_pago: "50000.00",
            valor_total_contrato: "300000.00",
            dias_atraso_obra: 0,
            ...inp,
          },
          refDate,
        ),
    },
  ],
  "salario-liquido": [
    {
      name: "calcular_salario_liquido",
      title: "Salário Líquido CLT & IRPF 2026",
      categoria: "Trabalho & Renda",
      description: "Calcula INSS progressivo, FGTS, redutor IRPF 2026 (Lei 15.270/2025) e salário líquido mensal.",
      inputSchema: {
        type: "object",
        properties: {
          salario_bruto: { type: "number", minimum: 1 },
          numero_dependentes: { type: "integer", minimum: 0 },
          pensao_alimenticia: { type: "number", minimum: 0 },
          outros_descontos_folha: { type: "number", minimum: 0 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateSalarioLiquido(
          bundles.social,
          { salario_bruto: "5000.00", numero_dependentes: 0, ...inp },
          refDate,
        ),
    },
  ],
  rescisao: [
    {
      name: "calcular_rescisao_clt",
      title: "Rescisão CLT (TRCT)",
      categoria: "Trabalho & Renda",
      description: "Calcula verbas rescisórias CLT (saldo salário, aviso prévio, férias + 1/3, 13º proporcional, multa FGTS 40%/20%, INSS e IRPF).",
      inputSchema: {
        type: "object",
        properties: {
          salario_bruto: { type: "number", minimum: 1 },
          tipo_rescisao: {
            type: "string",
            enum: ["sem_justa_causa", "pedido_demissao", "acordo_mutuo", "justa_causa", "termino_contrato_prazo"],
          },
          aviso_previo: { type: "string", enum: ["indenizado", "trabalhado", "dispensado", "nao_cumprido"] },
          anos_completos_empresa: { type: "integer", minimum: 0 },
          dias_trabalhados_no_mes: { type: "integer", minimum: 0, maximum: 31 },
          meses_trabalhados_no_ano: { type: "integer", minimum: 0, maximum: 12 },
          meses_ferias_proporcionais: { type: "integer", minimum: 0, maximum: 12 },
          saldo_fgts: { type: "number", minimum: 0 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateRescisaoClt(
          bundles.social,
          {
            salario_bruto: "4500.00",
            tipo_rescisao: "sem_justa_causa",
            aviso_previo: "indenizado",
            anos_completos_empresa: 2,
            dias_trabalhados_no_mes: 15,
            meses_trabalhados_no_ano: 6,
            meses_ferias_proporcionais: 6,
            saldo_fgts: "8000.00",
            ...inp,
          },
          refDate,
        ),
    },
    {
      name: "calcular_ferias_clt",
      title: "Férias CLT (+ 1/3)",
      categoria: "Trabalho & Renda",
      description: "Calcula férias + 1/3 constitucional, abono pecuniário isento (venda de até 10 dias), INSS e IRRF.",
      inputSchema: {
        type: "object",
        properties: {
          salario_bruto: { type: "number", minimum: 1 },
          dias_gozo: { type: "integer", minimum: 5, maximum: 30 },
          dias_abono_pecuniario: { type: "integer", minimum: 0, maximum: 10 },
          numero_dependentes: { type: "integer", minimum: 0 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateFerias(
          bundles.social,
          { salario_bruto: "4500.00", dias_gozo: 20, dias_abono_pecuniario: 10, ...inp },
          refDate,
        ),
    },
    {
      name: "calcular_decimo_terceiro",
      title: "13º Salário CLT",
      categoria: "Trabalho & Renda",
      description: "Calcula 1ª parcela (sem descontos), 2ª parcela líquida, INSS, IRRF 2026 e FGTS do 13º salário.",
      inputSchema: {
        type: "object",
        properties: {
          salario_bruto: { type: "number", minimum: 1 },
          meses_trabalhados: { type: "integer", minimum: 1, maximum: 12 },
          numero_dependentes: { type: "integer", minimum: 0 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateDecimoTerceiro(
          bundles.social,
          { salario_bruto: "4500.00", meses_trabalhados: 12, ...inp },
          refDate,
        ),
    },
  ],
  "seguro-desemprego": [
    {
      name: "calcular_seguro_desemprego",
      title: "Seguro-Desemprego",
      categoria: "Trabalho & Renda",
      description: "Calcula elegibilidade, quantidade de parcelas e valor conforme faixas MTE/CODEFAT 2026.",
      inputSchema: {
        type: "object",
        properties: {
          modalidade: { type: "string", enum: ["clt_formal", "empregado_domestico", "trabalhador_resgatado"] },
          media_ultimos_3_salarios: { type: "number", minimum: 0 },
          meses_trabalhados_janela: { type: "integer", minimum: 0 },
          numero_solicitacao: { type: "integer", minimum: 1, maximum: 10 },
          dispensa_sem_justa_causa: { type: "boolean" },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateSeguroDesemprego(
          bundles.social,
          {
            modalidade: "clt_formal",
            media_ultimos_3_salarios: "3000.00",
            meses_trabalhados_janela: 18,
            numero_solicitacao: 1,
            dispensa_sem_justa_causa: true,
            ...inp,
          },
          refDate,
        ),
    },
  ],
  abono: [
    {
      name: "verificar_abono_salarial",
      title: "Abono Salarial PIS/PASEP",
      categoria: "Trabalho & Renda",
      description: "Verifica direito ao PIS/PASEP e estima o valor proporcional aos meses trabalhados no ano-base.",
      inputSchema: {
        type: "object",
        properties: {
          anos_cadastro_pis_pasep: { type: "integer", minimum: 0 },
          meses_trabalhados_ano_base: { type: "integer", minimum: 0, maximum: 12 },
          dias_trabalhados_ano_base: { type: "integer", minimum: 0, maximum: 366 },
          remuneracao_media_mensal_ano_base: { type: "number", minimum: 0 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateAbonoSalarial(
          bundles.social,
          {
            anos_cadastro_pis_pasep: 6,
            meses_trabalhados_ano_base: 12,
            dias_trabalhados_ano_base: 360,
            remuneracao_media_mensal_ano_base: "2200.00",
            ...inp,
          },
          refDate,
        ),
    },
  ],
  "fgts-saque-aniversario": [
    {
      name: "calcular_fgts_saque_aniversario",
      title: "FGTS Saque-Aniversário x Rescisão",
      categoria: "Trabalho & Renda",
      description: "Calcula parcela anual do Saque-Aniversário, retenção na rescisão, multa rescisória e prazo de retorno.",
      inputSchema: {
        type: "object",
        properties: {
          saldo_fgts_total: { type: "number", minimum: 0 },
          mes_aniversario: { type: "integer", minimum: 1, maximum: 12 },
          cenario_demissao: { type: "string", enum: ["sem_justa_causa", "acordo_mutuo", "pedido_demissao", "justa_causa"] },
          possui_antecipacao_ativa: { type: "boolean" },
          simular_retorno_saque_rescisao: { type: "boolean" },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateFgtsSaqueAniversario(
          bundles.social,
          { saldo_fgts_total: "12000.00", mes_aniversario: 6, cenario_demissao: "sem_justa_causa", ...inp },
          refDate,
        ),
    },
  ],
  "empregado-domestico": [
    {
      name: "calcular_empregado_domestico",
      title: "Empregado Doméstico & Guia DAE",
      categoria: "Trabalho & Renda",
      description: "Calcula salário líquido, INSS/IRRF, Guia DAE patronal (eSocial LC 150) e custo total com provisões.",
      inputSchema: {
        type: "object",
        properties: {
          salario_bruto: { type: "number", minimum: 1 },
          dias_trabalhados_semana: { type: "integer", minimum: 1, maximum: 6 },
          dependentes_irrf: { type: "integer", minimum: 0 },
          recebe_vale_transporte: { type: "boolean" },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateEmpregadoDomestico(
          bundles.social,
          { salario_bruto: "1800.00", dias_trabalhados_semana: 5, ...inp },
          refDate,
        ),
    },
  ],
  "adicionais-clt": [
    {
      name: "calcular_adicionais_clt",
      title: "Adicionais & Estabilidades CLT",
      categoria: "Trabalho & Renda",
      description: "Calcula horas extras 50%/100%, DSR, adicional noturno, periculosidade, insalubridade e estabilidades provisórias.",
      inputSchema: {
        type: "object",
        properties: {
          salario_base: { type: "number", minimum: 1 },
          horas_extras_50: { type: "number", minimum: 0 },
          horas_extras_100: { type: "number", minimum: 0 },
          horas_noturnas_relogio: { type: "number", minimum: 0 },
          grau_insalubridade: { type: "string", enum: ["nenhum", "minimo_10", "medio_20", "maximo_40"] },
          exposto_periculosidade: { type: "boolean" },
          situacao_estabilidade: { type: "string", enum: ["nenhuma", "gestante", "acidente_trabalho_b91", "cipa_eleito", "dirigente_sindical"] },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateAdicionaisClt(
          bundles.social,
          { salario_base: "3000.00", horas_extras_50: "10", grau_insalubridade: "nenhum", ...inp },
          refDate,
        ),
    },
  ],
  inss: [
    {
      name: "simular_aposentadoria_inss",
      title: "Aposentadoria INSS (Transição EC 103)",
      categoria: "INSS & Renda",
      description: "Simula regras de transição do INSS (Pontos, Idade Progressiva, Pedágio 100%, Idade Urbana e Rural).",
      inputSchema: {
        type: "object",
        properties: {
          sexo: { type: "string", enum: ["F", "M"] },
          idade_anos: { type: "integer", minimum: 16, maximum: 110 },
          tempo_contribuicao_anos: { type: "number", minimum: 0 },
          professor_educacao_basica: { type: "boolean" },
          trabalhador_rural_segurado_especial: { type: "boolean" },
          media_salarial_desde_1994: { type: "number", minimum: 0 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateInssRetirement(
          bundles.social,
          { sexo: "F", idade_anos: 59, tempo_contribuicao_anos: "30", media_salarial_desde_1994: "3500.00", ...inp },
          refDate,
        ),
    },
  ],
  incapacidade: [
    {
      name: "calcular_incapacidade_inss",
      title: "Auxílio-Doença INSS",
      categoria: "INSS & Renda",
      description: "Calcula elegibilidade, carência e RMI estimada (91%) do auxílio por incapacidade temporária INSS.",
      inputSchema: {
        type: "object",
        properties: {
          categoria_segurado: { type: "string", enum: ["empregado_clt", "domestico", "avulso", "contribuinte_individual_mei", "facultativo", "segurado_especial"] },
          media_salarios_contribuicao: { type: "number", minimum: 1 },
          contribuicoes_carencia_meses: { type: "integer", minimum: 0 },
          dias_afastamento: { type: "integer", minimum: 1 },
          acidente_ou_doenca_grave_isenta_carencia: { type: "boolean" },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateIncapacidadeTemporaria(
          bundles.social,
          {
            categoria_segurado: "empregado_clt",
            media_salarios_contribuicao: "3000.00",
            contribuicoes_carencia_meses: 24,
            dias_afastamento: 30,
            ...inp,
          },
          refDate,
        ),
    },
    {
      name: "calcular_salario_maternidade",
      title: "Salário-Maternidade INSS",
      categoria: "INSS & Renda",
      description: "Simula duração, carência pós-ADI 2.110, RMI e responsável pelo pagamento do Salário-Maternidade.",
      inputSchema: {
        type: "object",
        properties: {
          categoria_segurada: {
            type: "string",
            enum: ["empregada_clt", "domestica", "avulsa", "contribuinte_individual", "mei", "facultativa", "segurada_especial", "desempregada_periodo_graca"],
          },
          evento: { type: "string", enum: ["parto", "adocao_guarda", "natimorto", "aborto_nao_criminoso"] },
          remuneracao_ou_media_mensal: { type: "number", minimum: 1 },
          contribuicoes_meses: { type: "integer", minimum: 0 },
          empresa_cidada: { type: "boolean" },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateSalarioMaternidade(
          bundles.social,
          { categoria_segurada: "empregada_clt", evento: "parto", remuneracao_ou_media_mensal: "2800.00", contribuicoes_meses: 12, ...inp },
          refDate,
        ),
    },
    {
      name: "calcular_pensao_morte",
      title: "Pensão por Morte INSS",
      categoria: "INSS & Renda",
      description: "Calcula cotas (EC 103/2019), rateio por dependente e duração do benefício para cônjuge/companheiro.",
      inputSchema: {
        type: "object",
        properties: {
          valor_aposentadoria_ou_base_instituidor: { type: "number", minimum: 1 },
          numero_dependentes: { type: "integer", minimum: 1 },
          inclui_conjuge_ou_companheiro: { type: "boolean" },
          idade_conjuge_no_obito: { type: "integer", minimum: 14, maximum: 110 },
          existe_dependente_invalido_ou_pcd_grave: { type: "boolean" },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluatePensaoMorte(
          bundles.social,
          {
            valor_aposentadoria_ou_base_instituidor: "3500.00",
            numero_dependentes: 2,
            inclui_conjuge_ou_companheiro: true,
            idade_conjuge_no_obito: 42,
            contribuicoes_instituidor_meses: 60,
            meses_casamento_ou_uniao: 48,
            ...inp,
          },
          refDate,
        ),
    },
  ],
  mei: [
    {
      name: "calcular_mei",
      title: "MEI (DAS e Teto Anual)",
      categoria: "INSS & Renda",
      description: "Calcula DAS mensal, limite anual proporcional, risco de desenquadramento e parcela isenta no IRPF.",
      inputSchema: {
        type: "object",
        properties: {
          categoria: {
            type: "string",
            enum: ["comercio_industria", "servicos", "comercio_e_servicos", "caminhoneiro_icms", "caminhoneiro_iss", "caminhoneiro_ambos"],
          },
          faturamento_anual_acumulado: { type: "number", minimum: 0 },
          meses_atividade_no_ano: { type: "integer", minimum: 1, maximum: 12 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateMei(
          bundles.social,
          { categoria: "servicos", faturamento_anual_acumulado: "60000.00", meses_atividade_no_ano: 12, ...inp },
          refDate,
        ),
    },
    {
      name: "comparar_clt_pj",
      title: "Comparador CLT x PJ",
      categoria: "INSS & Renda",
      description: "Compara ganho líquido anual e carga tributária entre contratação CLT e PJ (MEI ou Simples Anexo III/V).",
      inputSchema: {
        type: "object",
        properties: {
          salario_clt_bruto: { type: "number", minimum: 1 },
          faturamento_pj_mensal: { type: "number", minimum: 1 },
          regime_pj: { type: "string", enum: ["simples_fator_r", "simples_anexo_3", "simples_anexo_5", "mei"] },
          beneficios_clt_mensais: { type: "number", minimum: 0 },
          incluir_fgts_no_comparativo: { type: "boolean" },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateComparadorCltPj(
          bundles.social,
          { salario_clt_bruto: "8000.00", faturamento_pj_mensal: "11000.00", regime_pj: "simples_fator_r", ...inp },
          refDate,
        ),
    },
  ],
  acredita: [
    {
      name: "simular_acredita",
      title: "Programa Acredita (Microcrédito e ProCred 360)",
      categoria: "Crédito & Campo",
      description: "Simula acesso ao Acredita no Primeiro Passo (CadÚnico) e ProCred 360 (MEI/ME).",
      inputSchema: {
        type: "object",
        properties: {
          perfil_empreendedor: { type: "string", enum: ["cadunico_informal", "mei", "microempresa"] },
          faturamento_bruto_anual_anterior: { type: "number", minimum: 0 },
          cadunico_ativo: { type: "boolean" },
          mulher_empreendedora: { type: "boolean" },
          empresa_liderada_por_mulher: { type: "boolean" },
          idade: { type: "integer", minimum: 14, maximum: 100 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateAcredita(
          bundles.social,
          {
            perfil_empreendedor: "mei",
            faturamento_bruto_anual_anterior: "60000.00",
            cadunico_ativo: true,
            cnpj_regular_e_declaracao_entregue: true,
            idade: 32,
            ...inp,
          },
          refDate,
        ),
    },
  ],
  "move-brasil": [
    {
      name: "simular_move_brasil",
      title: "Move Brasil (Crédito Frota/App)",
      categoria: "Crédito & Campo",
      description: "Avalia elegibilidade ao Move Brasil para caminhoneiros autônomos, motoristas de aplicativo e entregadores.",
      inputSchema: {
        type: "object",
        properties: {
          modalidade: { type: "string", enum: ["caminhoes", "aplicativos", "entregadores"] },
          valor_veiculo: { type: "number", minimum: 0 },
          meses_atividade_mesma_plataforma_ou_empresa: { type: "integer", minimum: 0 },
          corridas_ou_entregas_periodo: { type: "integer", minimum: 0 },
          mulher_condutora: { type: "boolean" },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateMoveBrasil(
          bundles.social,
          {
            modalidade: "aplicativos",
            perfil: "motorista_aplicativo",
            valor_veiculo: "90000.00",
            meses_atividade_mesma_plataforma_ou_empresa: 12,
            corridas_ou_entregas_periodo: 600,
            ...inp,
          },
          refDate,
        ),
    },
  ],
  pronaf: [
    {
      name: "simular_pronaf",
      title: "PRONAF (Crédito Rural Familiar)",
      categoria: "Crédito & Campo",
      description: "Verifica linhas disponíveis do PRONAF (B, Custeio Alimentos, Mais Alimentos e Jovem) conforme CAF e renda.",
      inputSchema: {
        type: "object",
        properties: {
          renda_bruta_anual_familiar: { type: "number", minimum: 0 },
          area_modulos_fiscais: { type: "number", minimum: 0 },
          percentual_renda_rural: { type: "number", minimum: 0, maximum: 100 },
          possui_caf_ativo: { type: "boolean" },
          proponente_idade: { type: "integer", minimum: 16, maximum: 100 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluatePronaf(
          bundles.social,
          {
            renda_bruta_anual_familiar: "40000.00",
            area_modulos_fiscais: "1.5",
            percentual_renda_rural: "80",
            possui_caf_ativo: true,
            proponente_idade: 35,
            ...inp,
          },
          refDate,
        ),
    },
  ],
  paa: [
    {
      name: "simular_paa",
      title: "PAA — Compra Pública de Alimentos",
      categoria: "Crédito & Campo",
      description: "Calcula tetos anuais e saldo disponível no Programa de Aquisição de Alimentos (CAF individual ou cooperativa).",
      inputSchema: {
        type: "object",
        properties: {
          modalidade: {
            type: "string",
            enum: ["compra_doacao_simultanea", "compra_direta", "compra_institucional", "formacao_estoques", "paa_leite"],
          },
          perfil_fornecedor: { type: "string", enum: ["unidade_familiar", "organizacao_associativa"] },
          possui_caf_ativo: { type: "boolean" },
          producao_organica_ou_agroecologica: { type: "boolean" },
          valor_ja_vendido_ano: { type: "number", minimum: 0 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluatePaa(
          bundles.social,
          {
            modalidade: "compra_doacao_simultanea",
            perfil_fornecedor: "unidade_familiar",
            possui_caf_ativo: true,
            valor_ja_vendido_ano: "0.00",
            ...inp,
          },
          refDate,
        ),
    },
  ],
  "prouni-fies": [
    {
      name: "simular_prouni_fies",
      title: "ProUni e FIES / FIES Social",
      categoria: "Educação, PcD & Cidadania",
      description: "Avalia bolsa ProUni (100% ou 50%) e financiamento FIES / FIES Social com base em renda per capita e ENEM.",
      inputSchema: {
        type: "object",
        properties: {
          renda_familiar_bruta_mensal: { type: "number", minimum: 0 },
          numero_membros_familia: { type: "integer", minimum: 1, maximum: 20 },
          media_enem: { type: "number", minimum: 0, maximum: 1000 },
          nota_redacao: { type: "number", minimum: 0, maximum: 1000 },
          cadunico_ativo: { type: "boolean" },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateProuniFies(
          bundles.social,
          {
            renda_familiar_bruta_mensal: "2400.00",
            numero_membros_familia: 3,
            media_enem: "580",
            nota_redacao: "600",
            cadunico_ativo: true,
            ...inp,
          },
          refDate,
        ),
    },
  ],
  "pe-de-meia-licenciaturas": [
    {
      name: "simular_pe_de_meia_licenciaturas",
      title: "Pé-de-Meia Licenciaturas (CAPES)",
      categoria: "Educação, PcD & Cidadania",
      description: "Verifica bolsa mensal + poupança (CAPES/MEC) para estudantes de licenciaturas presenciais com ENEM >= 650.",
      inputSchema: {
        type: "object",
        properties: {
          media_enem: { type: "number", minimum: 0, maximum: 1000 },
          nota_redacao: { type: "number", minimum: 0, maximum: 1000 },
          forma_ingresso: { type: "string", enum: ["sisu", "prouni", "fies", "outra"] },
          curso_licenciatura_presencial: { type: "boolean" },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluatePeDeMeiaLicenciaturas(
          bundles.social,
          { media_enem: "680", nota_redacao: "700", forma_ingresso: "sisu", curso_licenciatura_presencial: true, ...inp },
          refDate,
        ),
    },
  ],
  "passe-livre-pcd": [
    {
      name: "simular_passe_livre_pcd",
      title: "Passe Livre Interestadual PcD",
      categoria: "Educação, PcD & Cidadania",
      description: "Verifica direito à gratuidade interestadual para PcD (Lei 8.899/94) e direito a acompanhante.",
      inputSchema: {
        type: "object",
        properties: {
          renda_familiar_bruta_mensal: { type: "number", minimum: 0 },
          membros_familia: { type: "integer", minimum: 1, maximum: 30 },
          modal_viagem: { type: "string", enum: ["rodoviario", "ferroviario", "aquaviario"] },
          cadunico_ativo: { type: "boolean" },
          precisa_acompanhante: { type: "boolean" },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluatePasseLivrePcd(
          bundles.social,
          { renda_familiar_bruta_mensal: "1621.00", membros_familia: 2, modal_viagem: "rodoviario", ...inp },
          refDate,
        ),
    },
  ],
  "isencao-veiculo-pcd": [
    {
      name: "simular_isencao_veiculo_pcd",
      title: "Isenção Veículo PcD (IPI/IOF/LC 227)",
      categoria: "Educação, PcD & Cidadania",
      description: "Verifica enquadramento em IPI, IOF, referência de ICMS e regime IBS/CBS (LC 227/2026) na compra de veículo PcD.",
      inputSchema: {
        type: "object",
        properties: {
          tipo_deficiencia: {
            type: "string",
            enum: ["fisica", "visual_total", "visual_monocular", "auditiva", "intelectual_mental", "tea"],
          },
          tipo_condutor: { type: "string", enum: ["condutor", "nao_condutor"] },
          preco_publico_veiculo: { type: "number", minimum: 1 },
          financiamento_bancario: { type: "boolean" },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateIsencaoVeiculoPcd(
          bundles.social,
          {
            tipo_deficiencia: "fisica",
            tipo_condutor: "condutor",
            preco_publico_veiculo: "115000.00",
            ...inp,
          },
          refDate,
        ),
    },
  ],
  "cnh-social": [
    {
      name: "simular_cnh_social",
      title: "CNH Social Gratuita",
      categoria: "Educação, PcD & Cidadania",
      description: "Avalia requisitos federais da CNH Social (Lei 15.153/2025) conforme CadÚnico, idade e edital Detran UF.",
      inputSchema: {
        type: "object",
        properties: {
          idade: { type: "integer", minimum: 18, maximum: 120 },
          renda_familiar_bruta_mensal: { type: "number", minimum: 0 },
          membros_familia: { type: "integer", minimum: 1, maximum: 30 },
          cadunico_ativo: { type: "boolean" },
          edital_detran_uf_aberto: { type: "boolean" },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateCnhSocial(
          bundles.social,
          { idade: 22, renda_familiar_bruta_mensal: "1621.00", membros_familia: 3, edital_detran_uf_aberto: true, ...inp },
          refDate,
        ),
    },
  ],
  "seguro-defeso": [
    {
      name: "simular_seguro_defeso",
      title: "Seguro-Defeso (Pescador Artesanal)",
      categoria: "Educação, PcD & Cidadania",
      description: "Verifica requisitos do RGP, CadÚnico/REAP/biometria e parcelas de 1 SM durante o período de defeso.",
      inputSchema: {
        type: "object",
        properties: {
          rgp_ativo_homologado_meses: { type: "integer", minimum: 0 },
          meses_comprovacao_venda_ou_gps_12m: { type: "integer", minimum: 0, maximum: 12 },
          cadunico_ativo: { type: "boolean" },
          biometria_regular: { type: "boolean" },
          reap_regular: { type: "boolean" },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateSeguroDefeso(
          bundles.social,
          { rgp_ativo_homologado_meses: 18, meses_comprovacao_venda_ou_gps_12m: 6, calendario_defeso_uf_confirmado: true, ...inp },
          refDate,
        ),
    },
  ],
  "transito-ctb": [
    {
      name: "simular_transito_ctb",
      title: "Multas de Trânsito, SNE 40% e Pontos CNH",
      categoria: "Consumidor & Trânsito",
      description: "Calcula pontos e risco de suspensão da CNH em 12 meses, advertência por escrito, decadência NA/NP e desconto SNE.",
      inputSchema: {
        type: "object",
        properties: {
          gravidade_infracao: { type: "string", enum: ["leve", "media", "grave", "gravissima"] },
          pontos_acumulados_12m: { type: "integer", minimum: 0, maximum: 100 },
          qtd_gravissimas_12m: { type: "integer", minimum: 0, maximum: 20 },
          exerce_atividade_remunerada_ear: { type: "boolean" },
          adesao_sne_cdt: { type: "boolean" },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateTransitoCtb(
          bundles.social,
          { gravidade_infracao: "media", pontos_acumulados_12m: 12, qtd_gravissimas_12m: 0, ...inp },
          refDate,
        ),
    },
  ],
  "prioridades-meia-entrada": [
    {
      name: "simular_prioridades_meia_entrada",
      title: "Prioridades, Vagas & Meia-Entrada",
      categoria: "Educação, PcD & Cidadania",
      description: "Verifica prioridade presencial/judicial, transporte gratuito, credencial de vaga e meia-entrada federal (50%).",
      inputSchema: {
        type: "object",
        properties: {
          idade_anos: { type: "integer", minimum: 0, maximum: 120 },
          pcd: { type: "boolean" },
          tea_autismo: { type: "boolean" },
          estudante_com_cie: { type: "boolean" },
          cadunico_ativo: { type: "boolean" },
          valor_ingresso_inteira: { type: "number", minimum: 0 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluatePrioridadesMeiaEntrada(
          bundles.social,
          { idade_anos: 62, valor_ingresso_inteira: "80.00", ...inp },
          refDate,
        ),
    },
  ],
  cdc: [
    {
      name: "simular_cdc",
      title: "CDC — Arrependimento, Defeito & Cobrança",
      categoria: "Consumidor & Trânsito",
      description: "Calcula direito de arrependimento (7d), prazo de reparo (30d), devolução em dobro (art. 42) e rito do JEC.",
      inputSchema: {
        type: "object",
        properties: {
          tipo_caso: { type: "string", enum: ["arrependimento", "vicio_produto", "vicio_servico", "cobranca_indevida"] },
          valor_pago: { type: "number", minimum: 0 },
          dias_desde_recebimento_ou_assinatura: { type: "integer", minimum: 0 },
          dias_em_reparo: { type: "integer", minimum: 0 },
          compra_fora_estabelecimento: { type: "boolean" },
          ja_pagou_cobranca_indevida: { type: "boolean" },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateCdc(
          bundles.consumidor,
          bundles.social,
          {
            tipo_caso: "arrependimento",
            valor_pago: "800.00",
            dias_desde_recebimento_ou_assinatura: 4,
            compra_fora_estabelecimento: true,
            ...inp,
          },
          refDate,
        ),
    },
  ],
  anac: [
    {
      name: "simular_anac_voo",
      title: "Passageiro Aéreo (ANAC Res. 400)",
      categoria: "Consumidor & Trânsito",
      description: "Calcula assistência material progressiva (1h/2h/4h), preterição, reembolso, desistência 24h e extravio de bagagem.",
      inputSchema: {
        type: "object",
        properties: {
          tipo_ocorrencia: {
            type: "string",
            enum: ["atraso", "cancelamento", "pretericao", "desistencia_24h", "bagagem_extraviada", "bagagem_avariada"],
          },
          tipo_voo: { type: "string", enum: ["domestico", "internacional"] },
          horas_espera: { type: "number", minimum: 0 },
          valor_passagem: { type: "number", minimum: 0 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateAnacVoo(
          bundles.consumidor,
          bundles.social,
          { tipo_ocorrencia: "atraso", tipo_voo: "domestico", horas_espera: "5", valor_passagem: "900.00", ...inp },
          refDate,
        ),
    },
  ],
  aneel: [
    {
      name: "simular_aneel_energia",
      title: "Energia Elétrica (ANEEL Res. 1.000)",
      categoria: "Consumidor & Trânsito",
      description: "Calcula prazos de vistoria e pagamento em dano elétrico (PID), compensação por falta de energia (>24h/48h) e corte indevido.",
      inputSchema: {
        type: "object",
        properties: {
          tipo_ocorrencia: {
            type: "string",
            enum: ["dano_eletrico_pid", "interrupcao_continuidade", "corte_indevido", "religacao_atrasada"],
          },
          zona: { type: "string", enum: ["urbana", "rural"] },
          dias_desde_dano: { type: "integer", minimum: 0 },
          horas_sem_energia: { type: "number", minimum: 0 },
          valor_estimado_dano: { type: "number", minimum: 0 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateAneelEnergia(
          bundles.consumidor,
          bundles.social,
          { tipo_ocorrencia: "dano_eletrico_pid", zona: "urbana", dias_desde_dano: 5, valor_estimado_dano: "2200.00", ...inp },
          refDate,
        ),
    },
  ],
  anatel: [
    {
      name: "simular_anatel_telecom",
      title: "Internet, Celular & TV (Anatel RGC)",
      categoria: "Consumidor & Trânsito",
      description: "Calcula restituição em dobro de fatura contestada, multa proporcional de fidelidade e desconto por interrupção.",
      inputSchema: {
        type: "object",
        properties: {
          tipo_ocorrencia: {
            type: "string",
            enum: ["contestacao_fatura", "cancelamento", "interrupcao_servico", "suspensao_indevida"],
          },
          servico: { type: "string", enum: ["banda_larga", "telefonia_movel", "combo"] },
          valor_contestado: { type: "number", minimum: 0 },
          ja_pagou_valor_contestado: { type: "boolean" },
          horas_sem_servico: { type: "number", minimum: 0 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateAnatelTelecom(
          bundles.consumidor,
          bundles.social,
          { tipo_ocorrencia: "contestacao_fatura", servico: "banda_larga", valor_contestado: "150.00", ja_pagou_valor_contestado: true, ...inp },
          refDate,
        ),
    },
  ],
  ans: [
    {
      name: "simular_ans_plano_saude",
      title: "Plano de Saúde (ANS · RN 566 / ADI 7.265)",
      categoria: "Consumidor & Trânsito",
      description: "Verifica prazos máximos de atendimento ANS, negativa no Rol, 5 critérios fora do Rol (STF ADI 7.265) e reembolso.",
      inputSchema: {
        type: "object",
        properties: {
          tipo_demanda: {
            type: "string",
            enum: ["prazo_atendimento", "negativa_cobertura_rol", "negativa_fora_do_rol", "atraso_autorizacao_ou_reembolso"],
          },
          categoria_atendimento: {
            type: "string",
            enum: ["urgencia_emergencia", "consulta_basica", "consulta_especialidade", "exames_diagnostico_terapia_ambulatorial", "internacao_eletiva"],
          },
          dias_uteis_espera: { type: "integer", minimum: 0 },
          valor_procedimento_ou_reembolso: { type: "number", minimum: 0 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateAnsPlanoSaude(
          bundles.consumidor,
          bundles.social,
          {
            tipo_demanda: "prazo_atendimento",
            categoria_atendimento: "consulta_especialidade",
            dias_uteis_espera: 18,
            valor_procedimento_ou_reembolso: "500.00",
            ...inp,
          },
          refDate,
        ),
    },
  ],
  "onibus-antt": [
    {
      name: "simular_onibus_antt",
      title: "Ônibus Interestadual (ANTT Res. 6.033)",
      categoria: "Consumidor & Trânsito",
      description: "Simula gratuidade idoso/ID Jovem/PcD, multa de cancelamento (5%), atraso e indenização de bagagem em ônibus.",
      inputSchema: {
        type: "object",
        properties: {
          cenario: { type: "string", enum: ["cancelamento_remarcacao", "atraso_interrupcao", "gratuidade_e_meia", "bagagem"] },
          perfil_passageiro: { type: "string", enum: ["geral", "idoso_60_mais", "id_jovem", "pcd_passe_livre"] },
          valor_tarifa: { type: "number", minimum: 0 },
          horas_antes_embarque: { type: "number", minimum: 0 },
          horas_atraso: { type: "number", minimum: 0 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateOnibusAntt(
          bundles.social,
          { cenario: "cancelamento_remarcacao", perfil_passageiro: "geral", valor_tarifa: "200.00", horas_antes_embarque: 12, ...inp },
          refDate,
        ),
    },
  ],
  "farmacia-popular": [
    {
      name: "simular_farmacia_popular",
      title: "Farmácia Popular (41 Itens Gratuitos)",
      categoria: "Saúde & SUS",
      description: "Verifica gratuidade de 41 itens no Farmácia Popular (contínuos, anticoncepcional, fraldas e Dignidade Menstrual).",
      inputSchema: {
        type: "object",
        properties: {
          tipo_solicitacao: { type: "string", enum: ["medicamento_continuo", "anticoncepcional", "fralda_geriatrica", "dignidade_menstrual"] },
          indicacao_clinica: { type: "string", enum: ["hipertensao", "diabetes", "asma", "osteoporose", "dislipidemia", "glaucoma", "anticoncepcao", "incontinencia_fraldas", "dignidade_menstrual"] },
          idade: { type: "integer", minimum: 0, maximum: 130 },
          possui_receita_valida: { type: "boolean" },
          cadunico_ativo: { type: "boolean" },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateFarmaciaPopularSaude(
          bundles.saude,
          bundles.social,
          {
            tipo_solicitacao: "medicamento_continuo",
            indicacao_clinica: "hipertensao",
            idade: 55,
            possui_receita_valida: true,
            ...inp,
          },
          refDate,
        ),
    },
  ],
  rename: [
    {
      name: "simular_rename_sus",
      title: "RENAME / Onde Retirar Remédio no SUS",
      categoria: "Saúde & SUS",
      description: "Identifica em qual componente do SUS (UBS Básico, Estratégico ou CEAF Alto Custo) e prazos LME/CONITEC.",
      inputSchema: {
        type: "object",
        properties: {
          perfil_doenca: {
            type: "string",
            enum: ["atencao_primaria_comum", "doenca_endemica_programa", "doenca_rara_cronica_alto_custo", "cancer_oncologia", "fora_pcdt_ou_sem_incorporacao"],
          },
          consta_na_rename: { type: "boolean" },
          possui_prescricao_dcb: { type: "boolean" },
          possui_lme_preenchido: { type: "boolean" },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateRenameComponente(
          bundles.saude,
          {
            perfil_doenca: "doenca_rara_cronica_alto_custo",
            consta_na_rename: true,
            possui_prescricao_dcb: true,
            possui_lme_preenchido: true,
            ...inp,
          },
          refDate,
        ),
    },
  ],
  "falta-sus": [
    {
      name: "simular_falta_sus",
      title: "Falta de Remédio no SUS (STF Temas 6 e 1.234)",
      categoria: "Saúde & SUS",
      description: "Define competência judicial (Federal >= 210 SM vs Estadual), requisitos do Tema 6/SV 61 e canais OuvSUS 136 / DPU.",
      inputSchema: {
        type: "object",
        properties: {
          situacao_medicamento: {
            type: "string",
            enum: ["incorporado_em_falta", "incorporado_atraso_ceaf", "nao_incorporado_com_anvisa", "oncologico_incorporado_ou_fora"],
          },
          custo_anual_estimado_pmvg: { type: "number", minimum: 0 },
          urgencia_risco_vida_ou_agravamento: { type: "boolean" },
          possui_negativa_ou_protocolo_administrativo: { type: "boolean" },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateFaltaSus(
          bundles.saude,
          bundles.social,
          {
            situacao_medicamento: "incorporado_em_falta",
            custo_anual_estimado_pmvg: "24000.00",
            urgencia_risco_vida_ou_agravamento: true,
            possui_negativa_ou_protocolo_administrativo: true,
            ...inp,
          },
          refDate,
        ),
    },
  ],
  "pix-med": [
    {
      name: "simular_pix_med",
      title: "Pix MED 2.0, Fraudes e Conta Essencial",
      categoria: "Bancos, Crédito & Dívidas",
      description: "Verifica prazo de 80 dias no MED 2.0, bloqueio cautelar em 72h, ressarcimento por falha bancária e Serviços Essenciais.",
      inputSchema: {
        type: "object",
        properties: {
          tipo_ocorrencia: {
            type: "string",
            enum: ["golpe_pix_vitima", "pix_bloqueado_recebedor", "fraude_conta_cartao", "tarifa_pacote_essencial"],
          },
          valor_afetado: { type: "number", minimum: 0 },
          dias_desde_evento: { type: "integer", minimum: 0 },
          contestou_no_banco: { type: "boolean" },
          registrou_bo: { type: "boolean" },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluatePixMedBanco(
          bundles.financeiro,
          bundles.social,
          { tipo_ocorrencia: "golpe_pix_vitima", valor_afetado: "1500.00", dias_desde_evento: 2, contestou_no_banco: true, registrou_bo: true, ...inp },
          refDate,
        ),
    },
  ],
  "rotativo-consignado": [
    {
      name: "simular_rotativo_consignado",
      title: "Rotativo 100% e Margem Consignado",
      categoria: "Bancos, Crédito & Dívidas",
      description: "Calcula teto de 100% do cartão rotativo (Lei 14.690/2023) e margem consignável disponível (INSS 45%, BPC, CLT).",
      inputSchema: {
        type: "object",
        properties: {
          modalidade: { type: "string", enum: ["rotativo_cartao", "margem_consignavel"] },
          valor_divida_original: { type: "number", minimum: 0 },
          total_cobrado_com_juros: { type: "number", minimum: 0 },
          perfil_consignado: { type: "string", enum: ["inss_aposentado_pensionista", "bpc_loas", "clt_privado"] },
          renda_liquida_base: { type: "number", minimum: 0 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateRotativoConsignado(
          bundles.financeiro,
          bundles.social,
          { modalidade: "rotativo_cartao", valor_divida_original: "1000.00", total_cobrado_com_juros: "2500.00", ...inp },
          refDate,
        ),
    },
  ],
  superendividamento: [
    {
      name: "simular_superendividamento",
      title: "Lei do Superendividamento (Lei 14.181)",
      categoria: "Bancos, Crédito & Dívidas",
      description: "Verifica comprometimento de renda, preservação do mínimo existencial (R$ 600) e plano de repactuação em até 5 anos.",
      inputSchema: {
        type: "object",
        properties: {
          renda_mensal_liquida: { type: "number", minimum: 0 },
          parcelas_dividas_consumo_mensais: { type: "number", minimum: 0 },
          total_dividas_consumo_acumulado: { type: "number", minimum: 0 },
          inclui_emprestimo_consignado: { type: "boolean" },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateSuperendividamento(
          bundles.financeiro,
          bundles.social,
          { renda_mensal_liquida: "2200.00", parcelas_dividas_consumo_mensais: "1700.00", total_dividas_consumo_acumulado: "25000.00", ...inp },
          refDate,
        ),
    },
  ],
  negativacao: [
    {
      name: "simular_negativacao_spc",
      title: "Negativação SPC/Serasa",
      categoria: "Bancos, Crédito & Dívidas",
      description: "Avalia ilicitude por falta de notificação prévia, atraso na baixa (5d úteis) ou caducidade de 5 anos no SPC/Serasa.",
      inputSchema: {
        type: "object",
        properties: {
          tipo_ocorrencia: {
            type: "string",
            enum: ["divida_paga_nao_baixada", "sem_notificacao_previa", "divida_mais_5_anos", "divida_inexistente_fraude"],
          },
          dias_uteis_apos_quitacao: { type: "integer", minimum: 0 },
          anos_desde_vencimento_divida: { type: "number", minimum: 0 },
          valor_cobrado_ou_pago_indevido: { type: "number", minimum: 0 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateNegativacaoSpcSerasa(
          bundles.financeiro,
          bundles.social,
          { tipo_ocorrencia: "divida_paga_nao_baixada", dias_uteis_apos_quitacao: 10, ...inp },
          refDate,
        ),
    },
  ],
  "juros-bancarios": [
    {
      // Alias intencional WebMCP (M-053): no servidor MCP Python a tool chama-se `avaliar_juros_bancarios`.
      name: "simular_juros_bancarios",
      title: "Auditoria de Juros vs. Média BCB (Tema 27 STJ)",
      categoria: "Bancos, Crédito & Dívidas",
      description: "Compara taxa PF (10 modalidades SGS) com a média oficial do BCB na contratação, separando juros remuneratórios de CET.",
      inputSchema: {
        type: "object",
        properties: {
          modalidade: {
            type: "string",
            enum: [
              "veiculos_pf",
              "outros_bens_pf",
              "pessoal_nao_consignado",
              "composicao_dividas",
              "consignado_inss",
              "consignado_publico",
              "consignado_privado",
              "cheque_especial",
              "cartao_rotativo",
              "cartao_parcelado",
            ],
          },
          data_contratacao: { type: "string" },
          tipo_taxa_informada: { type: "string", enum: ["juros_remuneratorios", "cet", "estimada_pela_parcela"] },
          taxa_informada_pct: { type: "number", minimum: 0 },
          valor_financiado: { type: "number", minimum: 0 },
          numero_parcelas: { type: "integer", minimum: 0 },
          parcelas_pagas: { type: "integer", minimum: 0 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateJurosBancarios(
          bundles.financeiro,
          bundles.social,
          bundles.bcb || null,
          {
            modalidade: "veiculos_pf",
            data_contratacao: "2026-06-15",
            taxa_informada_pct: "3.50",
            valor_financiado: "30000.00",
            numero_parcelas: 48,
            ...inp,
          },
          refDate,
        ),
    },
  ],
  "ranking-bancos-bcb": [
    {
      name: "consultar_instituicao_bcb_rdr",
      title: "Ranking de Bancos — BCB RDR & Consumidor.gov.br",
      categoria: "Bancos, Crédito & Dívidas",
      description: "Consulta indicadores públicos trimestrais do BCB RDR e dados opcionais do Consumidor.gov.br (365 dias, adesão voluntária) com avisos metodológicos não comerciais.",
      inputSchema: {
        type: "object",
        required: ["consulta"],
        properties: {
          consulta: { type: "string", minLength: 2, maxLength: 120 },
          porte: { type: "string", enum: ["todos", "top15", "demais"] },
          limite: { type: "integer", minimum: 1, maximum: 50 },
        },
      },
      run: (inp, bundles) => consultarInstituicaoBcbRdr(bundles.bcb || null, inp),
    },
  ],
  "ir-doenca-grave": [
    {
      name: "simular_ir_doenca_grave",
      title: "Isenção IRPF por Doença Grave (Lei 7.713)",
      categoria: "Impostos & Justiça",
      description: "Verifica rol taxativo da Lei 7.713/88 em aposentadoria/pensão, economia anual e restituição retroativa de até 5 anos.",
      inputSchema: {
        type: "object",
        properties: {
          condicao_medica: {
            type: "string",
            enum: ["neoplasia_maligna", "cardiopatia_grave", "cegueira", "doenca_de_parkinson", "nefropatia_grave", "outra_nao_listada"],
          },
          tipo_rendimento: { type: "string", enum: ["aposentadoria_inss_rpps", "pensao_por_morte", "salario_ativa"] },
          ir_retido_mensal_medio: { type: "number", minimum: 0 },
          meses_desde_diagnostico_com_ir: { type: "integer", minimum: 0, maximum: 600 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateIrDoencaGrave(
          { condicao_medica: "neoplasia_maligna", tipo_rendimento: "aposentadoria_inss_rpps", ir_retido_mensal_medio: "600.00", meses_desde_diagnostico_com_ir: 24, ...inp },
          bundles.tributario,
          refDate,
        ),
    },
  ],
  "irpf-anual": [
    {
      name: "calcular_irpf_anual",
      title: "IRPF Anual (Simplificado x Completo)",
      categoria: "Impostos & Justiça",
      description: "Compara declaração Simplificada vs Completa na tabela anual 2026 com redutor Lei 15.270 e imposto mínimo de altas rendas.",
      inputSchema: {
        type: "object",
        properties: {
          rendimentos_tributaveis_anuais: { type: "number", minimum: 0 },
          contribuicao_previdencia_oficial: { type: "number", minimum: 0 },
          despesas_medicas_anuais: { type: "number", minimum: 0 },
          numero_dependentes: { type: "integer", minimum: 0, maximum: 20 },
          irrf_retido_ou_carne_leao_anual: { type: "number", minimum: 0 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateIrpfAnual(
          {
            rendimentos_tributaveis_anuais: "84000.00",
            contribuicao_previdencia_oficial: "8000.00",
            despesas_medicas_anuais: "4000.00",
            numero_dependentes: 1,
            irrf_retido_ou_carne_leao_anual: "4500.00",
            ...inp,
          },
          bundles.tributario,
          refDate,
        ),
    },
  ],
  "cashback-reforma": [
    {
      name: "calcular_cashback_reforma",
      title: "Cashback Reforma Tributária (LC 214)",
      categoria: "Impostos & Justiça",
      description: "Estima devolução mensal e anual de CBS/IBS em contas essenciais (energia, água, gás, telecom) e compras gerais para CadÚnico.",
      inputSchema: {
        type: "object",
        properties: {
          renda_familiar_mensal: { type: "number", minimum: 0 },
          membros_familia: { type: "integer", minimum: 1, maximum: 30 },
          inscrito_cadunico: { type: "boolean" },
          gasto_mensal_energia: { type: "number", minimum: 0 },
          gasto_mensal_agua_esgoto: { type: "number", minimum: 0 },
          gasto_mensal_gas_botijao_ou_canalizado: { type: "number", minimum: 0 },
          gasto_mensal_telecom: { type: "number", minimum: 0 },
          gasto_mensal_demais_itens_tributados: { type: "number", minimum: 0 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateCashbackReforma(
          {
            renda_familiar_mensal: "1621.00",
            membros_familia: 3,
            inscrito_cadunico: true,
            gasto_mensal_energia: "180.00",
            gasto_mensal_agua_esgoto: "90.00",
            gasto_mensal_gas_botijao_ou_canalizado: "100.00",
            gasto_mensal_telecom: "70.00",
            gasto_mensal_demais_itens_tributados: "400.00",
            ...inp,
          },
          bundles.tributario,
          refDate,
        ),
    },
  ],
  "gratuidade-justica": [
    {
      name: "simular_gratuidade_justica",
      title: "Gratuidade de Justiça, DPU/DPE & JEC",
      categoria: "Impostos & Justiça",
      description: "Verifica acesso gratuito à DPU (CSDPU 240/2025), DPE, gratuidade de custas (CPC art. 98) e dispensa de advogado no JEC/JEF.",
      inputSchema: {
        type: "object",
        properties: {
          tipo_causa: {
            type: "string",
            enum: ["civel_consumidor_particular", "federal_inss_caixa_rfb", "saude_sus_federal", "familia_pensao_guarda", "trabalhista_clt"],
          },
          valor_causa: { type: "number", minimum: 0 },
          renda_familiar_mensal: { type: "number", minimum: 0 },
          membros_familia: { type: "integer", minimum: 1, maximum: 30 },
          recebe_bolsa_familia_ou_bpc: { type: "boolean" },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluateGratuidadeAcesso(
          {
            tipo_causa: "civel_consumidor_particular",
            valor_causa: "15000.00",
            renda_familiar_mensal: "2500.00",
            membros_familia: 3,
            ...inp,
          },
          bundles.justica,
          refDate,
        ),
    },
  ],
  "pensao-alimenticia": [
    {
      name: "simular_pensao_alimenticia",
      title: "Pensão Alimentícia (Execução e Reajuste)",
      categoria: "Impostos & Justiça",
      description: "Simula rito de prisão civil (3 últimas parcelas) vs penhora (art. 523 CPC), reajuste pelo SM/índice e regra de maioridade.",
      inputSchema: {
        type: "object",
        properties: {
          cenario: { type: "string", enum: ["execucao_atraso", "reajuste_anual", "maioridade_exoneracao", "revisao_valor"] },
          valor_parcela_mensal: { type: "number", minimum: 0 },
          parcelas_atrasadas_total: { type: "integer", minimum: 0, maximum: 120 },
          base_reajuste: { type: "string", enum: ["salario_minimo", "percentual_indice"] },
          percentual_salario_minimo: { type: "number", minimum: 0, maximum: 500 },
          indice_reajuste_pct: { type: "number", minimum: 0, maximum: 100 },
          idade_alimentando: { type: "integer", minimum: 0, maximum: 100 },
          ganhos_liquidos_alimentante: { type: "number", minimum: 0 },
          data_referencia: { type: "string" },
        },
      },
      run: (inp, bundles, refDate) =>
        evaluatePensaoAlimenticia(
          { cenario: "execucao_atraso", valor_parcela_mensal: "800.00", parcelas_atrasadas_total: 4, possui_titulo_judicial_ou_acordo_homologado: true, ...inp },
          bundles.justica,
          refDate,
        ),
    },
  ],
};

export const WEBMCP_CATALOG = Object.entries(WEBMCP_SLUG_TOOLS).map(([slug, tools]) => ({
  slug,
  titulo: tools[0].title,
  categoria: tools[0].categoria,
  ferramentas: tools.map((t) => t.name),
}));

export function createWebMcpController({
  modelContext,
  bundles,
  openCalculator,
  getActiveSlug = () => null,
  baseUrl = "https://vstiago.github.io/direitos-br/",
} = {}) {
  const coreController = new AbortController();
  let activeController = null;
  let pendingSlug = undefined;
  let syncPromise = Promise.resolve();

  async function registerSafe(toolDef, signal) {
    if (!modelContext || typeof modelContext.registerTool !== "function") return;
    await Promise.resolve(modelContext.registerTool(toolDef, { signal }));
  }

  function makeCalculatorToolDef(slug, spec) {
    const pageUrl = new URL(`${slug}/`, baseUrl).href;
    return {
      name: spec.name,
      description: spec.description,
      inputSchema: spec.inputSchema,
      annotations: { readOnlyHint: true },
      async execute(input = {}, ctx = {}) {
        if (ctx?.signal?.aborted) {
          return { ok: false, error: "Execução cancelada pelo usuário ou navegador." };
        }
        const safeInput = input && typeof input === "object" ? input : {};
        const piiReason = containsPiiInInput(safeInput);
        if (piiReason) {
          return {
            ok: false,
            error: `Política Zero-PII: ${piiReason} Remova dados pessoais e envie apenas números anônimos.`,
          };
        }
        try {
          const refDate = normalizeRefDate(safeInput.data_referencia);
          const result = spec.run(safeInput, bundles, refDate);
          return sanitizeJsonValue({
            ok: true,
            calculadora: slug,
            url: pageUrl,
            resultado: result,
          });
        } catch (err) {
          return {
            ok: false,
            error: err instanceof Error ? err.message : String(err),
          };
        }
      },
    };
  }

  function syncActiveSlug(slug) {
    const normalized = slug && WEBMCP_SLUG_TOOLS[slug] ? slug : null;
    if (normalized === pendingSlug) return syncPromise;
    pendingSlug = normalized;
    if (activeController) {
      activeController.abort();
      activeController = null;
    }
    syncPromise = syncPromise
      .catch(() => {})
      .then(async () => {
        if (normalized !== pendingSlug || !normalized || coreController.signal.aborted) return;
        const controller = new AbortController();
        activeController = controller;
        const signal = controller.signal;
        for (const spec of WEBMCP_SLUG_TOOLS[normalized]) {
          if (signal.aborted || normalized !== pendingSlug) break;
          await registerSafe(makeCalculatorToolDef(normalized, spec), signal);
        }
      });
    return syncPromise;
  }

  async function init(initialSlug = null) {
    const coreSignal = coreController.signal;
    const allSlugs = WEBMCP_CATALOG.map((item) => item.slug);

    await registerSafe(
      {
        name: "listar_calculadoras",
        description:
          "Lista e filtra as 48 calculadoras oficiais do direitos-br com slug, categoria e URL direta.",
        inputSchema: {
          type: "object",
          properties: {
            busca: { type: "string", description: "Termo livre (ex.: voo, pensao, mei, ferias, sus)." },
            categoria: { type: "string", description: "Filtro opcional por nome de categoria." },
          },
        },
        annotations: { readOnlyHint: true },
        async execute(input = {}, ctx = {}) {
          if (ctx?.signal?.aborted) {
            return { ok: false, error: "Execução cancelada." };
          }
          const q = String(input?.busca || "").trim().toLowerCase();
          const catFilter = String(input?.categoria || "").trim().toLowerCase();
          const items = WEBMCP_CATALOG.filter((item) => {
            if (catFilter && !item.categoria.toLowerCase().includes(catFilter)) return false;
            if (!q) return true;
            return (
              item.slug.toLowerCase().includes(q) ||
              item.titulo.toLowerCase().includes(q) ||
              item.categoria.toLowerCase().includes(q) ||
              item.ferramentas.some((fn) => fn.includes(q))
            );
          }).map((item) => ({
            ...item,
            url: new URL(`${item.slug}/`, baseUrl).href,
          }));
          return { ok: true, total: items.length, calculadoras: items };
        },
      },
      coreSignal,
    );

    await registerSafe(
      {
        name: "abrir_calculadora",
        description:
          "Abre uma das 48 calculadoras na tela e habilita suas ferramentas de cálculo determinístico para o agente.",
        inputSchema: {
          type: "object",
          required: ["slug"],
          properties: {
            slug: { type: "string", enum: allSlugs, description: "Slug canônico da calculadora." },
          },
        },
        annotations: { readOnlyHint: false },
        async execute(input = {}, ctx = {}) {
          if (ctx?.signal?.aborted) {
            return { ok: false, error: "Execução cancelada." };
          }
          const slug = String(input?.slug || "").trim();
          const specs = WEBMCP_SLUG_TOOLS[slug];
          if (!specs) {
            return {
              ok: false,
              error: `Calculadora '${slug}' não encontrada. Chame listar_calculadoras para ver os 48 slugs.`,
            };
          }
          if (typeof openCalculator === "function") {
            openCalculator(slug);
          }
          await syncActiveSlug(slug);
          return {
            ok: true,
            slug,
            titulo: specs[0].title,
            url: new URL(`${slug}/`, baseUrl).href,
            ferramentas_ativas: specs.map((s) => s.name),
          };
        },
      },
      coreSignal,
    );

    await registerSafe(
      {
        name: "consultar_parametros_vigentes",
        description:
          "Consulta parâmetros normativos oficiais vigentes (2026/2027): salário mínimo, teto RGPS, Bolsa Família, IRPF, MCMV, ANAC, ANEEL, ANS, Pix MED etc.",
        inputSchema: {
          type: "object",
          properties: {
            data_referencia: { type: "string", description: "Opcional YYYY-MM-DD (ex.: 2026-10-15 ou 2027-02-01)." },
            tema: {
              type: "string",
              enum: ["geral", "social", "trabalho", "consumidor", "saude", "financeiro", "tributario", "justica"],
            },
          },
        },
        annotations: { readOnlyHint: true },
        async execute(input = {}, ctx = {}) {
          if (ctx?.signal?.aborted) {
            return { ok: false, error: "Execução cancelada." };
          }
          const refDate = normalizeRefDate(input?.data_referencia);
          const tema = String(input?.tema || "geral").trim().toLowerCase();
          const { params: sp } = loadParams(bundles.social, refDate);
          const cp = loadConsumidorParams(bundles.consumidor, refDate);
          const hp = loadSaudeParams(bundles.saude, refDate);
          const fp = loadFinanceiroParams(bundles.financeiro, refDate);
          const tp = bundles.tributario?.versions?.find((v) => v.meta.version === sp.meta.version) || bundles.tributario?.versions?.[0];
          const jp = bundles.justica?.versions?.find((v) => v.meta.version === sp.meta.version) || bundles.justica?.versions?.[0];

          const allSections = {
            versao: sp.meta.version,
            salario_minimo: sp.salario_minimo,
            bolsa_familia: sp.bolsa_familia,
            bpc_loas: sp.bpc_loas,
            mcmv: sp.mcmv,
            irrf: sp.irrf,
            inss_aposentadoria: sp.inss_aposentadoria,
            mei: sp.mei,
            anac: cp.anac,
            aneel: cp.aneel,
            ans: cp.ans,
            farmacia_popular: hp.farmacia_popular,
            pix_med: fp.pix_med,
            rotativo_consignado: fp.rotativo_consignado,
            irpf_anual: tp?.irpf_anual,
            cashback_reforma: tp?.cashback_reforma,
            gratuidade_acesso: jp?.gratuidade_acesso,
            pensao_alimenticia: jp?.pensao_alimenticia,
          };
          const topicKeys = {
            social: ["versao", "salario_minimo", "bolsa_familia", "bpc_loas", "mcmv"],
            trabalho: ["versao", "salario_minimo", "irrf", "inss_aposentadoria", "mei"],
            consumidor: ["versao", "anac", "aneel", "ans"],
            saude: ["versao", "farmacia_popular"],
            financeiro: ["versao", "pix_med", "rotativo_consignado"],
            tributario: ["versao", "irpf_anual", "cashback_reforma"],
            justica: ["versao", "gratuidade_acesso", "pensao_alimenticia"],
          };
          const picked = topicKeys[tema];
          const dados = picked
            ? Object.fromEntries(picked.map((k) => [k, allSections[k]]))
            : allSections;
          return sanitizeJsonValue({ ok: true, tema, calculadora_ativa: getActiveSlug(), dados });
        },
      },
      coreSignal,
    );

    await syncActiveSlug(initialSlug ?? getActiveSlug());
  }

  function destroy() {
    if (activeController) {
      activeController.abort();
      activeController = null;
    }
    pendingSlug = undefined;
    coreController.abort();
  }

  return {
    init,
    syncActiveSlug,
    destroy,
  };
}
