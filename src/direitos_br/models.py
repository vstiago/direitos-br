"""Modelos Pydantic v2 estritamente tipados e com política zero-PII."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from direitos_br.core.citations import ActionStep, LegalCitation, StatutoryDeadline
from direitos_br.core.zero_pii import (
    FORBIDDEN_PII_KEYS as FORBIDDEN_PII_KEYS,
)
from direitos_br.core.zero_pii import (
    StrictZeroPIIModel as StrictZeroPIIModel,
)


class PersonProfile(StrictZeroPIIModel):
    """Perfil anônimo de um membro da família (sem dados pessoais identificáveis)."""

    idade: int = Field(ge=0, le=130, description="Idade em anos completos.")
    idade_meses: int | None = Field(
        default=None,
        ge=0,
        le=24,
        description="Idade em meses para bebês/crianças de 0 a 24 meses (ex.: BPI/BVF nutriz).",
    )
    renda_mensal: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Renda mensal bruta de trabalho, pensão ou outras fontes tributáveis (R$).",
    )
    renda_aprendiz_ou_estagio: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Renda de jovem aprendiz ou estágio supervisionado (excluída no BPC §9º).",
    )
    recebe_bpc: bool = Field(
        default=False,
        description="Indica se a pessoa já recebe BPC/LOAS.",
    )
    recebe_aposentadoria_ate_1sm: bool = Field(
        default=False,
        description="Indica se idoso recebe aposentadoria/pensão previdenciária de até 1 SM.",
    )
    valor_aposentadoria_ate_1sm: Decimal | None = Field(
        default=None,
        ge=Decimal("0.00"),
        description="Valor mensal da aposentadoria de até 1 SM (assume 1 SM se omitido).",
    )
    recebe_auxilio_inclusao: bool = Field(
        default=False,
        description="Indica se a pessoa já recebe Auxílio-Inclusão.",
    )
    pcd: bool = Field(
        default=False,
        description="Pessoa com deficiência (impedimento de longo prazo).",
    )
    gestante: bool = Field(default=False, description="Pessoa gestante.")
    nutriz: bool = Field(
        default=False,
        description="Pessoa nutriz com criança de até 6 meses na composição familiar.",
    )
    estudante_ensino_medio_publico: bool = Field(
        default=False,
        description="Matriculado(a) no ensino médio público (Regular ou EJA).",
    )
    modalidade_ensino_medio: Literal["nenhuma", "regular", "eja"] = Field(
        default="nenhuma",
        description="Modalidade no ensino médio público ('nenhuma', 'regular' ou 'eja').",
    )
    ano_ensino_medio: Literal[1, 2, 3] | None = Field(
        default=None,
        description="Série cursada no ensino médio (1, 2 ou 3) para elegibilidade ao bônus ENEM.",
    )
    frequencia_escolar_adequada: bool = Field(
        default=True,
        description="Atende ao requisito mínimo de frequência escolar (80% no Pé-de-Meia).",
    )
    doador_medula_ossea: bool = Field(
        default=False,
        description="Doador(a) de medula óssea cadastrado no REDOME (isenção Lei 13.656/2018).",
    )
    pessoa_que_menstrua: bool = Field(
        default=False,
        description="Elegível potencial ao Programa Dignidade Menstrual (10 a 49 anos).",
    )
    usa_aparelho_medico_eletrico: bool = Field(
        default=False,
        description="Uso contínuo de aparelho médico/hospitalar dependente de energia elétrica.",
    )
    proposta_emprego_formal_salario: Decimal | None = Field(
        default=None,
        ge=Decimal("0.00"),
        description="Salário bruto em oferta/contrato formal (simula Auxílio-Inclusão).",
    )
    cpf_regular: bool = Field(
        default=True,
        description="Situação cadastral regular do CPF na Receita Federal (booleano, sem número).",
    )


class HouseholdProfile(StrictZeroPIIModel):
    """Composição e situação socioeconômica anônima da família."""

    membros: list[PersonProfile] = Field(
        min_length=1,
        max_length=30,
        description="Lista de membros do grupo familiar (mínimo 1).",
    )
    cadunico_inscrito: bool = Field(
        default=True,
        description="Família inscrita no Cadastro Único (CadÚnico).",
    )
    cadunico_meses_desde_atualizacao: int = Field(
        default=0,
        ge=0,
        le=240,
        description="Meses desde a última atualização cadastral no CadÚnico.",
    )
    cadunico_em_averiguacao: bool = Field(
        default=False,
        description="Indica se o cadastro está em averiguação cadastral ou bloqueado.",
    )
    cpf_responsavel_regular: bool = Field(
        default=True,
        description="CPF da pessoa responsável familiar em situação regular (booleano).",
    )
    indigena_ou_quilombola: bool = Field(
        default=False,
        description="Família indígena ou quilombola registrada no CadÚnico.",
    )
    recebe_bolsa_familia_atualmente: bool = Field(
        default=False,
        description="Família já é beneficiária ativa do Bolsa Família.",
    )
    bolsa_familia_valor_atual: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor mensal atual recebido de Bolsa Família (R$).",
    )
    bolsa_familia_coorte_protecao: Literal["post_2025_07", "pre_2025_07"] = Field(
        default="post_2025_07",
        description="Coorte da Regra de Proteção ('post_2025_07' ou 'pre_2025_07').",
    )
    meses_em_regra_protecao: int = Field(
        default=0,
        ge=0,
        le=60,
        description="Quantidade de meses já transcorridos na Regra de Proteção.",
    )
    saiu_bolsa_familia_ha_meses: int | None = Field(
        default=None,
        ge=0,
        le=120,
        description="Meses desde desligamento anterior do Bolsa Família (Retorno Garantido).",
    )
    despesas_medicas_continuas_nao_supridas: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Gastos mensais contínuos de saúde não fornecidos pelo SUS (R$).",
    )
    consumo_energia_kwh_mes: int | None = Field(
        default=None,
        ge=0,
        le=10000,
        description="Consumo médio mensal de energia elétrica (kWh/mês).",
    )
    consumo_agua_m3_mes: int | None = Field(
        default=None,
        ge=0,
        le=1000,
        description="Consumo médio mensal de água (m³/mês).",
    )
    situacao_rua: bool = Field(
        default=False,
        description="Família ou membro em situação de rua.",
    )


class EligibilityStatus(StrEnum):
    """Classificação determinística de elegibilidade."""

    ELIGIBLE = "eligible"
    ELIGIBLE_PENDING_CADUNICO = "eligible_pending_cadunico"
    ELIGIBLE_PENDING_DOCUMENTATION = "eligible_pending_documentation"
    POTENTIALLY_ELIGIBLE_JUDICIAL = "potentially_eligible_judicial"
    ALREADY_RECEIVING = "already_receiving"
    INELIGIBLE = "ineligible"


class ProgramResult(BaseModel):
    """Resultado padronizado de avaliação de um programa social federal."""

    model_config = ConfigDict(extra="forbid")

    programa_id: str
    nome: str
    status: EligibilityStatus
    valor_mensal_estimado: Decimal | None = None
    valor_anual_estimado: Decimal | None = None
    base_legal: str
    resumo: str
    detalhes: dict[str, Any] = Field(default_factory=dict)
    pendencias: list[str] = Field(default_factory=list)
    proximos_passos: list[str] = Field(default_factory=list)


class BolsaFamiliaResult(BaseModel):
    """Detalhamento completo da avaliação e composição do Bolsa Família."""

    model_config = ConfigDict(extra="forbid")

    status: EligibilityStatus
    versao_parametros: str
    total_membros: int
    renda_familiar_considerada: Decimal
    renda_per_capita: Decimal
    limite_entrada_per_capita: Decimal
    limite_protecao_per_capita: Decimal
    brc: Decimal
    bco: Decimal
    bpi: Decimal
    bvf: Decimal
    valor_integral: Decimal
    valor_mensal: Decimal
    valor_anual: Decimal
    regime: Literal[
        "entrada_integral",
        "regra_de_protecao",
        "retorno_garantido_elegivel",
        "inelegivel",
    ]
    coorte_protecao: Literal["post_2025_07", "pre_2025_07"]
    meses_maximos_protecao: int
    meses_restantes_protecao: int
    retorno_garantido_aplicavel: bool
    base_legal: str
    resumo: str
    pendencias: list[str] = Field(default_factory=list)
    proximos_passos: list[str] = Field(default_factory=list)


class JobTransitionSimulationResult(BaseModel):
    """Simulação de ganho líquido ao aceitar emprego formal para família no Bolsa Família."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    coorte_protecao: Literal["post_2025_07", "pre_2025_07"]
    salario_bruto_proposto: Decimal
    renda_familiar_atual: Decimal
    renda_per_capita_atual: Decimal
    bolsa_familia_atual: Decimal
    renda_total_atual: Decimal
    renda_familiar_pos_emprego: Decimal
    renda_per_capita_pos_emprego: Decimal
    regime_pos_emprego: Literal[
        "integral",
        "regra_de_protecao",
        "encerramento_com_retorno_garantido",
    ]
    meses_duracao_regra_protecao: int
    bolsa_familia_durante_protecao: Decimal
    renda_total_durante_protecao: Decimal
    ganho_liquido_mensal_durante_protecao: Decimal
    renda_total_apos_protecao: Decimal
    ganho_liquido_mensal_apos_protecao: Decimal
    retorno_garantido_meses: int
    vale_a_pena_financeiramente: bool
    alertas_outros_programas: list[str] = Field(default_factory=list)
    resumo: str
    base_legal: str


class BpcAuditTrack(BaseModel):
    """Resultado de uma trilha de auditoria de renda (administrativa INSS ou judicial)."""

    model_config = ConfigDict(extra="forbid")

    elegivel: bool
    renda_considerada: Decimal
    renda_per_capita: Decimal
    limite_per_capita: Decimal
    itens_incluidos: list[str] = Field(default_factory=list)
    itens_excluidos: list[str] = Field(default_factory=list)
    observacao: str


class BpcMemberAudit(BaseModel):
    """Auditoria individual de elegibilidade ao BPC/LOAS e Auxílio-Inclusão."""

    model_config = ConfigDict(extra="forbid")

    membro_indice: int
    idade: int
    pcd: bool
    criterio_enquadramento: Literal["idoso_65_mais", "pcd", "nao_enquadrado"]
    status: EligibilityStatus
    trilha_administrativa: BpcAuditTrack
    trilha_judicial: BpcAuditTrack
    valor_mensal_bpc: Decimal | None = None
    valor_anual_bpc: Decimal | None = None
    elegivel_auxilio_inclusao: bool = False
    valor_mensal_auxilio_inclusao: Decimal | None = None
    motivo_auxilio_inclusao: str = ""


class BpcAndInclusaoResult(BaseModel):
    """Resultado consolidado da auditoria BPC/LOAS (trilha dupla) e Auxílio-Inclusão."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    bpc_programa: ProgramResult
    auxilio_inclusao_programa: ProgramResult
    auditorias_membros: list[BpcMemberAudit] = Field(default_factory=list)


class TarifasEGasResult(BaseModel):
    """Resultado combinado de Tarifa Social de Energia, Água e Gás do Povo."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    energia: ProgramResult
    agua: ProgramResult
    gas_do_povo: ProgramResult


class EducacaoEExtrasResult(BaseModel):
    """Resultado combinado de Pé-de-Meia e demais direitos sociais federais."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    pe_de_meia: ProgramResult
    farmacia_popular: ProgramResult
    id_jovem: ProgramResult
    carteira_pessoa_idoso: ProgramResult
    isencao_concursos_enem: ProgramResult


class CheckupReport(BaseModel):
    """Relatório completo do check-up determinístico de direitos sociais federais."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    data_referencia: date
    salario_minimo: Decimal
    total_membros: int
    renda_familiar_cadunico: Decimal
    renda_per_capita_cadunico: Decimal
    programas: list[ProgramResult]
    total_elegiveis: int
    total_pendentes_cadunico: int
    total_via_judicial: int
    total_ja_recebidos: int
    total_mensal_estimado: Decimal
    total_anual_estimado: Decimal
    aviso_legal: str


class SeguroDesempregoInput(StrictZeroPIIModel):
    """Dados anônimos do trabalhador dispensado para simulação do Seguro-Desemprego."""

    modalidade: Literal["clt_formal", "domestico", "resgatado"] = Field(
        default="clt_formal",
        description="Modalidade do seguro-desemprego ('clt_formal', 'domestico' ou 'resgatado').",
    )
    dispensa_sem_justa_causa: bool = Field(
        default=True,
        description="Dispensa sem justa causa, rescisão indireta ou resgate.",
    )
    media_ultimos_3_salarios: Decimal = Field(
        ge=Decimal("0.00"),
        description="Média aritmética dos últimos 3 salários anteriores à dispensa (R$).",
    )
    meses_trabalhados_janela: int = Field(
        ge=0,
        le=120,
        description="Meses trabalhados na janela legal (18m para 1ª, 12m para 2ª, 36m total).",
    )
    numero_solicitacao: Literal[1, 2, 3] = Field(
        default=1,
        description="Número da solicitação (1, 2 ou 3 para 3ª vez ou mais).",
    )
    possui_outra_renda_propria_suficiente: bool = Field(
        default=False,
        description="Possui outra renda própria (ex.: MEI ativo com faturamento) suficiente.",
    )
    recebe_beneficio_continuado_inss: bool = Field(
        default=False,
        description=(
            "Recebe benefício previdenciário continuado (exceto pensão ou auxílio-acidente)."
        ),
    )


