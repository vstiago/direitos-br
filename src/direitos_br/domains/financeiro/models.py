"""Modelos Pydantic v2 Zero-PII do domínio `financeiro`."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from direitos_br.core.citations import ActionStep, LegalCitation, StatutoryDeadline
from direitos_br.core.zero_pii import StrictZeroPIIModel
from direitos_br.domains.consumidor.models import JecRoutingInfo


class FinanceiroStatus(StrEnum):
    """Classificação determinística do direito financeiro ou bancário avaliado."""

    DIREITO_CONFIGURADO = "direito_configurado"
    PENDENTE_ANALISE_OU_PRAZO = "pendente_analise_ou_prazo"
    ELEGIVEL_COM_RESSALVAS = "elegivel_com_ressalvas"
    FORA_DO_PRAZO_OU_LIMITE = "fora_do_prazo_ou_limite"


class PixMedBancoInput(StrictZeroPIIModel):
    """Entrada anônima para Pix MED, fraude bancária e pacote essencial gratuito."""

    tipo_ocorrencia: Literal[
        "golpe_pix_vitima",
        "pix_bloqueado_recebedor",
        "fraude_conta_cartao",
        "tarifa_pacote_essencial",
    ] = Field(
        default="golpe_pix_vitima",
        description="Tipo de ocorrência financeira/bancária avaliada.",
    )
    dias_desde_evento: int = Field(
        default=1,
        ge=0,
        le=3650,
        description="Dias corridos desde a transação Pix, fraude, bloqueio ou cobrança.",
    )
    valor_afetado: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor financeiro contestado ou perdido na ocorrência (R$).",
    )
    contestou_no_banco: bool = Field(
        default=False,
        description="Indica se já houve solicitação formal de MED ou contestação no banco.",
    )
    registrou_bo: bool = Field(
        default=False,
        description="Indica se já há Boletim de Ocorrência registrado (sem informar número).",
    )
    coacao_ou_falha_seguranca_banco: bool = Field(
        default=False,
        description=(
            "Invasão de app, bypass biométrico, transação atípica fora do perfil ou falha de "
            "segurança interna da instituição financeira (Súmula 479 STJ)."
        ),
    )
    tarifa_cobrada_em_pacote_essencial: bool = Field(
        default=False,
        description=(
            "Cobrança de tarifa bancária sobre conta de Serviços Essenciais gratuitos "
            "(Res. CMN nº 3.919/2010: até 4 saques, 2 extratos e 2 transferências/mês)."
        ),
    )
    engano_justificavel: bool = Field(
        default=False,
        description="Indica se o banco demonstrou engano justificável compatível com boa-fé.",
    )
    data_evento: date | None = Field(
        default=None,
        description="Data opcional do evento (YYYY-MM-DD) para cálculo de prazos-limite.",
    )


class PixMedBancoResult(BaseModel):
    """Resultado determinístico para Pix MED, fraude bancária e pacote essencial."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    status: FinanceiroStatus
    tipo_ocorrencia: Literal[
        "golpe_pix_vitima",
        "pix_bloqueado_recebedor",
        "fraude_conta_cartao",
        "tarifa_pacote_essencial",
    ]
    med_elegivel: bool
    rastreamento_multicamadas_ativo: bool
    prazo_med_dias: int
    devolucao_em_dobro: bool
    valor_restituicao_estimado: Decimal
    direitos_aplicaveis: list[str]
    prazos: list[StatutoryDeadline]
    citacoes: list[LegalCitation]
    passos_acao: list[ActionStep]
    juizado_especial: JecRoutingInfo
    ressalvas: list[str]
    resumo: str
    aviso_legal: str


