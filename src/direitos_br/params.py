"""Carregador determinístico de tabelas normativas versionadas por data."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from functools import lru_cache

from pydantic import BaseModel, ConfigDict

from direitos_br.core.params_loader import (
    ParameterVersionSummary as ParameterVersionSummary,
)
from direitos_br.core.params_loader import (
    load_toml_versions,
    select_params_for_date,
    summarize_versions,
)


class ParamsMeta(BaseModel):
    """Metadados da versão de parâmetros legais."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    version: str
    effective_from: date
    provisional: bool = False
    description: str
    legal_sources: list[str]


class SalarioMinimoParams(BaseModel):
    """Valores e frações oficiais do salário mínimo nacional."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    valor: Decimal
    um_quarto: Decimal
    meio: Decimal
    dois: Decimal
    tres: Decimal
    legal_basis: str


class BolsaFamiliaParams(BaseModel):
    """Parâmetros vigentes do Programa Bolsa Família e Regra de Proteção."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    limite_entrada_per_capita: Decimal
    brc_por_pessoa: Decimal
    piso_familiar: Decimal
    bpi_menor_7_anos: Decimal
    bvf_7_a_17_gestante_nutriz: Decimal
    regra_protecao_atual_limite_per_capita: Decimal
    regra_protecao_atual_meses: int
    regra_protecao_legada_limite_per_capita: Decimal
    regra_protecao_legada_meses: int
    regra_protecao_percentual: Decimal
    retorno_garantido_meses: int
    cadunico_max_meses_atualizacao: int
    legal_basis: str


class BpcLoasParams(BaseModel):
    """Parâmetros do BPC/LOAS e Auxílio-Inclusão."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    valor_mensal: Decimal
    parcelas_anuais: int
    limite_per_capita_administrativo: Decimal
    idade_minima_idoso: int
    auxilio_inclusao_valor: Decimal
    auxilio_inclusao_limite_remuneracao: Decimal
    cadunico_max_meses_atualizacao: int
    legal_basis: str


class TarifaSocialEnergiaParams(BaseModel):
    """Parâmetros da Tarifa Social de Energia Elétrica e Desconto Social."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    tsee_faixa_gratuita_kwh: int
    tsee_limite_per_capita_cadunico: Decimal
    tsee_limite_renda_familiar_aparelho_medico: Decimal
    desconto_social_faixa_cde_kwh: int
    desconto_social_limite_per_capita_min_exclusivo: Decimal
    desconto_social_limite_per_capita_max: Decimal
    cadunico_max_meses_atualizacao: int
    legal_basis: str


class TarifaSocialAguaParams(BaseModel):
    """Parâmetros da Tarifa Social de Água e Esgoto."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    desconto_percentual: Decimal
    faixa_consumo_m3: int
    limite_per_capita_cadunico: Decimal
    cadunico_max_meses_atualizacao: int
    legal_basis: str


class GasDoPovoParams(BaseModel):
    """Parâmetros do Programa Gás do Povo."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    limite_per_capita_cadunico: Decimal
    cadunico_max_meses_atualizacao: int
    minimo_membros_familia: int
    recargas_ano_2_a_3_membros: int
    recargas_ano_4_ou_mais_membros: int
    legal_basis: str


class PeDeMeiaParams(BaseModel):
    """Parâmetros do Programa Pé-de-Meia (Regular e EJA)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    limite_per_capita_cadunico: Decimal
    regular_idade_min: int
    regular_idade_max: int
    regular_matricula: Decimal
    regular_frequencia_parcela: Decimal
    regular_frequencia_parcelas_ano: int
    regular_conclusao: Decimal
    regular_enem: Decimal
    eja_idade_min: int
    eja_idade_max: int
    eja_matricula: Decimal
    eja_frequencia_parcela: Decimal
    eja_frequencia_parcelas_semestre: int
    eja_conclusao: Decimal
    eja_enem: Decimal
    legal_basis: str


class ExtrasParams(BaseModel):
    """Parâmetros dos demais programas sociais federais cobertos."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    farmacia_popular_itens_gratuitos: int
    farmacia_popular_fralda_idade_min: int
    dignidade_menstrual_idade_min: int
    dignidade_menstrual_idade_max: int
    dignidade_menstrual_limite_per_capita_geral: Decimal
    dignidade_menstrual_limite_per_capita_estudante: Decimal
    id_jovem_idade_min: int
    id_jovem_idade_max: int
    id_jovem_limite_renda_familiar_total: Decimal
    carteira_idoso_idade_min: int
    carteira_idoso_limite_renda_individual: Decimal
    isencao_concursos_limite_per_capita: Decimal
    legal_basis_farmacia_popular: str
    legal_basis_id_jovem: str
    legal_basis_carteira_idoso: str
    legal_basis_isencao_concursos: str