class SeguroDesempregoResult(BaseModel):
    """Resultado determinístico da avaliação e cálculo de parcelas do Seguro-Desemprego."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    provisional: bool
    status: EligibilityStatus
    elegivel: bool
    modalidade: Literal["clt_formal", "domestico", "resgatado"]
    valor_parcela: Decimal
    quantidade_parcelas: int
    valor_total_estimado: Decimal
    faixa_aplicada: str
    motivos_inelegibilidade: list[str] = Field(default_factory=list)
    base_legal: str
    resumo: str
    proximos_passos: list[str] = Field(default_factory=list)


class AbonoSalarialInput(StrictZeroPIIModel):
    """Dados anônimos para verificação do Abono Salarial PIS/PASEP."""

    anos_cadastro_pis_pasep: int = Field(
        ge=0,
        le=80,
        description="Anos completos desde o primeiro vínculo com inscrição no PIS/PASEP.",
    )
    meses_trabalhados_ano_base: int = Field(
        ge=0,
        le=12,
        description="Meses trabalhados com carteira assinada no ano-base (1 a 12).",
    )
    dias_trabalhados_ano_base: int = Field(
        default=30,
        ge=0,
        le=366,
        description="Total de dias trabalhados no ano-base (mínimo 30 dias).",
    )
    remuneracao_media_mensal_ano_base: Decimal = Field(
        ge=Decimal("0.00"),
        description="Remuneração média mensal recebida no ano-base (R$).",
    )
    empregador_pessoa_juridica_contribuinte: bool = Field(
        default=True,
        description="Empregador é pessoa jurídica contribuinte do PIS/PASEP (exclui doméstico PF).",
    )
    informado_rais_esocial: bool = Field(
        default=True,
        description="Dados enviados corretamente pelo empregador na RAIS/eSocial.",
    )


class AbonoSalarialResult(BaseModel):
    """Resultado determinístico de elegibilidade e valor do Abono Salarial PIS/PASEP."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    provisional: bool
    ano_base_referencia: int
    status: EligibilityStatus
    elegivel: bool
    valor_abono: Decimal
    limite_remuneracao_mensal: Decimal
    motivos_inelegibilidade: list[str] = Field(default_factory=list)
    pendencias: list[str] = Field(default_factory=list)
    base_legal: str
    resumo: str
    proximos_passos: list[str] = Field(default_factory=list)


class InssProfile(StrictZeroPIIModel):
    """Perfil previdenciário anônimo para simulação de regras de transição do INSS."""

    sexo: Literal["F", "M"] = Field(description="Sexo registral no RGPS ('F' ou 'M').")
    idade_anos: int = Field(ge=0, le=120, description="Idade em anos completos.")
    idade_meses_adicionais: int = Field(
        default=0,
        ge=0,
        le=11,
        description="Meses adicionais além dos anos completos de idade (0 a 11).",
    )
    tempo_contribuicao_anos: Decimal = Field(
        ge=Decimal("0.0"),
        le=Decimal("80.0"),
        description="Tempo total de contribuição acumulado em anos (ex.: 30.5 = 30a 6m).",
    )
    carencia_meses: int = Field(
        default=180,
        ge=0,
        le=1000,
        description="Número de contribuições mensais válidas para carência (padrão 180).",
    )
    filiado_antes_reforma_2019: bool = Field(
        default=True,
        description="Já contribuía para o RGPS antes de 13/11/2019 (EC 103/2019).",
    )
    tempo_contribuicao_ate_2019_11_anos: Decimal | None = Field(
        default=None,
        ge=Decimal("0.0"),
        le=Decimal("70.0"),
        description="Tempo de contribuição acumulado até 13/11/2019 (para pedágios 50% e 100%).",
    )
    professor_educacao_basica: bool = Field(
        default=False,
        description="Comprovação exclusiva em efetivo magistério na educação básica.",
    )
    trabalhador_rural_segurado_especial: bool = Field(
        default=False,
        description="Enquadramento como trabalhador(a) rural / segurado(a) especial.",
    )
    media_salarial_desde_1994: Decimal | None = Field(
        default=None,
        ge=Decimal("0.00"),
        description="Média aritmética simples de todos os salários desde jul/1994 (R$).",
    )


class InssRuleEvaluation(BaseModel):
    """Avaliação individual de uma regra de aposentadoria ou transição no RGPS."""

    model_config = ConfigDict(extra="forbid")

    regra_id: str
    nome: str
    aplicavel: bool
    elegivel: bool
    requisitos_faltantes: list[str] = Field(default_factory=list)
    percentual_calculo: Decimal | None = None
    rmi_estimada: Decimal | None = None
    observacao: str


class InssSimulationResult(BaseModel):
    """Resultado consolidado da simulação de regras do INSS na data de referência."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    provisional: bool
    sexo: Literal["F", "M"]
    idade_anos_decimal: Decimal
    tempo_contribuicao_anos: Decimal
    pontos_atuais: Decimal
    regras: list[InssRuleEvaluation]
    melhor_regra_elegivel: str | None = None
    melhor_rmi_estimada: Decimal | None = None
    base_legal: str
    resumo: str
    proximos_passos: list[str] = Field(default_factory=list)


class PronafProfile(StrictZeroPIIModel):
    """Perfil anônimo de unidade familiar rural para enquadramento no PRONAF."""

    possui_caf_ativo: bool = Field(
        default=True,
        description=(
            "Unidade familiar possui Cadastro Nacional da Agricultura Familiar (CAF) ativo."
        ),
    )
    renda_bruta_anual_familiar: Decimal = Field(
        ge=Decimal("0.00"),
        description="Renda Bruta Anual Familiar (RBAF) dos últimos 12 meses (R$).",
    )
    area_modulos_fiscais: Decimal = Field(
        default=Decimal("1.0"),
        ge=Decimal("0.0"),
        le=Decimal("1000.0"),
        description="Área do estabelecimento rural em módulos fiscais (máx. 4,0 para PRONAF).",
    )
    mao_de_obra_predominantemente_familiar: bool = Field(
        default=True,
        description="Utiliza predominantemente mão de obra da própria família.",
    )
    empregados_permanentes: int = Field(
        default=0,
        ge=0,
        le=100,
        description="Quantidade de empregados permanentes contratados.",
    )
    percentual_renda_rural: Decimal = Field(
        default=Decimal("100.0"),
        ge=Decimal("0.0"),
        le=Decimal("100.0"),
        description="Percentual da renda familiar originada do estabelecimento rural (mín. 50%).",
    )
    producao_alimentos_cesta_basica_ou_organicos: bool = Field(
        default=False,
        description="Cultivo de alimentos da cesta básica, sociobiodiversidade ou orgânicos.",
    )
    aquisicao_maquinas_pequenas: bool = Field(
        default=False,
        description="Demanda crédito para máquinas/implementos agrícolas de pequeno porte.",
    )
    proponente_mulher: bool = Field(
        default=False,
        description="Operação contratada por agricultora familiar (PRONAF Mulher).",
    )
    proponente_idade: int = Field(
        default=35,
        ge=0,
        le=120,
        description="Idade do(a) proponente (16 a 29 anos habilita PRONAF Jovem).",
    )
    beneficiario_reforma_agraria_ou_credito_fundiario: bool = Field(
        default=False,
        description="Assentado(a) PNRA/PNCF/PCRF (PRONAF A ou A/C).",
    )
    indigena_ou_quilombola: bool = Field(
        default=False,
        description="Produtor(a) indígena ou quilombola residente em território reconhecido.",
    )


class PronafLineMatch(BaseModel):
    """Linha de crédito do PRONAF compatível com o perfil informado."""

    model_config = ConfigDict(extra="forbid")

    linha_id: str
    nome: str
    elegivel: bool
    taxa_juros_anual: Decimal
    teto_financiamento: Decimal | None = None
    observacao: str


class PronafResult(BaseModel):
    """Resultado determinístico de elegibilidade e linhas do PRONAF (Plano Safra 2026/2027)."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    provisional: bool
    status: EligibilityStatus
    elegivel_enquadramento_geral: bool
    linhas_elegiveis: list[PronafLineMatch] = Field(default_factory=list)
    motivos_inelegibilidade: list[str] = Field(default_factory=list)
    pendencias: list[str] = Field(default_factory=list)
    base_legal: str
    resumo: str
    proximos_passos: list[str] = Field(default_factory=list)


class McmvInput(StrictZeroPIIModel):
    """Entrada estritamente anônima para simulação do Minha Casa, Minha Vida."""

    area: Literal["urbana", "rural"] = "urbana"
    regiao: Literal["norte", "nordeste", "centro_oeste", "sudeste", "sul"] = "sudeste"
    renda_familiar_bruta_mensal: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    renda_familiar_bruta_anual: Decimal | None = Field(default=None, ge=Decimal("0.00"))
    valor_beneficios_excluidos_mensal: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Bolsa Família, BPC, Seguro-Desemprego ou Auxílio-Doença/Acidente já somados.",
    )
    possui_bolsa_familia_ou_bpc: bool = False
    cotista_fgts_36_meses: bool = False
    valor_imovel: Decimal = Field(default=Decimal("220000.00"), gt=Decimal("0.00"))
    valor_entrada_e_fgts: Decimal = Field(default=Decimal("20000.00"), ge=Decimal("0.00"))
    prazo_meses: int = Field(default=360, ge=12, le=420)
    primeiro_imovel: bool = True


