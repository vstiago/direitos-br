/**
 * Utilitários compartilhados de renderização (status labels, humanização e casos de demonstração).
 * Importado apenas sob demanda pelos módulos web/app/render-*.js — nunca no boot inicial.
 */

import { esc } from "./state.js";

export const STATUS_LABELS = {
  eligible: "Elegível",
  elegivel: "Elegível",
  already_receiving: "Já recebe",
  eligible_pending_cadunico: "Pendente CadÚnico",
  eligible_pending_documentation: "Pendente doc./RAIS",
  potentially_eligible_judicial: "Potencial via judicial",
  ineligible: "Não elegível",
  nao_elegivel: "Não elegível",
  aguardando_vigencia: "Aguardando vigência (2027)",
  atencao_procedimento: "Atenção ao procedimento",
  nao_aplicavel: "Não aplicável",
  direito_configurado: "Direito configurado",
  pendente_prazo_fornecedor: "Dentro do prazo / carência",
  pendente_analise_ou_prazo: "Em análise / prazo",
  elegivel_com_ressalvas: "Elegível com ressalvas",
  prazo_expirado_ou_nao_aplicavel: "Prazo expirado / não aplicável",
  requer_documentacao: "Requer documentação / protocolo",
  fora_do_elenco_ou_criterio: "Fora do elenco / critério",
  fora_do_prazo_ou_limite: "Fora do prazo / limite",
  orientacao_preventiva: "Orientação preventiva",
  via_judicial_excepcional: "Via judicial excepcional (STF)",
  alerta_irregularidade: "Alerta de irregularidade",
  alerta_abusividade: "Cláusula / multa abusiva",
  tolerancia_em_curso: "Dentro da tolerância (180d)",
  enquadramento_domestico: "Enquadramento doméstico (DAE)",
  alerta_diarista: "Perfil diarista (<= 2d/sem)",
  abaixo_salario_minimo: "Abaixo do salário mínimo",
  calculado: "Calculado",
  estabilidade_legal: "Estabilidade provisória legal",
  verificar_cct: "Verificar norma coletiva (CCT)",
  informativo: "Informativo",
  alerta_cobranca_ou_prazo: "Alerta de cobrança ou prazo",
  arquivamento_decadencia: "Arquivamento por decadência",
  conversao_advertencia_art267: "Conversão obrigatória (Art. 267 CTB)",
  defesa_ou_recurso_preservar_cnh: "Defesa/recurso para preservar CNH",
  reciclagem_preventiva_ear: "Reciclagem preventiva EAR (30–39 pts)",
  avaliar_sne_40_sem_recurso: "Avaliar SNE 40% (sem recurso)",
  pagamento_20_ou_defesa: "Desconto 20% ou defesa",
  superprioridade_80_mais: "Superprioridade (80+ anos)",
  prioridade_legal_caput: "Prioridade legal (caput)",
  prioridade_doador_sangue: "Prioridade doador (120 dias)",
  fila_comum: "Fila comum (prioridade ordinária)",
};

export const DEMO_CASES = {
  caso1: {
    cadunico_inscrito: true,
    cadunico_meses_desde_atualizacao: 6,
    cadunico_em_averiguacao: false,
    cpf_responsavel_regular: true,
    indigena_ou_quilombola: false,
    recebe_bolsa_familia_atualmente: false,
    bolsa_familia_valor_atual: "0.00",
    bolsa_familia_coorte_protecao: "post_2025_07",
    meses_em_regra_protecao: 0,
    saiu_bolsa_familia_ha_meses: null,
    despesas_medicas_continuas_nao_supridas: "0.00",
    consumo_energia_kwh_mes: 75,
    consumo_agua_m3_mes: 12,
    situacao_rua: false,
    membros: [
      { idade: 31, renda_mensal: "400.00", pessoa_que_menstrua: true },
      {
        idade: 17,
        renda_mensal: "0.00",
        estudante_ensino_medio_publico: true,
        modalidade_ensino_medio: "regular",
        ano_ensino_medio: 3,
      },
      { idade: 4, renda_mensal: "0.00" },
      { idade: 0, idade_meses: 4, renda_mensal: "0.00" },
    ],
  },
  caso2: {
    cadunico_inscrito: true,
    cadunico_meses_desde_atualizacao: 10,
    cadunico_em_averiguacao: false,
    cpf_responsavel_regular: true,
    indigena_ou_quilombola: false,
    recebe_bolsa_familia_atualmente: true,
    bolsa_familia_valor_atual: "749.00",
    bolsa_familia_coorte_protecao: "post_2025_07",
    meses_em_regra_protecao: 0,
    saiu_bolsa_familia_ha_meses: null,
    despesas_medicas_continuas_nao_supridas: "250.00",
    consumo_energia_kwh_mes: null,
    consumo_agua_m3_mes: null,
    situacao_rua: false,
    membros: [
      { idade: 67, renda_mensal: "0.00" },
      { idade: 35, renda_mensal: "650.00" },
      { idade: 10, renda_mensal: "0.00" },
    ],
  },
  caso3: {
    cadunico_inscrito: true,
    cadunico_meses_desde_atualizacao: 3,
    cadunico_em_averiguacao: false,
    cpf_responsavel_regular: true,
    indigena_ou_quilombola: false,
    recebe_bolsa_familia_atualmente: true,
    bolsa_familia_valor_atual: "691.00",
    bolsa_familia_coorte_protecao: "post_2025_07",
    meses_em_regra_protecao: 0,
    saiu_bolsa_familia_ha_meses: null,
    despesas_medicas_continuas_nao_supridas: "0.00",
    consumo_energia_kwh_mes: null,
    consumo_agua_m3_mes: null,
    situacao_rua: false,
    membros: [
      {
        idade: 28,
        renda_mensal: "0.00",
        pcd: true,
        recebe_bpc: true,
        proposta_emprego_formal_salario: "1900.00",
      },
      { idade: 26, renda_mensal: "0.00" },
      { idade: 5, renda_mensal: "0.00" },
    ],
  },
};