class SeguroDesempregoParams(BaseModel):
    """Parâmetros e faixas de cálculo do Seguro-Desemprego."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    piso: Decimal
    teto: Decimal
    faixa_1_limite: Decimal
    faixa_1_fator: Decimal
    faixa_2_limite: Decimal
    faixa_2_fator: Decimal
    faixa_2_base: Decimal
    parcelas_domestico: int
    parcelas_resgatado: int
    meses_min_domestico: int
    legal_basis: str


class AbonoSalarialParams(BaseModel):
    """Parâmetros do Abono Salarial PIS/PASEP."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    ano_base_referencia: int
    limite_remuneracao_mensal: Decimal
    min_anos_cadastro: int
    min_dias_trabalhados: int
    valor_maximo: Decimal
    legal_basis: str


class InssAposentadoriaParams(BaseModel):
    """Parâmetros das regras de transição e regra geral do INSS (EC 103/2019)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    piso: Decimal
    teto: Decimal
    pontos_mulher: int
    pontos_homem: int
    tempo_min_mulher_anos: int
    tempo_min_homem_anos: int
    idade_progressiva_mulher_meses: int
    idade_progressiva_homem_meses: int
    redutor_professor_anos: int
    idade_urbana_mulher: int
    idade_urbana_homem: int
    carencia_meses: int
    tempo_urbana_mulher_anos: int
    tempo_urbana_homem_pre_reforma_anos: int
    tempo_urbana_homem_pos_reforma_anos: int
    pedagio_100_idade_mulher: int
    pedagio_100_idade_homem: int
    idade_rural_mulher: int
    idade_rural_homem: int
    tempo_rural_anos: int
    legal_basis: str


class PronafParams(BaseModel):
    """Parâmetros do PRONAF / Plano Safra da Agricultura Familiar."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    limite_renda_bruta_anual_geral: Decimal
    max_modulos_fiscais: Decimal
    min_percentual_renda_rural: Decimal
    pronaf_b_limite_renda_bruta_anual: Decimal
    pronaf_b_limite_familia: Decimal
    pronaf_b_juros_anual: Decimal
    pronaf_custeio_alimentos_limite: Decimal
    pronaf_custeio_alimentos_juros_anual: Decimal
    pronaf_custeio_geral_juros_anual: Decimal
    pronaf_mais_alimentos_maquinas_pequenas_juros_anual: Decimal
    pronaf_mais_alimentos_geral_juros_anual: Decimal
    pronaf_jovem_idade_min: int
    pronaf_jovem_idade_max: int
    pronaf_jovem_limite: Decimal
    pronaf_jovem_juros_anual: Decimal
    legal_basis: str