class McmvResult(BaseModel):
    """Resultado determinístico do enquadramento e simulação MCMV."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    provisional: bool
    status: EligibilityStatus
    area: Literal["urbana", "rural"]
    regiao: Literal["norte", "nordeste", "centro_oeste", "sudeste", "sul"]
    faixa: str
    faixa_descricao: str
    renda_considerada_mensal: Decimal
    renda_considerada_anual: Decimal
    valor_beneficios_excluidos_mensal: Decimal
    imovel_dentro_teto: bool
    teto_imovel_min: Decimal | None = None
    teto_imovel_max: Decimal | None = None
    subsidio_maximo_regiao: Decimal
    isencao_parcelas_faixa_1_subsidiada: bool
    taxa_juros_anual_min: Decimal | None = None
    taxa_juros_anual_max: Decimal | None = None
    taxa_juros_anual_simulacao: Decimal | None = None
    valor_imovel: Decimal
    valor_entrada_e_fgts: Decimal
    valor_financiado_base: Decimal
    prazo_meses: int
    primeira_parcela_sac: Decimal | None = None
    parcela_price: Decimal | None = None
    parcela_maxima_renda_30: Decimal
    cabe_na_renda_30: bool | None = None
    alertas: list[str] = Field(default_factory=list)
    motivos_inelegibilidade: list[str] = Field(default_factory=list)
    base_legal: str
    resumo: str
    proximos_passos: list[str] = Field(default_factory=list)


class SalarioLiquidoInput(StrictZeroPIIModel):
    """Entrada estritamente anônima para cálculo de salário líquido CLT, INSS e IRRF."""

    salario_bruto: Decimal = Field(gt=Decimal("0.00"), description="Salário bruto mensal (R$).")
    numero_dependentes: int = Field(
        default=0,
        ge=0,
        le=30,
        description="Quantidade de dependentes legais no IRRF.",
    )
    pensao_alimenticia: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Pensão alimentícia judicial ou em escritura pública dedutível (R$/mês).",
    )
    outras_deducoes_legais: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Outras deduções legais admitidas (ex.: previdência complementar oficial).",
    )
    outros_descontos_folha: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Descontos não dedutíveis do IRRF (ex.: vale-transporte, plano de saúde).",
    )
    inss_manual: Decimal | None = Field(
        default=None,
        ge=Decimal("0.00"),
        description="Opcional: valor manual de INSS já retido na fonte (ex.: múltiplos vínculos).",
    )
    dependentes_salario_familia: int = Field(
        default=0,
        ge=0,
        le=30,
        description="Filhos ou equiparados até 14 anos ou inválidos para cota de Salário-Família.",
    )


class InssFaixaDetalhe(BaseModel):
    """Detalhamento da parcela progressiva de contribuição ao INSS por faixa salarial."""

    model_config = ConfigDict(extra="forbid")

    faixa: int
    aliquota_percentual: Decimal
    base_na_faixa: Decimal
    contribuicao: Decimal


class SalarioLiquidoResult(BaseModel):
    """Resultado determinístico do cálculo de Salário Líquido CLT, INSS, IRRF 2026 e FGTS."""

    model_config = ConfigDict(extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    salario_bruto: Decimal
    inss_descontado: Decimal
    inss_aliquota_efetiva_percentual: Decimal
    inss_no_teto: bool
    inss_faixas: list[InssFaixaDetalhe] = Field(default_factory=list)
    deducoes_legais_total: Decimal
    desconto_simplificado: Decimal
    metodo_deducao: Literal["simplificado", "legal"]
    deducao_aplicada: Decimal
    base_calculo_irrf: Decimal
    irrf_aliquota_marginal_percentual: Decimal
    irrf_parcela_deduzir: Decimal
    irrf_tabela_progressiva: Decimal
    reducao_lei_15270_faixa: Literal["isencao_total", "reducao_gradual", "sem_reducao"]
    reducao_lei_15270_aplicada: Decimal
    irrf_devido: Decimal
    irrf_aliquota_efetiva_percentual: Decimal
    economia_anual_lei_15270: Decimal
    fgts_deposito_empregador: Decimal
    outros_descontos: Decimal
    total_descontos: Decimal
    salario_familia_elegivel: bool = False
    salario_familia_cotas: int = 0
    salario_familia_valor: Decimal = Decimal("0.00")
    salario_liquido: Decimal
    alerts: list[str] = Field(default_factory=list)
    legal_basis: list[str] = Field(default_factory=list)
    audit_trail: list[str] = Field(default_factory=list)


RescisaoTipo = Literal[
    "sem_justa_causa",
    "pedido_demissao",
    "justa_causa",
    "acordo_mutuo",
    "termino_contrato_prazo",
]


class RescisaoCltInput(StrictZeroPIIModel):
    """Entrada estritamente anônima para simulação de rescisão trabalhista CLT."""

    salario_bruto: Decimal = Field(gt=Decimal("0.00"), description="Salário bruto mensal (R$).")
    tipo_rescisao: RescisaoTipo = Field(
        default="sem_justa_causa",
        description="Modalidade do desligamento CLT.",
    )
    aviso_previo: Literal["indenizado", "trabalhado", "dispensado", "nao_cumprido"] = Field(
        default="indenizado",
        description="Regime de cumprimento do aviso prévio.",
    )
    dias_trabalhados_no_mes: int = Field(
        default=15,
        ge=0,
        le=31,
        description="Dias trabalhados no mês da rescisão (0 a 31).",
    )
    anos_completos_empresa: int = Field(
        default=2,
        ge=0,
        le=60,
        description="Anos completos de contrato (define adicional de 3 dias/ano da Lei 12.506).",
    )
    meses_trabalhados_no_ano: int = Field(
        default=6,
        ge=0,
        le=12,
        description="Avos (meses >= 15 dias) de 13º salário no ano da saída (antes da projeção).",
    )
    ferias_vencidas_periodos: int = Field(
        default=0,
        ge=0,
        le=3,
        description="Quantidade de períodos completos de férias vencidas e não gozadas.",
    )
    meses_ferias_proporcionais: int = Field(
        default=6,
        ge=0,
        le=12,
        description="Avos de férias proporcionais do período aquisitivo atual (antes da projeção).",
    )
    saldo_fgts: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Saldo acumulado na conta vinculada FGTS para cálculo de multa e saque (R$).",
    )
    numero_dependentes: int = Field(default=0, ge=0, le=30)
    pensao_alimenticia: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    adiantamento_13_recebido: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    incluir_projecao_aviso_previo: bool = Field(
        default=True,
        description="Projeta aviso prévio indenizado em +avos de 13º e férias (OJ 82 SDI-1 TST).",
    )


class RescisaoCltResult(BaseModel):
    """Resultado determinístico do Termo de Rescisão CLT, tributos e FGTS."""

    model_config = ConfigDict(extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    tipo_rescisao: RescisaoTipo
    aviso_previo_dias_lei_12506: int
    avos_projecao_aviso: int
    saldo_salario: Decimal
    aviso_previo_indenizado: Decimal
    desconto_aviso_previo: Decimal
    decimo_terceiro_avos: int
    decimo_terceiro_proporcional: Decimal
    ferias_vencidas: Decimal
    terco_ferias_vencidas: Decimal
    ferias_proporcionais_avos: int
    ferias_proporcionais: Decimal
    terco_ferias_proporcionais: Decimal
    total_proventos_trct: Decimal
    inss_sobre_saldo_salario: Decimal
    irrf_sobre_saldo_salario: Decimal
    inss_sobre_decimo_terceiro: Decimal
    irrf_sobre_decimo_terceiro: Decimal
    desconto_adiantamento_13: Decimal
    total_descontos_trct: Decimal
    liquido_rescisao_trct: Decimal
    fgts_deposito_rescisao: Decimal
    fgts_multa_aliquota_percentual: Decimal
    fgts_multa_rescisoria: Decimal
    fgts_saque_permitido: bool
    fgts_saque_percentual: int
    fgts_total_estimado_saque: Decimal
    total_geral_com_fgts: Decimal
    direito_seguro_desemprego: bool
    alerts: list[str] = Field(default_factory=list)
    legal_basis: list[str] = Field(default_factory=list)
    audit_trail: list[str] = Field(default_factory=list)


class FeriasInput(StrictZeroPIIModel):
    """Entrada estritamente anônima para cálculo de férias CLT com opcional de abono."""

    salario_bruto: Decimal = Field(gt=Decimal("0.00"), description="Salário bruto mensal (R$).")
    media_variaveis: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Média mensal de horas extras, comissões e adicionais habituais (R$).",
    )
    dias_gozo: int = Field(
        default=30,
        ge=5,
        le=30,
        description="Dias de descanso efetivo de férias (5 a 30).",
    )
    dias_abono_pecuniario: int = Field(
        default=0,
        ge=0,
        le=10,
        description="Dias convertidos em dinheiro (abono pecuniário, máx. 10).",
    )
    adiantar_primeira_parcela_13: bool = Field(
        default=False,
        description="Inclui adiantamento de 50% da 1ª parcela do 13º salário nas férias.",
    )
    numero_dependentes: int = Field(default=0, ge=0, le=30)
    pensao_alimenticia: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    outras_deducoes_legais: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))

    @model_validator(mode="after")
    def _validate_dias_totais(self) -> FeriasInput:
        if self.dias_gozo + self.dias_abono_pecuniario > 30:
            raise ValueError(
                "A soma de dias_gozo e dias_abono_pecuniario não pode ultrapassar 30 dias."
            )
        return self


class FeriasResult(BaseModel):
    """Resultado determinístico do recibo de férias CLT, abono pecuniário e tributos."""

    model_config = ConfigDict(extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    remuneracao_base: Decimal
    dias_gozo: int
    dias_abono_pecuniario: int
    valor_ferias_gozadas: Decimal
    terco_ferias_gozadas: Decimal
    base_tributavel: Decimal
    valor_abono_pecuniario: Decimal
    terco_abono_pecuniario: Decimal
    total_abono_isento: Decimal
    adiantamento_primeira_parcela_13: Decimal
    total_bruto: Decimal
    inss_descontado: Decimal
    metodo_deducao_irrf: Literal["simplificado", "legal"]
    base_calculo_irrf: Decimal
    irrf_tabela_progressiva: Decimal
    reducao_lei_15270_aplicada: Decimal
    irrf_devido: Decimal
    pensao_alimenticia: Decimal
    total_descontos: Decimal
    valor_liquido: Decimal
    alerts: list[str] = Field(default_factory=list)
    legal_basis: list[str] = Field(default_factory=list)
    audit_trail: list[str] = Field(default_factory=list)


class DecimoTerceiroInput(StrictZeroPIIModel):
    """Entrada estritamente anônima para cálculo de 13º salário (1ª e 2ª parcelas)."""

    salario_bruto: Decimal = Field(gt=Decimal("0.00"), description="Salário bruto mensal (R$).")
    media_variaveis: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Média mensal de variáveis habituais no ano (R$).",
    )
    meses_trabalhados: int = Field(
        default=12,
        ge=1,
        le=12,
        description="Quantidade de meses com >= 15 dias trabalhados no ano (1 a 12 avos).",
    )
    numero_dependentes: int = Field(default=0, ge=0, le=30)
    pensao_alimenticia: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    outras_deducoes_legais: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    adiantamento_ja_recebido: Decimal | None = Field(
        default=None,
        ge=Decimal("0.00"),
        description="Valor opcional já recebido na 1ª parcela (padrão: 50% do bruto).",
    )


class DecimoTerceiroResult(BaseModel):
    """Resultado determinístico do 13º salário (Lei nº 4.090/1962 e Lei nº 15.270/2025)."""

    model_config = ConfigDict(extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    remuneracao_base: Decimal
    meses_trabalhados: int
    valor_bruto_total: Decimal
    primeira_parcela: Decimal
    inss_descontado: Decimal
    metodo_deducao_irrf: Literal["simplificado", "legal"]
    base_calculo_irrf: Decimal
    irrf_tabela_progressiva: Decimal
    reducao_lei_15270_faixa: Literal["isencao_total", "reducao_gradual", "sem_reducao"]
    reducao_lei_15270_aplicada: Decimal
    irrf_devido: Decimal
    pensao_alimenticia: Decimal
    total_descontos: Decimal
    valor_liquido_total: Decimal
    segunda_parcela_liquida: Decimal
    fgts_total_empregador: Decimal
    alerts: list[str] = Field(default_factory=list)
    legal_basis: list[str] = Field(default_factory=list)
    audit_trail: list[str] = Field(default_factory=list)


MeiCategoria = Literal[
    "comercio_industria",
    "servicos",
    "comercio_e_servicos",
    "caminhoneiro_icms",
    "caminhoneiro_iss",
    "caminhoneiro_ambos",
]


class MeiInput(StrictZeroPIIModel):
    """Entrada estritamente anônima para cálculo de DAS-MEI, teto e IRPF."""

    categoria: MeiCategoria = Field(
        default="servicos",
        description="Enquadramento de atividade MEI (geral ou caminhoneiro).",
    )
    faturamento_anual_acumulado: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Receita bruta anual acumulada no ano-calendário (R$).",
    )
    meses_atividade_no_ano: int = Field(
        default=12,
        ge=1,
        le=12,
        description="Meses de CNPJ ativo no ano-calendário (12 se ano cheio; 1..11 se abertura).",
    )
    despesas_comprovadas_anuais: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Despesas operacionais anuais comprovadas por notas/recibos (R$).",
    )


class MeiResult(BaseModel):
    """Resultado determinístico de DAS-MEI, limite proporcional, desenquadramento e IRPF."""

    model_config = ConfigDict(extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    categoria: MeiCategoria
    das_inss: Decimal
    das_icms: Decimal
    das_iss: Decimal
    das_mensal_total: Decimal
    das_anual_estimado: Decimal
    limite_anual_integral: Decimal
    limite_mensal_medio: Decimal
    limite_proporcional: Decimal
    limite_tolerancia_20_porcento: Decimal
    faturamento_anual_acumulado: Decimal
    percentual_uso_limite: Decimal
    valor_excedente: Decimal
    enquadramento_status: Literal[
        "regular", "excesso_ate_20_porcento", "desenquadramento_retroativo"
    ]
    max_empregados: int
    presuncao_isencao_percentual: Decimal
    lucro_evidenciado: Decimal
    parcela_isenta_irpf: Decimal
    parcela_tributavel_irpf: Decimal
    cobertura_previdenciaria: list[str] = Field(default_factory=list)
    alerts: list[str] = Field(default_factory=list)
    legal_basis: list[str] = Field(default_factory=list)
    audit_trail: list[str] = Field(default_factory=list)


RegimePjTipo = Literal["simples_fator_r", "simples_anexo_3", "simples_anexo_5", "mei"]


class ComparadorCltPjInput(StrictZeroPIIModel):
    """Entrada estritamente anônima para comparação líquida anual/mensal CLT vs. PJ."""

    salario_clt_bruto: Decimal = Field(
        gt=Decimal("0.00"),
        description="Salário bruto mensal CLT (R$).",
    )
    beneficios_clt_mensais: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Soma mensal de VR/VA, plano de saúde e outros benefícios CLT isentos (R$).",
    )
    faturamento_pj_mensal: Decimal = Field(
        gt=Decimal("0.00"),
        description="Faturamento bruto mensal como PJ (nota fiscal, R$).",
    )
    regime_pj: RegimePjTipo = Field(
        default="simples_fator_r",
        description="Regime tributário PJ simulado (Simples Fator R, Anexo III, Anexo V ou MEI).",
    )
    custos_fixos_pj_mensais: Decimal = Field(
        default=Decimal("300.00"),
        ge=Decimal("0.00"),
        description="Custos operacionais PJ mensais (contabilidade, taxa bancária, certificado).",
    )
    numero_dependentes: int = Field(default=0, ge=0, le=30)
    pensao_alimenticia: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    pro_labore_mensal: Decimal | None = Field(
        default=None,
        ge=Decimal("0.00"),
        description="Pró-labore mensal opcional (padrão: 28% Fator R ou 1 SM).",
    )
    incluir_fgts_no_comparativo: bool = Field(
        default=True,
        description="Inclui depósito anual de FGTS (8%) na remuneração total equivalente da CLT.",
    )


class ComparadorCltPjResult(BaseModel):
    """Resultado comparativo determinístico CLT (salário, 13º, férias, FGTS) vs. PJ."""

    model_config = ConfigDict(extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    clt_salario_bruto: Decimal
    clt_salario_liquido_mensal: Decimal
    clt_inss_mensal: Decimal
    clt_irrf_mensal: Decimal
    clt_ferias_liquidas: Decimal
    clt_decimo_terceiro_liquido: Decimal
    clt_fgts_anual: Decimal
    clt_beneficios_anuais: Decimal
    clt_total_anual: Decimal
    clt_equivalente_mensal: Decimal
    pj_faturamento_mensal: Decimal
    pj_rbt12_estimado: Decimal
    pj_regime_solicitado: RegimePjTipo
    pj_anexo_aplicado: Literal["anexo_3", "anexo_5", "mei"]
    pj_fator_r_percentual: Decimal
    pj_aliquota_efetiva_das_percentual: Decimal
    pj_das_mensal: Decimal
    pj_pro_labore_mensal: Decimal
    pj_inss_pro_labore_mensal: Decimal
    pj_irrf_pro_labore_mensal: Decimal
    pj_total_impostos_mensal: Decimal
    pj_custos_fixos_mensais: Decimal
    pj_carga_tributaria_efetiva_percentual: Decimal
    pj_liquido_mensal: Decimal
    pj_liquido_anual: Decimal
    diferenca_mensal_pj_menos_clt: Decimal
    diferenca_anual_pj_menos_clt: Decimal
    razao_pj_sobre_clt_percentual: Decimal
    regime_mais_vantajoso: Literal["pj", "clt", "empate"]
    alerts: list[str] = Field(default_factory=list)
    legal_basis: list[str] = Field(default_factory=list)
    audit_trail: list[str] = Field(default_factory=list)


IncapacidadeCategoria = Literal[
    "empregado_clt",
    "domestico",
    "avulso",
    "contribuinte_individual_mei",
    "facultativo",
    "segurado_especial",
]


class IncapacidadeTemporariaInput(StrictZeroPIIModel):
    """Entrada estritamente anônima para Auxílio por Incapacidade Temporária."""

    media_salarios_contribuicao: Decimal = Field(
        gt=Decimal("0.00"),
        description="Média dos 100% salários de contribuição desde jul/1994 (R$).",
    )
    media_ultimos_12_salarios: Decimal | None = Field(
        default=None,
        gt=Decimal("0.00"),
        description="Opcional: média dos 12 últimos salários (teto art. 29 par. 10 Lei 8.213).",
    )
    contribuicoes_carencia_meses: int = Field(default=12, ge=0, le=1000)
    mantem_qualidade_segurado: bool = True
    acidente_ou_doenca_grave_isenta_carencia: bool = False
    categoria_segurado: IncapacidadeCategoria = "empregado_clt"
    dias_afastamento: int = Field(default=30, ge=1, le=730)


class IncapacidadeTemporariaResult(BaseModel):
    """Resultado determinístico do Auxílio por Incapacidade Temporária (RGPS)."""

    model_config = ConfigDict(extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    elegivel: bool
    isento_carencia: bool
    carencia_exigida_meses: int
    salario_beneficio_base: Decimal
    rmi_91_porcento: Decimal
    limitado_media_ultimos_12: bool
    rmi_mensal: Decimal
    dias_afastamento: int
    dias_pagos_empregador: int
    dias_pagos_inss: int
    valor_estimado_inss_periodo: Decimal
    motivos_inelegibilidade: list[str] = Field(default_factory=list)
    alerts: list[str] = Field(default_factory=list)
    legal_basis: list[str] = Field(default_factory=list)
    audit_trail: list[str] = Field(default_factory=list)


MaternidadeCategoria = Literal[
    "empregada_clt",
    "domestica",
    "avulsa",
    "contribuinte_individual",
    "mei",
    "facultativa",
    "segurada_especial",
    "desempregada_periodo_graca",
]

MaternidadeEvento = Literal[
    "parto",
    "adocao_guarda",
    "natimorto",
    "aborto_nao_criminoso",
]


class SalarioMaternidadeInput(StrictZeroPIIModel):
    """Entrada estritamente anônima para cálculo do Salário-Maternidade."""

    categoria_segurada: MaternidadeCategoria = "empregada_clt"
    evento: MaternidadeEvento = "parto"
    remuneracao_ou_media_mensal: Decimal = Field(
        default=Decimal("1621.00"),
        ge=Decimal("0.00"),
        description="Remuneração integral (CLT) ou média/SC mensal dos últimos 12 meses (R$).",
    )
    contribuicoes_meses: int = Field(default=12, ge=0, le=1000)
    mantem_qualidade_segurada: bool = True
    empresa_cidada: bool = False


class SalarioMaternidadeResult(BaseModel):
    """Resultado determinístico do Salário-Maternidade (Lei 8.213/91, ADI 2.110/IN 188)."""

    model_config = ConfigDict(extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    elegivel: bool
    categoria_segurada: MaternidadeCategoria
    evento: MaternidadeEvento
    carencia_exigida_meses: int
    duracao_dias: int
    rmi_mensal: Decimal
    valor_total_estimado: Decimal
    responsavel_pagamento: Literal["empregador_com_compensacao_inss", "inss_direto"]
    motivos_inelegibilidade: list[str] = Field(default_factory=list)
    alerts: list[str] = Field(default_factory=list)
    legal_basis: list[str] = Field(default_factory=list)
    audit_trail: list[str] = Field(default_factory=list)


class PensaoMorteInput(StrictZeroPIIModel):
    """Entrada estritamente anônima para cálculo de Pensão por Morte (EC 103/2019)."""

    valor_aposentadoria_ou_base_instituidor: Decimal = Field(
        gt=Decimal("0.00"),
        description="Aposentadoria que o instituidor recebia ou a que teria direito (R$).",
    )
    numero_dependentes: int = Field(default=1, ge=1, le=20)
    existe_dependente_invalido_ou_pcd_grave: bool = False
    unica_fonte_renda_formal: bool = True
    inclui_conjuge_ou_companheiro: bool = True
    idade_conjuge_no_obito: int | None = Field(default=None, ge=14, le=120)
    meses_casamento_ou_uniao: int = Field(default=24, ge=0, le=1000)
    contribuicoes_instituidor_meses: int = Field(default=18, ge=0, le=1000)
    obito_acidente_ou_doenca_trabalho: bool = False
    mantem_qualidade_segurado_no_obito: bool = True


class PensaoMorteResult(BaseModel):
    """Resultado determinístico da Pensão por Morte (EC 103/2019 e Portaria ME 424/2020)."""

    model_config = ConfigDict(extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    elegivel: bool
    base_calculo: Decimal
    numero_dependentes: int
    cota_percentual: Decimal
    valor_bruto_cotas: Decimal
    valor_mensal_total: Decimal
    valor_por_dependente: Decimal
    duracao_conjuge_tipo: Literal[
        "nao_aplicavel", "temporaria_4_meses", "temporaria", "vitalicia", "idade_nao_informada"
    ]
    duracao_conjuge_meses: int | None = None
    duracao_conjuge_descricao: str
    motivos_inelegibilidade: list[str] = Field(default_factory=list)
    alerts: list[str] = Field(default_factory=list)
    legal_basis: list[str] = Field(default_factory=list)
    audit_trail: list[str] = Field(default_factory=list)


ProuniPerfilEscolar = Literal[
    "escola_publica_integral",
    "particular_bolsa_integral",
    "particular_bolsa_parcial",
    "particular_sem_bolsa",
    "misto_publica_particular",
    "pcd",
    "professor_rede_publica",
]


class ProuniFiesInput(StrictZeroPIIModel):
    """Entrada estritamente anônima para avaliação conjunta do ProUni e FIES / FIES Social."""

    renda_familiar_bruta_mensal: Decimal = Field(
        ge=Decimal("0.00"),
        description="Renda familiar mensal bruta somada de todos os membros da casa (R$).",
    )
    numero_membros_familia: int = Field(
        default=1,
        ge=1,
        le=30,
        description="Quantidade total de pessoas na família (incluindo o candidato).",
    )
    media_enem: Decimal = Field(
        ge=Decimal("0.00"),
        le=Decimal("1000.00"),
        description="Média simples das 5 notas do ENEM (0 a 1000).",
    )
    nota_redacao: Decimal = Field(
        default=Decimal("500.00"),
        ge=Decimal("0.00"),
        le=Decimal("1000.00"),
        description="Nota da redação do ENEM (precisa ser > 0).",
    )
    ano_enem: int = Field(
        default=2025,
        ge=2000,
        le=2030,
        description="Ano da edição do ENEM utilizada pelo candidato.",
    )
    participou_como_treineiro: bool = Field(
        default=False,
        description="Se true, a edição foi realizada apenas como treineiro.",
    )
    perfil_escolar_prouni: ProuniPerfilEscolar = Field(
        default="escola_publica_integral",
        description="Trajetória escolar no ensino médio ou cota legal aplicável ao ProUni.",
    )
    curso_licenciatura_ou_pedagogia: bool = Field(
        default=False,
        description="Indica se o curso pretendido é licenciatura presencial ou Pedagogia.",
    )
    possui_diploma_superior: bool = Field(
        default=False,
        description="Indica se o candidato já possui diploma de curso superior.",
    )
    cadunico_ativo: bool = Field(
        default=False,
        description="Indica inscrição ativa e atualizada no CadÚnico (para FIES Social).",
    )
    possui_contrato_fies_em_aberto: bool = Field(
        default=False,
        description="Indica existência de contrato FIES ativo ou inadimplente não quitado.",
    )


class ProuniFiesResult(BaseModel):
    """Resultado determinístico da elegibilidade para ProUni e FIES / FIES Social."""

    model_config = ConfigDict(extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    renda_per_capita: Decimal
    prouni_status: EligibilityStatus
    prouni_bolsa_tipo: Literal["integral_100", "parcial_50", "nao_elegivel"]
    prouni_bolsa_percentual: int
    prouni_dispensa_renda_professor: bool
    prouni_motivos: list[str] = Field(default_factory=list)
    fies_status: EligibilityStatus
    fies_modalidade: Literal["fies_social", "fies_regular", "nao_elegivel"]
    fies_financiamento_ate_100: bool
    fies_dispensa_comprovacao_cpsa: bool
    fies_motivos: list[str] = Field(default_factory=list)
    pode_combinar_prouni_parcial_com_fies: bool
    elegivel_pe_de_meia_licenciaturas_indicativo: bool
    proximos_passos: list[str] = Field(default_factory=list)
    alerts: list[str] = Field(default_factory=list)
    legal_basis: list[str] = Field(default_factory=list)
    audit_trail: list[str] = Field(default_factory=list)


class PeDeMeiaLicenciaturasInput(StrictZeroPIIModel):
    """Entrada estritamente anônima para simulação do Pé-de-Meia Licenciaturas."""

    media_enem: Decimal = Field(
        ge=Decimal("0.00"),
        le=Decimal("1000.00"),
        description="Média simples das 5 provas do ENEM (exige >= 650,00 pontos).",
    )
    nota_redacao: Decimal = Field(
        default=Decimal("600.00"),
        ge=Decimal("0.00"),
        le=Decimal("1000.00"),
        description="Nota da redação do ENEM (deve ser superior a zero).",
    )
    participou_como_treineiro: bool = Field(
        default=False,
        description="Se true, participou apenas como treineiro.",
    )
    forma_ingresso: Literal["sisu", "prouni", "fies", "outro"] = Field(
        default="sisu",
        description="Processo seletivo federal de ingresso na licenciatura.",
    )
    curso_licenciatura_presencial: bool = Field(
        default=True,
        description="Curso presencial de licenciatura reconhecido pelo MEC (EAD não elegível).",
    )
    duracao_curso_meses: int = Field(
        default=48,
        ge=12,
        le=72,
        description="Prazo regular de integralização da licenciatura em meses (12 a 72).",
    )
    instituicao_habilitada_mec: bool = Field(
        default=True,
        description="Instituição de Ensino Superior aderente ao edital CAPES/MEC.",
    )


class PeDeMeiaLicenciaturasResult(BaseModel):
    """Resultado determinístico do Pé-de-Meia Licenciaturas (Portaria CAPES nº 6/2025)."""

    model_config = ConfigDict(extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    status: EligibilityStatus
    elegivel: bool
    meses_beneficio_considerados: int
    bolsa_mensal_saque_livre: Decimal
    poupanca_mensal_retida: Decimal
    total_mensal: Decimal
    total_saque_livre_curso: Decimal
    total_poupanca_acumulada_curso: Decimal
    total_acumulado_curso: Decimal
    prazo_ingresso_rede_publica_anos: int
    motivos_inelegibilidade: list[str] = Field(default_factory=list)
    alerts: list[str] = Field(default_factory=list)
    proximos_passos: list[str] = Field(default_factory=list)
    legal_basis: list[str] = Field(default_factory=list)
    audit_trail: list[str] = Field(default_factory=list)


class PaaInput(StrictZeroPIIModel):
    """Entrada estritamente anônima para simulação do PAA (Decreto nº 11.802/2023)."""

    modalidade: Literal[
        "compra_doacao_simultanea",
        "compra_direta",
        "formacao_estoques",
        "paa_leite",
        "compra_institucional",
    ] = Field(
        default="compra_doacao_simultanea",
        description="Modalidade de execução do Programa de Aquisição de Alimentos (PAA).",
    )
    perfil_fornecedor: Literal["unidade_familiar", "organizacao_fornecedora"] = Field(
        default="unidade_familiar",
        description="Atuação como unidade familiar individual ou organização/cooperativa.",
    )
    possui_caf_ativo: bool = Field(
        default=True,
        description="Possui CAF (Cadastro Nacional da Agricultura Familiar) ativo.",
    )
    possui_dap_ativa: bool = Field(
        default=False,
        description="Possui DAP (Declaração de Aptidão ao PRONAF) ainda vigente.",
    )
    agricultor_familiar_lei_11326: bool = Field(
        default=True,
        description="Enquadramento nos requisitos da Lei nº 11.326/2006 (ou urbano/periurbano).",
    )
    participacao_dupla_cds: bool = Field(
        default=False,
        description="Participa na CDS individualmente e também via organização (art. 6º § 4º).",
    )
    situacao_emergencial_ou_especial: bool = Field(
        default=False,
        description="Enquadramento com resolução GGPAA para situação especial/emergencial.",
    )
    primeira_operacao_estoques: bool = Field(
        default=False,
        description="Primeira operação da organização em Formação de Estoques (teto R$ 500 mil).",
    )
    numero_orgaos_compradores: int = Field(
        default=1,
        ge=1,
        le=50,
        description="Quantidade de órgãos compradores distintos na Compra Institucional.",
    )
    valor_ja_vendido_ano: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor já comercializado no ano-calendário na modalidade selecionada (R$).",
    )
    producao_organica_ou_agroecologica: bool = Field(
        default=False,
        description="Produção orgânica ou agroecológica certificada (acréscimo de até 30%).",
    )
    mulher_agricultora: bool = Field(
        default=False,
        description="Proponente agricultora ou participação majoritária de mulheres.",
    )
    jovem_rural_18_29: bool = Field(
        default=False,
        description="Juventude rural (18 a 29 anos).",
    )
    povo_indigena_ou_comunidade_tradicional: bool = Field(
        default=False,
        description="Povo indígena, quilombola ou comunidade tradicional.",
    )
    assentado_reforma_agraria: bool = Field(
        default=False,
        description="Beneficiário(a) assentado(a) da reforma agrária.",
    )
    cadunico_ativo: bool = Field(
        default=False,
        description="Família inscrita no Cadastro Único (CadÚnico).",
    )
    fornecimento_cozinha_solidaria: bool = Field(
        default=False,
        description="Fornecimento destinado a Cozinhas Solidárias / segurança alimentar.",
    )
    reference_date: date | None = Field(
        default=None,
        description="Data de referência normativa opcional (ISO YYYY-MM-DD).",
    )


class PaaResult(BaseModel):
    """Resultado determinístico do Programa de Aquisição de Alimentos (PAA)."""

    model_config = ConfigDict(extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    status: EligibilityStatus
    elegivel: bool
    modalidade: str
    perfil_fornecedor: str
    limite_anual_base: Decimal
    limite_anual_aplicavel: Decimal
    saldo_disponivel_ano: Decimal
    excedeu_limite: bool
    acrescimo_organico_max_pct: Decimal
    prioridades_selecao: list[str] = Field(default_factory=list)
    motivos: list[str] = Field(default_factory=list)
    pendencias: list[str] = Field(default_factory=list)
    alerts: list[str] = Field(default_factory=list)
    proximos_passos: list[str] = Field(default_factory=list)
    audit_trail: list[str] = Field(default_factory=list)
    legal_basis: str


class AcreditaInput(StrictZeroPIIModel):
    """Entrada estritamente anônima para roteamento no Programa Acredita (Lei 14.995/2024)."""

    perfil_empreendedor: Literal["informal_pf", "mei", "microempresa", "epp_ou_maior"] = Field(
        default="mei",
        description="Enquadramento jurídico atual do empreendimento ou pessoa física.",
    )
    idade: int = Field(
        default=32,
        ge=0,
        le=120,
        description="Idade em anos completos do(a) proponente.",
    )
    cadunico_ativo: bool = Field(
        default=False,
        description="Inscrição ativa no Cadastro Único (CadÚnico).",
    )
    cadunico_atualizado_24m: bool = Field(
        default=True,
        description="Cadastro Único atualizado há menos de 24 meses.",
    )
    beneficiario_bolsa_familia: bool = Field(
        default=False,
        description="Família beneficiária do Programa Bolsa Família.",
    )
    faturamento_bruto_anual_anterior: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Receita/faturamento bruto anual registrado no exercício anterior (R$).",
    )
    empresa_liderada_por_mulher: bool = Field(
        default=False,
        description="Empresa com mulheres dirigentes ou sócias majoritárias (> 50% do capital).",
    )
    mulher_empreendedora: bool = Field(
        default=False,
        description="Titular mulher (MEI ou empreendedora individual).",
    )
    agricultor_familiar_ou_tradicional: bool = Field(
        default=False,
        description="Agricultor(a) familiar, pescador(a) artesanal ou povo tradicional.",
    )
    pessoa_com_deficiencia: bool = Field(
        default=False,
        description="Empreendedor(a) com deficiência (PcD).",
    )
    cnpj_regular_e_declaracao_entregue: bool = Field(
        default=True,
        description="CNPJ ativo e declaração fiscal (DASN-SIMEI ou ECF/DEFIS) entregue.",
    )
    taxa_selic_referencia_aa_pct: Decimal | None = Field(
        default=None,
        ge=Decimal("0.00"),
        le=Decimal("50.00"),
        description="Taxa SELIC anual de referência opcional (% a.a.) para estimar teto de juros.",
    )
    reference_date: date | None = Field(
        default=None,
        description="Data de referência normativa opcional (ISO YYYY-MM-DD).",
    )


class AcreditaResult(BaseModel):
    """Resultado determinístico para Acredita no Primeiro Passo e ProCred 360."""

    model_config = ConfigDict(extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    primeiro_passo_status: EligibilityStatus
    primeiro_passo_valor_min: Decimal
    primeiro_passo_valor_max: Decimal
    primeiro_passo_garantia_fgo_max_pct: Decimal
    primeiro_passo_motivos: list[str] = Field(default_factory=list)
    procred360_status: EligibilityStatus
    procred360_percentual_faturamento_pct: Decimal
    procred360_limite_credito_estimado: Decimal
    procred360_taxa_juros_formula: str
    procred360_taxa_max_estimada_aa_pct: Decimal | None
    procred360_prazo_max_meses: int
    procred360_carencia_max_meses: int
    procred360_motivos: list[str] = Field(default_factory=list)
    linha_recomendada: Literal[
        "ambas",
        "primeiro_passo",
        "procred_360",
        "pronampe_alternativo",
        "nenhuma",
    ]
    prioridades: list[str] = Field(default_factory=list)
    aviso_analise_bancaria: str
    alerts: list[str] = Field(default_factory=list)
    proximos_passos: list[str] = Field(default_factory=list)
    audit_trail: list[str] = Field(default_factory=list)
    legal_basis: str


class MoveBrasilInput(StrictZeroPIIModel):
    """Entrada estritamente anônima para checklist e elegibilidade no Move Brasil."""

    modalidade: Literal[
        "caminhoes_onibus",
        "aplicativos_taxistas",
        "entregadores_motoapps",
    ] = Field(
        default="aplicativos_taxistas",
        description="Eixo do Move Brasil: Caminhões/Ônibus, Aplicativos/Táxi ou Entregadores.",
    )
    perfil: Literal[
        "caminhoneiro_autonomo",
        "cooperativado_carga",
        "empresa_transporte",
        "motorista_aplicativo",
        "taxista",
        "cooperativa_taxi",
        "entregador_aplicativo",
        "entregador_clt",
    ] = Field(
        default="motorista_aplicativo",
        description="Perfil profissional do(a) solicitante.",
    )
    mulher_condutora: bool = Field(
        default=False,
        description="Condutora mulher (juros reduzidos e até 10% em itens de segurança).",
    )
    conta_gov_br_ativa: bool = Field(
        default=True,
        description="Possui conta gov.br ativa para solicitação digital de elegibilidade.",
    )
    meses_atividade_mesma_plataforma_ou_empresa: int = Field(
        default=12,
        ge=0,
        le=600,
        description="Meses de cadastro ativo na mesma plataforma ou emprego CLT.",
    )
    corridas_ou_entregas_periodo: int = Field(
        default=150,
        ge=0,
        le=100000,
        description="Quantidade de corridas ou entregas concluídas na mesma plataforma.",
    )
    plataforma_credenciada_mdic: bool = Field(
        default=True,
        description="Plataforma integrada/credenciada ao MDIC para envio automático de dados.",
    )
    rntrc_ou_licenca_regular: bool = Field(
        default=True,
        description="RNTRC regular (carga), licença táxi ativa ou regularidade cadastral.",
    )
    cnh_compativel: bool = Field(
        default=True,
        description="CNH compatível (C/D/E carga; B+EAR app/táxi; A moto; dispensada bike).",
    )
    veiculo_novo: bool = Field(
        default=True,
        description="Veículo zero-quilômetro (ou seminovo elegível para autônomo/app).",
    )
    veiculo_nacional_ou_lista_mdic: bool = Field(
        default=True,
        description="Modelo habilitado pelo BNDES/MDIC e em conformidade com conteúdo local.",
    )
    propulsao_sustentavel_ou_elegivel: bool = Field(
        default=True,
        description="Atende propulsão elegível (elétrico/híbrido/flex/etanol/moto <=165cc).",
    )
    valor_veiculo: Decimal = Field(
        default=Decimal("100000.00"),
        ge=Decimal("0.00"),
        description="Valor de referência do veículo na nota fiscal/proposta (R$).",
    )
    bicicleta_eletrica_ate_1000w: bool = Field(
        default=False,
        description="Veículo de duas rodas é bicicleta/autopropelido elétrico até 1.000W.",
    )
    reference_date: date | None = Field(
        default=None,
        description="Data de referência normativa opcional (ISO YYYY-MM-DD).",
    )


class MoveBrasilResult(BaseModel):
    """Resultado determinístico de elegibilidade e checklist do Programa Move Brasil."""

    model_config = ConfigDict(extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    modalidade: str
    perfil: str
    status: EligibilityStatus
    elegivel_habilitacao: bool
    teto_financiamento_referencia: Decimal | None
    prazo_max_meses: int
    carencia_max_meses: int
    taxa_juros_max_aa_pct: Decimal
    taxa_juros_max_am_pct: Decimal | None
    garantia_fundo_nome: str
    garantia_cobertura_op_pct: Decimal | None
    prazo_resposta_govbr_dias_uteis: int
    checklist_documentos: list[str] = Field(default_factory=list)
    motivos_inelegibilidade: list[str] = Field(default_factory=list)
    pendencias: list[str] = Field(default_factory=list)
    aviso_analise_bancaria: str
    alerts: list[str] = Field(default_factory=list)
    proximos_passos: list[str] = Field(default_factory=list)
    audit_trail: list[str] = Field(default_factory=list)
    legal_basis: str


class ReformaCasaBrasilInput(StrictZeroPIIModel):
    """Entrada zero-PII para simulação do Reforma Casa Brasil (MCID / Caixa / Fundo Social)."""

    renda_familiar_bruta_mensal: Decimal = Field(
        default=Decimal("4500.00"),
        ge=Decimal("0.00"),
        description="Renda familiar bruta mensal considerada (R$).",
    )
    valor_credito_solicitado: Decimal = Field(
        default=Decimal("20000.00"),
        ge=Decimal("0.00"),
        description="Valor de crédito desejado para a reforma habitacional (R$).",
    )
    prazo_meses: int = Field(
        default=60,
        ge=1,
        le=120,
        description="Prazo de financiamento pretendido em meses.",
    )
    idade_anos: int = Field(
        default=38,
        ge=18,
        le=100,
        description="Idade atual do(a) proponente mais velho(a) em anos.",
    )
    sistema_amortizacao: Literal["price", "sac"] = Field(
        default="price",
        description="Sistema de amortização: 'price' (parcela fixa) ou 'sac' (decrescente).",
    )
    area_urbana: bool = Field(
        default=True,
        description="Imóvel localizado em área urbana ou região metropolitana.",
    )
    imovel_residencial_ou_misto_residencia_propria: bool = Field(
        default=True,
        description="Imóvel residencial ou misto no qual o(a) proponente efetivamente reside.",
    )
    imovel_alugado_para_terceiros: bool = Field(
        default=False,
        description="Imóvel cedido ou alugado exclusivamente para terceiros (inelegível).",
    )
    area_risco_app_ou_embargada: bool = Field(
        default=False,
        description="Imóvel em área de risco geológico, APP ou sob embargo ambiental.",
    )
    possui_matricula_registro: bool = Field(
        default=True,
        description="Possui matrícula/escritura registrada (não impede se residir no imóvel).",
    )
    imovel_alugado_pelo_proponente: bool = Field(
        default=False,
        description="Proponente é inquilino(a) residente e solicita reforma com anuência.",
    )
    contrato_ativo_reforma_mesmo_cpf: bool = Field(
        default=False,
        description="Já possui contrato ativo no Reforma Casa Brasil (limite 1 por pessoa).",
    )
    quantidade_servicos_selecionados: int = Field(
        default=2,
        ge=1,
        le=12,
        description="Quantidade de serviços selecionados dentre os 12 elegíveis (máximo de 3).",
    )
    canal_solicitacao: Literal["digital_caixa_tem", "agencia_caixa"] = Field(
        default="digital_caixa_tem",
        description="Canal pretendido: app/web Caixa (individual) ou agência Caixa (familiar).",
    )
    composicao_renda_familiar: bool = Field(
        default=False,
        description="Haverá composição de renda entre cônjuges/familiares residentes.",
    )
    possui_conta_gov_br: bool = Field(
        default=True,
        description="Possui conta gov.br ativa e acesso aos canais da Caixa.",
    )
    reference_date: date | None = Field(
        default=None,
        description="Data de referência normativa opcional (ISO YYYY-MM-DD).",
    )


class ReformaCasaBrasilResult(BaseModel):
    """Resultado determinístico do simulador Reforma Casa Brasil (2026/2027)."""

    model_config = ConfigDict(extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    status: EligibilityStatus
    elegivel_programa: bool
    faixa: str
    faixa_descricao: str
    taxa_mensal_pct: Decimal | None
    taxa_anual_equivalente_pct: Decimal | None
    sistema_amortizacao: str
    prazo_meses: int
    prazo_min_meses: int
    prazo_max_meses: int
    prazo_max_por_idade_meses: int
    soma_idade_mais_prazo_anos: Decimal
    idade_mais_prazo_max_anos: int
    valor_credito_solicitado: Decimal
    valor_credito_min: Decimal
    valor_credito_max: Decimal
    valor_credito_max_pela_renda: Decimal | None
    comprometimento_max_mensal: Decimal
    comprometimento_renda_max_pct: Decimal
    parcela_price_estimada: Decimal | None
    primeira_parcela_sac_estimada: Decimal | None
    parcela_referencia_sistema: Decimal | None
    liberacao_inicial_estimada: Decimal
    liberacao_final_estimada: Decimal
    prazo_execucao_obra_dias: int
    elegivel_fghab: bool
    dispensa_matricula_escritura: bool
    canal_recomendado: str
    fgts_amortizacao_permitida: bool
    motivos_inelegibilidade: list[str] = Field(default_factory=list)
    pendencias: list[str] = Field(default_factory=list)
    aviso_analise_bancaria: str
    alerts: list[str] = Field(default_factory=list)
    proximos_passos: list[str] = Field(default_factory=list)
    audit_trail: list[str] = Field(default_factory=list)
    legal_basis: str


class FgtsSaqueAniversarioInput(StrictZeroPIIModel):
    """Entrada zero-PII para comparação FGTS Saque-Aniversário vs. Saque-Rescisão."""

    saldo_fgts_total: Decimal = Field(
        default=Decimal("10000.00"),
        ge=Decimal("0.00"),
        description="Saldo total nas contas vinculadas do FGTS (R$).",
    )
    mes_aniversario: int = Field(
        default=6,
        ge=1,
        le=12,
        description="Mês de aniversário do(a) trabalhador(a) (1 a 12).",
    )
    modalidade_atual: Literal["saque_rescisao", "saque_aniversario"] = Field(
        default="saque_aniversario",
        description="Sistemática atual vigente nas contas do FGTS.",
    )
    cenario_demissao: Literal[
        "sem_justa_causa",
        "acordo_mutuo",
        "pedido_demissao",
        "justa_causa",
    ] = Field(
        default="sem_justa_causa",
        description="Cenário hipotético de rescisão para cálculo do saldo liberado vs. retido.",
    )
    possui_antecipacao_ativa: bool = Field(
        default=False,
        description="Possui operação ativa de empréstimo de antecipação do Saque-Aniversário.",
    )
    valor_bloqueado_antecipacao: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor do saldo FGTS atualmente bloqueado por alienação fiduciária (R$).",
    )
    dias_desde_adesao_saque_aniversario: int = Field(
        default=120,
        ge=0,
        le=3650,
        description="Dias corridos desde a adesão ao Saque-Aniversário (carência 90 dias).",
    )
    simular_retorno_saque_rescisao: bool = Field(
        default=False,
        description="Calcular projeção de efetivação caso solicite retorno ao Saque-Rescisão.",
    )
    reference_date: date | None = Field(
        default=None,
        description="Data de referência normativa opcional (ISO YYYY-MM-DD).",
    )


class FgtsSaqueAniversarioResult(BaseModel):
    """Resultado determinístico da comparação FGTS Saque-Aniversário vs. Saque-Rescisão."""

    model_config = ConfigDict(extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    saldo_fgts_total: Decimal
    saldo_livre_sem_bloqueio_antecipacao: Decimal
    valor_bloqueado_antecipacao: Decimal
    faixa_indice: int
    faixa_descricao: str
    aliquota_faixa_pct: Decimal
    parcela_adicional_faixa: Decimal
    valor_saque_aniversario_anual: Decimal
    mes_aniversario: int
    mes_aniversario_nome: str
    mes_fim_janela: int
    mes_fim_janela_nome: str
    janela_saque_descricao: str
    em_janela_saque_na_data_referencia: bool
    modalidade_atual: str
    cenario_demissao: str
    multa_rescisoria_pct: Decimal
    valor_multa_rescisoria: Decimal
    total_no_saque_rescisao: Decimal
    total_no_saque_aniversario: Decimal
    saldo_retido_na_demissao: Decimal
    diferenca_imediata_demissao: Decimal
    data_efetivacao_retorno_rescisao: date
    carencia_retorno_mes_efetivacao: int
    retorno_bloqueado_por_antecipacao: bool
    elegivel_antecipacao_na_data: bool
    antecipacao_carencia_dias: int
    antecipacao_valor_min_parcela: Decimal
    antecipacao_valor_max_parcela: Decimal
    antecipacao_max_parcelas_vigente: int
    antecipacao_max_parcelas_pos_transicao: int
    nota_mp_1331_2025: str
    alerts: list[str] = Field(default_factory=list)
    proximos_passos: list[str] = Field(default_factory=list)
    audit_trail: list[str] = Field(default_factory=list)
    legal_basis: str


class PasseLivrePcdInput(StrictZeroPIIModel):
    """Entrada anônima para avaliação do Passe Livre Interestadual Digital PcD."""

    reference_date: date | None = Field(
        default=None,
        description="Data de referência YYYY-MM-DD (usa data atual se omitida).",
    )
    possui_deficiencia_pcd: bool = Field(
        default=True,
        description="Solicitante possui deficiência conforme critério legal (PcD).",
    )
    registro_referencia_pcd: bool = Field(
        default=True,
        description=(
            "Possui Registro de Referência da Pessoa com Deficiência ou avaliação/"
            "laudo médico CFM reconhecido no ecossistema gov.br."
        ),
    )
    cadunico_ativo: bool = Field(
        default=True,
        description="Família possui inscrição ativa e atualizada no CadÚnico.",
    )
    consta_api_renda_inss_ate_1sm: bool = Field(
        default=False,
        description="Renda comprovável automaticamente via API INSS/Gov.br de até 1 SM.",
    )
    renda_familiar_bruta_mensal: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Renda familiar bruta mensal total (R$).",
    )
    membros_familia: int = Field(
        default=1,
        ge=1,
        le=30,
        description="Quantidade de integrantes da família.",
    )
    modal_viagem: Literal["rodoviario", "ferroviario", "aquaviario"] = Field(
        default="rodoviario",
        description="Modal interestadual pretendido (rodoviario, ferroviario ou aquaviario).",
    )
    precisa_acompanhante: bool = Field(
        default=False,
        description="Beneficiário necessita viajar com acompanhante.",
    )
    atestado_acompanhante_medico_cfm: bool = Field(
        default=False,
        description=(
            "Possui atestado de necessidade de acompanhante assinado por médico CFM "
            "via login gov.br."
        ),
    )
    acompanhantes_cadastrados: int = Field(
        default=0,
        ge=0,
        le=10,
        description="Quantidade de acompanhantes que pretende pré-cadastrar (limite legal: 5).",
    )
    ja_possui_passe_livre_ativo: bool = Field(
        default=False,
        description="Indica se já possui credencial digital ativa do Passe Livre.",
    )


class PasseLivrePcdResult(BaseModel):
    """Resultado determinístico da avaliação do Passe Livre Interestadual Digital PcD."""

    model_config = ConfigDict(extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    status: EligibilityStatus
    elegivel_beneficio: bool
    renda_familiar_bruta_mensal: Decimal
    membros_familia: int
    renda_per_capita_estimada: Decimal
    limite_renda_per_capita: Decimal
    comprovacao_renda_via_cadunico_ou_inss: bool
    modal_viagem: Literal["rodoviario", "ferroviario", "aquaviario"]
    vagas_gratuitas_min_por_veiculo: int
    antecedencia_minima_reserva_horas: int
    acompanhante_direito_habilitado: bool
    max_acompanhantes_cadastrados: int
    max_acompanhantes_por_viagem: int
    prazo_analise_dias: int
    portal_solicitacao: str
    motivos_inelegibilidade: list[str] = Field(default_factory=list)
    pendencias: list[str] = Field(default_factory=list)
    alerts: list[str] = Field(default_factory=list)
    proximos_passos: list[str] = Field(default_factory=list)
    audit_trail: list[str] = Field(default_factory=list)
    legal_basis: str


class IsencaoVeiculoPcdInput(StrictZeroPIIModel):
    """Entrada anônima para simulação de isenção tributária em veículo PcD."""

    reference_date: date | None = Field(
        default=None,
        description="Data de referência YYYY-MM-DD (usa data atual se omitida).",
    )
    tipo_deficiencia: Literal[
        "fisica",
        "visual_total",
        "visual_monocular",
        "auditiva",
        "intelectual_mental",
        "tea",
    ] = Field(
        default="fisica",
        description="Natureza da deficiência para enquadramento federal e alertas de ICMS/IOF.",
    )
    grau_leve_ou_tea_nivel_1: bool = Field(
        default=False,
        description="Deficiência de grau leve ou TEA nível 1 de suporte (ADIs STF 7.779/7.790).",
    )
    tipo_condutor: Literal["condutor", "nao_condutor"] = Field(
        default="condutor",
        description="Aquisição para pessoa com deficiência condutora ou não condutora.",
    )
    possui_laudo_medico_pcd: bool = Field(
        default=True,
        description="Possui laudo/avaliação médica PcD nos padrões exigidos para o SISEN/RFB.",
    )
    preco_publico_veiculo: Decimal = Field(
        gt=Decimal("0.00"),
        description="Preço público sugerido do veículo com tributos (R$).",
    )
    custo_adaptacao_veicular: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Custo de adaptações/equipamentos para acessibilidade (descontado do teto).",
    )
    fabricacao_nacional: bool = Field(
        default=True,
        description="Veículo de fabricação nacional (ou Mercosul equiparado conforme legislação).",
    )
    numero_portas: int = Field(
        default=4,
        ge=2,
        le=6,
        description="Número de portas do automóvel (mínimo legal federal: 4 portas).",
    )
    financiamento_bancario: bool = Field(
        default=False,
        description="Compra envolve operação de financiamento sujeita a IOF.",
    )
    potencia_cv: int = Field(
        default=110,
        ge=1,
        le=1000,
        description="Potência do motor em cavalos-vapor (limite legal de IOF: 127 cv).",
    )
    ja_utilizou_isencao_iof: bool = Field(
        default=False,
        description="Já utilizou a isenção de IOF anteriormente (limite legal: 1 vez na vida).",
    )
    meses_desde_ultima_aquisicao_com_isencao: int | None = Field(
        default=None,
        ge=0,
        le=600,
        description="Meses desde a última compra com isenção federal (regra: 36 meses).",
    )
    teve_perda_total_ou_furto_veiculo_anterior: bool = Field(
        default=False,
        description="Houve perda total ou furto/roubo do veículo anterior antes de 3 anos.",
    )


class IsencaoVeiculoPcdResult(BaseModel):
    """Resultado determinístico da isenção tributária na compra de veículo PcD."""

    model_config = ConfigDict(extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    regime_federal: str
    status: EligibilityStatus
    elegivel_tributo_federal: bool
    tributo_federal_principal: str
    preco_publico_veiculo: Decimal
    custo_adaptacao_veicular: Decimal
    preco_veiculo_considerado: Decimal
    teto_preco_veiculo: Decimal
    limite_parcela_beneficio_federal: Decimal
    parcela_base_beneficio_federal_isenta: Decimal
    parcela_excedente_tributada_cbs_ibs: Decimal
    elegivel_isencao_imposto_seletivo: bool
    elegivel_isencao_iof: bool
    validade_carta_autorizacao_dias: int
    intervalo_aquisicao_anos: int
    icms_referencia_enquadramento: str
    icms_ref_teto_isencao_total: Decimal
    icms_ref_teto_isencao_parcial: Decimal
    icms_convenio_vigente_ate: str
    aviso_estadual_icms_ipva: str
    motivos_inelegibilidade: list[str] = Field(default_factory=list)
    pendencias: list[str] = Field(default_factory=list)
    alerts: list[str] = Field(default_factory=list)
    proximos_passos: list[str] = Field(default_factory=list)
    audit_trail: list[str] = Field(default_factory=list)
    legal_basis: str


class CnhSocialInput(StrictZeroPIIModel):
    """Entrada anônima para avaliação federal preliminar da CNH Social."""

    reference_date: date | None = Field(
        default=None,
        description="Data de referência YYYY-MM-DD (usa data atual se omitida).",
    )
    idade: int = Field(ge=0, le=120, description="Idade da pessoa candidata em anos.")
    sabe_ler_e_escrever: bool = Field(
        default=True,
        description="Atende ao requisito do CTB art. 140 de saber ler e escrever.",
    )
    cadunico_ativo: bool = Field(
        default=True,
        description="Possui inscrição ativa e atualizada no CadÚnico.",
    )
    renda_familiar_bruta_mensal: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Renda familiar bruta mensal total (R$).",
    )
    membros_familia: int = Field(
        default=1,
        ge=1,
        le=30,
        description="Número de moradores no grupo familiar.",
    )
    modalidade_pretendida: Literal[
        "primeira_habilitacao_a_b",
        "adicao_ou_mudanca_categoria",
    ] = Field(
        default="primeira_habilitacao_a_b",
        description="Finalidade pretendida na CNH Social.",
    )
    possui_cpf_regular: bool = Field(
        default=True,
        description="CPF regularizado (booleano, sem informar número).",
    )
    apto_exame_toxicologico: bool = Field(
        default=True,
        description=(
            "Aptidão no exame toxicológico exigido para 1ª CNH A ou B (CTB art. 148-A §10)."
        ),
    )
    edital_detran_uf_aberto: bool = Field(
        default=False,
        description="Edital estadual do Detran/UF encontra-se aberto e confirmado pela pessoa.",
    )


class CnhSocialResult(BaseModel):
    """Resultado determinístico da avaliação federal preliminar da CNH Social."""

    model_config = ConfigDict(extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    status: EligibilityStatus
    elegivel_criterio_federal_base: bool
    depende_edital_detran_uf: bool
    edital_detran_uf_aberto: bool
    renda_familiar_bruta_mensal: Decimal
    membros_familia: int
    renda_per_capita_estimada: Decimal
    limite_per_capita_cadunico: Decimal
    limite_familiar_total_cadunico: Decimal
    exame_toxicologico_obrigatorio: bool
    fonte_custeio_federal: str
    aviso_execucao_estadual: str
    motivos_inelegibilidade: list[str] = Field(default_factory=list)
    pendencias: list[str] = Field(default_factory=list)
    alerts: list[str] = Field(default_factory=list)
    proximos_passos: list[str] = Field(default_factory=list)
    audit_trail: list[str] = Field(default_factory=list)
    legal_basis: str


class SeguroDefesoInput(StrictZeroPIIModel):
    """Entrada anônima para avaliação do Seguro-Defeso ao pescador artesanal."""

    reference_date: date | None = Field(
        default=None,
        description="Data de referência YYYY-MM-DD (usa data atual se omitida).",
    )
    pescador_artesanal_exclusivo: bool = Field(
        default=True,
        description="Exerce pesca artesanal de forma exclusiva e ininterrupta, sem vínculo CLT.",
    )
    rgp_ativo_homologado_meses: int = Field(
        default=12,
        ge=0,
        le=600,
        description="Meses com Registro Geral da Atividade Pesqueira (RGP) ativo e homologado.",
    )
    meses_comprovacao_venda_ou_gps_12m: int = Field(
        default=6,
        ge=0,
        le=12,
        description="Meses com comprovante de venda/GPS nos últimos 12 meses.",
    )
    cadunico_ativo: bool = Field(
        default=True,
        description="Inscrição ativa no CadÚnico (exigida pela Lei nº 15.399/2026 sem teto renda).",
    )
    biometria_regular: bool = Field(
        default=True,
        description="Biometria regularizada exigida para concessão do benefício.",
    )
    reap_regular: bool = Field(
        default=True,
        description="Relatório de Exercício da Atividade Pesqueira (REAP) regularizado.",
    )
    municipio_coberto_pelo_defeso: bool = Field(
        default=True,
        description="Município abrangido pela portaria de defeso da espécie/bacia.",
    )
    calendario_defeso_uf_confirmado: bool = Field(
        default=False,
        description="Período exato de defeso/piracema da bacia/UF confirmado em portaria vigente.",
    )
    recebe_outro_beneficio_continuado: bool = Field(
        default=False,
        description="Recebe outro benefício previdenciário ou assistencial continuado.",
    )
    beneficio_cumulavel_pensao_ou_acidente: bool = Field(
        default=False,
        description="Benefício recebido é pensão por morte ou auxílio-acidente (cumuláveis).",
    )
    possui_outra_fonte_renda: bool = Field(
        default=False,
        description="Possui outra fonte de renda diversa da atividade pesqueira artesanal.",
    )
    meses_duracao_defeso_estimada: int = Field(
        default=4,
        ge=1,
        le=12,
        description="Duração estimada do defeso em meses (pagamento anual limitado a 5 parcelas).",
    )
    dias_relativos_ao_inicio_defeso: int | None = Field(
        default=0,
        ge=-180,
        le=365,
        description="Dias em relação ao início do defeso (-30 a +90 dias; negativo=antes).",
    )


class SeguroDefesoResult(BaseModel):
    """Resultado determinístico da avaliação do Seguro-Defeso (MTE)."""

    model_config = ConfigDict(extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    status: EligibilityStatus
    elegivel_criterio_federal_base: bool
    calendario_defeso_uf_confirmado: bool
    valor_parcela_mensal: Decimal
    parcelas_estimadas: int
    max_parcelas_anuais: int
    valor_total_estimado: Decimal
    dentro_janela_requerimento: bool
    orgao_gestor: str
    aviso_calendario_regional: str
    motivos_inelegibilidade: list[str] = Field(default_factory=list)
    pendencias: list[str] = Field(default_factory=list)
    alerts: list[str] = Field(default_factory=list)
    proximos_passos: list[str] = Field(default_factory=list)
    audit_trail: list[str] = Field(default_factory=list)
    legal_basis: str


class InquilinatoInput(StrictZeroPIIModel):
    """Entrada anonima para avaliacao pela Lei do Inquilinato (Lei no 8.245/1991)."""

    cenario: Literal[
        "rescisao_multa_proporcional",
        "garantia_caucao",
        "despesas_condominio",
        "prazo_retomada_despejo",
    ] = Field(
        default="rescisao_multa_proporcional",
        description="Situacao principal do contrato de locacao urbana.",
    )
    valor_aluguel: Decimal = Field(
        default=Decimal("2000.00"),
        ge=Decimal("0.00"),
        description="Valor mensal do aluguel em reais (R$).",
    )
    prazo_contrato_meses: int = Field(
        default=30,
        ge=1,
        le=240,
        description="Prazo total ajustado no contrato em meses.",
    )
    meses_cumpridos: int = Field(
        default=10,
        ge=0,
        le=240,
        description="Meses ja cumpridos do contrato ate a devolucao/analise.",
    )
    multa_contratual_alugueis: Decimal = Field(
        default=Decimal("3.00"),
        ge=Decimal("0.00"),
        le=Decimal("24.00"),
        description="Multa rescisoria integral pactuada (em numero de alugueis).",
    )
    contrato_prazo_indeterminado: bool = Field(
        default=False,
        description="Indica se o contrato ja foi prorrogado por prazo indeterminado (art. 6o).",
    )
    transferencia_empregador_com_aviso_30d: bool = Field(
        default=False,
        description=(
            "Locatario transferido pelo empregador com aviso escrito >= 30d (art. 4o, par. unico)."
        ),
    )
    numero_garantias_exigidas: int = Field(
        default=1,
        ge=0,
        le=5,
        description="Quantidade de garantias exigidas cumulativamente (maximo 1 pelo art. 37).",
    )
    caucao_dinheiro_meses: Decimal = Field(
        default=Decimal("3.00"),
        ge=Decimal("0.00"),
        le=Decimal("24.00"),
        description="Quantidade de alugueis exigidos como caucao em dinheiro (teto 3 meses).",
    )
    tipo_despesa: Literal[
        "extraordinaria_obra_estrutura_fundo_reserva",
        "ordinaria_manutencao_consumo",
        "iptu_sem_previsao_contratual",
        "iptu_previsto_em_contrato",
    ] = Field(
        default="extraordinaria_obra_estrutura_fundo_reserva",
        description="Natureza da despesa condominial ou IPTU em discussao.",
    )
    valor_despesa_questionada: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor da despesa ou cobranca em discussao (R$).",
    )


class InquilinatoResult(BaseModel):
    """Resultado deterministico da avaliacao pela Lei do Inquilinato (Lei no 8.245/1991)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    cenario: str
    status: Literal["direito_configurado", "alerta_irregularidade", "informativo"]
    meses_restantes: int
    multa_integral_contrato: Decimal
    multa_proporcional_devida: Decimal
    isento_multa_lei_8245: bool
    teto_caucao_dinheiro: Decimal
    caucao_cobrada: Decimal
    excesso_caucao_dinheiro: Decimal
    garantia_irregular: bool
    responsavel_despesa: Literal["locador", "locatario"]
    denuncia_vazia_permitida: bool
    cabe_jec_sem_advogado: bool
    cabe_jec_com_advogado: bool
    teto_jec_sem_advogado: Decimal
    teto_jec_com_advogado: Decimal
    resumo: str
    alertas: list[str] = Field(default_factory=list)
    citacoes: list[LegalCitation] = Field(default_factory=list)
    prazos: list[StatutoryDeadline] = Field(default_factory=list)
    proximos_passos: list[ActionStep] = Field(default_factory=list)
    aviso_legal: str