export function createDefaultMember() {
  return {
    idade: 30,
    idade_meses: null,
    renda_mensal: "0.00",
    renda_aprendiz_ou_estagio: "0.00",
    pcd: false,
    gestante: false,
    nutriz: false,
    recebe_bpc: false,
    recebe_aposentadoria_ate_1sm: false,
    recebe_auxilio_inclusao: false,
    estudante_ensino_medio_publico: false,
    modalidade_ensino_medio: "nenhuma",
    ano_ensino_medio: null,
    frequencia_escolar_adequada: true,
    doador_medula_ossea: false,
    pessoa_que_menstrua: false,
    usa_aparelho_medico_eletrico: false,
    proposta_emprego_formal_salario: null,
    cpf_regular: true,
  };
}

export function statusBadge(status) {
  const label = STATUS_LABELS[status] ?? status;
  return `<span class="status-badge status-${esc(status)}">${esc(label)}</span>`;
}

export function humanizeCitizenText(value) {
  return String(value ?? "")
    .replace(/\((coorte post_2025_07)\)/gi, "(regra atual)")
    .replace(/\((coorte pre_2025_07)\)/gi, "(regra anterior a jul/2025)")
    .replace(/\(coorte post_2025_07,\s*/gi, "(regra atual, ")
    .replace(/\(coorte pre_2025_07,\s*/gi, "(regra anterior a jul/2025, ")
    .replace(/\b(?:CBAF|CESAF|CEAF)\s*[—–-]\s*/g, "")
    .replace(/\bCEAF\s+(Grupo\s+[0-9A-Za-z/]+)\b/g, "Alto Custo $1")
    .replace(/\s*\((?:CBAF|CESAF|CEAF)\b([^)]*)\)/g, (_, rest) =>
      rest && rest.trim() ? ` (${rest.replace(/^\s*[—–-]\s*/, "").trim()})` : "",
    )
    .replace(/\bno\s+CEAF\b/g, "na Farmácia de Alto Custo")
    .replace(/\bdo\s+CEAF\b/g, "da Farmácia de Alto Custo")
    .replace(/\bpara\s+o\s+CEAF\b/g, "para a Farmácia de Alto Custo")
    .replace(/\bprocesso\s+CEAF\b/gi, "processo da Farmácia de Alto Custo")
    .replace(/\bCEAF estadual\b/gi, "Farmácia de Alto Custo estadual")
    .replace(/\bCEAF\b/g, "Farmácia de Alto Custo")
    .replace(/\bCBAF\b/g, "Posto de Saúde (UBS)")
    .replace(/\bCESAF\b/g, "Programa Especial do Ministério da Saúde")
    .replace(/\bRENAME\s*[—–-]\s*/g, "")
    .replace(/(^|\s)(na|da|à)\s+RENAME\/PCDT\b/g, "$1$2 lista oficial e protocolo do SUS")
    .replace(/(^|\s)(na|da|à)\s+RENAME\b/g, "$1$2 lista oficial do SUS")
    .replace(/\bRENAME\/PCDT\b/g, "lista oficial e protocolo do SUS")
    .replace(/\bRENAME\/SUS\b/g, "lista oficial do SUS")
    .replace(/\bRENAME\b/g, "lista oficial do SUS");
}
