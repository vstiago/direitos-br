"""Modelos Pydantic v2 Zero-PII do domínio `justica`."""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from direitos_br.core.citations import ActionStep, LegalCitation, StatutoryDeadline
from direitos_br.core.zero_pii import StrictZeroPIIModel


class JusticaStatus(StrEnum):
    """Classificação determinística do enquadramento de Acesso à Justiça / Pensão."""

    DIREITO_CONFIGURADO = "direito_configurado"
    ELEGIVEL_COM_RESSALVAS = "elegivel_com_ressalvas"
    ATENCAO_PROCEDIMENTO = "atencao_procedimento"
    NAO_APLICAVEL = "nao_aplicavel"


TipoCausaJustica = Literal[
    "civel_consumidor_particular",
    "familia_pensao_guarda",
    "federal_inss_caixa_rfb",
    "saude_sus_federal",
    "saude_sus_estadual_municipal",
    "fazenda_estadual_municipal",
    "trabalhista_clt",
]

CenarioPensao = Literal[
    "execucao_atraso",
    "reajuste_anual",
    "maioridade_exoneracao",
    "revisao_valor",
]


class GratuidadeAcessoInput(StrictZeroPIIModel):
    """Entrada anônima para triagem de Gratuidade de Justiça, Defensoria e Juizados."""

    tipo_causa: TipoCausaJustica = Field(
        default="civel_consumidor_particular",
        description="Natureza jurídica da demanda (cível, família, federal/INSS, saúde ou CLT).",
    )
    valor_causa: Decimal = Field(
        default=Decimal("15000.00"),
        ge=Decimal("0.00"),
        description="Valor econômico estimado da causa ou pedido (R$).",
    )
    renda_familiar_mensal: Decimal = Field(
        default=Decimal("2500.00"),
        ge=Decimal("0.00"),
        description="Renda bruta mensal total do núcleo familiar (R$).",
    )
    gastos_saude_ou_extraordinarios_mensais: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description=(
            "Gastos mensais com saúde por doença/acidente ou despesas extraordinárias "
            "indispensáveis dedutíveis na aferição (Res. CSDPU nº 240/2025, art. 2º, § 6º) (R$)."
        ),
    )
    membros_familia: int = Field(
        default=3,
        ge=1,
        le=30,
        description=(
            "Total de pessoas no núcleo familiar sob o mesmo teto com dependência econômica."
        ),
    )
    recebe_bolsa_familia_ou_bpc: bool = Field(
        default=False,
        description="Requerente beneficiário do Bolsa Família ou BPC/LOAS.",
    )
    idoso_renda_ate_1sm: bool = Field(
        default=False,
        description="Pessoa idosa cuja renda total decorra de benefício previdenciário até 1 SM.",
    )
    demanda_pericia_complexa: bool = Field(
        default=False,
        description=(
            "Demanda exige prova pericial complexa incompatível com rito sumaríssimo de JEC."
        ),
    )


class GratuidadeAcessoResult(BaseModel):
    """Resultado determinístico da triagem de Gratuidade de Justiça, DPU/DPE e Juizados."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    status: JusticaStatus
    defensoria_competente: Literal["DPU", "DPE", "sindicato_oab_ou_npjs"]
    presuncao_defensoria_atendida: bool
    gratuidade_judicial_cpc_aplicavel: bool
    clt_gratuidade_objetiva_40_rgps: bool
    suspensao_sucumbencia_anos: int
    orgao_judicial_indicado: str
    cabe_sem_advogado_1a_instancia: bool
    renda_familiar_aferida: Decimal
    renda_per_capita_aferida: Decimal
    teto_juizado_aplicavel: Decimal
    direitos_aplicaveis: list[str]
    prazos: list[StatutoryDeadline]
    citacoes: list[LegalCitation]
    passos_acao: list[ActionStep]
    ressalvas: list[str]
    resumo: str
    aviso_legal: str


class PensaoAlimenticiaInput(StrictZeroPIIModel):
    """Entrada anônima para Execução (3 parcelas), Reajuste, Maioridade e Revisão de Pensão."""

    cenario: CenarioPensao = Field(
        default="execucao_atraso",
        description="Cenário avaliado na pensão alimentícia.",
    )
    possui_titulo_judicial_ou_acordo_homologado: bool = Field(
        default=True,
        description="Indica existência de sentença, decisão liminar ou acordo homologado em juízo.",
    )
    valor_parcela_mensal: Decimal = Field(
        default=Decimal("500.00"),
        ge=Decimal("0.00"),
        description="Valor mensal vigente da pensão alimentícia (R$).",
    )
    parcelas_atrasadas_total: int = Field(
        default=0,
        ge=0,
        le=120,
        description="Quantidade total de meses vencidos e não pagos integralmente.",
    )
    ganhos_liquidos_alimentante: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description=(
            "Ganhos líquidos mensais do alimentante, quando conhecido, para teto de 50% em folha "
            "(CPC, art. 529, § 3º) (R$)."
        ),
    )
    base_reajuste: Literal["salario_minimo", "percentual_indice"] = Field(
        default="salario_minimo",
        description="Critério de reajuste fixado no título judicial (salário mínimo ou índice).",
    )
    percentual_salario_minimo: Decimal = Field(
        default=Decimal("30.00"),
        ge=Decimal("0.00"),
        le=Decimal("500.00"),
        description="Percentual sobre o salário mínimo quando a base for SM (%).",
    )
    indice_reajuste_pct: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        le=Decimal("100.00"),
        description=(
            "Índice acumulado de correção (ex.: INPC/IPCA anual) quando indexado a índice (%)."
        ),
    )
    idade_alimentando: int = Field(
        default=10,
        ge=0,
        le=100,
        description="Idade do filho/alimentando (anos completos).",
    )
    alimentando_estudante_tecnico_ou_superior: bool = Field(
        default=False,
        description="Alimentando maior cursando ensino técnico ou superior com comprovação.",
    )
    alimentando_tem_renda_propria_suficiente: bool = Field(
        default=False,
        description="Alimentando já possui economia/subsistência própria comprovada.",
    )


class PensaoAlimenticiaResult(BaseModel):
    """Resultado determinístico para Execução, Reajuste e Maioridade em Pensão Alimentícia."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    status: JusticaStatus
    cenario: CenarioPensao
    rito_prisao_aplicavel: bool
    parcelas_rito_prisao: int
    parcelas_rito_penhora: int
    valor_principal_rito_prisao: Decimal
    valor_principal_rito_penhora: Decimal
    valor_total_principal_atraso: Decimal
    valor_parcela_reajustada: Decimal
    diferenca_reajuste_mensal: Decimal
    teto_desconto_folha_mensal: Decimal
    margem_adicional_atrasados_folha: Decimal
    exoneracao_automatica_proibida: bool
    direitos_aplicaveis: list[str]
    prazos: list[StatutoryDeadline]
    citacoes: list[LegalCitation]
    passos_acao: list[ActionStep]
    ressalvas: list[str]
    resumo: str
    aviso_legal: str


__all__ = [
    "CenarioPensao",
    "GratuidadeAcessoInput",
    "GratuidadeAcessoResult",
    "JusticaStatus",
    "PensaoAlimenticiaInput",
    "PensaoAlimenticiaResult",
    "TipoCausaJustica",
]