class DistratoImovelInput(StrictZeroPIIModel):
    """Entrada anonima para simulacao de Distrato Imobiliario (Lei no 13.786/2018)."""

    tipo_empreendimento: Literal[
        "incorporacao_sem_afetacao",
        "incorporacao_com_afetacao",
        "loteamento",
    ] = Field(
        default="incorporacao_sem_afetacao",
        description="Regime juridico do imovel na planta ou loteamento.",
    )
    motivo_rescisao: Literal[
        "desistencia_comprador",
        "arrependimento_estande_7d",
        "atraso_obra_construtora",
    ] = Field(
        default="desistencia_comprador",
        description="Causa do desfazimento ou atraso contratual.",
    )
    valor_total_contrato: Decimal = Field(
        default=Decimal("400000.00"),
        ge=Decimal("0.00"),
        description="Valor total atualizado do contrato (R$).",
    )
    valor_efetivamente_pago: Decimal = Field(
        default=Decimal("100000.00"),
        ge=Decimal("0.00"),
        description="Total atualizado efetivamente pago pelo comprador ate a data (R$).",
    )
    comissao_corretagem_destacada: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Comissao de corretagem destacada no contrato e incluida no pago (R$).",
    )
    percentual_multa_contratual: Decimal = Field(
        default=Decimal("25.00"),
        ge=Decimal("0.00"),
        le=Decimal("100.00"),
        description="Percentual de pena convencional prevista no contrato (%).",
    )
    dias_atraso_obra: int = Field(
        default=0,
        ge=0,
        le=3650,
        description="Dias corridos de atraso apos a data prevista de entrega.",
    )
    opcao_comprador_atraso: Literal[
        "desfazer_contrato",
        "manter_contrato_indenizacao",
    ] = Field(
        default="desfazer_contrato",
        description="Opcao do adquirente caso o atraso supere 180 dias (art. 43-A).",
    )
    houve_entrega_chaves_fruicao: bool = Field(
        default=False,
        description="Indica se houve disponibilizacao/posse do imovel ou lote (fruicao).",
    )
    meses_fruicao: int = Field(
        default=0,
        ge=0,
        le=120,
        description="Meses de ocupacao/disponibilidade efetiva do imovel ou lote.",
    )
    unidade_revendida: bool = Field(
        default=False,
        description="Indica se a unidade ja foi revendida antes do prazo (antecipa em 30 dias).",
    )