class McmvParams(BaseModel):
    """Parâmetros do Programa Minha Casa, Minha Vida (Lei 14.620/2023 e Portaria MCID 333/2026)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    urbano_faixa_1_limite: Decimal
    urbano_faixa_2_limite: Decimal
    urbano_faixa_3_limite: Decimal
    urbano_faixa_4_limite: Decimal

    rural_faixa_1_limite_anual: Decimal
    rural_faixa_2_limite_anual: Decimal
    rural_faixa_3_limite_anual: Decimal

    teto_imovel_f1_f2_min: Decimal
    teto_imovel_f1_f2_max: Decimal
    teto_imovel_f3: Decimal
    teto_imovel_f4: Decimal

    subsidio_teto_norte: Decimal
    subsidio_teto_demais_regioes: Decimal

    juros_f1_no_ne_cotista: Decimal
    juros_f1_no_ne_nao_cotista: Decimal
    juros_f1_demais_cotista: Decimal
    juros_f1_demais_nao_cotista: Decimal

    juros_f2_no_ne_cotista_min: Decimal
    juros_f2_no_ne_cotista_max: Decimal
    juros_f2_demais_cotista_min: Decimal
    juros_f2_demais_cotista_max: Decimal
    adicional_nao_cotista: Decimal

    juros_f3_cotista: Decimal
    juros_f3_nao_cotista: Decimal
    juros_f4_padrao: Decimal

    prazo_max_meses: int
    comprometimento_max_renda_percentual: Decimal
    percentual_financiamento_tipico_max: Decimal
    legal_basis: str


class InssContribuicaoParams(BaseModel):
    """Alíquotas progressivas de contribuição do empregado CLT ao INSS e FGTS."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    faixa_1_limite: Decimal
    faixa_1_aliquota: Decimal
    faixa_2_limite: Decimal
    faixa_2_aliquota: Decimal
    faixa_3_limite: Decimal
    faixa_3_aliquota: Decimal
    faixa_4_limite: Decimal
    faixa_4_aliquota: Decimal
    fgts_aliquota: Decimal
    legal_basis: str


class IrrfParams(BaseModel):
    """Tabela progressiva mensal de IRRF, desconto simplificado e redução da Lei 15.270/2025."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    faixa_1_limite: Decimal
    faixa_1_aliquota: Decimal
    faixa_1_deducao: Decimal
    faixa_2_limite: Decimal
    faixa_2_aliquota: Decimal
    faixa_2_deducao: Decimal
    faixa_3_limite: Decimal
    faixa_3_aliquota: Decimal
    faixa_3_deducao: Decimal
    faixa_4_limite: Decimal
    faixa_4_aliquota: Decimal
    faixa_4_deducao: Decimal
    faixa_5_aliquota: Decimal
    faixa_5_deducao: Decimal
    deducao_por_dependente: Decimal
    desconto_simplificado_mensal: Decimal
    reducao_isencao_limite_rendimento: Decimal
    reducao_isencao_teto: Decimal
    reducao_gradual_limite_rendimento: Decimal
    reducao_gradual_constante: Decimal
    reducao_gradual_fator: Decimal
    legal_basis: str


class MeiParams(BaseModel):
    """Parâmetros vigentes de MEI (DAS, tetos anuais, tolerância 20% e IRPF)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    limite_anual_geral: Decimal
    limite_anual_caminhoneiro: Decimal
    tolerancia_excesso_percentual: Decimal
    inss_aliquota_geral: Decimal
    inss_aliquota_caminhoneiro: Decimal
    icms_fixo: Decimal
    iss_fixo: Decimal
    max_empregados: int
    presuncao_isencao_comercio: Decimal
    presuncao_isencao_transporte_passageiros: Decimal
    presuncao_isencao_servicos: Decimal
    legal_basis: str