class RotativoConsignadoInput(StrictZeroPIIModel):
    """Entrada anônima para teto do rotativo (100%) e margem consignável INSS/BPC/CLT."""

    modalidade: Literal["rotativo_cartao", "margem_consignavel"] = Field(
        default="rotativo_cartao",
        description="Modalidade avaliada: teto do rotativo/parcelado ou margem consignável.",
    )
    valor_divida_original: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor original da fatura/saldo levado ao rotativo ou parcelamento (R$).",
    )
    total_cobrado_com_juros: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor total já cobrado ou somado com juros e encargos (R$).",
    )
    ja_pagou_excesso: bool = Field(
        default=False,
        description="Indica se o valor acima do teto legal já foi efetivamente pago.",
    )
    perfil_consignado: Literal[
        "inss_aposentado_pensionista",
        "bpc_loas",
        "clt_privado",
    ] = Field(
        default="inss_aposentado_pensionista",
        description="Vínculo/benefício para apuração da margem consignável legal.",
    )
    renda_liquida_base: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Benefício líquido ou salário líquido base para cálculo da margem (R$).",
    )
    desconto_emprestimo_atual: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Total mensal descontado atualmente em empréstimos consignados (R$).",
    )
    desconto_cartao_atual: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Total mensal descontado em cartão consignado / cartão benefício (R$).",
    )
    taxa_juros_mensal_cobrada_pct: Decimal | None = Field(
        default=None,
        ge=Decimal("0.00"),
        le=Decimal("100.00"),
        description="Taxa de juros mensal (% a.m.) informada no contrato consignado.",
    )
    desconto_nao_autorizado: bool = Field(
        default=False,
        description="Indica desconto em folha ou benefício realizado sem autorização válida.",
    )
    dias_desde_concessao_inss: int = Field(
        default=90,
        ge=0,
        le=3650,
        description="Dias corridos desde a concessão do benefício INSS/BPC (regra 90d IN 138).",
    )
    engano_justificavel: bool = Field(
        default=False,
        description="Indica engano justificável compatível com boa-fé.",
    )


class RotativoConsignadoResult(BaseModel):
    """Resultado determinístico para teto do rotativo e margem consignável."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    status: FinanceiroStatus
    modalidade: Literal["rotativo_cartao", "margem_consignavel"]
    violacao_teto_detectada: bool
    teto_legal_total: Decimal
    excesso_acima_teto: Decimal
    valor_restituicao_estimado: Decimal
    devolucao_em_dobro: bool
    limite_emprestimo_mensal: Decimal
    limite_cartao_mensal: Decimal
    limite_total_mensal: Decimal
    margem_disponivel_emprestimo: Decimal
    margem_disponivel_total: Decimal
    excesso_mensal_desconto: Decimal
    excede_teto_juros_inss: bool
    direitos_aplicaveis: list[str]
    prazos: list[StatutoryDeadline]
    citacoes: list[LegalCitation]
    passos_acao: list[ActionStep]
    juizado_especial: JecRoutingInfo
    ressalvas: list[str]
    resumo: str
    aviso_legal: str


class SuperendividamentoInput(StrictZeroPIIModel):
    """Entrada anônima para avaliação da Lei do Superendividamento (Lei nº 14.181/2021)."""

    renda_mensal_liquida: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Renda líquida mensal disponível da pessoa natural (R$).",
    )
    parcelas_dividas_consumo_mensais: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description=(
            "Soma mensal das parcelas de dívidas de consumo (cartões, empréstimos, carnês, "
            "cheque especial e contas básicas em atraso, R$)."
        ),
    )
    dividas_excluidas_garantia_ou_fiscais: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description=(
            "Soma mensal de dívidas excluídas pela lei (financiamento com garantia real, "
            "tributos, pensão alimentícia ou crédito rural, R$)."
        ),
    )
    total_dividas_consumo_acumulado: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Montante total estimado das dívidas de consumo para referência do plano (R$).",
    )
    inclui_emprestimo_consignado: bool = Field(
        default=False,
        description="Há descontos de empréstimo consignado entre as dívidas de consumo.",
    )
    ja_repactuou_nos_ultimos_2_anos: bool = Field(
        default=False,
        description="Já utilizou repactuação judicial de superendividamento nos últimos 2 anos.",
    )


class SuperendividamentoResult(BaseModel):
    """Resultado determinístico da avaliação de superendividamento (Lei nº 14.181/2021)."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    status: FinanceiroStatus
    enquadra_superendividamento: bool
    compromete_minimo_existencial: bool
    minimo_existencial_decreto: Decimal
    renda_disponivel_para_dividas: Decimal
    sobra_apos_parcelas: Decimal
    deficit_mensal_minimo_existencial: Decimal
    comprometimento_dividas_pct: Decimal
    parcela_mensal_maxima_plano_5_anos: Decimal
    parcela_referencia_60x: Decimal
    direitos_aplicaveis: list[str]
    prazos: list[StatutoryDeadline]
    citacoes: list[LegalCitation]
    passos_acao: list[ActionStep]
    juizado_especial: JecRoutingInfo
    ressalvas: list[str]
    resumo: str
    aviso_legal: str