class DistratoImovelResult(BaseModel):
    """Resultado deterministico do Distrato de Imovel na Planta / Loteamento."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    tipo_empreendimento: str
    motivo_rescisao: str
    status: Literal["direito_configurado", "alerta_abusividade", "tolerancia_em_curso"]
    teto_retencao_legal_pct: Decimal
    multa_contratual_excede_teto: bool
    multa_retida_teto_legal: Decimal
    corretagem_descontada: Decimal
    taxa_fruicao_estimada: Decimal
    total_retido_estimado: Decimal
    valor_a_restituir_estimado: Decimal
    dias_atraso_alem_tolerancia: int
    indenizacao_atraso_estimada: Decimal
    prazo_devolucao_dias: int | None
    prazo_devolucao_descricao: str
    resumo: str
    alertas: list[str] = Field(default_factory=list)
    citacoes: list[LegalCitation] = Field(default_factory=list)
    prazos: list[StatutoryDeadline] = Field(default_factory=list)
    proximos_passos: list[ActionStep] = Field(default_factory=list)
    aviso_legal: str


class EmpregadoDomesticoInput(StrictZeroPIIModel):
    """Entrada anonima para calculo da Guia DAE eSocial do Empregado Domestico (LC 150/15)."""

    salario_bruto: Decimal = Field(
        default=Decimal("1621.00"),
        ge=Decimal("0.00"),
        description="Salario bruto mensal contratado em reais (R$).",
    )
    dias_trabalhados_semana: int = Field(
        default=5,
        ge=1,
        le=6,
        description="Frequencia semanal na residencia (3+ dias caracteriza vinculo na LC 150).",
    )
    dependentes_irrf: int = Field(
        default=0,
        ge=0,
        le=20,
        description="Numero de dependentes para deducao de IRRF.",
    )
    dependentes_salario_familia: int = Field(
        default=0,
        ge=0,
        le=20,
        description="Filhos/equiparados elegiveis ao Salario-Familia.",
    )
    pensao_alimenticia: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Pensao alimenticia judicial descontada em folha (R$).",
    )
    outras_deducoes_irrf: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Outras deducoes legais mensais de IRRF (R$).",
    )
    recebe_vale_transporte: bool = Field(
        default=False,
        description="Indica se o empregado recebe vale-transporte (desconto maximo 6%).",
    )
    valor_vale_transporte_mensal: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Custo mensal total das passagens de vale-transporte (R$).",
    )
    incluir_provisao_mensal_ferias_13: bool = Field(
        default=True,
        description="Incluir estimativa de provisao mensal de 13o, ferias + 1/3 e encargos.",
    )


class EmpregadoDomesticoResult(BaseModel):
    """Resultado deterministico do calculo de Empregado Domestico e Guia DAE."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    status: Literal["enquadramento_domestico", "alerta_diarista", "abaixo_salario_minimo"]
    caracteriza_vinculo_domestico: bool
    salario_bruto: Decimal
    inss_empregado: Decimal
    irrf_empregado: Decimal
    metodo_deducao_irrf: str
    salario_familia_elegivel: bool
    salario_familia_valor: Decimal
    desconto_vale_transporte: Decimal
    custo_vale_transporte_empregador: Decimal
    salario_liquido_empregado: Decimal
    inss_patronal: Decimal
    gilrat: Decimal
    fgts_mensal: Decimal
    fgts_reserva_indenizatoria: Decimal
    total_encargos_patronais: Decimal
    total_guia_dae: Decimal
    custo_mensal_desembolso_empregador: Decimal
    provisao_mensal_ferias_13_encargos: Decimal
    custo_mensal_real_com_provisoes: Decimal
    resumo: str
    alertas: list[str] = Field(default_factory=list)
    citacoes: list[LegalCitation] = Field(default_factory=list)
    prazos: list[StatutoryDeadline] = Field(default_factory=list)
    proximos_passos: list[ActionStep] = Field(default_factory=list)
    aviso_legal: str