class SimplesNacionalParams(BaseModel):
    """Parâmetros do Simples Nacional (Fator R, INSS pró-labore, Anexos III e V)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    fator_r_limite: Decimal
    inss_pro_labore_aliquota: Decimal
    teto_anual_simples: Decimal
    sublimite_iss_icms: Decimal
    anexo_3_faixa_1_limite: Decimal
    anexo_3_faixa_1_aliquota: Decimal
    anexo_3_faixa_1_deducao: Decimal
    anexo_3_faixa_2_limite: Decimal
    anexo_3_faixa_2_aliquota: Decimal
    anexo_3_faixa_2_deducao: Decimal
    anexo_3_faixa_3_limite: Decimal
    anexo_3_faixa_3_aliquota: Decimal
    anexo_3_faixa_3_deducao: Decimal
    anexo_3_faixa_4_limite: Decimal
    anexo_3_faixa_4_aliquota: Decimal
    anexo_3_faixa_4_deducao: Decimal
    anexo_3_faixa_5_limite: Decimal
    anexo_3_faixa_5_aliquota: Decimal
    anexo_3_faixa_5_deducao: Decimal
    anexo_3_faixa_6_limite: Decimal
    anexo_3_faixa_6_aliquota: Decimal
    anexo_3_faixa_6_deducao: Decimal
    anexo_5_faixa_1_limite: Decimal
    anexo_5_faixa_1_aliquota: Decimal
    anexo_5_faixa_1_deducao: Decimal
    anexo_5_faixa_2_limite: Decimal
    anexo_5_faixa_2_aliquota: Decimal
    anexo_5_faixa_2_deducao: Decimal
    anexo_5_faixa_3_limite: Decimal
    anexo_5_faixa_3_aliquota: Decimal
    anexo_5_faixa_3_deducao: Decimal
    anexo_5_faixa_4_limite: Decimal
    anexo_5_faixa_4_aliquota: Decimal
    anexo_5_faixa_4_deducao: Decimal
    anexo_5_faixa_5_limite: Decimal
    anexo_5_faixa_5_aliquota: Decimal
    anexo_5_faixa_5_deducao: Decimal
    anexo_5_faixa_6_limite: Decimal
    anexo_5_faixa_6_aliquota: Decimal
    anexo_5_faixa_6_deducao: Decimal
    legal_basis: str


class InssBeneficiosParams(BaseModel):
    """Parâmetros de benefícios do RGPS (Auxílio-Doença, Maternidade, Pensão e Salário-Família)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    salario_familia_limite_renda: Decimal
    salario_familia_cota: Decimal
    incapacidade_percentual: Decimal
    incapacidade_carencia_meses: int
    incapacidade_dias_empregador_clt: int
    maternidade_dias_padrao: int
    maternidade_dias_empresa_cidada: int
    maternidade_dias_aborto_nao_criminoso: int
    maternidade_carencia_pos_adi2110_meses: int
    pensao_cota_familiar: Decimal
    pensao_cota_por_dependente: Decimal
    pensao_min_contribuicoes_duracao_longa: int
    pensao_min_meses_uniao_duracao_longa: int
    pensao_duracao_curta_meses: int
    pensao_idade_3_anos_max: int
    pensao_idade_6_anos_max: int
    pensao_idade_10_anos_max: int
    pensao_idade_15_anos_max: int
    pensao_idade_20_anos_max: int
    pensao_idade_vitalicia_min: int
    legal_basis: str


class EducacaoSuperiorParams(BaseModel):
    """Parâmetros do ProUni, FIES / FIES Social e Pé-de-Meia Licenciaturas."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    prouni_limite_integral_per_capita: Decimal
    prouni_limite_parcial_per_capita: Decimal
    prouni_nota_minima_enem: Decimal
    prouni_ano_enem_min: int
    prouni_ano_enem_max: int
    fies_limite_per_capita: Decimal
    fies_renda_familiar_minima_regular: Decimal
    fies_social_limite_per_capita: Decimal
    fies_social_percentual_financiamento_max: int
    fies_social_reserva_vagas_percentual: int
    fies_nota_minima_enem: Decimal
    fies_ano_enem_minimo: int
    pe_de_meia_lic_nota_minima_enem: Decimal
    pe_de_meia_lic_bolsa_mensal: Decimal
    pe_de_meia_lic_poupanca_mensal: Decimal
    pe_de_meia_lic_total_mensal: Decimal
    pe_de_meia_lic_max_meses: int
    pe_de_meia_lic_prazo_ingresso_docencia_anos: int
    legal_basis_prouni: str
    legal_basis_fies: str
    legal_basis_pe_de_meia_lic: str


class PaaParams(BaseModel):
    """Parâmetros do Programa de Aquisição de Alimentos (PAA)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    limite_familia_cds: Decimal
    limite_familia_compra_direta: Decimal
    limite_familia_formacao_estoques: Decimal
    limite_familia_paa_leite: Decimal
    limite_familia_compra_institucional: Decimal
    limite_familia_emergencial_cds_cd: Decimal
    limite_org_cds: Decimal
    limite_org_compra_direta: Decimal
    limite_org_formacao_estoques: Decimal
    limite_org_formacao_estoques_primeira_op: Decimal
    limite_org_compra_institucional: Decimal
    limite_org_emergencial_cds_cd: Decimal
    percentual_minimo_mulheres_pct: Decimal
    percentual_minimo_compra_institucional_federal_pct: Decimal
    acrescimo_max_organicos_pct: Decimal
    legal_basis: str


