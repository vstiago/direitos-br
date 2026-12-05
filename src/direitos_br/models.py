"""Modelos Pydantic v2 estritamente tipados e com política zero-PII."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

FORBIDDEN_PII_KEYS: frozenset[str] = frozenset(
    {
        "cpf",
        "nis",
        "nome",
        "nome_completo",
        "name",
        "full_name",
        "primeiro_nome",
        "sobrenome",
        "endereco",
        "address",
        "logradouro",
        "rg",
        "telefone",
        "celular",
        "phone",
        "email",
        "cep",
        "data_nascimento",
        "birth_date",
        "cns",
        "pis",
        "pasep",
        "titulo_eleitor",
        "ctps",
        "mae",
        "nome_mae",
        "pai",
        "nome_pai",
    }
)


class StrictZeroPIIModel(BaseModel):
    """Base estrita que proíbe campos extras e rejeita explicitamente chaves de PII."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_default=True,
    )

    @model_validator(mode="before")
    @classmethod
    def _reject_pii_keys(cls, data: Any) -> Any:
        if isinstance(data, dict):
            for raw_key in data:
                normalized = str(raw_key).strip().lower()
                if normalized in FORBIDDEN_PII_KEYS:
                    raise ValueError(
                        f"Campo de dado pessoal (PII) rejeitado pela política zero-PII: "
                        f"'{raw_key}'. Nunca informe CPF, NIS, nome ou endereço."
                    )
        return data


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