class AdicionaisCltInput(StrictZeroPIIModel):
    """Entrada anonima para calculo de Adicionais, DSR e Estabilidades CLT."""

    salario_base: Decimal = Field(
        default=Decimal("2500.00"),
        ge=Decimal("0.00"),
        description="Salario-base contratual mensal (R$).",
    )
    divisor_mensal: int = Field(
        default=220,
        ge=100,
        le=240,
        description="Divisor mensal da jornada (220 para 44h, 200 para 40h, 180 para 36h).",
    )
    horas_extras_50: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        le=Decimal("400.00"),
        description="Quantidade de horas extras com adicional de 50%.",
    )
    horas_extras_100: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        le=Decimal("400.00"),
        description="Quantidade de horas extras em domingos/feriados (100%).",
    )
    horas_noturnas_relogio: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        le=Decimal("400.00"),
        description="Horas de relogio trabalhadas em horario noturno no mes.",
    )
    regime_noturno: Literal[
        "urbano_22h_5h",
        "rural_lavoura_21h_5h",
        "rural_pecuaria_20h_4h",
    ] = Field(
        default="urbano_22h_5h",
        description="Regime de trabalho noturno (urbano 20% com 52m30s ou rural 25%).",
    )
    grau_insalubridade: Literal["nenhum", "minimo_10", "medio_20", "maximo_40"] = Field(
        default="nenhum",
        description="Grau de insalubridade sobre o salario minimo (CLT art. 192).",
    )
    exposto_periculosidade: bool = Field(
        default=False,
        description="Exposicao a atividade perigosa (30% sobre salario-base, CLT art. 193).",
    )
    dias_uteis_mes: int = Field(
        default=25,
        ge=1,
        le=31,
        description="Dias uteis no mes para reflexo em DSR (Sumula 172 TST).",
    )
    domingos_feriados_mes: int = Field(
        default=5,
        ge=0,
        le=15,
        description="Domingos e feriados no mes para reflexo em DSR.",
    )
    situacao_estabilidade: Literal[
        "nenhuma",
        "gestante",
        "acidente_trabalho_b91",
        "cipa_eleito",
        "dirigente_sindical",
        "pre_aposentadoria_cct",
    ] = Field(
        default="nenhuma",
        description="Hipotese de garantia provisoria de emprego / estabilidade.",
    )
    meses_restantes_estabilidade: int = Field(
        default=0,
        ge=0,
        le=60,
        description="Meses restantes estimados do periodo estabilitario.",
    )