class AcreditaParams(BaseModel):
    """Parâmetros do Programa Acredita (Acredita no Primeiro Passo e ProCred 360)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    primeiro_passo_idade_min: int
    primeiro_passo_idade_max: int
    primeiro_passo_idade_min_credito: int
    primeiro_passo_valor_min: Decimal
    primeiro_passo_valor_max: Decimal
    primeiro_passo_garantia_fgo_max_pct: Decimal
    primeiro_passo_cota_mulheres_min_pct: Decimal
    procred360_faturamento_max_anual: Decimal
    procred360_percentual_geral_pct: Decimal
    procred360_percentual_mulher_pct: Decimal
    procred360_teto_por_cnpj: Decimal
    procred360_spread_max_aa_pct: Decimal
    procred360_prazo_max_meses: int
    procred360_carencia_max_meses: int
    procred360_garantia_fgo_op_max_pct: Decimal
    procred360_garantia_fgo_carteira_max_pct: Decimal
    legal_basis: str


class MoveBrasilParams(BaseModel):
    """Parâmetros do Programa Move Brasil (Caminhões/Ônibus, Aplicativos/Táxi e Entregadores)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    prazo_resposta_elegibilidade_dias_uteis: int
    caminhoes_orcamento_total_bi: Decimal
    caminhoes_reserva_autonomos_bi: Decimal
    caminhoes_teto_beneficiario: Decimal
    caminhoes_prazo_max_meses_autonomo: int
    caminhoes_carencia_max_meses_autonomo: int
    caminhoes_taxa_ref_aa_pct: Decimal
    aplicativos_orcamento_total_bi: Decimal
    aplicativos_min_meses_atividade: int
    aplicativos_min_corridas: int
    aplicativos_teto_veiculo: Decimal
    aplicativos_prazo_max_meses: int
    aplicativos_carencia_max_meses: int
    aplicativos_taxa_max_aa_geral_pct: Decimal
    aplicativos_taxa_max_aa_mulher_pct: Decimal
    aplicativos_taxa_max_am_geral_pct: Decimal
    aplicativos_taxa_max_am_mulher_pct: Decimal
    aplicativos_itens_seguranca_max_pct: Decimal
    aplicativos_garantia_fgi_op_pct: Decimal
    entregadores_min_meses_atividade: int
    entregadores_min_entregas: int
    entregadores_min_meses_clt: int
    entregadores_moto_flex_max_cc: int
    entregadores_moto_eletrica_max_w: int
    entregadores_bike_eletrica_max_w: int
    entregadores_prazo_max_meses: int
    entregadores_carencia_max_meses: int
    entregadores_garantia_fgo_op_pct: Decimal
    legal_basis: str


class ReformaCasaBrasilParams(BaseModel):
    """Parâmetros do Programa Reforma Casa Brasil (Fundo Social / MCID)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    faixa_unica: bool
    faixa_1_renda_max: Decimal
    faixa_2_renda_max: Decimal
    renda_maxima_mensal: Decimal
    taxa_mensal_faixa_1_pct: Decimal
    taxa_mensal_faixa_2_pct: Decimal
    valor_credito_min: Decimal
    valor_credito_max: Decimal
    prazo_min_meses: int
    prazo_max_meses: int
    comprometimento_renda_max_pct: Decimal
    idade_mais_prazo_max_anos: int
    liberacao_inicial_pct: Decimal
    liberacao_final_pct: Decimal
    prazo_execucao_obra_dias: int
    max_servicos_por_contrato: int
    permite_fghab_todas_faixas: bool
    legal_basis: str


class FgtsSaqueAniversarioFaixa(BaseModel):
    """Faixa progressiva da tabela anual do Saque-Aniversário do FGTS."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    ate: Decimal | None = None
    aliquota_pct: Decimal
    parcela_adicional: Decimal


