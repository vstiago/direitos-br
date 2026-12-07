"""Modelos Pydantic v2 Zero-PII do domínio `tributario`."""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from direitos_br.core.citations import ActionStep, LegalCitation, StatutoryDeadline
from direitos_br.core.zero_pii import StrictZeroPIIModel


class TributarioStatus(StrEnum):
    """Classificação determinística do direito tributário avaliado."""

    ELEGIVEL = "elegivel"
    ELEGIVEL_COM_RESSALVAS = "elegivel_com_ressalvas"
    AGUARDANDO_VIGENCIA = "aguardando_vigencia"
    NAO_ELEGIVEL = "nao_elegivel"


CondicaoMedicaIr = Literal[
    "acidente_em_servico",
    "molestia_profissional",
    "tuberculose_ativa",
    "alienacao_mental",
    "esclerose_multipla",
    "neoplasia_maligna",
    "cegueira",
    "hanseniase",
    "paralisia_irreversivel",
    "cardiopatia_grave",
    "doenca_de_parkinson",
    "espondiloartrose_anquilosante",
    "nefropatia_grave",
    "hepatopatia_grave",
    "doenca_de_paget",
    "contaminacao_radiacao",
    "sida_aids",
    "fibrose_cistica",
    "outra_nao_listada",
]

TipoRendimentoIr = Literal[
    "aposentadoria_inss_rpps",
    "pensao_por_morte",
    "previdencia_privada_complementar",
    "salario_ativa",
    "misto_aposentadoria_e_ativa",
]


class IrDoencaGraveInput(StrictZeroPIIModel):
    """Entrada anônima para avaliação de isenção de IRPF por doença grave (Lei nº 7.713/88)."""

    condicao_medica: CondicaoMedicaIr = Field(
        default="neoplasia_maligna",
        description="Doença grave prevista no rol taxativo do art. 6º, XIV, da Lei nº 7.713/1988.",
    )
    tipo_rendimento: TipoRendimentoIr = Field(
        default="aposentadoria_inss_rpps",
        description="Natureza do rendimento percebido (inatividade/pensão ou atividade laboral).",
    )
    possui_laudo_medico_oficial: bool = Field(
        default=False,
        description=(
            "Laudo pericial emitido por serviço médico oficial da União, Estados, DF ou Municípios."
        ),
    )
    possui_laudo_medico_particular: bool = Field(
        default=True,
        description=(
            "Laudo, biópsia, exames ou relatório emitido por médico assistente (Súmula 598 STJ)."
        ),
    )
    doenca_em_remissao_sem_sintomas: bool = Field(
        default=False,
        description=(
            "Indica cura aparente, remissão clínica ou ausência atual de sintomas (Súmula 627 STJ)."
        ),
    )
    ir_retido_mensal_medio: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor médio mensal aproximado de IR retido nos proventos isentáveis (R$).",
    )
    meses_desde_diagnostico_com_ir: int = Field(
        default=0,
        ge=0,
        le=600,
        description=(
            "Meses com retenção de IR após a data do diagnóstico médico (retroativo até 60 meses)."
        ),
    )


class IrDoencaGraveResult(BaseModel):
    """Resultado determinístico da avaliação de isenção de IRPF por doença grave."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    status: TributarioStatus
    no_rol_taxativo: bool
    isencao_aplicavel: bool
    isencao_parcial_apenas_inatividade: bool
    via_administrativa_pronta: bool
    via_judicial_dispensa_laudo_oficial: bool
    meses_restituiveis: int
    economia_anual_estimada: Decimal
    restituicao_retroativa_estimada: Decimal
    cabe_jef: bool
    teto_jef: Decimal
    direitos_aplicaveis: list[str]
    prazos: list[StatutoryDeadline]
    citacoes: list[LegalCitation]
    passos_acao: list[ActionStep]
    ressalvas: list[str]
    resumo: str
    aviso_legal: str


class IrpfAnualInput(StrictZeroPIIModel):
    """Entrada anônima para comparativo da Declaração de Ajuste Anual (Simplificado x Completo)."""

    rendimentos_tributaveis_anuais: Decimal = Field(
        default=Decimal("84000.00"),
        ge=Decimal("0.00"),
        description=(
            "Total anual de rendimentos tributáveis sujeitos ao ajuste (excluído o 13º "
            "salário) (R$)."
        ),
    )
    contribuicao_previdencia_oficial: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Contribuições anuais à Previdência Oficial (INSS/RPPS) (R$).",
    )
    numero_dependentes: int = Field(
        default=0,
        ge=0,
        le=20,
        description="Número de dependentes legais declarados no ano-calendário.",
    )
    despesas_medicas_anuais: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Despesas médicas e odontológicas dedutíveis sem teto legal (R$).",
    )
    despesas_educacao_anuais: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Despesas anuais com instrução formal do titular e dependentes (R$).",
    )
    qtd_pessoas_educacao: int = Field(
        default=1,
        ge=0,
        le=21,
        description=(
            "Quantidade de pessoas (titular e dependentes) com gastos de instrução (limite "
            "individual)."
        ),
    )
    contribuicao_pgbl_anual: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description=(
            "Aportes anuais em previdência complementar PGBL (teto de 12% se contribuir ao "
            "RGPS/RPPS)."
        ),
    )
    pensao_alimenticia_judicial_anual: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description=(
            "Pensão alimentícia paga por decisão judicial ou escritura pública no ano (R$)."
        ),
    )
    irrf_retido_ou_carne_leao_anual: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description=(
            "Total anual já retido na fonte ou pago via Carnê-Leão sobre rendimentos do "
            "ajuste (R$)."
        ),
    )
    aposentado_65_mais: bool = Field(
        default=False,
        description=(
            "Contribuinte com 65 anos ou mais (sinaliza parcela isenta adicional de "
            "aposentadoria/pensão)."
        ),
    )
    outros_rendimentos_isentos_ou_exclusivos_anuais: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description=(
            "Outros rendimentos isentos, exclusivos ou dividendos no ano para checagem de alta "
            "renda (R$)."
        ),
    )


class IrpfAnualResult(BaseModel):
    """Resultado determinístico do comparativo IRPF Anual (Simplificado x Completo + Lei 15.270)."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    status: TributarioStatus
    rendimentos_tributaveis_anuais: Decimal
    desconto_simplificado: Decimal
    base_simplificada: Decimal
    imposto_tabela_simplificado: Decimal
    reducao_lei_15270_simplificado: Decimal
    imposto_devido_simplificado: Decimal
    saldo_simplificado: Decimal
    deducao_dependentes: Decimal
    deducao_educacao_aproveitada: Decimal
    deducao_pgbl_aproveitada: Decimal
    total_deducoes_legais: Decimal
    base_completa: Decimal
    imposto_tabela_completa: Decimal
    reducao_lei_15270_completa: Decimal
    imposto_devido_completa: Decimal
    saldo_completo: Decimal
    modelo_mais_vantajoso: Literal["simplificado", "completo", "empate"]
    economia_escolha: Decimal
    aliquota_efetiva_melhor_pct: Decimal
    alerta_altas_rendas: bool
    direitos_aplicaveis: list[str]
    prazos: list[StatutoryDeadline]
    citacoes: list[LegalCitation]
    passos_acao: list[ActionStep]
    ressalvas: list[str]
    resumo: str
    aviso_legal: str