class AdicionaisCltResult(BaseModel):
    """Resultado deterministico de Adicionais, DSR e Estabilidades CLT."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    parameter_version: str
    provisional: bool
    reference_date: date
    status: Literal["calculado", "estabilidade_legal", "verificar_cct"]
    valor_hora_normal: Decimal
    base_hora_extra_valor_hora: Decimal
    adicional_insalubridade_candidato: Decimal
    adicional_periculosidade_candidato: Decimal
    adicional_risco_aplicado: Literal["nenhum", "insalubridade", "periculosidade"]
    adicional_risco_valor: Decimal
    regra_nao_cumulacao_aplicada: bool
    valor_horas_extras_50: Decimal
    valor_horas_extras_100: Decimal
    horas_noturnas_computadas: Decimal
    adicional_noturno_percentual: Decimal
    valor_adicional_noturno: Decimal
    dsr_sobre_variaveis: Decimal
    total_adicionais_mensal: Decimal
    remuneracao_bruta_estimada: Decimal
    fgts_sobre_adicionais: Decimal
    possui_estabilidade_legal: bool
    indenizacao_estabilidade_estimada: Decimal
    resumo: str
    alertas: list[str] = Field(default_factory=list)
    citacoes: list[LegalCitation] = Field(default_factory=list)
    prazos: list[StatutoryDeadline] = Field(default_factory=list)
    proximos_passos: list[ActionStep] = Field(default_factory=list)
    aviso_legal: str


class OnibusAnttInput(StrictZeroPIIModel):
    """Entrada anonima para direitos no transporte rodoviario interestadual (ANTT)."""

    cenario: Literal[
        "gratuidade_desconto",
        "cancelamento_remarcacao",
        "atraso_interrupcao",
        "bagagem",
    ] = Field(
        default="gratuidade_desconto",
        description="Situacao principal da viagem rodoviaria interestadual.",
    )
    valor_tarifa: Decimal = Field(
        default=Decimal("180.00"),
        ge=Decimal("0.00"),
        description="Valor da tarifa convencional da passagem em reais (R$).",
    )
    perfil_passageiro: Literal[
        "geral",
        "idoso_60_mais",
        "id_jovem",
        "pcd_passe_livre",
        "crianca_ate_5",
    ] = Field(
        default="idoso_60_mais",
        description="Perfil do passageiro para analise de gratuidade ou meia-passagem.",
    )
    idade_anos: int = Field(
        default=65,
        ge=0,
        le=120,
        description="Idade do passageiro em anos completos.",
    )
    renda_referencia_mensal: Decimal = Field(
        default=Decimal("1621.00"),
        ge=Decimal("0.00"),
        description=(
            "Renda mensal de referencia (individual p/ idoso, familiar p/ ID Jovem ou "
            "per capita p/ Passe Livre PcD) em reais (R$)."
        ),
    )
    cadunico_ativo: bool = Field(
        default=True,
        description="Inscricao ativa no CadUnico (exigida para ID Jovem / Passe Livre).",
    )
    servico_convencional: bool = Field(
        default=True,
        description="Viagem operada em veiculo do servico convencional aprovado pela ANTT.",
    )
    vagas_gratuitas_esgotadas: bool = Field(
        default=False,
        description="Indica se as 2 vagas gratuitas do veiculo ja foram preenchidas.",
    )
    horas_antes_embarque: Decimal = Field(
        default=Decimal("6.0"),
        ge=Decimal("0.0"),
        description="Antecedencia em horas do pedido de cancelamento/remarcacao.",
    )
    compra_online_ate_7d: bool = Field(
        default=False,
        description="Compra pela internet/app realizada ha ate 7 dias (CDC art. 49).",
    )
    horas_atraso: Decimal = Field(
        default=Decimal("0.0"),
        ge=Decimal("0.0"),
        description="Atraso ou interrupcao na partida/viagem em horas.",
    )
    pernoite_necessario: bool = Field(
        default=False,
        description="Impossibilidade de seguir viagem no mesmo dia exigindo pernoite.",
    )
    peso_bagageiro_kg: Decimal = Field(
        default=Decimal("20.0"),
        ge=Decimal("0.0"),
        description="Peso total da bagagem despachada no bagageiro (kg).",
    )
    peso_porta_embrulhos_kg: Decimal = Field(
        default=Decimal("4.0"),
        ge=Decimal("0.0"),
        description="Peso da bagagem de mao no porta-embrulhos (kg).",
    )
    ocorrencia_bagagem: Literal[
        "nenhuma",
        "dano_parcial",
        "dano_integral_extravio",
    ] = Field(
        default="nenhuma",
        description="Ocorrencia de dano ou extravio da bagagem despachada.",
    )
    valor_bagagem_declarado: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor previamente declarado pelo passageiro no despacho (R$).",
    )
    equipamento_locomocao_pcd: bool = Field(
        default=False,
        description="Inclui cadeira de rodas ou equipamento indispensavel a locomocao PcD.",
    )


class OnibusAnttResult(BaseModel):
    """Resultado deterministico dos direitos de passageiro interestadual (ANTT)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    versao_parametros: str
    data_referencia: date
    cenario: str
    status_enquadramento: Literal[
        "direito_configurado",
        "alerta_cobranca_ou_prazo",
        "informativo",
    ]
    resumo: str
    direito_gratuidade_integral: bool
    direito_desconto_50_pct: bool
    percentual_desconto_aplicavel: Decimal
    valor_passagem_estimado: Decimal
    pode_cancelar_com_reembolso: bool
    multa_maxima_pct: Decimal
    valor_multa_maxima: Decimal
    valor_reembolso_estimado: Decimal
    validade_bilhete_meses: int
    direito_reacomodacao_ou_reembolso: bool
    direito_alimentacao: bool
    direito_hospedagem: bool
    excesso_bagagem_kg: int
    valor_excesso_bagagem: Decimal
    teto_indenizacao_bagagem_antt: Decimal
    valor_indenizacao_referencia: Decimal
    teto_jec_sem_advogado: Decimal
    teto_jec_com_advogado: Decimal
    alertas: list[str] = Field(default_factory=list)
    citacoes: list[LegalCitation] = Field(default_factory=list)
    prazos: list[StatutoryDeadline] = Field(default_factory=list)
    passos_acao: list[ActionStep] = Field(default_factory=list)
    aviso_legal: str