class FgtsSaqueAniversarioParams(BaseModel):
    """Parâmetros do Saque-Aniversário FGTS vs. Saque-Rescisão (Lei nº 8.036/1990)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    faixas: tuple[FgtsSaqueAniversarioFaixa, ...]
    carencia_retorno_mes_efetivacao: int
    janela_saque_meses_apos_aniversario: int
    multa_sem_justa_causa_pct: Decimal
    multa_acordo_mutuo_pct: Decimal
    antecipacao_carencia_dias: int
    antecipacao_valor_min_parcela: Decimal
    antecipacao_valor_max_parcela: Decimal
    antecipacao_max_parcelas: int
    antecipacao_max_parcelas_pos_transicao: int
    legal_basis: str


class PasseLivrePcdParams(BaseModel):
    """Parâmetros do Passe Livre Interestadual Digital PcD (Lei nº 8.899/1994)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    renda_per_capita_max_sm: Decimal
    vagas_gratuitas_min_por_veiculo: int
    antecedencia_minima_reserva_horas: int
    max_acompanhantes_cadastrados: int
    max_acompanhantes_por_viagem: int
    prazo_analise_dias: int
    portal_url: str
    legal_basis: str


class IsencaoVeiculoPcdParams(BaseModel):
    """Parâmetros da isenção tributária na compra de veículo PcD."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    regime_federal: str
    teto_preco_veiculo: Decimal
    limite_parcela_beneficio_federal: Decimal
    teto_imposto_seletivo: Decimal
    intervalo_aquisicao_anos: int
    validade_carta_autorizacao_dias: int
    min_portas_veiculo: int
    exige_fabricacao_nacional: bool
    exige_adaptacao_veicular: bool
    inclui_deficiencia_leve_e_tea_nivel_1: bool
    iof_potencia_max_cv: int
    iof_limite_uso_vida: int
    icms_ref_teto_isencao_total: Decimal
    icms_ref_teto_isencao_parcial: Decimal
    icms_convenio_vigente_ate: str
    legal_basis: str


class CnhSocialParams(BaseModel):
    """Parâmetros federais da CNH Social (Lei nº 15.153/2025 e CTB)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    idade_minima_anos: int
    renda_per_capita_max_sm: Decimal
    renda_familiar_total_max_sm: Decimal
    exige_alfabetizacao: bool
    exige_cadunico_ativo: bool
    exige_toxicologico_primeira_cnh_ab: bool
    fonte_custeio: str
    execucao_estadual_depende_edital_detran: bool
    legal_basis: str


class SeguroDefesoParams(BaseModel):
    """Parâmetros federais do Seguro-Defeso ao pescador artesanal."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    valor_parcela_sm: Decimal
    max_parcelas_anuais: int
    meses_minimos_rgp_homologado: int
    meses_comprovacao_venda_ou_gps_min: int
    janela_apuracao_meses: int
    prazo_pedido_dias_antes_inicio: int
    prazo_pedido_dias_apos_inicio: int
    exige_cadunico_ativo_sem_teto_renda: bool
    exige_biometria: bool
    exige_reap: bool
    orgao_gestor: str
    legal_basis: str


class InquilinatoParams(BaseModel):
    """Parametros da Lei do Inquilinato (Lei no 8.245/1991) e JEC."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    caucao_dinheiro_max_meses: int
    max_modalidades_garantia: int
    aviso_previo_transferencia_dias: int
    aviso_previo_prazo_indeterminado_dias: int
    prazo_minimo_denuncia_vazia_meses: int
    prazo_retomada_contrato_curto_anos: int
    prazo_acao_revisional_anos: int
    jec_sem_advogado_sm: int
    jec_com_advogado_sm: int
    legal_basis: str