class NegativacaoInput(StrictZeroPIIModel):
    """Entrada anônima para inscrição e baixa em cadastros restritivos (SPC/Serasa)."""

    tipo_ocorrencia: Literal[
        "divida_paga_nao_baixada",
        "sem_notificacao_previa",
        "divida_mais_5_anos",
        "divida_inexistente_fraude",
    ] = Field(
        default="divida_paga_nao_baixada",
        description="Cenário de restrição em cadastro de inadimplentes.",
    )
    dias_uteis_apos_quitacao: int = Field(
        default=0,
        ge=0,
        le=3650,
        description="Dias úteis decorridos após o pagamento integral do débito ou acordo.",
    )
    recebeu_notificacao_previa: bool = Field(
        default=False,
        description="Recebeu comunicação prévia por escrito antes da negativação (CDC art. 43).",
    )
    anos_desde_vencimento_divida: Decimal = Field(
        default=Decimal("0.0"),
        ge=Decimal("0.0"),
        le=Decimal("100.0"),
        description="Anos decorridos desde o vencimento originário da dívida.",
    )
    outra_negativacao_legitima_preexistente: bool = Field(
        default=False,
        description="Possui outra inscrição legítima preexistente ativa (Súmula 385 STJ).",
    )
    valor_cobrado_ou_pago_indevido: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        description="Valor indevidamente cobrado ou pago na dívida contestada (R$).",
    )
    ja_pagou_valor_indevido: bool = Field(
        default=False,
        description="Indica se pagou quantia indevida sob coação ou fraude.",
    )
    engano_justificavel: bool = Field(
        default=False,
        description="Indica engano justificável compatível com boa-fé.",
    )


class NegativacaoResult(BaseModel):
    """Resultado determinístico para negativação em cadastros de inadimplentes."""

    model_config = ConfigDict(extra="forbid")

    versao_parametros: str
    status: FinanceiroStatus
    tipo_ocorrencia: Literal[
        "divida_paga_nao_baixada",
        "sem_notificacao_previa",
        "divida_mais_5_anos",
        "divida_inexistente_fraude",
    ]
    direito_exclusao_imediata: bool
    cabimento_dano_moral: bool
    prazo_baixa_dias_uteis: int
    prazo_max_cadastro_anos: int
    devolucao_em_dobro: bool
    valor_restituicao_estimado: Decimal
    direitos_aplicaveis: list[str]
    prazos: list[StatutoryDeadline]
    citacoes: list[LegalCitation]
    passos_acao: list[ActionStep]
    juizado_especial: JecRoutingInfo
    ressalvas: list[str]
    resumo: str
    aviso_legal: str


__all__ = [
    "FinanceiroStatus",
    "JecRoutingInfo",
    "NegativacaoInput",
    "NegativacaoResult",
    "PixMedBancoInput",
    "PixMedBancoResult",
    "RotativoConsignadoInput",
    "RotativoConsignadoResult",
    "SuperendividamentoInput",
    "SuperendividamentoResult",
]