class TransitoCtbInput(StrictZeroPIIModel):
    """Entrada anonima para simulacao de multa, pontuacao CNH, SNE e prazos (CTB)."""

    gravidade_infracao: Literal["leve", "media", "grave", "gravissima"] = Field(
        default="media",
        description="Natureza da infracao atual segundo o art. 258 do CTB.",
    )
    fator_multiplicador: Literal[1, 2, 3, 5, 10, 20, 60] = Field(
        default=1,
        description="Fator agravante previsto no CTB (aplicavel apenas a gravissimas).",
    )
    infracao_autossuspensiva: bool = Field(
        default=False,
        description="Infracao com penalidade especifica de suspensao direta do direito de dirigir.",
    )
    pontos_acumulados_12m: int = Field(
        default=12,
        ge=0,
        le=200,
        description="Pontos validos ja acumulados na CNH nos ultimos 12 meses.",
    )
    qtd_gravissimas_12m: int = Field(
        default=0,
        ge=0,
        le=50,
        description="Quantidade de infracoes gravissimas anteriores nos ultimos 12 meses.",
    )
    qtd_medias_12m: int = Field(
        default=0,
        ge=0,
        le=50,
        description="Quantidade de infracoes medias anteriores nos ultimos 12 meses (PPD).",
    )
    exerce_atividade_remunerada_ear: bool = Field(
        default=False,
        description="CNH possui anotacao EAR (Exerce Atividade Remunerada, teto 40 pontos).",
    )
    cnh_provisoria_ppd: bool = Field(
        default=False,
        description="Condutor possui Permissao para Dirigir (PPD - 1o ano).",
    )
    sem_outras_infracoes_12m: bool = Field(
        default=False,
        description="Nao cometeu nenhuma outra infracao nos ultimos 12 meses (art. 267 CTB).",
    )
    adesao_sne_cdt: bool = Field(
        default=True,
        description="Condutor/proprietario aderiu ao Sistema de Notificacao Eletronica (CDT).",
    )
    orgao_autuador_aderente_sne: bool = Field(
        default=True,
        description="Orgao autuador integra o SNE habilitando desconto de 40%.",
    )
    dias_expedicao_na: int = Field(
        default=15,
        ge=0,
        le=3650,
        description="Dias corridos entre a infracao e a expedicao da Notificacao de Autuacao.",
    )
    apresentou_defesa_previa: bool = Field(
        default=False,
        description="Houve apresentacao de defesa previa (eleva limite NP para 360 dias).",
    )
    dias_expedicao_np: int | None = Field(
        default=None,
        ge=0,
        le=3650,
        description="Dias corridos ate a expedicao da Notificacao de Penalidade (opcional).",
    )


class TransitoCtbResult(BaseModel):
    """Resultado deterministico da avaliacao de infracao, CNH, SNE e decadencia (CTB)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    versao_parametros: str
    data_referencia: date
    gravidade_infracao: str
    fator_multiplicador_aplicado: int
    valor_multa_cheio: Decimal
    valor_com_desconto_20: Decimal
    valor_com_desconto_40_sne: Decimal
    economia_sne_40: Decimal
    pontos_infracao_atual: int
    pontos_apos_infracao: int
    teto_pontos_cnh: int
    margem_pontos_restante: int
    risco_suspensao_cnh: bool
    risco_perda_ppd: bool
    elegivel_reciclagem_preventiva_ear: bool
    elegivel_advertencia_obrigatoria_art267: bool
    decadencia_notificacao_autuacao: bool
    decadencia_notificacao_penalidade: bool
    prazo_limite_np_dias: int
    estrategia_recomendada: Literal[
        "arquivamento_decadencia",
        "conversao_advertencia_art267",
        "defesa_ou_recurso_preservar_cnh",
        "reciclagem_preventiva_ear",
        "avaliar_sne_40_sem_recurso",
        "pagamento_20_ou_defesa",
    ]
    resumo: str
    alertas: list[str] = Field(default_factory=list)
    citacoes: list[LegalCitation] = Field(default_factory=list)
    prazos: list[StatutoryDeadline] = Field(default_factory=list)
    passos_acao: list[ActionStep] = Field(default_factory=list)
    aviso_legal: str


class PrioridadesMeiaEntradaInput(StrictZeroPIIModel):
    """Entrada anonima para atendimento prioritario, meia-entrada e tramitacao (PAPI)."""

    idade_anos: int = Field(
        default=65,
        ge=0,
        le=120,
        description="Idade em anos completos (60+ idoso; 65+ urbano federal; 80+ superprioridade).",
    )
    pcd: bool = Field(
        default=False,
        description="Pessoa com deficiencia (Lei no 13.146/2015).",
    )
    tea_autismo: bool = Field(
        default=False,
        description="Pessoa com Transtorno do Espectro Autista (Lei no 14.626/2023).",
    )
    gestante: bool = Field(
        default=False,
        description="Gestante (Lei no 10.048/2000).",
    )
    lactante: bool = Field(
        default=False,
        description="Lactante (Lei no 10.048/2000).",
    )
    crianca_de_colo: bool = Field(
        default=False,
        description="Pessoa acompanhada por crianca de colo (Lei no 10.048/2000).",
    )
    obesidade: bool = Field(
        default=False,
        description="Pessoa obesa (Lei no 10.048/2000).",
    )
    mobilidade_reduzida: bool = Field(
        default=False,
        description="Pessoa com mobilidade reduzida (Lei no 14.626/2023).",
    )
    doador_sangue: bool = Field(
        default=False,
        description="Doador regular de sangue com comprovante.",
    )
    dias_desde_doacao_sangue: int = Field(
        default=30,
        ge=0,
        le=3650,
        description="Dias corridos desde a ultima doacao de sangue (validade federal: 120 dias).",
    )
    doenca_grave_lei_7713: bool = Field(
        default=False,
        description="Portador de doenca grave (CPC art. 1.048 / Lei no 9.784 art. 69-A).",
    )
    vitima_violencia_domestica: bool = Field(
        default=False,
        description="Demanda envolvendo vitima de violencia domestica/familiar (CPC art. 1.048).",
    )
    estudante_com_cie: bool = Field(
        default=False,
        description="Estudante portador de Carteira de Identificacao Estudantil (CIE).",
    )
    cadunico_ativo: bool = Field(
        default=False,
        description="Inscricao ativa no CadUnico (para ID Jovem / meia-entrada).",
    )
    renda_familiar_mensal: Decimal = Field(
        default=Decimal("2000.00"),
        ge=Decimal("0.00"),
        description="Renda familiar bruta mensal para afericao de ID Jovem (ate 2 SM).",
    )
    precisa_acompanhante: bool = Field(
        default=False,
        description="PcD ou pessoa com TEA necessita de acompanhamento em eventos culturais.",
    )
    valor_ingresso_inteira: Decimal = Field(
        default=Decimal("100.00"),
        ge=Decimal("0.00"),
        description="Valor integral do ingresso em reais (R$).",
    )


class PrioridadesMeiaEntradaResult(BaseModel):
    """Resultado deterministico de prioridades legais, meia-entrada e tramitacao."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    versao_parametros: str
    data_referencia: date
    nivel_prioridade_presencial: Literal[
        "superprioridade_80_mais",
        "prioridade_legal_caput",
        "prioridade_doador_sangue",
        "fila_comum",
    ]
    tem_superprioridade_80_mais: bool
    grupos_prioridade_presencial: list[str]
    doador_sangue_comprovante_valido: bool
    tem_prioridade_processual_judicial: bool
    tem_prioridade_administrativa_federal: bool
    fundamentos_tramitacao_prioritaria: list[str]
    elegivel_meia_entrada_federal: bool
    modalidades_meia_entrada: list[str]
    meia_entrada_acompanhante: bool
    sujeito_cota_40_pct: bool
    valor_meia_entrada: Decimal
    economia_por_ingresso: Decimal
    valor_total_com_acompanhante: Decimal
    direito_vaga_estacionamento_especial: bool
    tipo_credencial_estacionamento: str
    transporte_urbano_gratuito_federal: bool
    resumo: str
    alertas: list[str] = Field(default_factory=list)
    citacoes: list[LegalCitation] = Field(default_factory=list)
    prazos: list[StatutoryDeadline] = Field(default_factory=list)
    passos_acao: list[ActionStep] = Field(default_factory=list)
    aviso_legal: str