class DistratoImovelParams(BaseModel):
    """Parametros da Lei do Distrato Imobiliario (Lei no 13.786/2018)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    arrependimento_estande_dias: int
    tolerancia_atraso_obra_dias: int
    indenizacao_atraso_mensal_pct: Decimal
    prazo_devolucao_culpa_incorporadora_dias: int
    retencao_max_sem_afetacao_pct: Decimal
    retencao_max_com_afetacao_pct: Decimal
    prazo_devolucao_sem_afetacao_dias: int
    prazo_devolucao_com_afetacao_pos_habitese_dias: int
    prazo_devolucao_revenda_dias: int
    fruicao_incorporacao_mensal_pct: Decimal
    loteamento_retencao_max_contrato_pct: Decimal
    loteamento_fruicao_mensal_pct: Decimal
    loteamento_max_parcelas_devolucao: int
    loteamento_inicio_devolucao_dias: int
    legal_basis: str


class EmpregadoDomesticoParams(BaseModel):
    """Parametros do Simples Domestico e DAE eSocial (LC no 150/2015)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    inss_patronal_aliquota: Decimal
    gilrat_aliquota: Decimal
    fgts_mensal_aliquota: Decimal
    fgts_reserva_indenizatoria_aliquota: Decimal
    vale_transporte_desconto_max_pct: Decimal
    dia_vencimento_dae: int
    dia_pagamento_salario: int
    dias_semana_vinculo_min: int
    legal_basis: str


class AdicionaisCltParams(BaseModel):
    """Parametros de adicionais de salario, DSR e estabilidades CLT."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    hora_extra_padrao_pct: Decimal
    hora_extra_domingo_feriado_pct: Decimal
    adicional_noturno_urbano_pct: Decimal
    hora_noturna_urbana_minutos: Decimal
    adicional_noturno_rural_pct: Decimal
    insalubridade_minimo_pct: Decimal
    insalubridade_medio_pct: Decimal
    insalubridade_maximo_pct: Decimal
    periculosidade_pct: Decimal
    estabilidade_gestante_meses_pos_parto: int
    estabilidade_acidentaria_meses: int
    estabilidade_cipa_meses_pos_mandato: int
    estabilidade_sindical_meses_pos_mandato: int
    legal_basis: str


class OnibusAnttParams(BaseModel):
    """Parametros de transporte rodoviario interestadual (ANTT Res. 6.033/2023)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    crianca_colo_idade_max_anos: int
    idoso_idade_min_anos: int
    idoso_renda_max_sm: Decimal
    idoso_vagas_gratuitas: int
    idoso_desconto_excedente_pct: Decimal
    id_jovem_idade_min_anos: int
    id_jovem_idade_max_anos: int
    id_jovem_renda_familiar_max_sm: Decimal
    id_jovem_vagas_gratuitas: int
    id_jovem_vagas_meia: int
    id_jovem_desconto_pct: Decimal
    antecedencia_cancelamento_horas: int
    antecedencia_reserva_gratuidade_horas: int
    antecedencia_embarque_gratuidade_min: int
    multa_cancelamento_max_pct: Decimal
    multa_remarcacao_pos_prazo_max_pct: Decimal
    validade_bilhete_meses: int
    prazo_reembolso_dias: int
    atraso_reacomodacao_horas: int
    atraso_assistencia_alimentacao_horas: int
    bagagem_bagageiro_max_kg: int
    bagagem_porta_embrulhos_max_kg: int
    bagagem_excesso_pct_tarifa_por_kg: Decimal
    umrp_valor_brl: Decimal
    indenizacao_dano_parcial_umrp: int
    indenizacao_extravio_umrp: int
    prazo_indenizacao_bagagem_dias: int
    legal_basis: str