class CashbackReformaInput(StrictZeroPIIModel):
    """Entrada anônima para simulação de Cashback da Reforma Tributária (LC nº 214/2025)."""

    inscrito_cadunico: bool = Field(
        default=True,
        description="Família inscrita no Cadastro Único (CadÚnico).",
    )
    cpf_regular: bool = Field(
        default=True,
        description="Responsável familiar com CPF em situação regular.",
    )
    reside_no_brasil: bool = Field(
        default=True,
        description="Residência em território nacional.",
    )
    renda_familiar_mensal: Decimal = Field(
        default=Decimal("1621.00"),
        ge=Decimal("0.00"),
        description="Renda familiar bruta mensal total (R$).",
    )
    membros_familia: int = Field(
        default=3,
        ge=1,
        le=30,
        description="Quantidade total de moradores do domicílio.",
    )
    gasto_mensal_energia: Decimal = Field(
        default=Decimal("150.00"),
        ge=Decimal("0.00"),
        description="Gasto mensal com conta de energia elétrica residencial (R$).",
    )
    gasto_mensal_agua_esgoto: Decimal = Field(
        default=Decimal("90.00"),
        ge=Decimal("0.00"),
        description="Gasto mensal com abastecimento de água e esgotamento sanitário (R$).",
    )
    gasto_mensal_gas_botijao_ou_canalizado: Decimal = Field(
        default=Decimal("110.00"),
        ge=Decimal("0.00"),
        description="Gasto mensal equivalente com botijão GLP até 13 kg ou gás canalizado (R$).",
    )
    gasto_mensal_telecom: Decimal = Field(
        default=Decimal("80.00"),
        ge=Decimal("0.00"),
        description="Gasto mensal com serviços de telecomunicações/internet (R$).",
    )
    gasto_mensal_demais_itens_tributados: Decimal = Field(
        default=Decimal("400.00"),
        ge=Decimal("0.00"),
        description=(
            "Demais gastos mensais tributados por CBS/IBS com CPF na nota (fora Cesta Zero e "
            "IS) (R$)."
        ),
    )


class CashbackReformaResult(BaseModel):
    """Resultado determinístico da simulação de Cashback CBS/IBS (LC nº 214/2025)."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    status: TributarioStatus
    criterios_elegiveis: bool
    cashback_cbs_ativo_na_data: bool
    cashback_ibs_ativo_na_data: bool
    renda_per_capita: Decimal
    limite_renda_per_capita: Decimal
    gasto_essenciais: Decimal
    cashback_mensal_fase_2027_cbs: Decimal
    cashback_mensal_fase_plena_cbs_ibs: Decimal
    cashback_anual_fase_2027_cbs: Decimal
    cashback_anual_fase_plena_cbs_ibs: Decimal
    cashback_mensal_vigente_na_data: Decimal
    direitos_aplicaveis: list[str]
    prazos: list[StatutoryDeadline]
    citacoes: list[LegalCitation]
    passos_acao: list[ActionStep]
    ressalvas: list[str]
    resumo: str
    aviso_legal: str


__all__ = [
    "CashbackReformaInput",
    "CashbackReformaResult",
    "CondicaoMedicaIr",
    "IrDoencaGraveInput",
    "IrDoencaGraveResult",
    "IrpfAnualInput",
    "IrpfAnualResult",
    "TipoRendimentoIr",
    "TributarioStatus",
]