class TransitoCtbParams(BaseModel):
    """Parametros do Codigo de Transito Brasileiro (CTB, SNE, CNH e prazos)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    multa_leve: Decimal
    pontos_leve: int
    multa_media: Decimal
    pontos_media: int
    multa_grave: Decimal
    pontos_grave: int
    multa_gravissima: Decimal
    pontos_gravissima: int
    teto_pontos_zero_gravissima: int
    teto_pontos_uma_gravissima: int
    teto_pontos_duas_ou_mais_gravissimas: int
    teto_pontos_ear: int
    reciclagem_preventiva_ear_min_pontos: int
    reciclagem_preventiva_ear_max_pontos: int
    desconto_pagamento_vencimento_pct: Decimal
    desconto_sne_pct: Decimal
    prazo_expedicao_na_dias: int
    prazo_expedicao_np_sem_defesa_dias: int
    prazo_expedicao_np_com_defesa_dias: int
    prazo_minimo_defesa_e_condutor_dias: int
    prazo_minimo_recurso_jari_dias: int
    janela_pontos_meses: int
    legal_basis: str


class PrioridadesMeiaEntradaParams(BaseModel):
    """Parametros federais de atendimento prioritario, meia-entrada e tramitacao."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    idoso_idade_min_anos: int
    superprioridade_idade_min_anos: int
    transporte_urbano_gratuito_federal_idade_anos: int
    doador_sangue_validade_comprovante_dias: int
    meia_entrada_desconto_pct: Decimal
    meia_entrada_cota_eventos_pct: Decimal
    id_jovem_idade_min_anos: int
    id_jovem_idade_max_anos: int
    id_jovem_renda_familiar_max_sm: Decimal
    vagas_estacionamento_idoso_pct: Decimal
    vagas_estacionamento_pcd_pct: Decimal
    legal_basis: str


class StatutoryParams(BaseModel):
    """Conjunto completo e versionado de parâmetros legais federais."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    meta: ParamsMeta
    salario_minimo: SalarioMinimoParams
    bolsa_familia: BolsaFamiliaParams
    bpc_loas: BpcLoasParams
    tarifa_social_energia: TarifaSocialEnergiaParams
    tarifa_social_agua: TarifaSocialAguaParams
    gas_do_povo: GasDoPovoParams
    pe_de_meia: PeDeMeiaParams
    extras: ExtrasParams
    seguro_desemprego: SeguroDesempregoParams
    abono_salarial: AbonoSalarialParams
    inss_aposentadoria: InssAposentadoriaParams
    pronaf: PronafParams
    mcmv: McmvParams
    inss_contribuicao: InssContribuicaoParams
    irrf: IrrfParams
    mei: MeiParams
    simples_nacional: SimplesNacionalParams
    inss_beneficios: InssBeneficiosParams
    educacao_superior: EducacaoSuperiorParams
    paa: PaaParams
    acredita: AcreditaParams
    move_brasil: MoveBrasilParams
    reforma_casa_brasil: ReformaCasaBrasilParams
    fgts_saque_aniversario: FgtsSaqueAniversarioParams
    passe_livre_pcd: PasseLivrePcdParams
    isencao_veiculo_pcd: IsencaoVeiculoPcdParams
    cnh_social: CnhSocialParams
    seguro_defeso: SeguroDefesoParams
    inquilinato: InquilinatoParams
    distrato_imovel: DistratoImovelParams
    empregado_domestico: EmpregadoDomesticoParams
    adicionais_clt: AdicionaisCltParams
    onibus_antt: OnibusAnttParams
    transito_ctb: TransitoCtbParams
    prioridades_meia_entrada: PrioridadesMeiaEntradaParams


@lru_cache(maxsize=1)
def _load_all_versions() -> tuple[StatutoryParams, ...]:
    return load_toml_versions(
        "direitos_br.data",
        StatutoryParams,
        get_effective_from=lambda item: item.meta.effective_from,
    )


def list_parameter_versions() -> list[ParameterVersionSummary]:
    """Lista todas as versões de parâmetros ordenadas cronologicamente."""
    return summarize_versions(_load_all_versions(), get_meta=lambda item: item.meta)


def load_params(reference_date: date | None = None) -> StatutoryParams:
    """Carrega a tabela de parâmetros vigente na data de referência informada."""
    return select_params_for_date(
        _load_all_versions(),
        reference_date=reference_date,
        get_effective_from=lambda item: item.meta.effective_from,
    )
